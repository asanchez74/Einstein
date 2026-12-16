"""Lots à envoyer à une élève, après validation de l'administrateur.

Un lot est un sous-dossier `<dossier>/_sortant/<lot>/` contenant :
- `message.txt` : le texte envoyé à l'élève avant les documents ;
- des fichiers `*.pdf` (directement dans le lot) ;
- `PRET` : écrit EN DERNIER, contenant la liste des fichiers du lot
  (un nom par ligne, `message.txt` compris). Le lot n'est proposé que
  lorsque tous ces fichiers sont présents : Synology Drive ne synchronise
  pas les fichiers dans l'ordre d'écriture. Un `PRET` vide reste accepté
  (lot écrit directement sur le NAS, par SMB).

Le bot écrit `etat.json` : `propose`, puis `envoye` ou `annule`.
Rien n'est envoyé à l'élève sans un clic de l'administrateur.
"""

from dataclasses import dataclass
from datetime import datetime
import json
from pathlib import Path
import re
from typing import Any

from einstein_core.telegram.registre import Eleve

LOT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,47}$")
CALLBACK_MAX = 64
MESSAGE_MAX = 4096


class LotError(ValueError):
    """Lot incomplet ou refusé (le message est montré à l'administrateur)."""


@dataclass(frozen=True)
class Lot:
    eleve: Eleve
    nom: str
    dossier: Path
    message: str
    pdfs: tuple[Path, ...]

    def callback(self, action: str) -> str:
        return f"{action}:{self.eleve.cle}:{self.nom}"


def lire_etat(dossier: Path) -> dict[str, Any]:
    try:
        data = json.loads((dossier / "etat.json").read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def ecrire_etat(dossier: Path, etat: str, maintenant: datetime, **extra: Any) -> None:
    data = {"etat": etat, "date": maintenant.isoformat(timespec="seconds"), **extra}
    temporaire = dossier / "etat.json.tmp"
    temporaire.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temporaire.replace(dossier / "etat.json")


def charger_lot(eleve: Eleve, nom: str, max_upload_bytes: int) -> Lot:
    """Valide un lot ; lève LotError avec une explication lisible."""

    if not LOT_RE.fullmatch(nom):
        raise LotError(f"nom de lot refusé : {nom!r}")
    racine = eleve.sortant.resolve()
    dossier = (eleve.sortant / nom)
    if dossier.is_symlink() or not dossier.is_dir():
        raise LotError(f"{nom} : dossier introuvable")
    if dossier.resolve().parent != racine:
        raise LotError(f"{nom} : chemin hors de _sortant")
    lot_callback = f"x:{eleve.cle}:{nom}"
    if len(lot_callback.encode()) > CALLBACK_MAX:
        raise LotError(f"{nom} : nom trop long pour un bouton Telegram")

    invalides = noms_invalides(dossier)
    if invalides:
        raise LotError(f"{nom} : noms refusés dans PRET : {', '.join(invalides)}")
    manquants = fichiers_manquants(dossier)
    if manquants:
        raise LotError(f"{nom} : fichiers annoncés absents : {', '.join(manquants)}")

    fichier_message = dossier / "message.txt"
    if fichier_message.is_symlink() or not fichier_message.is_file():
        raise LotError(f"{nom} : message.txt manquant")
    message = fichier_message.read_text(encoding="utf-8").strip()
    if not message:
        raise LotError(f"{nom} : message.txt vide")
    if len(message) > MESSAGE_MAX:
        raise LotError(f"{nom} : message.txt dépasse {MESSAGE_MAX} caractères")

    pdfs = []
    for chemin in sorted(dossier.iterdir()):
        if chemin.suffix.lower() != ".pdf":
            continue
        if chemin.is_symlink() or not chemin.is_file():
            raise LotError(f"{nom} : {chemin.name} n'est pas un fichier ordinaire")
        if chemin.stat().st_size > max_upload_bytes:
            raise LotError(f"{nom} : {chemin.name} dépasse la limite d'envoi")
        pdfs.append(chemin)
    return Lot(eleve=eleve, nom=nom, dossier=dossier, message=message, pdfs=tuple(pdfs))


def fichiers_annonces(dossier: Path) -> list[str]:
    """Noms listés dans PRET (lignes vides et commentaires ignorés)."""

    try:
        lignes = (dossier / "PRET").read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return []
    return [l.strip() for l in lignes if l.strip() and not l.strip().startswith("#")]


def _nom_valide(nom: str) -> bool:
    return Path(nom).name == nom and nom not in {".", ".."}


def fichiers_manquants(dossier: Path) -> list[str]:
    """Fichiers annoncés dans PRET (noms valides) pas encore arrivés."""

    return [
        nom
        for nom in fichiers_annonces(dossier)
        if _nom_valide(nom) and not (dossier / nom).is_file()
    ]


def noms_invalides(dossier: Path) -> list[str]:
    """Noms de PRET qui sortiraient du lot (refusés par charger_lot)."""

    return [nom for nom in fichiers_annonces(dossier) if not _nom_valide(nom)]


def lots_en_attente(eleve: Eleve) -> dict[str, list[str]]:
    """Lots marqués PRET dont des fichiers annoncés manquent encore."""

    attente: dict[str, list[str]] = {}
    if not eleve.sortant.is_dir():
        return attente
    for dossier in sorted(eleve.sortant.iterdir()):
        if dossier.is_symlink() or not dossier.is_dir():
            continue
        if (dossier / "PRET").is_file() and not lire_etat(dossier):
            manquants = fichiers_manquants(dossier)
            if manquants:
                attente[dossier.name] = manquants
    return attente


def lots_prets(eleve: Eleve) -> list[str]:
    """Noms des lots marqués PRET, complets et pas encore proposés."""

    if not eleve.sortant.is_dir():
        return []
    noms = []
    for dossier in sorted(eleve.sortant.iterdir()):
        if dossier.is_symlink() or not dossier.is_dir():
            continue
        if not (dossier / "PRET").is_file() or lire_etat(dossier):
            continue
        if fichiers_manquants(dossier):
            continue  # synchronisation en cours : on réessaie au cycle suivant
        noms.append(dossier.name)
    return noms


def apercu(lot: Lot) -> str:
    """Texte montré à l'administrateur avant validation."""

    fichiers = "\n".join(f"• {p.name}" for p in lot.pdfs) or "• (aucun PDF)"
    return (
        f"📤 Envoi proposé à {lot.eleve.nom} — lot « {lot.nom} »\n\n"
        f"Message :\n{lot.message}\n\nPièces jointes :\n{fichiers}"
    )


def clavier(lot: Lot) -> dict[str, Any]:
    return {
        "inline_keyboard": [
            [
                {"text": f"✅ Envoyer à {lot.eleve.nom}", "callback_data": lot.callback("env")},
                {"text": "❌ Annuler", "callback_data": lot.callback("ann")},
            ]
        ]
    }
