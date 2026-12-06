import pytest

from pisos_baratos.filters.occupancy import analyze_auction_fields, analyze_text


@pytest.mark.parametrize(
    "text",
    [
        "Piso ocupado, venta sin posesión",
        "Vivienda con okupas",
        "Se vende piso alquilado con inquilino al corriente de pago",
        "Inversión: actualmente arrendado, rentabilidad actual del 8%",
        "Venta de nuda propiedad",
        "Cesión de crédito hipotecario sobre vivienda",
        "Compra de deuda NPL con garantía hipotecaria",
        "Se vende mitad indivisa de vivienda",
        "25% VIVIENDA CL PILAR 1 CORRAL DE ALMAGUER",
        "19,8482764% PLENO DOMINIO. VIVIENDA. CL/ YEDRA, 27",
    ],
)
def test_hard_exclusions(text):
    assert analyze_text(text).excluded


@pytest.mark.parametrize(
    "text",
    [
        "Piso desocupado y listo para entrar a vivir",
        "Vivienda libre de ocupantes",
        "Piso sin okupas ni inquilinos, para reformar",
        "No está ocupado. Ideal para alquilar o inversores",
        "Se subasta el 100 % del pleno dominio de la finca",
        "Piso de 3 habitaciones en Talavera, para reformar",
    ],
)
def test_not_excluded(text):
    assert analyze_text(text).excluded is None


def test_cesion_de_remate_is_flagged_not_excluded():
    r = analyze_text("Piso en proceso de CESIÓN DE REMATE, sin fotos, 80.000 €")
    assert r.excluded is None
    assert r.is_cesion_remate


def test_cesion_de_credito_excluded_even_with_remate_words():
    assert analyze_text("Cesión de crédito; posterior cesión de remate").excluded


def test_debtor_occupation_is_warning_not_exclusion():
    r = analyze_text("La vivienda está ocupada por el obligado al pago y su familia.")
    assert r.excluded is None
    assert any("deudor" in w for w in r.warnings)


def test_no_visit_warning():
    assert "no se puede visitar" in analyze_text("Inmueble que no se puede visitar").warnings


def test_auction_fields():
    assert analyze_auction_fields({"situacion_posesoria": "Ocupado"}).excluded
    assert analyze_auction_fields({"situacion_posesoria": "Con arrendatario"}).excluded
    assert analyze_auction_fields({"titulo_juridico": "NUDA PROPIEDAD"}).excluded

    r = analyze_auction_fields(
        {"situacion_posesoria": "No consta", "visitable": "No consta", "vivienda_habitual": "Sí"}
    )
    assert r.excluded is None
    assert len(r.warnings) == 3

    assert analyze_auction_fields({"situacion_posesoria": "Libre"}).warnings == []


def test_servicer_wording_excluded():
    txt = (
        "¡¡¡ Posible ocupación del inmueble, no se puede visitar ni financiar !!! "
        "2. Venta sin posesión. Desconocemos si la propiedad está ocupada."
    )
    assert analyze_text(txt).excluded


def test_auction_intermediary_warning():
    r = analyze_text("PROPIEDAD EN PROCESO DE SUBASTA. Accede a nuestra web")
    assert r.excluded is None
    assert any("intermediario" in w for w in r.warnings)
