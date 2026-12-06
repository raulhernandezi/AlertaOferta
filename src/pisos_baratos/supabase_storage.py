"""Persistencia en Supabase: qué se ha visto, qué se ha notificado y a qué precio.

Única persistencia del scraper. Al crearlo carga en memoria, con consultas
paginadas, el estado de todo lo ya conocido; las escrituras se acumulan y se suben por lotes en
`flush()` (que `commit()` y `close()` también llaman).
"""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

from .config import Config
from .models import Listing
from .sync import BATCH_SIZE, TIMEOUT, SyncError, listing_to_row

log = logging.getLogger(__name__)

PAGE_SIZE = 1000  # PostgREST limita a 1000 filas por respuesta
PATCH_CHUNK = 100  # ids por PATCH (límite de longitud de URL)
_STATE_COLS = "source,source_id,price,status,reason,notified_at,last_notified_price,first_seen"


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _quote(value: str) -> str:
    """Valor entre comillas para un filtro `in.(...)` de PostgREST."""
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _num(value: Any) -> float | None:
    return None if value is None else float(value)


@dataclass
class Stored:
    source: str
    source_id: str
    price: float | None
    status: str
    reason: str | None
    notified_at: str | None
    last_notified_price: float | None


class SupabaseStorage:
    def __init__(
        self,
        url: str,
        service_key: str,
        client: httpx.Client | None = None,
        batch_size: int = BATCH_SIZE,
        page_size: int = PAGE_SIZE,
        sumar_cargas: bool = True,
    ):
        self.endpoint = url.rstrip("/") + "/rest/v1/listings"
        self.batch_size = batch_size
        self.page_size = page_size
        self.sumar_cargas = sumar_cargas
        self._headers = {
            "apikey": service_key,
            "Authorization": f"Bearer {service_key}",
            "Content-Type": "application/json",
        }
        self._owns_client = client is None
        self._client = client or httpx.Client(timeout=TIMEOUT)
        self._lock = threading.RLock()  # las fuentes se ejecutan en hilos distintos
        self._stored: dict[tuple[str, str], Stored] = {}
        self._first_seen: dict[tuple[str, str], str] = {}
        self._by_base: dict[tuple[str, str], set[str]] = {}
        self._pending: dict[tuple[str, str], dict[str, Any]] = {}
        self._notify_patches: dict[tuple[str, str], tuple[str, float | None]] = {}
        self._touched: dict[str, set[str]] = {}
        self._load()

    @classmethod
    def from_config(cls, cfg: Config, client: httpx.Client | None = None) -> SupabaseStorage:
        if not cfg.supabase_configured:
            raise SyncError(
                "Faltan SUPABASE_URL / SUPABASE_SERVICE_KEY en .env: "
                "no se puede usar la base de datos de Supabase."
            )
        return cls(
            cfg.supabase_url,  # type: ignore[arg-type]
            cfg.supabase_service_key,  # type: ignore[arg-type]
            client,
            sumar_cargas=cfg.subastas.sumar_cargas,
        )

    # --- HTTP -----------------------------------------------------------------------------

    def _request(self, method: str, params: dict[str, str], **kw: Any) -> httpx.Response:
        try:
            resp = self._client.request(method, self.endpoint, params=params, timeout=TIMEOUT, **kw)
        except httpx.HTTPError as e:
            raise SyncError(f"Error de red al hablar con Supabase: {type(e).__name__}") from None
        if resp.status_code >= 400:
            raise SyncError(f"Supabase respondió HTTP {resp.status_code}: {resp.text[:300]}")
        return resp

    def _select(self, params: dict[str, str]) -> list[dict[str, Any]]:
        """Todas las filas de una consulta, paginando hasta recibir una página vacía."""
        out: list[dict[str, Any]] = []
        while True:
            page_params = {**params, "limit": str(self.page_size), "offset": str(len(out))}
            resp = self._request("GET", page_params, headers=self._headers)
            try:
                page = resp.json()
            except ValueError:
                raise SyncError("Supabase devolvió una respuesta que no es JSON válido") from None
            if not isinstance(page, list):
                raise SyncError("Supabase devolvió una respuesta inesperada al listar anuncios")
            if not page:
                return out
            out.extend(page)

    def _load(self) -> None:
        rows = self._select({"select": _STATE_COLS, "order": "source.asc,source_id.asc"})
        for r in rows:
            key = (r["source"], r["source_id"])
            self._stored[key] = Stored(
                source=r["source"],
                source_id=r["source_id"],
                price=_num(r.get("price")),
                status=r["status"],
                reason=r.get("reason"),
                notified_at=r.get("notified_at"),
                last_notified_price=_num(r.get("last_notified_price")),
            )
            self._first_seen[key] = r["first_seen"]
            self._index(*key)
        log.info("Supabase: %d anuncios conocidos cargados", len(rows))

    def _index(self, source: str, source_id: str) -> None:
        self._by_base.setdefault((source, source_id.split("#", 1)[0]), set()).add(source_id)

    # --- Interfaz pública --------------------------------------------------------------

    def get(self, source: str, source_id: str) -> Stored | None:
        with self._lock:
            s = self._stored.get((source, source_id))
            return Stored(**vars(s)) if s else None

    def is_known(self, source: str, source_id: str) -> bool:
        with self._lock:
            return (source, source_id) in self._stored

    def has_prefix(self, source: str, prefix: str) -> bool:
        """¿Hay algún registro cuyo id sea `prefix` o empiece por `prefix#`? (subastas con lotes)."""
        with self._lock:
            return (source, prefix) in self._stored or (source, prefix) in self._by_base

    def touch(self, source: str, source_id: str) -> None:
        with self._lock:
            ids = set(self._by_base.get((source, source_id), ()))
            if (source, source_id) in self._stored:
                ids.add(source_id)
            if ids:
                self._touched.setdefault(source, set()).update(ids)

    def record(self, listing: Listing, status: str, reason: str = "") -> None:
        now = _now()
        key = listing.key
        with self._lock:
            prev = self._stored.get(key)
            first_seen = self._first_seen.get(key) or now
            notified_at = prev.notified_at if prev else None
            last_price = prev.last_notified_price if prev else None
            # Siempre se envía el estado de avisos actual: en un lote mixto, una columna ausente
            # se subiría como NULL y borraría el aviso previo.
            state = {
                "reason": reason or None,
                "notified_at": notified_at,
                "last_notified_price": last_price,
            }
            self._pending[key] = listing_to_row(
                listing, status, first_seen, now, self.sumar_cargas, state=state
            )
            self._notify_patches.pop(key, None)
            self._stored[key] = Stored(
                listing.source,
                listing.source_id,
                listing.price,
                status,
                reason or None,
                notified_at,
                last_price,
            )
            self._first_seen[key] = first_seen
            self._index(*key)
            if len(self._pending) >= self.batch_size:
                self.flush()

    def mark_notified(self, listing: Listing) -> None:
        now = _now()
        key = listing.key
        with self._lock:
            s = self._stored.get(key)
            if s is None:
                return
            s.notified_at = now
            s.last_notified_price = listing.price
            if key in self._pending:
                self._pending[key]["notified_at"] = now
                self._pending[key]["last_notified_price"] = listing.price
            else:
                self._notify_patches[key] = (now, listing.price)

    @staticmethod
    def should_notify(previous: Stored | None, listing: Listing, drop_threshold: float) -> bool:
        """Una vez por anuncio; de nuevo solo si el precio baja al menos `drop_threshold`."""
        if previous is None or previous.notified_at is None:
            return True
        if previous.last_notified_price and listing.price:
            drop = 1 - listing.price / previous.last_notified_price
            return drop >= drop_threshold
        return False

    def recent(self, days: int, only_ok: bool = True) -> list[dict[str, Any]]:
        self.flush()
        since = (datetime.now(UTC) - timedelta(days=days)).isoformat(timespec="seconds")
        params = {
            "select": "*",
            "first_seen": f"gte.{since}",
            "order": "first_seen.desc,source.asc,source_id.asc",
        }
        if only_ok:
            params["status"] = "eq.ok"
        return self._select(params)

    def all_rows(self, sources: list[str] | None = None) -> list[dict[str, Any]]:
        """Todas las filas (ok y descartadas), p. ej. para re-evaluar lo guardado."""
        self.flush()
        params = {"select": "*", "order": "source.asc,source_id.asc"}
        if sources:
            params["source"] = "in.(" + ",".join(_quote(x) for x in sources) + ")"
        return self._select(params)

    def all_ok(self) -> list[dict[str, Any]]:
        self.flush()
        return self._select(
            {
                "select": "*",
                "status": "eq.ok",
                "order": "first_seen.asc,source.asc,source_id.asc",
            }
        )

    @staticmethod
    def listing_from_row(row: dict[str, Any]) -> Listing:
        """Reconstruye el Listing desde una fila de `public.listings`."""
        return Listing(
            source=row["source"],
            source_id=row["source_id"],
            url=row.get("url") or "",
            title=row.get("title") or "",
            price=_num(row.get("price")),
            m2=_num(row.get("m2")),
            rooms=row.get("rooms"),
            property_type=row.get("property_type"),
            municipio=row.get("municipio"),
            provincia=row.get("provincia"),
            ine_code=row.get("ine_code"),
            postal_code=row.get("postal_code"),
            zone=row.get("zone"),
            description=row.get("description") or "",
            photo_url=row.get("photo_url"),
            has_photos=row.get("has_photos"),
            tags=list(row.get("tags") or []),
            is_auction=bool(row.get("is_auction")),
            cargas=_num(row.get("cargas")),
            auction_fields=dict(row.get("auction_fields") or {}),
            is_cesion_remate=bool(row.get("is_cesion_remate")),
            discount=_num(row.get("discount")),
            ref_eur_m2=_num(row.get("ref_eur_m2")),
            ref_source=row.get("ref_source"),
            warnings=list(row.get("warnings") or []),
        )

    # --- Escritura por lotes --------------------------------------------------------------

    def flush(self) -> None:
        """Sube lo pendiente. Si falla, lo no subido se conserva para reintentar."""
        with self._lock:
            self._flush_upserts()
            self._flush_notify_patches()
            self._flush_touches()

    def _flush_upserts(self) -> None:
        headers = {**self._headers, "Prefer": "resolution=merge-duplicates,return=minimal"}
        keys = list(self._pending)
        for i in range(0, len(keys), self.batch_size):
            chunk = keys[i : i + self.batch_size]
            self._request(
                "POST",
                {"on_conflict": "source,source_id"},
                headers=headers,
                json=[self._pending[k] for k in chunk],
            )
            for k in chunk:
                del self._pending[k]

    def _flush_notify_patches(self) -> None:
        headers = {**self._headers, "Prefer": "return=minimal"}
        for key in list(self._notify_patches):
            at, price = self._notify_patches[key]
            self._request(
                "PATCH",
                {"source": f"eq.{key[0]}", "source_id": f"eq.{key[1]}"},
                headers=headers,
                json={"notified_at": at, "last_notified_price": price},
            )
            del self._notify_patches[key]

    def _flush_touches(self) -> None:
        headers = {**self._headers, "Prefer": "return=minimal"}
        now = _now()
        for source in list(self._touched):
            ids = sorted(self._touched[source])
            for i in range(0, len(ids), PATCH_CHUNK):
                chunk = ids[i : i + PATCH_CHUNK]
                self._request(
                    "PATCH",
                    {
                        "source": f"eq.{source}",
                        "source_id": "in.(" + ",".join(_quote(x) for x in chunk) + ")",
                    },
                    headers=headers,
                    json={"last_seen": now},
                )
                self._touched[source].difference_update(chunk)
            del self._touched[source]

    def commit(self) -> None:
        self.flush()

    def close(self) -> None:
        try:
            self.flush()
        finally:
            if self._owns_client:
                self._client.close()
