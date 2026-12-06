import json

import httpx
import pytest

from pisos_baratos.config import Config
from pisos_baratos.models import Listing
from pisos_baratos.storage import Storage
from pisos_baratos.supabase_storage import SupabaseStorage
from pisos_baratos.sync import SyncError, listing_to_row

KEY = "SECRET-SERVICE-KEY-123"
URL = "https://abc.supabase.co"
OLD = "2026-01-01T10:00:00+00:00"


def make(price=60000, **kw) -> Listing:
    kw.setdefault("source_id", "A1")
    return Listing(source="pisoscom", url="https://x/1", title="Piso", price=price, **kw)


class FakeSupabase:
    """Imita lo mínimo de PostgREST: select paginado, upsert por lotes y PATCH con filtros."""

    def __init__(self, rows=None, max_page=1000):
        self.rows = {(r["source"], r["source_id"]): dict(r) for r in rows or []}
        self.max_page = max_page
        self.requests: list[httpx.Request] = []

    def stored(self, source, source_id):
        return self.rows[(source, source_id)]

    def __call__(self, req: httpx.Request) -> httpx.Response:
        self.requests.append(req)
        assert req.headers["apikey"] == KEY
        p = req.url.params
        if req.method == "GET":
            rows = sorted(self.rows.values(), key=lambda r: (r["source"], r["source_id"]))
            if "status" in p:
                rows = [r for r in rows if r["status"] == p["status"].removeprefix("eq.")]
            if "first_seen" in p:
                since = p["first_seen"].removeprefix("gte.")
                rows = [r for r in rows if r["first_seen"] >= since]
            off, lim = int(p["offset"]), min(int(p["limit"]), self.max_page)
            return httpx.Response(200, json=rows[off : off + lim])
        if req.method == "POST":
            assert p["on_conflict"] == "source,source_id"
            assert req.headers["Prefer"] == "resolution=merge-duplicates,return=minimal"
            batch = json.loads(req.content)
            assert len({tuple(r) for r in batch}) == 1  # claves uniformes en el lote
            for r in batch:
                assert r["first_seen"] and r["last_seen"] and r["status"]
                self.rows.setdefault((r["source"], r["source_id"]), {}).update(r)
            return httpx.Response(201)
        if req.method == "PATCH":
            body = json.loads(req.content)
            src = p["source"].removeprefix("eq.")
            if p["source_id"].startswith("eq."):
                ids = {p["source_id"][3:]}
            else:
                ids = set(json.loads("[" + p["source_id"][4:-1] + "]"))
            for (s, i), r in self.rows.items():
                if s == src and i in ids:
                    r.update(body)
            return httpx.Response(204)
        raise AssertionError(req.method)

    def calls(self, method):
        return [r for r in self.requests if r.method == method]


def storage(fake, **kw) -> SupabaseStorage:
    client = httpx.Client(transport=httpx.MockTransport(fake))
    return SupabaseStorage(URL, KEY, client=client, **kw)


def row(source, source_id, price=1000.0, status="ok", **kw):
    base = {
        "source": source,
        "source_id": source_id,
        "price": price,
        "status": status,
        "reason": None,
        "notified_at": None,
        "last_notified_price": None,
        "first_seen": OLD,
        "last_seen": OLD,
    }
    return base | kw


def test_notify_once_then_only_on_price_drop():
    fake = FakeSupabase()
    st = storage(fake)
    lst = make()
    assert SupabaseStorage.should_notify(st.get("pisoscom", "A1"), lst, 0.05)
    st.record(lst, "ok")
    st.mark_notified(lst)
    st.commit()

    prev = st.get("pisoscom", "A1")
    assert not SupabaseStorage.should_notify(prev, make(60000), 0.05)
    assert not SupabaseStorage.should_notify(prev, make(58000), 0.05)  # -3,3 %
    assert SupabaseStorage.should_notify(prev, make(55000), 0.05)  # -8,3 %
    assert fake.stored("pisoscom", "A1")["last_notified_price"] == 60000


