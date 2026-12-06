from pisos_baratos.models import Listing
from pisos_baratos.notify.format import format_listing
from pisos_baratos.storage import Storage


def make(price=60000, **kw) -> Listing:
    return Listing(
        source="pisoscom", source_id="A1", url="https://x/1", title="Piso", price=price, **kw
    )


def test_notify_once_then_only_on_price_drop():
    st = Storage(":memory:")
    lst = make()
    assert Storage.should_notify(st.get("pisoscom", "A1"), lst, 0.05)
    st.record(lst, "ok")
    st.mark_notified(lst)

    prev = st.get("pisoscom", "A1")
    assert not Storage.should_notify(prev, make(60000), 0.05)
    assert not Storage.should_notify(prev, make(58000), 0.05)  # -3,3 %
    assert Storage.should_notify(prev, make(55000), 0.05)  # -8,3 %


def test_has_prefix_matches_lots():
    st = Storage(":memory:")
    st.record(Listing(source="boe", source_id="SUB-1#2", url="u"), "ok")
    assert st.has_prefix("boe", "SUB-1")
    assert not st.has_prefix("boe", "SUB-10")


def test_format_listing(cfg):
    lst = make(
        price=60000,
        m2=80,
        rooms=3,
        municipio="Talavera de la Reina",
        discount=0.39,
        ref_eur_m2=1239,
        is_cesion_remate=True,
        warnings=["sin fotos"],
    )
    html = format_listing(lst, cfg)
    assert "60.000 €" in html and "★" in html
    assert "-39%" in html
    assert "#venta" in html and "#remate" in html and "#estrella" in html
    assert "#talavera_de_la_reina" in html and "#3hab" in html
    assert html.splitlines()[1].startswith("🏠")
    assert "CESIÓN DE REMATE" in html
    assert "⚠️ sin fotos" in html
    assert 'href="https://x/1"' in html


def test_format_source_tags(cfg):
    lst = Listing(
        source="solvia",
        source_id="1",
        url="https://x/1",
        title="Piso",
        price=70000,
        municipio="Móstoles",
        tags=["situacion_especial"],
    )
    first = format_listing(lst, cfg).splitlines()[0]
    assert first == "#venta #banco #estrella #situacion_especial #solvia"
