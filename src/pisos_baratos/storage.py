"""Persistencia SQLite: qué se ha visto, qué se ha notificado y a qué precio."""

from __future__ import annotations

import json
import sqlite3
import threading
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from functools import wraps
from pathlib import Path

from .models import Listing

SCHEMA = """
CREATE TABLE IF NOT EXISTS listings (
    source TEXT NOT NULL,
    source_id TEXT NOT NULL,
    url TEXT,
    title TEXT,
    municipio TEXT,
    price REAL,
    status TEXT NOT NULL,          -- 'ok' | 'descartado'
    reason TEXT,
    first_seen TEXT NOT NULL,
    last_seen TEXT NOT NULL,
    notified_at TEXT,
    last_notified_price REAL,
    data TEXT,
    PRIMARY KEY (source, source_id)
);
"""


def _locked(fn):
    @wraps(fn)
    def wrapper(self, *args, **kwargs):
        with self._lock:
            return fn(self, *args, **kwargs)

    return wrapper


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


@dataclass
class Stored:
    source: str
    source_id: str
    price: float | None
    status: str
    reason: str | None
    notified_at: str | None
    last_notified_price: float | None


class Storage:
    def __init__(self, path: Path | str):
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()  # las fuentes se ejecutan en hilos distintos
        self.db = sqlite3.connect(str(path), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    @_locked
    def get(self, source: str, source_id: str) -> Stored | None:
        r = self.db.execute(
            "SELECT source, source_id, price, status, reason, notified_at, last_notified_price "
            "FROM listings WHERE source=? AND source_id=?",
            (source, source_id),
        ).fetchone()
        return Stored(**dict(r)) if r else None

    @_locked
    def has_prefix(self, source: str, prefix: str) -> bool:
        """¿Hay algún registro cuyo id empiece por `prefix`? (subastas con varios lotes)."""
        r = self.db.execute(
            "SELECT 1 FROM listings WHERE source=? AND (source_id=? OR source_id LIKE ?) LIMIT 1",
            (source, prefix, prefix + "#%"),
        ).fetchone()
        return r is not None

    @_locked
    def touch(self, source: str, source_id: str) -> None:
        self.db.execute(
            "UPDATE listings SET last_seen=? WHERE source=? AND (source_id=? OR source_id LIKE ?)",
            (_now(), source, source_id, source_id + "#%"),
        )

    @_locked
    def record(self, listing: Listing, status: str, reason: str = "") -> None:
        now = _now()
        self.db.execute(
            """
            INSERT INTO listings (source, source_id, url, title, municipio, price, status, reason,
                                  first_seen, last_seen, data)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(source, source_id) DO UPDATE SET
                url=excluded.url, title=excluded.title, municipio=excluded.municipio,
                price=excluded.price, status=excluded.status, reason=excluded.reason,
                last_seen=excluded.last_seen, data=excluded.data
            """,
            (
                listing.source,
                listing.source_id,
                listing.url,
                listing.title,
                listing.municipio,
                listing.price,
                status,
                reason,
                now,
                now,
                json.dumps(asdict(listing), ensure_ascii=False, default=str),
            ),
        )

    @_locked
    def mark_notified(self, listing: Listing) -> None:
        self.db.execute(
            "UPDATE listings SET notified_at=?, last_notified_price=? WHERE source=? AND source_id=?",
            (_now(), listing.price, listing.source, listing.source_id),
        )

    @staticmethod
    def should_notify(previous: Stored | None, listing: Listing, drop_threshold: float) -> bool:
        """Notificar si nunca se notificó o si el precio ha bajado lo suficiente desde el aviso."""
        if previous is None or previous.notified_at is None:
            return True
        if previous.last_notified_price and listing.price:
            drop = 1 - listing.price / previous.last_notified_price
            return drop >= drop_threshold
        return False

    @_locked
    def recent(self, days: int, only_ok: bool = True) -> list[sqlite3.Row]:
        since = (datetime.now(UTC) - timedelta(days=days)).isoformat(timespec="seconds")
        q = "SELECT * FROM listings WHERE first_seen >= ?"
        if only_ok:
            q += " AND status='ok'"
        return self.db.execute(q + " ORDER BY first_seen DESC", (since,)).fetchall()

    @_locked
    def all_ok(self) -> list[sqlite3.Row]:
        """Todas las filas con status 'ok' (incluye `data`, `first_seen` y `last_seen`)."""
        return self.db.execute(
            "SELECT * FROM listings WHERE status='ok' ORDER BY first_seen, source, source_id"
        ).fetchall()

    @staticmethod
    def listing_from_row(row: sqlite3.Row) -> Listing:
        """Reconstruye el Listing guardado en la columna `data`."""
        return Listing.from_dict(json.loads(row["data"]))

    @_locked
    def commit(self) -> None:
        self.db.commit()

    @_locked
    def close(self) -> None:
        self.db.commit()
        self.db.close()