def test_politica_identica_a_storage():
    sqlite = Storage(":memory:")
    sb = storage(FakeSupabase())
    for st in (sqlite, sb):
        st.record(make(), "ok")
        st.mark_notified(make())
    for price in (60000, 58000, 55000, None):
        a = Storage.should_notify(sqlite.get("pisoscom", "A1"), make(price), 0.05)
        b = SupabaseStorage.should_notify(sb.get("pisoscom", "A1"), make(price), 0.05)
        assert a == b


def test_carga_inicial_paginada_sin_peticion_por_anuncio():
    rows = [row("pisoscom", f"P{i:04d}") for i in range(2500)]
    rows.append(row("boe", "SUB-1#2", status="descartado", reason="caro"))
    fake = FakeSupabase(rows)
    st = storage(fake)
    n_load = len(fake.requests)
    assert n_load == 4  # 1000 + 1000 + 501 + página vacía
    assert [r.url.params["offset"] for r in fake.requests] == ["0", "1000", "2000", "2501"]
    assert st.is_known("pisoscom", "P0007") and not st.is_known("pisoscom", "ZZ")
    assert st.has_prefix("boe", "SUB-1") and not st.has_prefix("boe", "SUB-10")
    assert st.get("boe", "SUB-1#2").status == "descartado"
    assert st.get("boe", "SUB-1#2").reason == "caro"
    assert len(fake.requests) == n_load  # consultas en memoria


def test_carga_con_servidor_que_recorta_la_pagina():
    fake = FakeSupabase([row("pisoscom", f"P{i}") for i in range(25)], max_page=10)
    st = storage(fake, page_size=1000)
    assert all(st.is_known("pisoscom", f"P{i}") for i in range(25))


def test_has_prefix_matches_lots():
    st = storage(FakeSupabase())
    st.record(Listing(source="boe", source_id="SUB-1#2", url="u"), "ok")
    assert st.has_prefix("boe", "SUB-1")
    assert st.has_prefix("boe", "SUB-1#2")
    assert not st.has_prefix("boe", "SUB-10")
    assert not st.has_prefix("pisoscom", "SUB-1")


def test_record_por_lotes_y_flush():
    fake = FakeSupabase()
    st = storage(fake, batch_size=2)
    for i in range(5):
        st.record(make(source_id=f"A{i}"), "ok")
    posts = fake.calls("POST")
    assert [len(json.loads(r.content)) for r in posts] == [2, 2]  # autoflush al llegar al lote
    assert len(fake.rows) == 4
    st.flush()
    assert len(fake.rows) == 5 and len(fake.calls("POST")) == 3
    st.flush()
    assert len(fake.calls("POST")) == 3  # nada pendiente


def test_record_guarda_descartados_con_motivo():
    fake = FakeSupabase()
    st = storage(fake)
    st.record(make(), "descartado", "precio alto")
    st.commit()
    r = fake.stored("pisoscom", "A1")
    assert r["status"] == "descartado" and r["reason"] == "precio alto"
    assert st.get("pisoscom", "A1").status == "descartado"


def test_rerecord_conserva_first_seen_y_aviso():
    fake = FakeSupabase(
        [row("pisoscom", "A1", price=60000.0, notified_at=OLD, last_notified_price=60000.0)]
    )
    st = storage(fake)
    st.record(make(58000), "ok")
    st.record(make(source_id="B2"), "ok")  # lote mixto: nuevo + existente
    st.commit()
    r = fake.stored("pisoscom", "A1")
    assert r["first_seen"] == OLD and r["last_seen"] != OLD
    assert r["notified_at"] == OLD and r["last_notified_price"] == 60000
    assert r["price"] == 58000
    assert fake.stored("pisoscom", "B2")["notified_at"] is None


def test_mark_notified_tras_flush_usa_patch():
    fake = FakeSupabase()
    st = storage(fake)
    st.record(make(), "ok")
    st.commit()
    st.mark_notified(make(55000))
    st.commit()
    assert len(fake.calls("PATCH")) == 1
    r = fake.stored("pisoscom", "A1")
    assert r["last_notified_price"] == 55000 and r["notified_at"]


def test_mark_notified_de_desconocido_se_ignora():
    fake = FakeSupabase()
    st = storage(fake)
    st.mark_notified(make())
    st.commit()
    assert not fake.calls("PATCH") and not fake.calls("POST")


