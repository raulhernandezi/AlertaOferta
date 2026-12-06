"""Portal de Subastas del BOE (subastas.boe.es).

Búsqueda avanzada por provincia + tipo Inmueble/Vivienda (subtipo 501) + estado, y luego
fichas: ver=1 (información general: valor, tasación, depósito) y ver=3 (bienes: dirección,
situación posesoria, cargas...). Las subastas con lotes se expanden en un Listing por lote
con id "SUB-XXX#<n>".
"""

from __future__ import annotations

import logging
import re
from collections.abc import Iterator
from urllib.parse import urljoin

from selectolax.lexbor import LexborHTMLParser as HTMLParser
from selectolax.lexbor import LexborNode as Node

from ..filters.geo import province_code
from ..models import Listing
from ..text import norm, parse_es_number
from .base import SourceContext
from .numbers import extract_m2

log = logging.getLogger(__name__)

BASE = "https://subastas.boe.es/"
SEARCH_URL = BASE + "subastas_ava.php"


def detail_url(sub_id: str, ver: int = 1, lote: int | None = None) -> str:
    url = f"{BASE}detalleSubasta.php?idSub={sub_id}&ver={ver}"
    return url + (f"&idLote={lote}" if lote else "")


def search_form(provincia: str, estado: str) -> dict[str, str]:
    return {
        "campo[0]": "SUBASTA.ORIGEN",
        "dato[0]": "",
        "campo[2]": "SUBASTA.ESTADO.CODIGO",
        "dato[2]": estado,
        "campo[3]": "BIEN.TIPO",
        "dato[3]": "I",
        "dato[4]": "501",  # Vivienda
        "campo[8]": "BIEN.COD_PROVINCIA",
        "dato[8]": provincia,
        "page_hits": "500",
        "sort_field[0]": "SUBASTA.FECHA_FIN",
        "sort_order[0]": "asc",
        "accion": "Buscar",
    }


def _text(node: Node | None) -> str:
    return re.sub(r"\s+", " ", node.text()).strip() if node else ""


# ---------------------------------------------------------------- parsers (puros)


def parse_search(html: str) -> tuple[list[dict], list[str]]:
    """Devuelve (resultados, urls de páginas siguientes)."""
    tree = HTMLParser(html)
    if "resultados obtenidos para la consulta realizada es excesivo" in html:
        log.warning("BOE: demasiados resultados, la búsqueda necesita más filtros")
    results = []
    for li in tree.css("li.resultado-busqueda"):
        h3 = _text(li.css_first("h3"))
        m = re.search(r"(SUB-[A-Z0-9-]+)", h3)
        if not m:
            continue
        ps = [_text(p) for p in li.css("p")]
        estado = next((p for p in ps if p.startswith("Estado:")), "")
        expediente = next((p for p in ps if p.startswith("Expediente:")), "")
        desc = [p for p in ps if p not in (estado, expediente)]
        results.append(
            {
                "id": m.group(1),
                "autoridad": _text(li.css_first("h4")),
                "estado": estado.removeprefix("Estado:").strip(),
                "expediente": expediente.removeprefix("Expediente:").strip(),
                "descripcion": " ".join(desc),
            }
        )
    pages: list[str] = []
    for a in tree.css("div.paginar2 a"):
        href = a.attributes.get("href")
        if href and "accion=Mas" in href and _text(a).isdigit():
            pages.append(urljoin(BASE, href))
    return results, pages


def _table(node: Node | None) -> dict[str, str]:
    out: dict[str, str] = {}
    if node is None:
        return out
    for tr in node.css("tr"):
        th, td = tr.css_first("th"), tr.css_first("td")
        if th and td:
            out[norm(_text(th))] = _text(td)
    return out


def parse_general(html: str) -> dict[str, str]:
    """Pestaña ver=1: {'valor subasta': '71.613,12 €', 'tasacion': ..., 'lotes': ...}."""
    return _table(HTMLParser(html).css_first("#idBloqueDatos1"))


def parse_bienes(html: str) -> dict:
    """Pestaña ver=3 (o un lote concreto). Devuelve datos del lote y del bien principal."""
    tree = HTMLParser(html)
    root = tree.css_first("#idBloqueDatos3")
    lot_tabs = [
        int(m.group(1))
        for a in tree.css("a[id^=idTabLote]")
        if (m := re.match(r"idTabLote(\d+)", a.attributes.get("id", "")))
    ]
    block = root.css_first("div.bloque") if root else None
    lote_data: dict[str, str] = {}
    bienes: list[tuple[str, dict[str, str]]] = []
    titulo = otra_info = ""
    if block:
        caja = block.css_first("div.caja")
        titulo = _text(caja)
        otra_info = " ".join(_text(em) for em in block.css("em"))
        for h3 in block.css("h3"):
            if "Datos relacionados con la subasta" in _text(h3):
                lote_data = _table(h3.parent.css_first("table"))
        for h4 in block.css("h4"):
            bienes.append((_text(h4), _table(h4.parent.css_first("table"))))
    viviendas = [b for b in bienes if "vivienda" in norm(b[0])]
    principal = (viviendas or bienes or [("", {})])[0]
    return {
        "titulo": titulo,
        "otra_info": otra_info,
        "lote": lote_data,
        "bien_tipo": principal[0],
        "bien": principal[1],
        "n_bienes": len(bienes),
        "n_viviendas": len(viviendas),
        "lotes": sorted(lot_tabs),
    }


