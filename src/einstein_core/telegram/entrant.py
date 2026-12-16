"""Dépôt des messages reçus d'une élève dans son dossier `_entrant/`.

Arborescence : `<dossier>/_entrant/AAAA-MM-JJ/`
- `HHMMSS_photo_<id>.jpg`, `HHMMSS_vocal_<id>.oga`, `HHMMSS_doc_<nom>` ;
- `demande.md` : journal horodaté des textes, légendes et fichiers reçus.
"""

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
import re
from typing import Any, Protocol

NOM_SUR_RE = re.compile(r"[^A-Za-z0-9._-]+")


class Telechargeur(Protocol):
    def download(self, file_id: str) -> bytes: ...


@dataclass
class Reception:
    """Ce qui a été reçu d'une élève pendant un cycle de lecture."""

    photos: int = 0
    vocaux: int = 0
    documents: int = 0
    textes: list[str] = field(default_factory=list)
    refuses: list[str] = field(default_factory=list)
    dossier: Path | None = None

    def ajouter(self, autre: "Reception") -> None:
        self.photos += autre.photos
        self.vocaux += autre.vocaux
        self.documents += autre.documents
        self.textes.extend(autre.textes)
        self.refuses.extend(autre.refuses)
        self.dossier = autre.dossier or self.dossier

    def vide(self) -> bool:
        return not (self.photos or self.vocaux or self.documents or self.textes or self.refuses)

    def resume(self) -> str:
        morceaux = []
        if self.photos:
            morceaux.append(f"{self.photos} photo(s)")
        if self.vocaux:
            morceaux.append(f"{self.vocaux} vocal(aux)")
        if self.documents:
            morceaux.append(f"{self.documents} document(s)")
        if self.textes:
            morceaux.append(f"{len(self.textes)} texte(s)")
        return ", ".join(morceaux) or "rien d'exploitable"


def nom_sur(nom: str, defaut: str = "fichier") -> str:
    """Nom de fichier sans séparateur de chemin ni caractère spécial."""

    propre = NOM_SUR_RE.sub("_", Path(nom).name).strip("._")
    return propre[:80] or defaut


def _ecrire_nouveau(chemin: Path, contenu: bytes) -> Path:
    """Écrit sans jamais écraser un fichier existant."""

    candidat = chemin
    n = 1
    while candidat.exists():
        candidat = chemin.with_name(f"{chemin.stem}-{n}{chemin.suffix}")
        n += 1
    candidat.write_bytes(contenu)
    return candidat


def enregistrer(
    message: dict[str, Any],
    dossier_eleve: Path,
    api: Telechargeur,
    maintenant: datetime,
    max_bytes: int,
) -> Reception:
    """Range un message dans `_entrant/AAAA-MM-JJ/` et retourne le décompte."""

    jour = dossier_eleve / "_entrant" / maintenant.strftime("%Y-%m-%d")
    jour.mkdir(parents=True, exist_ok=True)
    heure = maintenant.strftime("%H%M%S")
    mid = str(message.get("message_id", "0"))
    recu = Reception(dossier=jour)
    lignes: list[str] = []

    def telecharger(file_id: str, taille: int | None, cible: Path, libelle: str) -> bool:
        if taille is not None and taille > max_bytes:
            recu.refuses.append(f"{libelle} trop volumineux ({taille} octets)")
            lignes.append(f"- {libelle} refusé : trop volumineux pour l'API Bot")
            return False
        ecrit = _ecrire_nouveau(cible, api.download(file_id))
        lignes.append(f"- {libelle} : `{ecrit.name}`")
        return True

    photos = message.get("photo")
    if isinstance(photos, list) and photos:
        meilleure = max(photos, key=lambda p: (p.get("width", 0) * p.get("height", 0)))
        if telecharger(meilleure["file_id"], meilleure.get("file_size"), jour / f"{heure}_photo_{mid}.jpg", "photo"):
            recu.photos += 1

    for cle, ext in (("voice", ".oga"), ("audio", ".m4a")):
        media = message.get(cle)
        if isinstance(media, dict):
            if telecharger(media["file_id"], media.get("file_size"), jour / f"{heure}_vocal_{mid}{ext}", "vocal"):
                recu.vocaux += 1

    doc = message.get("document")
    if isinstance(doc, dict):
        nom = nom_sur(doc.get("file_name", ""), defaut=f"document_{mid}")
        if telecharger(doc["file_id"], doc.get("file_size"), jour / f"{heure}_doc_{nom}", "document"):
            recu.documents += 1

    for cle in ("text", "caption"):
        texte = message.get(cle)
        if isinstance(texte, str) and texte.strip():
            recu.textes.append(texte.strip())
            lignes.append(f"- texte : {texte.strip()}")

    if lignes:
        with (jour / "demande.md").open("a", encoding="utf-8") as journal:
            journal.write(f"\n## {maintenant.strftime('%H:%M:%S')} (message {mid})\n")
            journal.write("\n".join(lignes) + "\n")
    return recu