def test_touch_incluye_lotes_y_se_envia_en_flush():
    fake = FakeSupabase([row("boe", "SUB-1#1"), row("boe", "SUB-1#2"), row("boe", "SUB-10")])
    st = storage(fake)
    n = len(fake.requests)
    st.touch("boe", "SUB-1")
    st.touch("boe", "NO-EXISTE")
    assert len(fake.requests) == n
    st.commit()
    assert len(fake.calls("PATCH")) == 1
    assert fake.stored("boe", "SUB-1#1")["last_seen"] != OLD
    assert fake.stored("boe", "SUB-1#2")["last_seen"] != OLD
    assert fake.stored("boe", "SUB-10")["last_seen"] == OLD


def test_listados_recent_y_all_ok():
    fake = FakeSupabase(
        [
            row("pisoscom", "A", first_seen="2026-01-01T00:00:00+00:00"),
            row("pisoscom", "B", status="descartado", reason="x"),
        ]
    )
    st = storage(fake)
    st.record(make(source_id="C"), "ok")
    assert {r["source_id"] for r in st.all_ok()} == {"A", "C"}  # hace flush antes de leer
    assert {r["source_id"] for r in st.recent(7)} == {"C"}
    assert {r["source_id"] for r in st.recent(36500, only_ok=False)} == {"A", "B", "C"}


def test_listing_roundtrip():
    original = Listing(
        source="boe",
        source_id="SUB-1#1",
        url="https://x/u",
        title="Piso",
        price=50000.0,
        m2=80.5,
        rooms=3,
        property_type="piso",
        municipio="Toledo",
        provincia="Toledo",
        ine_code="45168",
        postal_code="45001",
        zone="Centro",
        description="desc",
        photo_url="https://x/p.jpg",
        has_photos=True,
        tags=["ventaflash"],
        is_auction=True,
        cargas=10000.0,
        auction_fields={"origen": "judicial", "tasacion": 90000},
        is_cesion_remate=True,
        discount=0.4,
        ref_eur_m2=1200.0,
        ref_source="mivau",
        warnings=["w"],
    )
    fake = FakeSupabase()
    st = storage(fake)
    st.record(original, "ok")
    (r,) = st.all_ok()
    assert SupabaseStorage.listing_from_row(r) == original


def test_listing_from_row_con_nulls():
    r = listing_to_row(Listing(source="s", source_id="1", url="u"), "ok", OLD, OLD)
    r.update(title=None, description=None, tags=None, warnings=None, auction_fields=None, url=None)
    lst = SupabaseStorage.listing_from_row(r)
    assert lst.title == "" and lst.description == "" and lst.tags == [] and lst.auction_fields == {}


def test_error_http_sin_filtrar_clave():
    def handler(req):
        return httpx.Response(500, text="boom " * 500)

    with pytest.raises(SyncError) as e:
        SupabaseStorage(URL, KEY, client=httpx.Client(transport=httpx.MockTransport(handler)))
    msg = str(e.value)
    assert "500" in msg and KEY not in msg and len(msg) < 400


def test_error_de_red_en_flush_conserva_pendientes():
    fake = FakeSupabase()
    st = storage(fake)
    st.record(make(), "ok")
    down = {"on": True}
    inner = st._client._transport

    def flaky(req):
        if down["on"]:
            raise httpx.ConnectError("sin red", request=req)
        return inner.handle_request(req)

    st._client = httpx.Client(transport=httpx.MockTransport(flaky))
    with pytest.raises(SyncError) as e:
        st.commit()
    assert KEY not in str(e.value) and "red" in str(e.value)
    assert not fake.rows
    down["on"] = False
    st.commit()  # reintento: no se pierde nada
    assert ("pisoscom", "A1") in fake.rows


def test_from_config():
    with pytest.raises(SyncError, match="SUPABASE_URL"):
        SupabaseStorage.from_config(Config())
    cfg = Config(supabase_url=URL, supabase_service_key=KEY)
    client = httpx.Client(transport=httpx.MockTransport(FakeSupabase()))
    assert isinstance(SupabaseStorage.from_config(cfg, client), SupabaseStorage)
