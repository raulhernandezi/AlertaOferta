"""Solvia (solvia.es) — servicer de inmuebles de bancos y fondos.

Listado por provincia: /es/comprar/viviendas/<provincia>?numeroPagina=N (20 por página).
El HTML renderizado en servidor ignora los filtros de precio y orden (se aplican en el
navegador vía /api/, que robots.txt excluye), así que se recorren todas las páginas de la
provincia (Madrid ≈ 13) y el precio se filtra en `prefilter`.

La ficha trae los datos estructurados en el estado de Angular (`<script id="ng-state">`,
clave `propertyBasicDetail`): descripción, precio, m², dormitorios, código INE del municipio
(`poblacion.id`) y si el inmueble está «en situación especial». Ojo: su campo `cp` repite
el código INE, no es el código postal.
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Iterator
from typing import Any

from selectolax.lexbor import LexborHTMLParser as HTMLParser
from selectolax.lexbor import LexborNode as Node

from ..filters.geo import province_code
from ..models import Listing
from ..text import parse_es_number
from .base import SourceContext, paginate

log = logging.getLogger(__name__)

BASE = "https://www.solvia.es"
SLUGS = {
    "28": "madrid",
    "45": "toledo",
    "19": "guadalajara",
    "16": "cuenca",
    "40": "segovia",
    "05": "avila",
}
# Tipos que usa Solvia en la URL de la ficha ("chalet-adosado-rivas-...-198088-241979").
_URL_TYPES = (
    "chalet-independiente",
    "chalet-adosado",
    "casa-rural",
    "apartamento",
    "bungalow",
    "estudio",
    "duplex",
    "atico",
    "bajo",
    "casa",
    "piso",
)
_ID_RE = re.compile(r"-(\d+)-(\d+)/?$")
_M2_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*m")

WARN_SITUACION_ESPECIAL = (
    "Solvia lo marca «en situación especial» (suele ser ocupación o incidencia jurídica): "
    "preguntar antes de visitar u ofertar"
)
WARN_VENTA_FLASH = "venta flash (en concurrencia): el precio es de salida"
WARN_SIN_DESCRIPCION = "ficha sin descripción: ocupación no verificada"


def list_url(prov_slug: str, page: int) -> str:
    url = f"{BASE}/es/comprar/viviendas/{prov_slug}"
    return url if page == 1 else f"{url}?numeroPagina={page}"


def _text(node: Node | None) -> str:
    return re.sub(r"\s+", " ", node.text()).strip() if node else ""


def _m2(text: str) -> float | None:
    """Solvia escribe los m² con punto decimal: '83.19 m2' → 83.19."""
    m = _M2_RE.search(text)
    return float(m.group(1).replace(",", ".")) if m else None


def _type_from_url(path: str) -> str | None:
    slug = path.rstrip("/").rsplit("/", 1)[-1]
    for t in _URL_TYPES:
        if slug.startswith(t + "-"):
            return t.replace("-", " ")
    return None


def parse_list(html: str) -> list[Listing]:
    tree = HTMLParser(html)
    out = []
    for card in tree.css("figure.house-card"):
        link = card.css_first('a[href*="/propiedades/comprar/"]')
        href = link.attributes.get("href") if link else None
        m = _ID_RE.search(href or "")
        if not href or not m:
            continue
        listing = Listing(
            source="solvia",
            source_id=m.group(2),  # idVivienda (la ficha es "<idVivienda>-<idPromocion>-O")
            url=href,
            title=_text(card.css_first(".build-name")),
            price=parse_es_number(_text(card.css_first(".final-price"))),
            property_type=_type_from_url(href),
        )
        # <span></span><span> Madrid </span><span>, Coslada</span><span> - C/ Perú </span>
        spans = [_text(s) for s in card.css(".build-address span")]
        if len(spans) >= 3:
            listing.provincia = province_code(spans[1])
            listing.municipio = spans[2].lstrip(", ").strip() or None
        if len(spans) >= 4:
            listing.zone = spans[3].lstrip("- ").strip() or None
        for li in card.css(".build-tags li"):
            icon = li.css_first(".icon-item")
            cls = icon.attributes.get("class", "") if icon else ""
            if "icon-medidas" in cls:
                listing.m2 = _m2(_text(li))
            elif "icon-dormitorio" in cls:
                listing.rooms = int(parse_es_number(_text(li)) or 0) or None
        labels = []
        for li in card.css("li.etiqueta"):
            cls = li.attributes.get("class", "")
            labels.append(_text(li))
            if "situacion-especial" in cls:
                listing.tags.append("situacion_especial")
                listing.add_warning(WARN_SITUACION_ESPECIAL)
            elif "subasta" in cls:  # "Venta flash"
                listing.tags.append("ventaflash")
                listing.add_warning(WARN_VENTA_FLASH)
        # Las etiquetas («SIN POSESIÓN»…) pasan por los filtros de texto de ocupación.
        listing.description = " · ".join(labels)
        img = card.css_first(".carousel-container img.swiper-lazy")
        if img:
            listing.photo_url = img.attributes.get("src")
        listing.has_photos = img is not None
        out.append(listing)
    return out


def _ng_state(html: str) -> dict[str, Any]:
    node = HTMLParser(html).css_first("script#ng-state")
    if node is None:
        return {}
    try:
        return json.loads(node.text())
    except ValueError:
        return {}


def parse_detail(html: str, stub: Listing) -> Listing:
    data = _ng_state(html).get("propertyBasicDetail")
    if not data:
        # Página de bloqueo o ficha a medio cargar: reintentar en otra pasada.
        raise ValueError(f"ficha de Solvia sin datos: {stub.url}")
    desc = (data.get("textoDescripcion") or "").strip()
    if desc:
        stub.description = " · ".join(filter(None, [stub.description, desc]))
    else:
        stub.add_warning(WARN_SIN_DESCRIPCION)
    stub.title = data.get("tituloFicha") or stub.title
    if stub.price is None and data.get("precio"):
        stub.price = float(data["precio"])
    stub.m2 = float(data["m2"]) if data.get("m2") else stub.m2
    stub.rooms = int(data["totalDormitorios"]) if data.get("totalDormitorios") else stub.rooms
    stub.property_type = (data.get("tipoVivienda") or {}).get("name") or stub.property_type
    prov = str((data.get("provincia") or {}).get("id") or "")
    if prov.isdigit():
        stub.provincia = prov.zfill(2)
    pob = data.get("poblacion") or {}
    ine = str(pob.get("id") or "").zfill(5)
    if ine.isdigit() and stub.provincia and ine.startswith(stub.provincia):
        stub.ine_code = ine
    stub.municipio = pob.get("name") or stub.municipio
    stub.zone = (data.get("direccion") or "").strip() or stub.zone
    if photo := data.get("imagenBuscadorPc"):
        stub.photo_url = photo.replace("\\", "/")
    stub.has_photos = bool(data.get("listaImagenesInmueble")) or bool(stub.has_photos)
    if str(data.get("enSituacionEspecial")) == "1" and "situacion_especial" not in stub.tags:
        stub.tags.append("situacion_especial")
        stub.add_warning(WARN_SITUACION_ESPECIAL)
    if data.get("reservado") == "S":
        stub.add_warning("reservado")
    return stub


class SolviaSource:
    name = "solvia"

    def fetch(self, ctx: SourceContext) -> Iterator[Listing]:
        cfg = ctx.cfg.fuentes.solvia
        for prov in ctx.cfg.criterios.provincias:
            slug = SLUGS.get(prov)
            if not slug:
                log.warning("Solvia: provincia %s sin slug configurado", prov)
                continue
            # Sin orden por fecha en el HTML: se recorre la provincia entera (stale_limit=None).
            yield from paginate(
                ctx,
                lambda page, slug=slug: list_url(slug, page),
                parse_list,
                cfg.max_paginas,
                None,
                f"Solvia {slug}",
            )

    def enrich(self, ctx: SourceContext, stub: Listing) -> list[Listing]:
        resp = ctx.http.get(stub.url)
        if resp.status_code in (404, 410):
            return []
        resp.raise_for_status()
        return [parse_detail(resp.text, stub)]
