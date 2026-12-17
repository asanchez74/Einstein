"""Tests du bot Telegram avec une fausse API, sans réseau."""

from datetime import datetime
import json
from pathlib import Path

import pytest

from einstein_core.telegram import sortant
from einstein_core.telegram.api import TelegramAPI, TelegramError
from einstein_core.telegram.bot import Bot
from einstein_core.telegram.entrant import nom_sur
from einstein_core.telegram.registre import RegistreError, load_registre

ADMIN = 100
CLARA = 200
NOEMIE = 300
INCONNU = 999
MAINTENANT = datetime(2026, 12, 16, 14, 30, 5)


class FausseAPI:
    def __init__(self) -> None:
        self.updates: list[list[dict]] = []
        self.fichiers: dict[str, bytes] = {}
        self.messages: list[tuple[int, str, dict | None]] = []
        self.documents: list[tuple[int, str]] = []
        self.editions: list[tuple[int, int, str]] = []
        self.reponses: list[tuple[str, str]] = []
        self.panne_download = False
        self.offsets: list[int | None] = []

    def get_updates(self, offset, timeout):
        self.offsets.append(offset)
        return self.updates.pop(0) if self.updates else []

    def download(self, file_id):
        if self.panne_download:
            raise TelegramError("download : réseau indisponible")
        return self.fichiers[file_id]

    def send_message(self, chat_id, text, reply_markup=None):
        self.messages.append((chat_id, text, reply_markup))
        return {"message_id": len(self.messages)}

    def edit_message_text(self, chat_id, message_id, text):
        self.editions.append((chat_id, message_id, text))

    def answer_callback(self, callback_id, text=""):
        self.reponses.append((callback_id, text))

    def send_document(self, chat_id, path, caption=None):
        self.documents.append((chat_id, Path(path).name))

    def a_ecrit(self, chat_id):
        return [t for c, t, _ in self.messages if c == chat_id]


@pytest.fixture
def env(tmp_path):
    dossiers = {}
    for cle in ("clara", "noemie"):
        dossiers[cle] = tmp_path / cle
        dossiers[cle].mkdir()
    registre_file = tmp_path / "eleves.json"
    registre_file.write_text(
        json.dumps(
            {
                "admin": {"nom": "Tonio", "telegram_id": ADMIN},
                "eleves": [
                    {"cle": "clara", "nom": "Clara", "telegram_id": CLARA, "dossier": str(dossiers["clara"])},
                    {"cle": "noemie", "nom": "Noémie", "telegram_id": NOEMIE, "dossier": str(dossiers["noemie"])},
                ],
            }
        ),
        encoding="utf-8",
    )
    state = tmp_path / "state"
    state.mkdir()
    api = FausseAPI()
    bot = Bot(api, load_registre(registre_file), state, horloge=lambda: MAINTENANT)
    return api, bot, dossiers, state


def msg(update_id, expediteur, **contenu):
    return {
        "update_id": update_id,
        "message": {
            "message_id": update_id,
            "from": {"id": expediteur},
            "chat": {"id": expediteur, "type": "private"},
            **contenu,
        },
    }


def bouton(update_id, auteur, data, message_id=1):
    return {
        "update_id": update_id,
        "callback_query": {
            "id": f"cb{update_id}",
            "from": {"id": auteur},
            "data": data,
            "message": {"message_id": message_id, "chat": {"id": ADMIN}},
        },
    }


def preparer_lot(dossier: Path, nom="2026-12-16_allemand", pret=True):
    lot = dossier / "_sortant" / nom
    lot.mkdir(parents=True)
    (lot / "message.txt").write_text("Coucou, voici tes documents.", encoding="utf-8")
    (lot / "resume.pdf").write_bytes(b"%PDF-1.4 resume")
    (lot / "notes.tex").write_text("ignoré", encoding="utf-8")
    if pret:
        (lot / "PRET").touch()
    return lot


# --- registre ------------------------------------------------------------------


