"""CLI: `pisos run`, `pisos test-notify`, `pisos list`."""

from __future__ import annotations

import logging
from typing import Annotated

import typer

from .config import load_config
from .models import Listing
from .notify.format import format_listing
from .notify.telegram import Telegram
from .runner import run as run_once
from .storage import Storage
from .text import fmt_eur

app = typer.Typer(add_completion=False, help="Alertas de pisos baratos (portales y subastas).")


def _telegram(cfg) -> Telegram | None:
    if cfg.telegram_bot_token and cfg.telegram_chat_id:
        return Telegram(cfg.telegram_bot_token, cfg.telegram_chat_id)
    return None


@app.command()
def run(
    source: Annotated[
        list[str] | None, typer.Option("--source", "-s", help="Solo esta fuente")
    ] = None,
    dry_run: Annotated[bool, typer.Option("--dry-run", help="No guarda ni envía nada")] = False,
    cache: Annotated[
        bool,
        typer.Option(
            "--cache",
            help="Con --dry-run: guarda los descartes (no avisa ni guarda aceptados) para acelerar las siguientes ejecuciones",
        ),
    ] = False,
    verbose: Annotated[bool, typer.Option("--verbose", "-v", help="Muestra los descartes")] = False,
) -> None:
    """Rastrea las fuentes activas y avisa de los pisos nuevos que cumplen los criterios."""
    logging.basicConfig(
        level=logging.INFO if verbose else logging.WARNING,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    cfg = load_config()
    tg = None if dry_run else _telegram(cfg)
    if not dry_run and tg is None:
        typer.secho("Telegram no configurado (.env): se guardará sin avisar.", fg="yellow")

    def on_reject(listing: Listing, reason: str) -> None:
        if verbose:
            typer.echo(
                f"  ✗ [{listing.source}] {listing.municipio or '?'} {fmt_eur(listing.price)} — {reason}"
            )

    storage = Storage(cfg.db_path)
    try:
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
        storage.close()

    for listing in stats.aceptados:
        if dry_run or verbose:
            typer.echo("\n" + format_listing(listing, cfg))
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
    if stats.errores:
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
    """Muestra lo guardado en la base de datos."""
    cfg = load_config()
    storage = Storage(cfg.db_path)
    rows = storage.recent(days, only_ok=not all_)
    for r in rows:
        mark = "🔔" if r["notified_at"] else "  "
        extra = "" if r["status"] == "ok" else f" — {r['reason']}"
        typer.echo(
            f"{mark} {r['first_seen'][:10]} [{r['source']}] {fmt_eur(r['price']):>10} "
            f"{(r['municipio'] or '?')[:25]:<25} {r['url']}{extra}"
        )
    typer.echo(f"{len(rows)} registros")
    storage.close()


if __name__ == "__main__":
    app()
