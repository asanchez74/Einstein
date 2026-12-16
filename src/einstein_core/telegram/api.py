"""Client minimal de l'API Bot Telegram, bibliothèque standard uniquement.

Le jeton fait partie de l'URL : il ne doit jamais apparaître dans un message
d'erreur ni dans un journal. Les exceptions levées ici ne contiennent que le
nom de la méthode et la description renvoyée par Telegram.
"""

import json
from pathlib import Path
from typing import Any
import urllib.error
import urllib.request
import uuid

API_BASE = "https://api.telegram.org"


class TelegramError(RuntimeError):
    """Appel refusé ou réseau indisponible (sans le jeton)."""


class TelegramAPI:
    """Appels utilisés par le bot."""

    def __init__(self, token: str, timeout: float = 70) -> None:
        if not token or any(c.isspace() for c in token):
            raise TelegramError("Jeton Telegram vide ou invalide")
        self._token = token
        self._timeout = timeout

    # --- transport -----------------------------------------------------

    def _open(self, request: urllib.request.Request, methode: str) -> bytes:
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            corps = exc.read()
            try:
                description = json.loads(corps).get("description", "")
            except ValueError:
                description = ""
            raise TelegramError(f"{methode} : HTTP {exc.code} {description}".strip()) from None
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raison = getattr(exc, "reason", exc)
            raise TelegramError(f"{methode} : réseau indisponible ({type(raison).__name__})") from None

    def _decode(self, brut: bytes, methode: str) -> Any:
        try:
            data = json.loads(brut)
        except ValueError:
            raise TelegramError(f"{methode} : réponse illisible") from None
        if not data.get("ok"):
            raise TelegramError(f"{methode} : {data.get('description', 'refusé')}")
        return data.get("result")

    def call(self, methode: str, params: dict[str, Any] | None = None) -> Any:
        corps = json.dumps(params or {}).encode("utf-8")
        request = urllib.request.Request(
            f"{API_BASE}/bot{self._token}/{methode}",
            data=corps,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        return self._decode(self._open(request, methode), methode)

    # --- méthodes ------------------------------------------------------

    def get_updates(self, offset: int | None, timeout: int) -> list[dict[str, Any]]:
        params: dict[str, Any] = {
            "timeout": timeout,
            "allowed_updates": ["message", "callback_query"],
        }
        if offset is not None:
            params["offset"] = offset
        return self.call("getUpdates", params) or []

    def download(self, file_id: str) -> bytes:
        info = self.call("getFile", {"file_id": file_id})
        chemin = info.get("file_path") if isinstance(info, dict) else None
        if not chemin:
            raise TelegramError("getFile : fichier indisponible")
        request = urllib.request.Request(f"{API_BASE}/file/bot{self._token}/{chemin}")
        return self._open(request, "download")

    def send_message(
        self,
        chat_id: int,
        text: str,
        reply_markup: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"chat_id": chat_id, "text": text[:4096]}
        if reply_markup is not None:
            params["reply_markup"] = reply_markup
        return self.call("sendMessage", params)

    def edit_message_text(self, chat_id: int, message_id: int, text: str) -> None:
        self.call(
            "editMessageText",
            {"chat_id": chat_id, "message_id": message_id, "text": text[:4096]},
        )

    def answer_callback(self, callback_id: str, text: str = "") -> None:
        self.call("answerCallbackQuery", {"callback_query_id": callback_id, "text": text[:200]})

    def send_document(self, chat_id: int, path: Path, caption: str | None = None) -> None:
        limite = uuid.uuid4().hex
        parties: list[bytes] = []

        def champ(nom: str, valeur: str) -> None:
            parties.append(
                f'--{limite}\r\nContent-Disposition: form-data; name="{nom}"\r\n\r\n{valeur}\r\n'.encode()
            )

        champ("chat_id", str(chat_id))
        if caption:
            champ("caption", caption[:1024])
        nom_fichier = path.name.replace('"', "")
        parties.append(
            (
                f"--{limite}\r\n"
                f'Content-Disposition: form-data; name="document"; filename="{nom_fichier}"\r\n'
                "Content-Type: application/pdf\r\n\r\n"
            ).encode()
        )
        parties.append(path.read_bytes())
        parties.append(f"\r\n--{limite}--\r\n".encode())
        request = urllib.request.Request(
            f"{API_BASE}/bot{self._token}/sendDocument",
            data=b"".join(parties),
            headers={"Content-Type": f"multipart/form-data; boundary={limite}"},
            method="POST",
        )
        self._decode(self._open(request, "sendDocument"), "sendDocument")