def test_registre_refuse_admin_eleve(tmp_path):
    f = tmp_path / "r.json"
    f.write_text(json.dumps({
        "admin": {"nom": "T", "telegram_id": 1},
        "eleves": [{"cle": "clara", "nom": "C", "telegram_id": 1, "dossier": "/x"}],
    }))
    with pytest.raises(RegistreError, match="administrateur"):
        load_registre(f)


@pytest.mark.parametrize("cle", ["Clara", "../x", "", "a b"])
def test_registre_refuse_cle_invalide(tmp_path, cle):
    f = tmp_path / "r.json"
    f.write_text(json.dumps({
        "admin": {"nom": "T", "telegram_id": 1},
        "eleves": [{"cle": cle, "nom": "C", "telegram_id": 2, "dossier": "/x"}],
    }))
    with pytest.raises(RegistreError):
        load_registre(f)


def test_registre_refuse_dossier_relatif(tmp_path):
    f = tmp_path / "r.json"
    f.write_text(json.dumps({
        "admin": {"nom": "T", "telegram_id": 1},
        "eleves": [{"cle": "clara", "nom": "C", "telegram_id": 2, "dossier": "relatif"}],
    }))
    with pytest.raises(RegistreError, match="absolu"):
        load_registre(f)


# --- réception -------------------------------------------------------------------


def test_album_et_vocal_ranges_et_un_seul_avis(env):
    api, bot, dossiers, state = env
    api.fichiers = {"p1-grand": b"JPG1", "p2-grand": b"JPG2", "v1": b"OGG"}
    api.updates = [[
        msg(1, CLARA, photo=[{"file_id": "p1-petit", "width": 90, "height": 90},
                             {"file_id": "p1-grand", "width": 1280, "height": 960}],
            caption="Exercice chapitre à compléter", media_group_id="g"),
        msg(2, CLARA, photo=[{"file_id": "p2-grand", "width": 1280, "height": 960}], media_group_id="g"),
        msg(3, CLARA, voice={"file_id": "v1", "duration": 33, "file_size": 3}),
    ]]

    bot.cycle()

    jour = dossiers["clara"] / "_entrant" / "2026-12-16"
    assert (jour / "143005_photo_1.jpg").read_bytes() == b"JPG1"
    assert (jour / "143005_photo_2.jpg").read_bytes() == b"JPG2"
    assert (jour / "143005_vocal_3.oga").read_bytes() == b"OGG"
    assert "Exercice chapitre à compléter" in (jour / "demande.md").read_text(encoding="utf-8")
    avis_admin = api.a_ecrit(ADMIN)
    assert len(avis_admin) == 1
    assert "Clara : 2 photo(s), 1 vocal(aux), 1 texte(s)" in avis_admin[0]
    assert "/clara" in avis_admin[0]
    assert len(api.a_ecrit(CLARA)) == 1
    assert (state / "offset").read_text() == "4"
    assert not (dossiers["noemie"] / "_entrant").exists()


def test_eleves_separees(env):
    api, bot, dossiers, _ = env
    api.fichiers = {"n": b"N"}
    api.updates = [[msg(1, NOEMIE, photo=[{"file_id": "n", "width": 1, "height": 1}])]]
    bot.cycle()
    assert list((dossiers["noemie"] / "_entrant" / "2026-12-16").glob("*.jpg"))
    assert not (dossiers["clara"] / "_entrant").exists()
    assert "Noémie : 1 photo(s)" in api.a_ecrit(ADMIN)[0]


def test_fichier_trop_gros_refuse(env):
    api, bot, dossiers, _ = env
    api.updates = [[msg(1, CLARA, document={"file_id": "d", "file_name": "gros.pdf", "file_size": 30_000_000})]]
    bot.cycle()
    assert "trop volumineux" in api.a_ecrit(ADMIN)[0]
    assert not list((dossiers["clara"] / "_entrant" / "2026-12-16").glob("*_doc_*"))


