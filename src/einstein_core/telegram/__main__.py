"""Point d'entrée : `python -m einstein_core.telegram [--verifier]`."""

import argparse
import logging
import sys
import time

from einstein_core.logging_config import configure_logging
from einstein_core.telegram.api import TelegramAPI, TelegramError
from einstein_core.telegram.bot import Bot
from einstein_core.telegram.config import TelegramSettings
from einstein_core.telegram.registre import RegistreError, load_registre

logger = logging.getLogger("einstein_core.telegram")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Bot Telegram Einstein")
    parser.add_argument(
        "--verifier",
        action="store_true",
        help="Valider le registre et les dossiers, puis quitter (aucun appel réseau)",
    )
    args = parser.parse_args(argv)
    settings = TelegramSettings()
    configure_logging(settings.log_level)

    try:
        registre = load_registre(settings.registre_file)
    except RegistreError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    manquants = [e.nom for e in registre.eleves if not e.dossier.is_dir()]
    if manquants:
        print(f"Dossier absent pour : {', '.join(manquants)}", file=sys.stderr)
        return 1
    if args.verifier:
        print(f"Registre valide : {len(registre.eleves)} élève(s), administrateur {registre.admin_nom}")
        return 0

    try:
        token = settings.token_file.read_text(encoding="utf-8").strip()
        api = TelegramAPI(token, timeout=settings.http_timeout_seconds)
    except (OSError, TelegramError) as exc:
        print(f"Jeton illisible : {type(exc).__name__}", file=sys.stderr)
        return 1

    settings.state_dir.mkdir(parents=True, exist_ok=True)
    bot = Bot(
        api,
        registre,
        settings.state_dir,
        poll_timeout=settings.poll_timeout_seconds,
        max_download_bytes=settings.max_download_bytes,
        max_upload_bytes=settings.max_upload_bytes,
    )
    logger.info("Bot démarré : %d élève(s)", len(registre.eleves))
    attente = 5
    while True:
        try:
            bot.cycle()
            attente = 5
        except TelegramError as exc:
            logger.warning("Telegram indisponible : %s ; nouvel essai dans %d s", exc, attente)
            bot.battement()
            time.sleep(attente)
            attente = min(attente * 2, 300)


if __name__ == "__main__":
    raise SystemExit(main())
