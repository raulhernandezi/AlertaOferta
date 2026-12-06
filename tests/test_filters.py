from pisos_baratos.models import Listing
from pisos_baratos.sources.numbers import extract_m2
from pisos_baratos.text import canonical_place, parse_es_number, pretty_place


def make(**kw) -> Listing:
    base = dict(source="test", source_id="1", url="https://example.com/1", title="Piso")
    return Listing(**(base | kw))


# --- texto / geo


def test_canonical_place_variants():
    assert canonical_place("Rozas de Madrid, Las") == "las rozas de madrid"
    assert canonical_place("Rozas de Madrid (Las)") == "las rozas de madrid"
    assert canonical_place("LAS ROZAS DE MADRID") == "las rozas de madrid"
    assert canonical_place("Seseña") == canonical_place("SESENA")
    assert pretty_place("Rozas de Madrid, Las") == "Las Rozas de Madrid"


def test_parse_es_number():
    assert parse_es_number("71.613,12 €") == 71613.12
    assert parse_es_number("113 m²") == 113
    assert parse_es_number("No consta") is None


def test_geo_resolve(geo):
    assert geo.resolve(ine_code="45165").nombre == "Talavera de la Reina"
    assert geo.resolve("TALAVERA DE LA REINA", "Toledo").ine_code == "45165"
    assert geo.resolve("Las Rozas de Madrid").ine_code == "28127"
    assert geo.resolve("Talavera de la Reina", "Madrid") is None


def test_extract_m2():
    assert (
        extract_m2("TIENE UNA SUPERFICIE ÚTIL TOTAL DE OCHENTA METROS CON QUINCE DECÍMETROS") == 80
    )
    txt = (
        "TIENE UNA SUPERFICIE TOTAL CONSTRUIDA DE 107METROS, 43 DECÍMETROS CUADRADOS Y UTIL DE "
        "NOVENTA METROS TREINTA DECÍMETROS CUADRADOS"
    )
    assert extract_m2(txt) == 107
    assert extract_m2("superficie útil de ciento veintidós metros cuadrados") == 122
    assert extract_m2("piso con 3 habitaciones") is None


# --- pipeline


def test_prefilter_rejects_by_price_type_and_zone(pipeline):
    assert not pipeline.prefilter(make(price=95000, ine_code="45165")).ok
    assert not pipeline.prefilter(make(price=60000, ine_code="45187")).ok  # 5.000 hab.
    assert not pipeline.prefilter(make(price=60000, property_type="plaza de garaje")).ok
    assert not pipeline.prefilter(make(price=60000, municipio="Albacete")).ok
    # Desconocido aún (stub del BOE sin precio ni municipio): pasa
    assert pipeline.prefilter(make(price=None)).ok


def test_capital_always_eligible(pipeline, cfg):
    cfg.criterios.poblacion_min = 1_000_000
    assert pipeline.prefilter(make(price=60000, ine_code="40194")).ok
    assert not pipeline.prefilter(make(price=60000, ine_code="45165")).ok


def test_evaluate_computes_discount(pipeline):
    lst = make(price=60000, m2=80, ine_code="45165", description="Para reformar")
    d = pipeline.evaluate(lst)
    assert d.ok, d.reason
    assert lst.municipio == "Talavera de la Reina"
    assert round(lst.discount, 3) == round(1 - 750 / 1239.0, 3)


def test_evaluate_rejects_small_discount(pipeline):
    lst = make(price=85000, m2=70, ine_code="45165")  # 1.214 €/m² vs 1.239
    d = pipeline.evaluate(lst)
    assert not d.ok and "descuento" in d.reason


def test_missing_m2_is_warning_not_rejection(pipeline):
    lst = make(price=70000, ine_code="45081")
    assert pipeline.evaluate(lst).ok
    assert any("descuento no calculable" in w for w in lst.warnings)


def test_postal_code_override_and_provincial_fallback(pipeline):
    lst = make(price=60000, m2=100, ine_code="45165", postal_code="45600")
    pipeline.evaluate(lst)
    assert lst.ref_eur_m2 == 1000.0

    lst = make(price=50000, m2=100, ine_code="45161")  # Seseña: sin dato propio
    assert pipeline.evaluate(lst).ok
    assert lst.ref_eur_m2 == 1833.5
    assert any("provincial" in w for w in lst.warnings)


def test_auction_adds_cargas_and_skips_discount_min(pipeline):
    lst = make(price=71613, cargas=85759, is_auction=True, ine_code="45081", m2=80)
    d = pipeline.evaluate(lst)
    assert not d.ok and "cargas" in d.reason  # 157k > 120k

    lst = make(price=82338, is_auction=True, ine_code="28058", m2=60)
    assert pipeline.evaluate(lst).ok  # descuento bajo, pero en subastas solo es informativo


def test_cesion_remate_passes_with_flag(pipeline):
    lst = make(price=60000, m2=90, ine_code="45165", description="Cesión de remate, sin visitas")
    assert pipeline.evaluate(lst).ok
    assert lst.is_cesion_remate


def test_zone_override(cfg, geo):
    from pisos_baratos.filters.market import Market, Ref
    from pisos_baratos.filters.pipeline import Pipeline

    market = Market(
        oficial={"28058": Ref(2919.6, "MIVAU")},
        manual={"zona:28058:loranca": Ref(2000.0, "manual")},
    )
    p = Pipeline(cfg, geo, market)
    lst = make(price=80000, m2=80, ine_code="28058", zone="Loranca (Fuenlabrada)")
    assert p.evaluate(lst).ok
    assert lst.ref_eur_m2 == 2000.0
    lst = make(price=80000, m2=80, ine_code="28058", zone="Centro (Fuenlabrada)")
    p.evaluate(lst)
    assert lst.ref_eur_m2 == 2919.6


def test_check_geo_normaliza_provincia_municipio_e_ine(pipeline):
    # BOE: provincia en texto crudo / ausente; pisos.com: solo municipio con nombre INE invertido.
    a = make(price=60000, municipio="LAS ROZAS DE MADRID", provincia="MADRID")
    assert pipeline.prefilter(a).ok
    assert (a.provincia, a.municipio, a.ine_code) == ("28", "Las Rozas de Madrid", "28127")
    b = make(price=60000, ine_code="45165", provincia=None)
    assert pipeline.prefilter(b).ok
    assert (b.provincia, b.municipio) == ("45", "Talavera de la Reina")
