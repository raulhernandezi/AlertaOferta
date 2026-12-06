"""Envío por la Bot API de Telegram."""

from __future__ import annotations

import logging
import time

import httpx

log = logging.getLogger(__name__)

API = "https://api.telegram.org/bot{token}/{method}"
CAPTION_LIMIT = 1024


class TelegramError(RuntimeError):
    pass


class Telegram:
    def __init__(self, token: str, chat_id: str):
        self.token = token
        self.chat_id = chat_id
        self.client = httpx.Client(timeout=30)
        self._last = 0.0

    def _call(self, method: str, payload: dict) -> dict:
        wait = self._last + 1.1 - time.monotonic()  # ~1 mensaje/segundo por chat
        if wait > 0:
            time.sleep(wait)
        for _ in range(3):
            resp = self.client.post(API.format(token=self.token, method=method), json=payload)
            self._last = time.monotonic()
            data = resp.json()
            if resp.status_code == 429:
                time.sleep(data.get("parameters", {}).get("retry_after", 5))
                continue
            if not data.get("ok"):
                raise TelegramError(data.get("description", resp.text))
            return data
        raise TelegramError("demasiados reintentos (429)")

    def send(self, html: str, photo_url: str | None = None) -> None:
        base = {"chat_id": self.chat_id, "parse_mode": "HTML"}
        if photo_url and len(html) <= CAPTION_LIMIT:
            try:
                self._call("sendPhoto", base | {"photo": photo_url, "caption": html})
                return
            except TelegramError as exc:
                log.warning("sendPhoto falló (%s); envío sin foto", exc)
        self._call(
            "sendMessage", base | {"text": html, "link_preview_options": {"is_disabled": True}}
        )
