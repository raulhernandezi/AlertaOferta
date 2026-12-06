"""Texto HTML de los avisos de Telegram."""

from __future__ import annotations

from html import escape

from ..config import Config
from ..models import Listing
from ..text import canonical_place, fmt_eur

SOURCE_NAMES = {"boe": "Subastas BOE", "pisoscom": "pisos.com", "solvia": "Solvia"}
# Portales de bancos/servicers: se marcan con #banco
SERVICER_SOURCES = {"solvia"}

CESION_REMATE_CHECKLIST = (
    "Antes de pagar: pedir nº de procedimiento, juzgado e id de subasta del BOE y verificarlos; "
    "nota simple y certificación de cargas (las anteriores NO se cancelan); situación posesoria; "
    "deudas de comunidad e IBI; pagar solo en la comparecencia ante el LAJ o con escrow; abogado propio."
)


def place_tag(name: str | None) -> str | None:
    """ "Las Rozas de Madrid" → "#las_rozas_de_madrid" (sin tildes, buscable en Telegram)."""
    key = canonical_place(name)
    return "#" + key.replace(" ", "_") if key else None


def format_listing(listing: Listing, cfg: Config, price_drop_from: float | None = None) -> str:
    price = listing.effective_price(cfg.subastas.sumar_cargas)
    is_star = price is not None and price <= cfg.criterios.precio_estrella
    star = " ★" if is_star else ""

    tags = ["#subasta" if listing.is_auction else "#venta"]
    if listing.is_auction and listing.auction_fields.get("origen"):
        tags.append(f"#{listing.auction_fields['origen']}")
    if listing.source in SERVICER_SOURCES:
        tags.append("#banco")
    if listing.is_cesion_remate:
        tags.append("#remate")
    if is_star:
        tags.append("#estrella")
    if price_drop_from:
        tags.append("#bajada")
    tags += [f"#{t}" for t in listing.tags]
    tags.append(f"#{listing.source}")
    lines = [" ".join(tags), f"🏠 <b>{fmt_eur(price)}{star}</b>"]

    if listing.m2:
        eur_m2 = f" ({fmt_eur(price / listing.m2)}/m²)" if price else ""
        lines.append(f"📐 {listing.m2:.0f} m²{eur_m2}")
    if listing.discount is not None and listing.ref_eur_m2:
        lines.append(
            f"📊 <b>{-listing.discount:+.0%}</b> vs mercado ({fmt_eur(listing.ref_eur_m2)}/m²)"
        )
    if listing.rooms:
        lines.append(f"🛏 {listing.rooms} hab #{listing.rooms}hab")

    place = escape(place_tag(listing.municipio) or "#?")
    if listing.postal_code:
        place += f" ({listing.postal_code})"
    lines.append(f"📍 {place}")

    if price_drop_from:
        lines.append(f"📉 Bajada de precio: antes {fmt_eur(price_drop_from)}")
    if listing.is_cesion_remate:
        lines.append("⚖️ <b>CESIÓN DE REMATE</b>")
        lines.append(f"<i>{escape(CESION_REMATE_CHECKLIST)}</i>")

    if listing.is_auction:
        f = listing.auction_fields
        if f.get("via_portal"):
            # Detectada en el texto de un portal de venta: el precio es el publicado, no un valor de subasta.
            auction = [f"🔨 Subasta (según el anuncio): precio publicado {fmt_eur(listing.price)}"]
        else:
            auction = [f"🔨 Subasta: valor {fmt_eur(listing.price)}"]
        if listing.cargas:
            auction.append(f"cargas {fmt_eur(listing.cargas)}")
        if f.get("tasacion"):
            auction.append(f"tasación {fmt_eur(f['tasacion'])}")
        if f.get("deposito"):
            auction.append(f"depósito {escape(str(f['deposito']))}")
        lines.append(" · ".join(auction))
        if f.get("fecha_fin"):
            lines.append(f"⏰ Fin: {escape(f['fecha_fin'])}")
        if f.get("direccion"):
            lines.append(f"Dirección: {escape(f['direccion'])}")

    lines.append(f"<i>{escape(listing.title[:200])}</i>")
    for w in listing.warnings:
        lines.append(f"⚠️ {escape(w)}")
    src = SOURCE_NAMES.get(listing.source, listing.source)
    lines.append(f'<a href="{escape(listing.url, quote=True)}">Ver en {src}</a>')
    return "\n".join(lines)


def format_errors(errors: dict[str, str]) -> str:
    lines = ["⚠️ <b>pisos-baratos: fuentes con errores</b>"]
    lines += [f"• {escape(k)}: {escape(v[:300])}" for k, v in errors.items()]
    return "\n".join(lines)
