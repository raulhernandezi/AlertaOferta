import json

import httpx
import pytest

from pisos_baratos.config import Config
from pisos_baratos.models import Listing
from pisos_baratos.sync import SupabaseSync, SyncError, listing_to_row

KEY = "SECRET-SERVICE-KEY-123"
SEEN = "2026-12-06T10:00:00+00:00"


def make(price=60000, **kw) -> Listing:
    return Listing(
        source="pisoscom", source_id="A1", url="https://x/1", title="Piso", price=price, **kw
    )


def _sync(handler, **kw) -> SupabaseSync:
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return SupabaseSync("https://abc.supabase.co/", KEY, client=client, **kw)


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


def test_upsert_lotes_cabeceras_y_url():
    reqs: list[httpx.Request] = []

    def handler(req):
        reqs.append(req)
        return httpx.Response(201)

    rows = [{"source": "s", "source_id": str(i)} for i in range(450)]
    assert _sync(handler).upsert(rows) == 450
    assert [len(json.loads(r.content)) for r in reqs] == [200, 200, 50]
    r = reqs[0]
    assert r.url.path == "/rest/v1/listings"
    assert r.url.params["on_conflict"] == "source,source_id"
    assert r.headers["apikey"] == KEY
    assert r.headers["Authorization"] == f"Bearer {KEY}"
    assert r.headers["Prefer"] == "resolution=merge-duplicates,return=minimal"
    assert r.headers["Content-Type"] == "application/json"


def test_upsert_vacio_no_hace_peticiones():
    def handler(req):
        raise AssertionError("no debería llamar")

    assert _sync(handler).upsert([]) == 0


def test_error_http_sin_filtrar_clave():
    def handler(req):
        return httpx.Response(401, text="x" * 1000)

    with pytest.raises(SyncError) as e:
        _sync(handler).upsert([{"source": "s", "source_id": "1"}])
    msg = str(e.value)
    assert "401" in msg and KEY not in msg and len(msg) < 400


def test_error_de_red_sin_filtrar_clave():
    def handler(req):
        raise httpx.ConnectError("fallo", request=req)

    with pytest.raises(SyncError) as e:
        _sync(handler).upsert([{"source": "s", "source_id": "1"}])
    assert KEY not in str(e.value)


def test_from_config_sin_credenciales():
    assert SupabaseSync.from_config(Config()) is None
    assert SupabaseSync.from_config(Config(supabase_url="https://a.supabase.co")) is None


def test_from_config_con_credenciales():
    cfg = Config(supabase_url="https://a.supabase.co", supabase_service_key=KEY)
    assert cfg.supabase_configured
    assert isinstance(SupabaseSync.from_config(cfg), SupabaseSync)
