"""Sincronización de anuncios con Supabase (PostgREST) para la web."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

import httpx

from pisos_baratos.config import Config
from pisos_baratos.models import Listing

log = logging.getLogger(__name__)

BATCH_SIZE = 200
TIMEOUT = 30.0


class SyncError(RuntimeError):
    """Fallo al subir datos a Supabase (el mensaje nunca incluye las claves)."""


def _iso(value: datetime | str | None) -> str | None:
    if value is None:
        return None
    return value.isoformat() if isinstance(value, datetime) else str(value)


def listing_to_row(
    listing: Listing,
    status: str,
    first_seen: datetime | str | None,
    last_seen: datetime | str | None,
    sumar_cargas: bool = True,
    *,
    state: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Convierte un Listing en una fila de `public.listings` (ver supabase/schema.sql).

    `state` (solo SupabaseStorage) añade el estado del scraper: `reason`, `notified_at` y
    `last_notified_price`. Sin él esas columnas no se envían (así `pisos sync` no las pisa).
    """
    row: dict[str, Any] = {
        "source": listing.source,
        "source_id": listing.source_id,
        "url": listing.url,
        "title": listing.title,
        "municipio": listing.municipio,
        "provincia": listing.provincia,
        "postal_code": listing.postal_code,
        "price": listing.price,
        "effective_price": listing.effective_price(sumar_cargas),
        "m2": listing.m2,
        "eur_m2": listing.eur_m2,
        "rooms": listing.rooms,
        "property_type": listing.property_type,
        "discount": listing.discount,
        "ref_eur_m2": listing.ref_eur_m2,
        "is_auction": bool(listing.is_auction),
        "is_cesion_remate": bool(listing.is_cesion_remate),
        "origen": (listing.auction_fields or {}).get("origen"),
        "tags": list(listing.tags),
        "warnings": list(listing.warnings),
        "photo_url": listing.photo_url,
        "description": listing.description,
        "auction_fields": dict(listing.auction_fields) if listing.auction_fields else None,
        "ine_code": listing.ine_code,
        "zone": listing.zone,
        "has_photos": listing.has_photos,
        "cargas": listing.cargas,
        "ref_source": listing.ref_source,
        "status": status,
        "first_seen": _iso(first_seen),
        "last_seen": _iso(last_seen),
    }
    if state:
        row.update(state)
    # Con first_seen/last_seen ausentes, que mande el default de la base de datos.
    return {k: v for k, v in row.items() if not (k in ("first_seen", "last_seen") and v is None)}


class SupabaseSync:
    def __init__(
        self,
        url: str,
        service_key: str,
        client: httpx.Client | None = None,
        batch_size: int = BATCH_SIZE,
    ):
        self.endpoint = url.rstrip("/") + "/rest/v1/listings"
        self.batch_size = batch_size
        self._headers = {
            "apikey": service_key,
            "Authorization": f"Bearer {service_key}",
            "Prefer": "resolution=merge-duplicates,return=minimal",
            "Content-Type": "application/json",
        }
        self._client = client or httpx.Client(timeout=TIMEOUT)

    @classmethod
    def from_config(cls, cfg: Config, client: httpx.Client | None = None) -> SupabaseSync | None:
        """None si faltan credenciales: el sync queda desactivado sin error."""
        if not cfg.supabase_configured:
            return None
        return cls(cfg.supabase_url, cfg.supabase_service_key, client)  # type: ignore[arg-type]

    def upsert(self, rows: list[dict[str, Any]]) -> int:
        """Sube las filas por lotes (upsert por source,source_id). Devuelve cuántas envió."""
        for i in range(0, len(rows), self.batch_size):
            self._post(rows[i : i + self.batch_size])
        return len(rows)

    def _post(self, batch: list[dict[str, Any]]) -> None:
        try:
            resp = self._client.post(
                self.endpoint,
                params={"on_conflict": "source,source_id"},
                headers=self._headers,
                json=batch,
                timeout=TIMEOUT,
            )
        except httpx.HTTPError as e:
            raise SyncError(
                f"Error de red al sincronizar con Supabase: {type(e).__name__}"
            ) from None
        if resp.status_code >= 400:
            raise SyncError(f"Supabase respondió HTTP {resp.status_code}: {resp.text[:300]}")
