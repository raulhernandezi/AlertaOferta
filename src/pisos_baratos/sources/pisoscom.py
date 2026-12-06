"""pisos.com — listados por provincia ordenados por más recientes.

URL: /venta/pisos-<provincia>/hasta-<precio>/fecharecientedesde-desc/<pagina>/
Cada tarjeta trae en `data-ga-ecom` el código INE del municipio ("P45/M45165/...").
La ficha se descarga solo para candidatos (descripción completa y superficie).
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Iterator
from urllib.parse import urljoin

from selectolax.lexbor import LexborHTMLParser as HTMLParser
from selectolax.lexbor import LexborNode as Node

from ..models import Listing
from ..text import norm, parse_es_number
from .base import SourceContext, paginate

log = logging.getLogger(__name__)

BASE = "https://www.pisos.com"
SLUGS = {
    "28": "madrid",
    "45": "toledo",
    "19": "guadalajara",
    "16": "cuenca",
    "40": "segovia",
    "05": "avila",
}


def list_url(prov_slug: str, precio_max: int, page: int) -> str:
    url = f"{BASE}/venta/pisos-{prov_slug}/hasta-{precio_max}/fecharecientedesde-desc/"
    return url if page == 1 else f"{url}{page}/"


def _text(node: Node | None) -> str:
    return re.sub(r"\s+", " ", node.text()).strip() if node else ""


def _type_from_url(path: str) -> str | None:
    m = re.match(r"/comprar/([a-z_]+)-", path)
    return m.group(1).replace("_", " ") if m else None


def parse_list(html: str) -> list[Listing]:
    tree = HTMLParser(html)
    out = []
    for card in tree.css("div.ad-preview[id]"):
        ad_id = card.attributes.get("id") or ""
        path = card.attributes.get("data-lnk-href") or ""
        if not ad_id or not path.startswith("/comprar/"):
            continue
        listing = Listing(
            source="pisoscom",
            source_id=ad_id,
            url=urljoin(BASE, path),
            title=_text(card.css_first(".ad-preview__title")),
            price=parse_es_number(_text(card.css_first(".ad-preview__price"))),
            property_type=_type_from_url(path),
            municipio=_text(card.css_first(".ad-preview__subtitle")) or None,
            zone=_text(card.css_first(".ad-preview__subtitle")) or None,
            description=_text(card.css_first(".ad-preview__description")),
        )
        for ch in card.css(".ad-preview__char"):
            t = norm(_text(ch))
            if t.endswith("m2"):
                listing.m2 = parse_es_number(t)
            elif "hab" in t:
                listing.rooms = int(parse_es_number(t) or 0) or None
        ecom = card.css_first("[data-ga-ecom]")
        # "P45/M45165/..." — sin ceros a la izquierda en Ávila: "P5/M5019" = 05019
        if ecom and (
            m := re.search(r"P(\d{1,2})/M(\d{4,5})\b", ecom.attributes.get("data-ga-ecom", ""))
        ):
            listing.provincia, listing.ine_code = m.group(1).zfill(2), m.group(2).zfill(5)
        img = card.css_first(".carousel__main-photo img")
        if img:
            listing.photo_url = img.attributes.get("src") or img.attributes.get("data-src")
        listing.has_photos = img is not None
        out.append(listing)
    return out


def parse_detail(html: str, stub: Listing) -> Listing:
    tree = HTMLParser(html)
    desc = _text(tree.css_first(".description__content"))
    feats = [_text(f) for f in tree.css(".features__feature")]
    feats = [f for f in feats if f]
    if desc:
        stub.description = desc
    elif feats:
        # pisos.com a veces sirve la ficha sin descripción. Se usan las características
        # (y el texto del listado, si lo hay) para las exclusiones duras, pero la ocupación
        # no queda verificada: se avisa en el mensaje.
        stub.description = " ".join(
            filter(None, [stub.description, "Características: " + "; ".join(feats)])
        )
        stub.add_warning("ficha sin descripción: ocupación no verificada")
    else:
        # Ni descripción ni características: página de bloqueo o ficha a medio cargar.
        # Mejor reintentar en otra pasada.
        raise ValueError(f"ficha sin descripción ni características: {stub.url}")
    h1 = tree.css_first(".details__block h1")
    if h1:
        stub.title = _text(h1)
        # "<p>Centro (Talavera de la Reina)</p>" justo debajo del título
        sibling = h1.next
        while sibling is not None and sibling.tag != "p":
            sibling = sibling.next
        if sibling is not None and _text(sibling):
            stub.zone = _text(sibling)
    for feat in tree.css(".features__feature"):
        label = norm(_text(feat.css_first(".features__label"))).rstrip(":")
        value = _text(feat.css_first(".features__value"))
        if label == "superficie construida":
            stub.m2 = parse_es_number(value) or stub.m2
        elif label == "superficie util" and not stub.m2:
            stub.m2 = parse_es_number(value)
        elif label == "habitaciones":
            stub.rooms = int(parse_es_number(value) or 0) or stub.rooms
        elif label in ("tipo de casa", "tipo de vivienda"):
            stub.property_type = value or stub.property_type
    for script in tree.css('script[type="application/ld+json"]'):
        try:
            data = json.loads(script.text())
        except ValueError:
            continue
        if isinstance(data, dict) and (addr := data.get("address")):
            stub.postal_code = stub.postal_code or addr.get("postalCode")
    return stub


class PisoscomSource:
    name = "pisoscom"

    def fetch(self, ctx: SourceContext) -> Iterator[Listing]:
        cfg = ctx.cfg.fuentes.pisoscom
        precio = int(ctx.cfg.criterios.precio_max)
        for prov in ctx.cfg.criterios.provincias:
            slug = SLUGS.get(prov)
            if not slug:
                log.warning("pisos.com: provincia %s sin slug configurado", prov)
                continue
            yield from paginate(
                ctx,
                lambda page, slug=slug: list_url(slug, precio, page),
                parse_list,
                cfg.max_paginas,
                cfg.paginas_sin_novedades,
                f"pisos.com {slug}",
            )

    def enrich(self, ctx: SourceContext, stub: Listing) -> list[Listing]:
        resp = ctx.http.get(stub.url)
        if resp.status_code in (404, 410):
            return []
        resp.raise_for_status()
        return [parse_detail(resp.text, stub)]
