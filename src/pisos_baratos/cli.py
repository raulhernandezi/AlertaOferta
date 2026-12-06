"""CLI: `pisos run`, `pisos test-notify`, `pisos list`."""

from __future__ import annotations

import logging
from typing import Annotated

import httpx
import typer

from .config import load_config
from .models import Listing
from .notify.format import format_listing
from .notify.telegram import Telegram
from .runner import reevaluar as reevaluar_once
from .runner import run as run_once
from .supabase_storage import SupabaseStorage
from .sync import SyncError
from .text import fmt_eur

app = typer.Typer(add_completion=False, help="Alertas de pisos baratos (portales y subastas).")


def _telegram(cfg) -> Telegram | None:
    if cfg.telegram_bot_token and cfg.telegram_chat_id:
        return Telegram(cfg.telegram_bot_token, cfg.telegram_chat_id)
    return None


# Cliente HTTP inyectable (los tests usan httpx.MockTransport).
_http_client: httpx.Client | None = None


def _open_storage(cfg) -> SupabaseStorage:
    """Abre la base de datos de Supabase o termina con un error claro (exit 1).

    Sin credenciales no se sigue: una base vacía haría re-avisar todo lo ya visto.
    """
    try:
        return SupabaseStorage.from_config(cfg, client=_http_client)
    except SyncError as e:
        typer.secho(f"Error: {e}", fg="red", err=True)
        raise typer.Exit(1) from None


def _lock_unica_ejecucion(cfg):
    """Evita dos `pisos run` a la vez en esta máquina (se pisarían el estado de avisos).

    Devuelve el fichero con el bloqueo (hay que mantenerlo abierto hasta el final) o None si
    el sistema no soporta `fcntl` (Windows): ahí no se protege, solo se avisa.
    No cubre ejecuciones desde otras máquinas contra el mismo Supabase.
    """
    try:
        import fcntl
    except ImportError:
        typer.secho(
            "Aviso: este sistema no permite bloquear ejecuciones simultáneas; "
            "no lances dos `pisos run` a la vez.",
            fg="yellow",
            err=True,
        )
        return None
    cfg.data_dir.mkdir(parents=True, exist_ok=True)
    f = open(cfg.data_dir / ".run.lock", "w")  # noqa: SIM115
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        typer.secho(
            "Ya hay otro `pisos run` en marcha: dos ejecuciones a la vez pueden duplicar avisos.",
            fg="red",
            err=True,
        )
        raise typer.Exit(1) from None
    return f


@app.command()
def run(
    source: Annotated[
        list[str] | None, typer.Option("--source", "-s", help="Solo esta fuente")
    ] = None,
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="Solo lee: no escribe en Supabase ni envía nada")
    ] = False,
    cache: Annotated[
        bool,
        typer.Option(
            "--cache",
            help="Obsoleto: se ignora (un --dry-run nunca escribe en Supabase)",
        ),
    ] = False,
    verbose: Annotated[bool, typer.Option("--verbose", "-v", help="Muestra los descartes")] = False,
    reevaluar: Annotated[
        bool,
        typer.Option(
            "--reevaluar",
            help="No rastrea: re-evalúa lo guardado cuyo texto indica subasta. "
            "Solo avisa de lo descartado antes por precio con texto completo",
        ),
    ] = False,
) -> None:
    """Rastrea las fuentes activas y avisa de los pisos nuevos que cumplen los criterios."""
    logging.basicConfig(
        level=logging.INFO if verbose else logging.WARNING,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    cfg = load_config()
    closing_failed = False
    tg = None if dry_run else _telegram(cfg)
    if not dry_run and tg is None:
        typer.secho("Telegram no configurado (.env): se guardará sin avisar.", fg="yellow")

    def on_reject(listing: Listing, reason: str) -> None:
        if verbose:
            typer.echo(
                f"  ✗ [{listing.source}] {listing.municipio or '?'} "
                f"{fmt_eur(listing.price)} — {reason}"
            )

    lock = None if dry_run else _lock_unica_ejecucion(cfg)
    try:
        storage = _open_storage(cfg)
    except typer.Exit:
        if lock:
            lock.close()
        raise
    try:
        if reevaluar:
            stats = reevaluar_once(
                cfg, storage, send=tg.send if tg else None, only=source, dry_run=dry_run
            )
            for linea in stats.reclasificados:
                typer.echo(f"  ↻ {linea}")
        else:
            stats = run_once(
                cfg,
                storage,
                send=tg.send if tg else None,
                only=source,
                dry_run=dry_run,
                cache=cache,
                on_reject=on_reject,
            )
    finally:
        try:
            storage.close()
        except SyncError as e:
            typer.secho(f"ERROR al guardar en Supabase: {e}", fg="red", err=True)
            closing_failed = True
        if lock:
            lock.close()

    for listing in stats.aceptados:
        if dry_run or verbose:
            typer.echo("\n" + format_listing(listing, cfg))
    if reevaluar:
        typer.echo(
            f"\nRe-evaluados: {stats.vistos} · reclasificados: {len(stats.reclasificados)} · "
            f"{'se avisaría de' if dry_run else 'notificados:'} "
            f"{len(stats.aceptados) if dry_run else stats.notificados}"
        )
    else:
        typer.echo(
            f"\nVistos: {stats.vistos} · fichas descargadas: {stats.fichas} · "
            f"aceptados: {len(stats.aceptados)} · notificados: {stats.notificados}"
        )
    if stats.descartados:
        resumen = ", ".join(
            f"{k}: {v}" for k, v in sorted(stats.descartados.items(), key=lambda x: -x[1])
        )
        typer.echo(f"Descartes: {resumen}")
    for name, err in stats.errores.items():
        typer.secho(f"ERROR en {name}: {err}", fg="red")
    if stats.errores or closing_failed:
        raise typer.Exit(1)


@app.command("test-notify")
def test_notify() -> None:
    """Envía un mensaje de prueba a Telegram."""
    cfg = load_config()
    tg = _telegram(cfg)
    if tg is None:
        typer.secho("Faltan TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID en .env", fg="red")
        raise typer.Exit(1)
    tg.send("✅ <b>pisos-baratos</b>: Telegram Bot configurado correctamente.")
    typer.echo("Mensaje enviado.")


@app.command("list")
def list_cmd(
    days: Annotated[int, typer.Option("--days", "-d", help="Últimos N días")] = 7,
    all_: Annotated[bool, typer.Option("--all", help="Incluir descartados")] = False,
) -> None:
    """Muestra lo guardado en la base de datos (Supabase)."""
    cfg = load_config()
    storage = _open_storage(cfg)
    try:
        rows = storage.recent(days, only_ok=not all_)
    except SyncError as e:
        typer.secho(f"Error: {e}", fg="red", err=True)
        raise typer.Exit(1) from None
    finally:
        storage.close()
    for r in rows:
        mark = "🔔" if r["notified_at"] else "  "
        extra = "" if r["status"] == "ok" else f" — {r['reason']}"
        typer.echo(
            f"{mark} {r['first_seen'][:10]} [{r['source']}] {fmt_eur(r['price']):>10} "
            f"{(r['municipio'] or '?')[:25]:<25} {r['url']}{extra}"
        )
    typer.echo(f"{len(rows)} registros")


if __name__ == "__main__":
    app()
