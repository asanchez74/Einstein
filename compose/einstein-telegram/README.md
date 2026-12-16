# Einstein Telegram

Bot Telegram « Einstein » pour l'accompagnement scolaire de Clara et de
Noémie ([ADR-0016](../../docs/adr/0016-bot-telegram-eleves.md)).

- Même image qu'Einstein Core, point d'entrée `python -m einstein_core.telegram`.
- Aucun port publié : long polling sortant vers `api.telegram.org`.
- Écrit uniquement dans les dossiers montés des élèves (`_entrant/`,
  `_sortant/*/etat.json`) et dans `/state`.

Mise en service, flux de travail et retour arrière : voir le
[guide d'exploitation](../../docs/telegram-einstein.md).

```bash
cp .env.example .env    # puis adapter PUID, PGID et les chemins
../../scripts/stack-up.sh einstein-telegram
../../scripts/stack-logs.sh einstein-telegram
```