def auction_origin(sub_id: str, tipo_subasta: str | None = None) -> str:
    """judicial | notarial | aeat | administrativa.

    Se usa el "Tipo de subasta" de la ficha y, si falta, el prefijo del id
    (SUB-JA/JC/JV… judicial, SUB-NN/NH… notarial, SUB-AT agencia tributaria).
    """
    tipo = norm(tipo_subasta)
    if "judicial" in tipo:
        return "judicial"
    if "notarial" in tipo:
        return "notarial"
    if "agencia tributaria" in tipo:
        return "aeat"
    if tipo:
        return "administrativa"
    code = sub_id.removeprefix("SUB-")[:2]
    if code == "AT":
        return "aeat"
    if code.startswith("J"):
        return "judicial"
    if code.startswith("N"):
        return "notarial"
    return "administrativa"


def build_listing(sub_id: str, general: dict[str, str], bienes: dict, lote: int | None) -> Listing:
    bien = bienes["bien"]
    lote_d = bienes["lote"]
    valor = parse_es_number(lote_d.get("valor subasta") or general.get("valor subasta"))
    tasacion = parse_es_number(lote_d.get("valor de tasacion") or general.get("tasacion"))
    deposito = lote_d.get("importe del deposito") or general.get("importe del deposito")
    cargas = parse_es_number(bien.get("cargas"))
    descripcion = " ".join(
        x for x in (bien.get("descripcion"), bien.get("informacion adicional")) if x
    )
    title = bienes["titulo"] or descripcion[:120]
    fields = {
        "tipo_subasta": general.get("tipo de subasta"),
        "origen": auction_origin(sub_id, general.get("tipo de subasta")),
        "fecha_fin": general.get("fecha de conclusion", "").split("(")[0].strip(),
        "tasacion": tasacion or None,
        "deposito": deposito,
        "cantidad_reclamada": general.get("cantidad reclamada"),
        "puja_minima": lote_d.get("puja minima") or general.get("puja minima"),
        "situacion_posesoria": bien.get("situacion posesoria"),
        "visitable": bien.get("visitable"),
        "vivienda_habitual": bien.get("vivienda habitual"),
        "titulo_juridico": bien.get("titulo juridico"),
        "referencia_catastral": bien.get("referencia catastral"),
        "direccion": bien.get("direccion"),
        "otra_info": bienes["otra_info"],
    }
    if bienes["n_viviendas"] > 1:
        fields["nota"] = f"el lote incluye {bienes['n_viviendas']} viviendas"
    return Listing(
        source="boe",
        source_id=f"{sub_id}#{lote}" if lote else sub_id,
        url=detail_url(sub_id, 3, lote) if lote else detail_url(sub_id, 1),
        title=title,
        price=valor,
        m2=extract_m2(f"{title} {descripcion}"),
        property_type=bienes["bien_tipo"].split("(")[-1].rstrip(")") or "Vivienda",
        municipio=(bien.get("localidad") or "").title() or None,
        # Solo código INE: nunca el texto crudo (la web filtra por igualdad con el código).
        provincia=province_code(bien.get("provincia")),
        postal_code=bien.get("codigo postal"),
        zone=bien.get("direccion"),
        description=descripcion,
        is_auction=True,
        cargas=cargas or None,
        auction_fields={k: v for k, v in fields.items() if v not in (None, "")},
    )


# ---------------------------------------------------------------- fuente


class BoeSource:
    name = "boe"

    def fetch(self, ctx: SourceContext) -> Iterator[Listing]:
        seen: set[str] = set()
        for prov in ctx.cfg.criterios.provincias:
            for estado in ctx.cfg.fuentes.boe.estados:
                resp = ctx.http.post(SEARCH_URL, data=search_form(prov, estado))
                resp.raise_for_status()
                results, pages = parse_search(resp.text)
                for url in pages:
                    more, _ = parse_search(ctx.http.get(url).text)
                    results.extend(more)
                log.info("BOE prov %s estado %s: %d subastas", prov, estado, len(results))
                for r in results:
                    if r["id"] in seen:
                        continue
                    seen.add(r["id"])
                    yield Listing(
                        source=self.name,
                        source_id=r["id"],
                        url=detail_url(r["id"]),
                        title=r["descripcion"],
                        provincia=prov,
                        is_auction=True,
                        auction_fields={"autoridad": r["autoridad"], "estado": r["estado"]},
                    )

    def enrich(self, ctx: SourceContext, stub: Listing) -> list[Listing]:
        sub_id = stub.source_id
        general = parse_general(ctx.http.get(detail_url(sub_id, 1)).text)
        bienes = parse_bienes(ctx.http.get(detail_url(sub_id, 3)).text)
        if not bienes["lotes"]:
            out = [build_listing(sub_id, general, bienes, None)]
        else:
            out = [build_listing(sub_id, general, bienes, bienes["lotes"][0])]
            for n in bienes["lotes"][1:]:
                lot = parse_bienes(ctx.http.get(detail_url(sub_id, 3, n)).text)
                out.append(build_listing(sub_id, general, lot, n))
        for listing in out:
            listing.auction_fields = stub.auction_fields | listing.auction_fields
        return out
