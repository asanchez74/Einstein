"""Registre des personnes autorisées à parler au bot."""

from dataclasses import dataclass
import json
from pathlib import Path
import re

CLE_RE = re.compile(r"^[a-z][a-z0-9-]{0,30}$")


class RegistreError(ValueError):
    """Registre absent ou invalide."""


@dataclass(frozen=True)
class Eleve:
    """Élève accompagnée : ses messages vont dans son dossier de l'année."""

    cle: str
    nom: str
    telegram_id: int
    dossier: Path
    skill: str

    @property
    def entrant(self) -> Path:
        return self.dossier / "_entrant"

    @property
    def sortant(self) -> Path:
        return self.dossier / "_sortant"


@dataclass(frozen=True)
class Registre:
    """Administrateur (valide les envois) et élèves autorisées."""

    admin_id: int
    admin_nom: str
    eleves: tuple[Eleve, ...]

    def eleve_par_id(self, telegram_id: int) -> Eleve | None:
        return next((e for e in self.eleves if e.telegram_id == telegram_id), None)

    def eleve_par_cle(self, cle: str) -> Eleve | None:
        return next((e for e in self.eleves if e.cle == cle), None)


def _entier(valeur: object, champ: str) -> int:
    if isinstance(valeur, bool) or not isinstance(valeur, int) or valeur <= 0:
        raise RegistreError(f"{champ} : identifiant Telegram entier positif attendu")
    return valeur


def _texte(valeur: object, champ: str) -> str:
    if not isinstance(valeur, str) or not valeur.strip():
        raise RegistreError(f"{champ} : texte non vide attendu")
    return valeur.strip()


def load_registre(path: Path) -> Registre:
    """Charge et valide le registre JSON."""

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise RegistreError(f"Registre introuvable : {path}") from exc
    except json.JSONDecodeError as exc:
        raise RegistreError(f"Registre JSON invalide : {exc}") from exc
    if not isinstance(data, dict):
        raise RegistreError("Registre : objet JSON attendu")

    admin = data.get("admin")
    if not isinstance(admin, dict):
        raise RegistreError("admin : objet attendu")
    admin_id = _entier(admin.get("telegram_id"), "admin.telegram_id")
    admin_nom = _texte(admin.get("nom"), "admin.nom")

    brutes = data.get("eleves")
    if not isinstance(brutes, list) or not brutes:
        raise RegistreError("eleves : liste non vide attendue")

    eleves: list[Eleve] = []
    for index, brut in enumerate(brutes):
        prefixe = f"eleves[{index}]"
        if not isinstance(brut, dict):
            raise RegistreError(f"{prefixe} : objet attendu")
        cle = _texte(brut.get("cle"), f"{prefixe}.cle")
        if not CLE_RE.fullmatch(cle):
            raise RegistreError(f"{prefixe}.cle : minuscules, chiffres et tirets seulement")
        dossier = Path(_texte(brut.get("dossier"), f"{prefixe}.dossier"))
        if not dossier.is_absolute():
            raise RegistreError(f"{prefixe}.dossier : chemin absolu attendu")
        eleves.append(
            Eleve(
                cle=cle,
                nom=_texte(brut.get("nom"), f"{prefixe}.nom"),
                telegram_id=_entier(brut.get("telegram_id"), f"{prefixe}.telegram_id"),
                dossier=dossier,
                skill=_texte(brut.get("skill", f"/{cle}"), f"{prefixe}.skill"),
            )
        )

    ids = [e.telegram_id for e in eleves]
    if len(set(ids)) != len(ids):
        raise RegistreError("Deux élèves partagent le même identifiant Telegram")
    if admin_id in ids:
        raise RegistreError("L'administrateur ne peut pas être aussi une élève")
    cles = [e.cle for e in eleves]
    if len(set(cles)) != len(cles):
        raise RegistreError("Deux élèves partagent la même clé")

    return Registre(admin_id=admin_id, admin_nom=admin_nom, eleves=tuple(eleves))
