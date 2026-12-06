"""Detección de subastas en el texto de anuncios de portales de venta."""

import json

import pytest

from pisos_baratos.filters.auction import WARNING_PORTAL, classify, detect
from pisos_baratos.models import Listing
from tests.conftest import fixture

CASOS = json.loads(fixture("pisoscom/descripciones_subasta.json"))["casos"]


@pytest.mark.parametrize("caso", CASOS, ids=[c["id"] for c in CASOS])
def test_descripciones_reales_son_subasta(caso):
    sig = detect(caso["texto"])
    assert sig.is_auction
    assert sig.origen == caso["origen"]


@pytest.mark.parametrize(
    "texto",
    [
        "Piso luminoso en el centro, sin subasta ni cargas",
        "No es una subasta, es una venta directa del propietario",
        "Se vende fuera de subasta",
        "Venta libre de subasta y de cargas",
        "Evita la subasta y compra directamente",
        "No se trata de una subasta judicial",
        "Piso procedente de ejecución hipotecaria, adjudicado al banco, venta directa",
        "Hipoteca al 100 %. Entra en la web y haz tu simulación",
        "",
        None,
    ],
)
def test_frases_negadas_o_sin_relacion_no_marcan(texto):
    assert not detect(texto).is_auction


@pytest.mark.parametrize(
    "texto",
    [
        "No se puede visitar en subasta",
        "Vivienda no ocupada en subasta judicial",
        "No se puede visitar ni financiar la subasta",
        "No se puede visitar ni financiar, subasta judicial",
        "Inmueble en proceso de subasta",
        "Cesión de remate sin posesión",
        "Fase de solicitud de subasta",
        "Precio valorado a efectos de subasta",
        "Se vende en subasta judicial",
    ],
)
def test_negaciones_lejanas_no_anulan_la_subasta(texto):
    assert detect(texto).is_auction


@pytest.mark.parametrize(
    "texto",
    [
        "Piso adquirido en subasta, vendo directamente",
        "Vivienda adjudicada en subasta hace años, venta directa",
        "Olvídate de subastas y compra con escritura inmediata",
        "No está en subasta",
        "No es subasta",
        "Procedimiento de ejecución hipotecaria finalizado",
        "Proceso de adjudicación completado, vivienda del banco",
    ],
)
def test_falsos_positivos_conocidos(texto):
    assert not detect(texto).is_auction


def test_ejecucion_no_implica_origen_judicial():
    assert detect("Subasta por ejecución").origen is None


def test_negacion_no_se_extiende_por_la_puntuacion():
    assert detect("No se puede visitar. Inmueble en subasta.").is_auction


def test_origenes():
    assert detect("Subasta notarial en la notaría de Toledo").origen == "notarial"
    assert detect("Subasta de la Agencia Tributaria").origen == "administrativa"
    assert detect("Subasta online").origen is None


def test_classify_marca_y_es_idempotente():
    lst = Listing(
        source="pisoscom", source_id="1", url="u", description=CASOS[0]["texto"], price=50000
    )
    assert classify(lst)
    assert lst.is_auction
    assert lst.auction_fields == {"via_portal": True, "origen": "judicial"}
    assert lst.warnings == [WARNING_PORTAL]
    assert not classify(lst)
    assert lst.warnings == [WARNING_PORTAL]


def test_classify_no_toca_subastas_boe():
    lst = Listing(
        source="boe",
        source_id="S",
        url="u",
        is_auction=True,
        description="subasta",
        auction_fields={"origen": "aeat"},
    )
    assert not classify(lst)
    assert lst.auction_fields == {"origen": "aeat"} and lst.warnings == []


# --- integración con pipeline, aviso y persistencia


def _anuncio(texto, price=100000, **kw) -> Listing:
    base = dict(
        source="pisoscom",
        source_id="X1",
        url="https://x/1",
        title="Piso en venta",
        price=price,
        m2=90,
        municipio="Talavera de la Reina",
        ine_code="45165",
        description=texto,
    )
    return Listing(**(base | kw))


def test_pipeline_usa_reglas_de_subasta(pipeline):
    # 100.000 € supera precio_max (90.000) pero no subastas.valor_max (120.000)
    lst = _anuncio(CASOS[0]["texto"])
    assert pipeline.evaluate(lst).ok
    assert lst.is_auction and WARNING_PORTAL in lst.warnings
    normal = _anuncio("Piso reformado en el centro")
    d = pipeline.evaluate(normal)
    assert not d.ok and d.kind == "precio" and not normal.is_auction


def test_pipeline_cesion_de_remate_sigue_permitida_y_marcada(pipeline):
    lst = _anuncio(CASOS[2]["texto"], price=44000)
    assert pipeline.evaluate(lst).ok
    assert lst.is_auction and lst.is_cesion_remate


def test_pipeline_ocupado_sigue_excluido(pipeline):
    lst = _anuncio(CASOS[0]["texto"] + " Inmueble ocupado por inquilinos.", price=50000)
    d = pipeline.evaluate(lst)
    assert not d.ok and d.kind == "ocupacion"


def test_aviso_lleva_subasta_y_aclara_que_viene_de_portal(cfg, pipeline):
    from pisos_baratos.notify.format import format_listing

    lst = _anuncio(CASOS[0]["texto"], price=50000)
    assert pipeline.evaluate(lst).ok
    msg = format_listing(lst, cfg)
    assert msg.splitlines()[0].startswith("#subasta #judicial")
    assert "Subasta (según el anuncio): precio publicado 50.000 €" in msg
    assert "sin valor de subasta ni cargas verificados" in msg


def test_fila_persiste_subasta_y_origen():
    from pisos_baratos.sync import listing_to_row

    lst = _anuncio(CASOS[0]["texto"], price=50000)
    classify(lst)
    row = listing_to_row(lst, "ok", None, None)
    assert row["is_auction"] is True and row["origen"] == "judicial"
    assert row["auction_fields"]["via_portal"] is True
