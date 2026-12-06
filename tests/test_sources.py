"""Parsers contra HTML real guardado en tests/fixtures (sin red)."""

from pisos_baratos.models import Listing
from pisos_baratos.sources import boe, pisoscom, solvia

from .conftest import fixture

# --- BOE


def test_boe_parse_search():
    results, pages = boe.parse_search(fixture("boe/busqueda_toledo.html"))
    assert len(results) == 10
    first = results[0]
    assert first["id"] == "SUB-JA-2025-251935"
    assert "TALAVERA" in first["autoridad"]
    assert first["estado"].startswith("Celebrándose")
    assert first["expediente"] == "0146/23"
    assert pages == []


def test_boe_parse_search_pagination():
    results, pages = boe.parse_search(fixture("boe/busqueda_madrid_paginada.html"))
    assert len(results) == 50
    assert pages and all("accion=Mas" in p for p in pages)


def test_boe_aeat_with_cargas():
    general = boe.parse_general(fixture("boe/detalle_at_general.html"))
    bienes = boe.parse_bienes(fixture("boe/detalle_at_bienes.html"))
    lst = boe.build_listing("SUB-AT-2026-26R4586001184", general, bienes, None)
    assert lst.price == 71613.12
    assert lst.cargas == 85758.96
    assert lst.effective_price() == 71613.12 + 85758.96
    assert lst.municipio == "Illescas"
    assert lst.provincia == "45"
    assert lst.postal_code == "45200"
    assert lst.m2 == 80
    assert lst.auction_fields["tasacion"] == 157372.08
    assert lst.auction_fields["situacion_posesoria"] == "No consta"
    assert "ocupada por el obligado" in lst.auction_fields["otra_info"]
    assert lst.auction_fields["origen"] == "aeat"


def test_boe_judicial():
    general = boe.parse_general(fixture("boe/detalle_ja2_general.html"))
    bienes = boe.parse_bienes(fixture("boe/detalle_ja2_bienes.html"))
    lst = boe.build_listing("SUB-JA-2026-266519", general, bienes, None)
    assert lst.price == 82338.66
    assert lst.cargas is None
    assert lst.municipio == "Arganda Del Rey"
    assert lst.auction_fields["vivienda_habitual"] == "Sí"
    assert lst.auction_fields["cantidad_reclamada"] == "15.754,24 €"
    assert lst.auction_fields["origen"] == "judicial"


def test_boe_origin_from_id_prefix():
    assert boe.auction_origin("SUB-NN-2026-1") == "notarial"
    assert boe.auction_origin("SUB-NH-2026-1") == "notarial"
    assert boe.auction_origin("SUB-JV-2026-1") == "judicial"
    assert boe.auction_origin("SUB-AT-2026-1") == "aeat"
    assert boe.auction_origin("SUB-XX-2026-1", "Otras administraciones") == "administrativa"


def test_boe_lotes():
    general = boe.parse_general(fixture("boe/detalle_lotes_general.html"))
    bienes = boe.parse_bienes(fixture("boe/detalle_lotes_bienes.html"))
    assert bienes["lotes"] == [1, 2]
    lst = boe.build_listing("SUB-JA-2026-266525", general, bienes, 1)
    assert lst.source_id == "SUB-JA-2026-266525#1"
    assert lst.price == 237987.45  # valor del lote, no el general
    assert lst.municipio == "Fuenlabrada"
    assert "idLote=1" in lst.url


def test_boe_listing_through_pipeline(pipeline):
    general = boe.parse_general(fixture("boe/detalle_ja2_general.html"))
    bienes = boe.parse_bienes(fixture("boe/detalle_ja2_bienes.html"))
    lst = boe.build_listing("SUB-JA-2026-266519", general, bienes, None)
    d = pipeline.evaluate(lst)
    assert d.ok, d.reason
    assert lst.municipio == "Arganda del Rey"
    assert any("vivienda habitual" in w for w in lst.warnings)


# --- pisos.com


def test_pisoscom_parse_list():
    cards = pisoscom.parse_list(fixture("pisoscom/listado_toledo.html"))
    assert len(cards) == 30
    talavera = next(c for c in cards if c.source_id == "70007235707.100200")
    assert talavera.price == 79900
    assert talavera.ine_code == "45165"
    assert talavera.provincia == "45"
    assert talavera.property_type == "piso"
    assert talavera.url.startswith("https://www.pisos.com/comprar/")
    assert talavera.photo_url
    assert all(c.price for c in cards)


def test_pisoscom_empty_page():
    assert pisoscom.parse_list(fixture("pisoscom/listado_vacio.html")) == []


