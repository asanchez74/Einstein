"""Configuration du bot Telegram (variables EINSTEIN_TELEGRAM_*)."""

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class TelegramSettings(BaseSettings):
    """Configuration chargée depuis les variables d'environnement."""

    model_config = SettingsConfigDict(
        env_prefix="EINSTEIN_TELEGRAM_",
        case_sensitive=False,
        extra="ignore",
    )

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    # Fichier contenant uniquement le jeton du bot (secret, jamais dans Git).
    token_file: Path = Path("/secrets/telegram_token")
    # Registre JSON : administrateur et élèves autorisés.
    registre_file: Path = Path("/config/eleves.json")
    # Offset de lecture et battement de cœur pour le healthcheck.
    state_dir: Path = Path("/state")
    poll_timeout_seconds: int = Field(default=50, ge=1, le=50)
    http_timeout_seconds: float = Field(default=70, gt=0, le=300, allow_inf_nan=False)
    # Limite de téléchargement de l'API Bot (20 Mo) et d'envoi (50 Mo).
    max_download_bytes: int = Field(default=20 * 1024 * 1024, ge=1, le=20 * 1024 * 1024)
    max_upload_bytes: int = Field(default=50 * 1024 * 1024, ge=1, le=50 * 1024 * 1024)
