"""Boucle du bot : lecture des messages, notifications, envois validés."""

from collections.abc import Callable
from datetime import datetime, timedelta
import logging
from pathlib import Path
from typing import Any, Protocol

from einstein_core.telegram import entrant, sortant
from einstein_core.telegram.api import TelegramError
from einstein_core.telegram.registre import Eleve, Registre

logger = logging.getLogger(__name__)

ATTENTE_ALERTE = timedelta(minutes=10)


class Api(Protocol):
    def get_updates(self, offset: int | None, timeout: int) -> list[dict[str, Any]]: ...
    def download(self, file_id: str) -> bytes: ...
    def send_message(self, chat_id: int, text: str, reply_markup: dict[str, Any] | None = None) -> dict[str, Any]: ...
    def edit_message_text(self, chat_id: int, message_id: int, text: str) -> None: ...
    def answer_callback(self, callback_id: str, text: str = "") -> None: ...
    def send_document(self, chat_id: int, path: Path, caption: str | None = None) -> None: ...


class Bot:
    """Un cycle = un appel getUpdates, puis l'examen des lots à proposer."""

    def __init__(
        self,
        api: Api,
        registre: Registre,
        state_dir: Path,
        poll_timeout: int = 50,
        max_download_bytes: int = 20 * 1024 * 1024,
        max_upload_bytes: int = 50 * 1024 * 1024,
        horloge: Callable[[], datetime] = datetime.now,
    ) -> None:
        self.api = api
        self.registre = registre
        self.state_dir = state_dir
        self.poll_timeout = poll_timeout
        self.max_download_bytes = max_download_bytes
        self.max_upload_bytes = max_upload_bytes
        self.horloge = horloge
        self._inconnus_signales: set[int] = set()
        self._attentes_signalees: set[tuple[str, str]] = set()

    # --- état persistant -------------------------------------------------

    @property
    def _fichier_offset(self) -> Path:
        return self.state_dir / "offset"

    def _lire_offset(self) -> int | None:
        try:
            return int(self._fichier_offset.read_text().strip())
        except (FileNotFoundError, ValueError):
            return None

    def _ecrire_offset(self, offset: int) -> None:
        temporaire = self._fichier_offset.with_suffix(".tmp")
        temporaire.write_text(str(offset))
        temporaire.replace(self._fichier_offset)

    def battement(self) -> None:
        (self.state_dir / "heartbeat").write_text(self.horloge().isoformat(timespec="seconds"))

    # --- cycle -----------------------------------------------------------

    def cycle(self) -> None:
        offset = self._lire_offset()
        updates = self.api.get_updates(offset, self.poll_timeout)
        receptions: dict[str, entrant.Reception] = {}
        try:
            for update in updates:
                try:
                    self._traiter(update, receptions)
                except TelegramError:
                    # Réseau ou API : l'offset n'avance pas, le message sera relu.
                    raise
                except Exception:
                    logger.exception("Mise à jour %s non traitée", update.get("update_id"))
                self._ecrire_offset(int(update["update_id"]) + 1)
        finally:
            # Un seul avis par élève et par cycle (un album = plusieurs messages).
            for cle, recu in receptions.items():
                eleve = self.registre.eleve_par_cle(cle)
                if eleve is not None and not recu.vide():
                    self._notifier_reception(eleve, recu)
        self.proposer_lots()
        self.battement()

    def _traiter(self, update: dict[str, Any], receptions: dict[str, entrant.Reception]) -> None:
        if "callback_query" in update:
            self._traiter_bouton(update["callback_query"])
            return
        message = update.get("message")
        if not isinstance(message, dict):
            return
        expediteur = (message.get("from") or {}).get("id")
        chat = (message.get("chat") or {})
        if chat.get("type") != "private" or not isinstance(expediteur, int):
            return  # groupes et canaux ignorés
        if expediteur == self.registre.admin_id:
            self._commande_admin(message)
            return
        eleve = self.registre.eleve_par_id(expediteur)
        if eleve is None:
            self._inconnu(expediteur, message)
            return
        recu = entrant.enregistrer(
            message, eleve.dossier, self.api, self.horloge(), self.max_download_bytes
        )
        receptions.setdefault(eleve.cle, entrant.Reception()).ajouter(recu)

    # --- élèves ------------------------------------------------------------

    def _notifier_reception(self, eleve: Eleve, recu: entrant.Reception) -> None:
        self.api.send_message(
            eleve.telegram_id,
            f"Bien reçu ({recu.resume()}). Je prépare tes documents, tu les recevras ici.",
        )
        lignes = [f"📥 {eleve.nom} : {recu.resume()}"]
        if recu.textes:
            lignes.append("« " + " / ".join(recu.textes)[:500] + " »")
        if recu.refuses:
            lignes.append("⚠️ " + "; ".join(recu.refuses))
        if recu.dossier is not None:
            lignes.append(f"Dossier : {recu.dossier.relative_to(eleve.dossier)}")
        lignes.append(f"Pour préparer : {eleve.skill}")
        self.api.send_message(self.registre.admin_id, "\n".join(lignes))

    def _inconnu(self, expediteur: int, message: dict[str, Any]) -> None:
        logger.info("Message ignoré d'un compte non autorisé : %s", expediteur)
        # /start obtient toujours une réponse ; tout autre premier message aussi,
        # une seule fois (le bouton Démarrer n'apparaît pas toujours).
        demande_start = (message.get("text") or "").startswith("/start")
        if expediteur in self._inconnus_signales and not demande_start:
            return
        self._inconnus_signales.add(expediteur)
        self.api.send_message(
            expediteur,
            f"Ce bot est privé. Ton identifiant Telegram est {expediteur} : "
            "transmets-le à l'administrateur si tu dois y avoir accès.",
        )

    # --- administrateur ------------------------------------------------------

    def _commande_admin(self, message: dict[str, Any]) -> None:
        texte = (message.get("text") or "").strip()
        if texte.startswith("/statut") or texte.startswith("/start"):
            lignes = [f"Einstein en service. Élèves : {', '.join(e.nom for e in self.registre.eleves)}."]
            for eleve in self.registre.eleves:
                en_attente = [
                    d.name
                    for d in sorted(eleve.sortant.glob("*/"))
                    if sortant.lire_etat(d).get("etat") == "propose"
                ] if eleve.sortant.is_dir() else []
                if en_attente:
                    lignes.append(f"{eleve.nom} : en attente de validation → {', '.join(en_attente)}")
            self.api.send_message(self.registre.admin_id, "\n".join(lignes))

    def proposer_lots(self) -> None:
        for eleve in self.registre.eleves:
            for nom in sortant.lots_prets(eleve):
                dossier = eleve.sortant / nom
                try:
                    lot = sortant.charger_lot(eleve, nom, self.max_upload_bytes)
                except sortant.LotError as exc:
                    sortant.ecrire_etat(dossier, "refuse", self.horloge(), raison=str(exc))
                    self.api.send_message(self.registre.admin_id, f"⚠️ Lot refusé ({eleve.nom}) : {exc}")
                    continue
                reponse = self.api.send_message(
                    self.registre.admin_id, sortant.apercu(lot), reply_markup=sortant.clavier(lot)
                )
                sortant.ecrire_etat(
                    dossier, "propose", self.horloge(), message_id=reponse.get("message_id")
                )
            self._signaler_attentes(eleve)

    def _signaler_attentes(self, eleve: Eleve) -> None:
        """Un avis unique pour un lot resté incomplet plus de 10 minutes."""

        for nom, manquants in sortant.lots_en_attente(eleve).items():
            if (eleve.cle, nom) in self._attentes_signalees:
                continue
            try:
                pret = datetime.fromtimestamp((eleve.sortant / nom / "PRET").stat().st_mtime)
            except OSError:
                continue
            if self.horloge() - pret >= ATTENTE_ALERTE:
                self._attentes_signalees.add((eleve.cle, nom))
                self.api.send_message(
                    self.registre.admin_id,
                    f"⏳ Lot « {nom} » ({eleve.nom}) incomplet depuis plus de 10 min, "
                    f"il manque : {', '.join(manquants)}. "
                    "Vérifie la synchronisation ou écris le lot par SMB.",
                )

    def _traiter_bouton(self, callback: dict[str, Any]) -> None:
        cb_id = str(callback.get("id", ""))
        auteur = (callback.get("from") or {}).get("id")
        if auteur != self.registre.admin_id:
            logger.warning("Bouton ignoré : compte %s non administrateur", auteur)
            self.api.answer_callback(cb_id, "Action réservée à l'administrateur.")
            return
        action, _, reste = str(callback.get("data", "")).partition(":")
        cle, _, nom = reste.partition(":")
        eleve = self.registre.eleve_par_cle(cle)
        if eleve is None or not sortant.LOT_RE.fullmatch(nom):
            self.api.answer_callback(cb_id, "Lot inconnu.")
            return
        dossier = eleve.sortant / nom
        if sortant.lire_etat(dossier).get("etat") != "propose":
            self.api.answer_callback(cb_id, "Ce lot a déjà été traité.")
            return
        message = callback.get("message") or {}
        if action == "ann":
            sortant.ecrire_etat(dossier, "annule", self.horloge())
            self.api.answer_callback(cb_id, "Annulé.")
            self._editer(message, f"❌ Envoi annulé : lot « {nom} » ({eleve.nom}).")
            return
        if action != "env":
            self.api.answer_callback(cb_id, "Action inconnue.")
            return
        try:
            lot = sortant.charger_lot(eleve, nom, self.max_upload_bytes)
        except sortant.LotError as exc:
            sortant.ecrire_etat(dossier, "refuse", self.horloge(), raison=str(exc))
            self.api.answer_callback(cb_id, "Lot invalide.")
            self._editer(message, f"⚠️ Lot refusé : {exc}")
            return
        # Marqué avant l'envoi : un redémarrage au milieu ne renvoie jamais deux fois.
        sortant.ecrire_etat(dossier, "envoi_en_cours", self.horloge())
        self.api.answer_callback(cb_id, f"Envoi à {eleve.nom}…")
        self.api.send_message(eleve.telegram_id, lot.message)
        for pdf in lot.pdfs:
            self.api.send_document(eleve.telegram_id, pdf)
        sortant.ecrire_etat(dossier, "envoye", self.horloge(), pdfs=[p.name for p in lot.pdfs])
        self._editer(message, f"✅ Envoyé à {eleve.nom} : lot « {nom} » ({len(lot.pdfs)} PDF).")

    def _editer(self, message: dict[str, Any], texte: str) -> None:
        chat_id = (message.get("chat") or {}).get("id")
        message_id = message.get("message_id")
        if isinstance(chat_id, int) and isinstance(message_id, int):
            self.api.edit_message_text(chat_id, message_id, texte)
        else:
            self.api.send_message(self.registre.admin_id, texte)