def test_pisoscom_parse_detail():
    stub = Listing(source="pisoscom", source_id="70007235707.100200", url="u", price=79900)
    lst = pisoscom.parse_detail(fixture("pisoscom/detalle_talavera.html"), stub)
    assert lst.m2 == 90
    assert lst.rooms == 2
    assert "TALAVERA" in lst.description.upper()
    assert len(lst.description) > 200
    assert lst.zone == "Centro (Talavera de la Reina)"


def test_pisoscom_list_url():
    assert pisoscom.list_url("toledo", 90000, 1).endswith(
        "/pisos-toledo/hasta-90000/fecharecientedesde-desc/"
    )
    assert pisoscom.list_url("toledo", 90000, 3).endswith("/fecharecientedesde-desc/3/")


def test_pisoscom_avila_codes_without_leading_zero():
    html = (
        '<div id="1.2" class="ad-preview" data-lnk-href="/comprar/piso-avila-1_2/">'
        '<span class="ad-preview__price">60.000 €</span>'
        '<div class="contact-box" data-ga-ecom="parrilla-sm,venta,P5/M5019/L2798,3,False,1.2,60000">'
        "</div></div>"
    )
    (card,) = pisoscom.parse_list(html)
    assert card.provincia == "05"
    assert card.ine_code == "05019"


def test_pisoscom_detail_without_anything_raises():
    import pytest

    stub = Listing(source="pisoscom", source_id="x", url="u")
    with pytest.raises(ValueError):
        pisoscom.parse_detail("<html><body>Acceso bloqueado</body></html>", stub)


def test_pisoscom_detail_without_description_uses_features():
    html = fixture("pisoscom/detalle_talavera.html")
    import re

    html = re.sub(r'class="description__content"', 'class="x"', html)
    stub = Listing(source="pisoscom", source_id="x", url="u")
    lst = pisoscom.parse_detail(html, stub)
    assert "Cocina equipada" in lst.description
    assert lst.m2 == 90 and lst.rooms == 2
    assert any("sin descripción" in w for w in lst.warnings)


# --- Solvia


def test_solvia_parse_list():
    cards = solvia.parse_list(fixture("solvia/listado_madrid.html"))
    assert len(cards) == 20
    mostoles = next(c for c in cards if c.source_id == "195061")
    assert mostoles.price == 49000
    assert mostoles.municipio == "Móstoles"
    assert mostoles.provincia == "28"
    assert mostoles.m2 == 111 and mostoles.rooms == 3
    assert mostoles.property_type == "piso"
    assert mostoles.url.endswith("piso-mostoles-3-dormitorios-157649-195061")
    assert "situacion_especial" in mostoles.tags
    assert any("situación especial" in w for w in mostoles.warnings)
    flash = [c for c in cards if "ventaflash" in c.tags]
    assert len(flash) == 2
    chalet = next(c for c in cards if c.source_id == "241979")
    assert chalet.property_type == "chalet adosado"
    # m² con punto decimal: 47.74, no 4774
    assert next(c for c in cards if c.source_id == "209803").m2 == 47.74


def test_solvia_empty_page():
    assert solvia.parse_list(fixture("solvia/listado_vacio.html")) == []


def test_solvia_list_url():
    assert solvia.list_url("madrid", 1) == "https://www.solvia.es/es/comprar/viviendas/madrid"
    assert solvia.list_url("madrid", 3).endswith("/viviendas/madrid?numeroPagina=3")


def test_solvia_parse_detail():
    stub = Listing(source="solvia", source_id="273131", url="u", price=191800)
    lst = solvia.parse_detail(fixture("solvia/detalle_fuenlabrada.html"), stub)
    assert lst.ine_code == "28058"
    assert lst.municipio == "Fuenlabrada"
    assert lst.postal_code is None  # su campo "cp" es el código INE
    assert lst.m2 == 59.36 and lst.rooms == 2
    assert "propiedad de un particular" in lst.description
    assert lst.photo_url and "\\" not in lst.photo_url
    assert "situacion_especial" not in lst.tags


def test_solvia_detail_blocked_raises():
    import pytest

    stub = Listing(source="solvia", source_id="x", url="u")
    with pytest.raises(ValueError):
        solvia.parse_detail("<html><body>Acceso bloqueado</body></html>", stub)


def test_solvia_nuda_propiedad_excluded(pipeline):
    (card,) = [
        c
        for c in solvia.parse_list(fixture("solvia/listado_madrid.html"))
        if c.source_id == "195061"
    ]
    assert pipeline.prefilter(card).ok  # 49.000 € en Móstoles: se descarga la ficha
    lst = solvia.parse_detail(fixture("solvia/detalle_situacion_especial.html"), card)
    assert lst.ine_code == "28092"
    d = pipeline.evaluate(lst)
    assert not d.ok and "nuda propiedad" in d.reason
