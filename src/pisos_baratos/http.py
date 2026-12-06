"""Cliente HTTP compartido: cabeceras de navegador, retardo por dominio y reintentos."""

from __future__ import annotations

import logging
import random
import threading
import time
from urllib.parse import urlsplit

import httpx

from .config import HttpCfg

log = logging.getLogger(__name__)

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0 Safari/537.36"
)
RETRY_STATUS = {429, 500, 502, 503, 504}


class Http:
    def __init__(self, cfg: HttpCfg, retries: int = 3):
        self.cfg = cfg
        self.retries = retries
        self._last: dict[str, float] = {}
        self._lock = threading.Lock()
        self.client = httpx.Client(
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "es-ES,es;q=0.9",
            },
            timeout=cfg.timeout,
            follow_redirects=True,
        )

    def _wait(self, url: str) -> None:
        """Reserva el siguiente hueco para el host (seguro entre hilos) y espera hasta él."""
        host = urlsplit(url).netloc
        with self._lock:
            now = time.monotonic()
            last = self._last.get(host)
            target = now
            if last is not None:
                target = max(now, last + random.uniform(self.cfg.retardo_min, self.cfg.retardo_max))
            self._last[host] = target
        if target > now:
            time.sleep(target - now)

    def request(self, method: str, url: str, **kwargs) -> httpx.Response:
        for attempt in range(1, self.retries + 1):
            self._wait(url)
            try:
                resp = self.client.request(method, url, **kwargs)
            except httpx.TransportError as exc:
                if attempt == self.retries:
                    raise
                log.warning("Error de red en %s (%s), reintento %d", url, exc, attempt)
            else:
                if resp.status_code not in RETRY_STATUS or attempt == self.retries:
                    return resp
                log.warning("HTTP %s en %s, reintento %d", resp.status_code, url, attempt)
            time.sleep(5 * attempt)
        raise RuntimeError("inalcanzable")

    def get(self, url: str, **kwargs) -> httpx.Response:
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs) -> httpx.Response:
        return self.request("POST", url, **kwargs)

    def close(self) -> None:
        self.client.close()