def test_nom_de_document_assaini():
    assert nom_sur("../../etc/passwd") == "passwd"
    assert nom_sur("Cours d'allemand é.pdf") == "Cours_d_allemand_.pdf"
    assert nom_sur("...") == "fichier"


def test_inconnu_ignore_et_recoit_son_identifiant_une_fois(env):
    api, bot, dossiers, _ = env
    api.updates = [[msg(1, INCONNU, text="salut"), msg(2, INCONNU, text="tu es là ?")]]
    bot.cycle()
    reponses = api.a_ecrit(INCONNU)
    assert len(reponses) == 1 and str(INCONNU) in reponses[0]
    assert api.a_ecrit(ADMIN) == []
    assert not any((d / "_entrant").exists() for d in dossiers.values())


def test_start_repond_toujours_meme_apres_un_autre_message(env):
    api, bot, _, _ = env
    api.updates = [[msg(1, INCONNU, text="salut"), msg(2, INCONNU, text="/start")]]
    bot.cycle()
    assert len(api.a_ecrit(INCONNU)) == 2


def test_groupes_ignores(env):
    api, bot, dossiers, _ = env
    update = msg(1, CLARA, text="salut")
    update["message"]["chat"]["type"] = "group"
    api.updates = [[update]]
    bot.cycle()
    assert api.messages == []


def test_panne_reseau_n_avance_pas_l_offset(env):
    api, bot, _, state = env
    api.panne_download = True
    api.updates = [[msg(5, CLARA, photo=[{"file_id": "x", "width": 1, "height": 1}])]]
    with pytest.raises(TelegramError):
        bot.cycle()
    assert not (state / "offset").exists()


# --- envoi validé ------------------------------------------------------------------


def test_lot_propose_puis_envoye_apres_clic_admin(env):
    api, bot, dossiers, _ = env
    lot = preparer_lot(dossiers["clara"])

    bot.cycle()

    assert sortant.lire_etat(lot)["etat"] == "propose"
    texte, clavier = [(t, k) for c, t, k in api.messages if c == ADMIN][0]
    assert "Envoi proposé à Clara" in texte and "resume.pdf" in texte and "notes.tex" not in texte
    data = clavier["inline_keyboard"][0][0]["callback_data"]
    assert data == "env:clara:2026-12-16_allemand"
    assert api.a_ecrit(CLARA) == []  # rien n'est parti sans validation

    api.updates = [[bouton(1, ADMIN, data)]]
    bot.cycle()

    assert api.a_ecrit(CLARA) == ["Coucou, voici tes documents."]
    assert api.documents == [(CLARA, "resume.pdf")]
    assert sortant.lire_etat(lot)["etat"] == "envoye"
    assert "✅ Envoyé à Clara" in api.editions[-1][2]


def test_double_clic_n_envoie_qu_une_fois(env):
    api, bot, dossiers, _ = env
    preparer_lot(dossiers["clara"])
    bot.cycle()
    data = "env:clara:2026-12-16_allemand"
    api.updates = [[bouton(1, ADMIN, data), bouton(2, ADMIN, data)]]
    bot.cycle()
    assert len(api.documents) == 1
    assert api.reponses[-1][1] == "Ce lot a déjà été traité."


def test_clic_d_une_eleve_refuse(env):
    api, bot, dossiers, _ = env
    lot = preparer_lot(dossiers["clara"])
    bot.cycle()
    api.updates = [[bouton(1, CLARA, "env:clara:2026-12-16_allemand")]]
    bot.cycle()
    assert api.documents == []
    assert sortant.lire_etat(lot)["etat"] == "propose"


def test_annulation(env):
    api, bot, dossiers, _ = env
    lot = preparer_lot(dossiers["clara"])
    bot.cycle()
    api.updates = [[bouton(1, ADMIN, "ann:clara:2026-12-16_allemand")]]
    bot.cycle()
    assert sortant.lire_etat(lot)["etat"] == "annule"
    assert api.a_ecrit(CLARA) == [] and api.documents == []


