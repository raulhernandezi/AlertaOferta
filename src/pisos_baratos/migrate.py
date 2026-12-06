"""Migración única de `data/pisos.db` (SQLite) a Supabase.

Sube TODAS las filas (`ok` y `descartado`) con su estado de avisos. Es idempotente: se hace upsert
por (source, source_id) y, si la fila ya existe en Supabase, nunca se pisa con NULL el estado de
avisos (`notified_at` / `last_notified_price`) ni se acortan las fechas first/last seen.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import httpx

from .filters.geo import Geo
from .models import Listing
from .sync import BATCH_SIZE, TIMEOUT, SupabaseSync, SyncError, listing_to_row

PAGE_SIZE = 1000
_EXISTING_COLS = "source,source_id,first_seen,last_seen,notified_at,last_notified_price"
_MIN = datetime.min.replace(tzinfo=UTC)


@dataclass
class MigrationPlan:
    rows: list[dict[str, Any]] = field(default_factory=list)
    por_estado: dict[str, int] = field(default_factory=dict)
    avisados: int = 0
    sin_datos: int = 0  # filas sin JSON válido: se reconstruyen con las columnas básicas

    def resumen(self) -> str:
        estados = ", ".join(f"{k}: {v}" for k, v in sorted(self.por_estado.items())) or "ninguno"
        return f"{len(self.rows)} anuncios ({estados}); avisados: {self.avisados}"


def _dt(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        d = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=UTC)


def _num(value: Any) -> float | None:
    return None if value is None else float(value)


def read_sqlite(db: sqlite3.Connection) -> list[sqlite3.Row]:
    db.row_factory = sqlite3.Row
    return db.execute("SELECT * FROM listings ORDER BY source, source_id").fetchall()


def _listing(r: sqlite3.Row) -> tuple[Listing, bool]:
    """(Listing, ¿reconstruido solo con columnas?). `data` vacío o corrupto no aborta la carga."""
    try:
        if r["data"]:
            return Listing.from_dict(json.loads(r["data"])), False
    except (json.JSONDecodeError, TypeError):
        pass
    return (
        Listing(
            source=r["source"],
            source_id=r["source_id"],
            url=r["url"] or "",
            title=r["title"] or "",
            price=r["price"],
            municipio=r["municipio"],
        ),
        True,
    )


def _merge_state(
    r: sqlite3.Row, old: dict[str, Any] | None
) -> tuple[str | None, float | None, str | None, str | None]:
    """Combina el estado de SQLite con el ya presente en Supabase (nunca pierde un aviso)."""
    notified, price = r["notified_at"], r["last_notified_price"]
    first, last = r["first_seen"], r["last_seen"]
    if old:
        o_not = old.get("notified_at")
        if o_not and (not notified or (_dt(o_not) or _MIN) > (_dt(notified) or _MIN)):
            notified, price = o_not, _num(old.get("last_notified_price"))
        elif o_not and price is None:
            price = _num(old.get("last_notified_price"))
        o_first, o_last = _dt(old.get("first_seen")), _dt(old.get("last_seen"))
        if o_first and (_dt(first) is None or o_first < _dt(first)):  # type: ignore[operator]
            first = old["first_seen"]
        if o_last and (_dt(last) is None or o_last > _dt(last)):  # type: ignore[operator]
            last = old["last_seen"]
    return notified, price, first, last


def build_plan(
    sqlite_rows: Iterable[sqlite3.Row],
    existing: dict[tuple[str, str], dict[str, Any]] | None = None,
    geo: Geo | None = None,
    sumar_cargas: bool = True,
) -> MigrationPlan:
    plan = MigrationPlan()
    existing = existing or {}
    now = datetime.now(UTC).isoformat(timespec="seconds")
    for r in sqlite_rows:
        listing, reconstruido = _listing(r)
        plan.sin_datos += reconstruido
        if geo is not None:
            geo.normalize(listing)
        status = r["status"] if r["status"] in ("ok", "descartado") else "descartado"
        notified, price, first, last = _merge_state(r, existing.get((r["source"], r["source_id"])))
        # Un aviso sin precio guardado (no debería pasar) se completa con el precio del anuncio.
        if notified and price is None:
            price = listing.price
        plan.rows.append(
            listing_to_row(
                listing,
                status,
                first or last or now,
                last or first or now,
                sumar_cargas=sumar_cargas,
                state={
                    "reason": r["reason"] or None,
                    "notified_at": notified,
                    "last_notified_price": price,
                },
            )
        )
        plan.por_estado[status] = plan.por_estado.get(status, 0) + 1
        plan.avisados += bool(notified)
    return plan


def fetch_existing(
    url: str, service_key: str, client: httpx.Client | None = None
) -> dict[tuple[str, str], dict[str, Any]]:
    """Estado actual en Supabase (para no pisar avisos ya presentes)."""
    endpoint = url.rstrip("/") + "/rest/v1/listings"
    headers = {"apikey": service_key, "Authorization": f"Bearer {service_key}"}
    client = client or httpx.Client(timeout=TIMEOUT)
    out: dict[tuple[str, str], dict[str, Any]] = {}
    while True:
        params = {
            "select": _EXISTING_COLS,
            "order": "source.asc,source_id.asc",
            "limit": str(PAGE_SIZE),
            "offset": str(len(out)),
        }
        try:
            resp = client.get(endpoint, params=params, headers=headers, timeout=TIMEOUT)
        except httpx.HTTPError as e:
            raise SyncError(f"Error de red al leer de Supabase: {type(e).__name__}") from None
        if resp.status_code >= 400:
            raise SyncError(f"Supabase respondió HTTP {resp.status_code}: {resp.text[:300]}")
        try:
            page = resp.json()
        except ValueError:
            raise SyncError("Supabase devolvió una respuesta que no es JSON válido") from None
        if not isinstance(page, list):
            raise SyncError("Supabase devolvió una respuesta inesperada al listar anuncios")
        if not page:
            return out
        for p in page:
            out[(p["source"], p["source_id"])] = p


def upload(
    plan: MigrationPlan,
    url: str,
    service_key: str,
    client: httpx.Client | None = None,
    batch_size: int | None = None,
) -> int:
    return SupabaseSync(url, service_key, client, batch_size or BATCH_SIZE).upsert(plan.rows)
