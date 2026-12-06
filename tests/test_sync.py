import json

from pisos_baratos.models import Listing
from pisos_baratos.sync import listing_to_row

SEEN = "2026-12-06T10:00:00+00:00"


def make(price=60000, **kw) -> Listing:
    return Listing(
        source="pisoscom", source_id="A1", url="https://x/1", title="Piso", price=price, **kw
    )


def test_row_venta_normal():
    lst = make(m2=80, rooms=3, municipio="Toledo", tags=["ventaflash"], warnings=["w"])
    row = listing_to_row(lst, "ok", SEEN, SEEN)
    assert row["source"] == "pisoscom" and row["source_id"] == "A1"
    assert row["price"] == row["effective_price"] == 60000
    assert row["eur_m2"] == 750
    assert row["is_auction"] is False and row["origen"] is None
    assert row["tags"] == ["ventaflash"] and row["warnings"] == ["w"]
    assert row["auction_fields"] is None
    assert row["status"] == "ok" and row["first_seen"] == SEEN
    json.dumps(row)


def test_row_subasta_con_cargas():
    lst = Listing(
        source="boe",
        source_id="SUB-1#1",
        url="u",
        price=50000,
        is_auction=True,
        cargas=10000,
        is_cesion_remate=True,
        auction_fields={"origen": "judicial", "tasacion": 90000},
    )
    row = listing_to_row(lst, "descartado", SEEN, SEEN)
    assert row["price"] == 50000 and row["effective_price"] == 60000
    assert row["is_auction"] and row["is_cesion_remate"]
    assert row["origen"] == "judicial"
    assert row["auction_fields"] == {"origen": "judicial", "tasacion": 90000}
    assert listing_to_row(lst, "ok", SEEN, SEEN, sumar_cargas=False)["effective_price"] == 50000