def test_lot_sans_marqueur_pret_ignore(env):
    api, bot, dossiers, _ = env
    lot = preparer_lot(dossiers["clara"], pret=False)
    bot.cycle()
    assert api.messages == [] and sortant.lire_etat(lot) == {}


def test_lot_sans_message_refuse(env):
    api, bot, dossiers, _ = env
    lot = preparer_lot(dossiers["clara"])
    (lot / "message.txt").unlink()
    bot.cycle()
    assert sortant.lire_etat(lot)["etat"] == "refuse"
    assert "message.txt manquant" in api.a_ecrit(ADMIN)[0]


def test_bouton_forge_hors_sortant_refuse(env):
    api, bot, dossiers, _ = env
    api.updates = [[bouton(1, ADMIN, "env:clara:../../etc")]]
    bot.cycle()
    assert api.reponses[-1][1] == "Lot inconnu."
    assert api.documents == []


def test_lot_d_une_eleve_jamais_envoye_a_l_autre(env):
    api, bot, dossiers, _ = env
    preparer_lot(dossiers["noemie"], nom="lot1")
    bot.cycle()
    api.updates = [[bouton(1, ADMIN, "env:clara:lot1")]]
    bot.cycle()
    assert api.documents == []
    api.updates = [[bouton(2, ADMIN, "env:noemie:lot1")]]
    bot.cycle()
    assert api.documents == [(NOEMIE, "resume.pdf")]


def test_lot_attend_les_fichiers_annonces_dans_pret(env):
    api, bot, dossiers, _ = env
    lot = preparer_lot(dossiers["clara"], pret=False)
    (lot / "PRET").write_text("message.txt\nresume.pdf\nfiche.pdf\n", encoding="utf-8")

    bot.cycle()  # fiche.pdf pas encore synchronisée
    assert api.messages == [] and sortant.lire_etat(lot) == {}

    (lot / "fiche.pdf").write_bytes(b"%PDF-1.4 fiche")
    bot.cycle()
    texte = api.a_ecrit(ADMIN)[0]
    assert "fiche.pdf" in texte and "resume.pdf" in texte
    assert sortant.lire_etat(lot)["etat"] == "propose"


def test_lot_incomplet_signale_une_fois_apres_dix_minutes(env):
    import os

    api, bot, dossiers, _ = env
    lot = preparer_lot(dossiers["clara"], pret=False)
    (lot / "PRET").write_text("message.txt\nabsent.pdf\n", encoding="utf-8")
    ancien = MAINTENANT.timestamp() - 11 * 60
    os.utime(lot / "PRET", (ancien, ancien))

    bot.cycle()
    bot.cycle()

    avis = api.a_ecrit(ADMIN)
    assert len(avis) == 1 and "absent.pdf" in avis[0]
    assert sortant.lire_etat(lot) == {}


def test_nom_hors_lot_dans_pret_refuse(env):
    api, bot, dossiers, _ = env
    lot = preparer_lot(dossiers["clara"], pret=False)
    (lot / "PRET").write_text("message.txt\n../../secret.pdf\n", encoding="utf-8")
    bot.cycle()
    assert sortant.lire_etat(lot)["etat"] == "refuse"
    assert "noms refusés" in api.a_ecrit(ADMIN)[0]


# --- client HTTP -------------------------------------------------------------------


def test_jeton_absent_des_erreurs(monkeypatch):
    import urllib.error
    import urllib.request

    secret = "123456:SECRET-TOKEN"

    def refus(request, timeout):
        raise urllib.error.URLError(OSError(f"connexion impossible à {request.full_url}"))

    monkeypatch.setattr(urllib.request, "urlopen", refus)
    with pytest.raises(TelegramError) as exc_info:
        TelegramAPI(secret).get_updates(None, 1)
    assert "SECRET" not in str(exc_info.value)
    assert exc_info.value.__cause__ is None
