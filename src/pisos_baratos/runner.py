"""Orquestación de una pasada: fuente → prefiltro → ficha → filtros → SQLite → Telegram."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from .config import Config
from .filters.geo import Geo
from .filters.market import Market
from .filters.pipeline import Decision, Pipeline
from .http import Http
from .models import Listing
from .notify.format import format_errors, format_listing
from .sources import REGISTRY, SourceContext
from .storage import Storage

log = logging.getLogger(__name__)


@dataclass
class RunStats:
    vistos: int = 0
    fichas: int = 0
    aceptados: list[Listing] = field(default_factory=list)
    notificados: int = 0
    descartados: dict[str, int] = field(default_factory=dict)
    errores: dict[str, str] = field(default_factory=dict)

    def merge(self, other: RunStats) -> None:
        self.vistos += other.vistos
        self.fichas += other.fichas
        self.aceptados += other.aceptados
        self.notificados += other.notificados
        for k, v in other.descartados.items():
            self.descartados[k] = self.descartados.get(k, 0) + v
        self.errores.update(other.errores)


def build_pipeline(cfg: Config) -> Pipeline:
    return Pipeline(cfg, Geo.load(cfg.data_dir / "municipios.csv"), Market.load(cfg.data_dir))


def run(
    cfg: Config,
    storage: Storage,
    send: Callable[[str, str | None], None] | None,
    only: list[str] | None = None,
    dry_run: bool = False,
    cache: bool = False,
    on_reject: Callable[[Listing, str], None] | None = None,
) -> RunStats:
    """`send(html, photo_url)` es None en dry-run o si Telegram no está configurado.

    Las fuentes corren en paralelo (un hilo cada una; el retardo ya es por host).
    En dry-run con `cache=True` se guardan solo los descartes, para no volver a
    descargar sus fichas; los aceptados no se guardan, así que se avisarán en la
    primera ejecución real.
    """
    pipeline = build_pipeline(cfg)
    http = Http(cfg.http)
    stats = RunStats()
    send_lock = threading.Lock()
    safe_send = None
    if send:

        def safe_send(html, photo):
            with send_lock:
                send(html, photo)

    def work(name, cls) -> RunStats:
        local = RunStats()
        try:
            _run_source(
                cls(), cfg, storage, http, pipeline, safe_send, dry_run, cache, local, on_reject
            )
        except Exception as exc:  # una fuente rota no debe parar las demás
            log.exception("Fuente %s falló", name)
            local.errores[name] = f"{type(exc).__name__}: {exc}"
        if not dry_run or cache:
            storage.commit()
        return local

    try:
        selected = [
            (name, cls)
            for name, cls in REGISTRY.items()
            if (name in only if only else getattr(cfg.fuentes, name).activa)
        ]
        if selected:
            with ThreadPoolExecutor(max_workers=len(selected)) as pool:
                for local in pool.map(lambda nc: work(*nc), selected):
                    stats.merge(local)
    finally:
        http.close()
    if stats.errores and safe_send and not dry_run:
        safe_send(format_errors(stats.errores), None)
    return stats


def _run_source(
    source, cfg, storage, http, pipeline, send, dry_run, cache, stats, on_reject
) -> None:
    ctx = SourceContext(cfg, http, is_known=lambda sid: storage.has_prefix(source.name, sid))

    def reject(listing: Listing, d: Decision) -> None:
        reason = d.reason
        stats.descartados[d.kind] = stats.descartados.get(d.kind, 0) + 1
        if on_reject:
            on_reject(listing, reason)
        if not dry_run or cache:
            storage.record(listing, "descartado", reason)

    for stub in source.fetch(ctx):
        stats.vistos += 1
        d = pipeline.prefilter(stub)
        if not d.ok:
            reject(stub, d)
            continue
        # ¿Ya procesado y sin cambios de precio? No descargamos la ficha otra vez.
        if storage.has_prefix(source.name, stub.source_id):
            prev = storage.get(source.name, stub.source_id)
            if stub.price is None or (prev and prev.price == stub.price):
                if not dry_run or cache:
                    storage.touch(source.name, stub.source_id)
                continue
        stats.fichas += 1
        try:
            full_listings = source.enrich(ctx, stub)
        except Exception as exc:
            log.warning("No se pudo descargar la ficha %s: %s", stub.url, exc)
            continue
        for listing in full_listings:
            d = pipeline.evaluate(listing)
            if not d.ok:
                reject(listing, d)
                continue
            stats.aceptados.append(listing)
            prev = storage.get(listing.source, listing.source_id)
            if dry_run:
                continue
            storage.record(listing, "ok")
            if send and Storage.should_notify(prev, listing, cfg.criterios.aviso_bajada_precio):
                drop_from = prev.last_notified_price if prev and prev.notified_at else None
                send(format_listing(listing, cfg, drop_from), listing.photo_url)
                storage.mark_notified(listing)
                stats.notificados += 1
            storage.commit()
