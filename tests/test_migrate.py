import copy
import json
import sqlite3

import httpx
from typer.testing import CliRunner

from pisos_baratos import cli
from pisos_baratos.config import Config
from pisos_baratos.models import Listing
from pisos_baratos.storage import Storage
from pisos_baratos.supabase_storage import SupabaseStorage

KEY = "SECRET-KEY"
URL = "https://abc.supabase.co"
runner = CliRunner()


def _lst(i, **kw) -> Listing:
    return Listing(source="pisoscom", source_id=i, url="https://x/" + i, price=60000, **kw)


def _seed(path):
    st = Storage(path)
    st.record(_lst("A1", m2=80, municipio="Toledo"), "ok")
    st.record(_lst("A2"), "descartado", "caro")
    st.record(_lst("A3"), "ok")
    st.mark_notified(_lst("A3"))
    st.db.execute("UPDATE listings SET first_seen='2026-01-01T10:00:00+00:00' WHERE source_id='A3'")
    st.close()


def _cfg(tmp_path) -> Config:
    cfg = Config()
    cfg.db_path = tmp_path / "t.db"
    cfg.data_dir = tmp_path  # sin municipios.csv: aviso y sin normalizar
    cfg.supabase_url = URL
    cfg.supabase_service_key = KEY
    return cfg


class Fake:
    """PostgREST mínimo: GET paginado y upsert por lotes (columnas ausentes -> NULL, como real)."""

    def __init__(self, rows=None):
        self.rows = {(r["source"], r["source_id"]): dict(r) for r in rows or []}
        self.posts = 0

    def __call__(self, req: httpx.Request) -> httpx.Response:
        if req.method == "GET":
            p = req.url.params
            rows = sorted(self.rows.values(), key=lambda r: (r["source"], r["source_id"]))
            off, lim = int(p["offset"]), int(p["limit"])
            return httpx.Response(200, json=rows[off : off + lim])
        batch = json.loads(req.content)
        self.posts += 1
        assert len({tuple(r) for r in batch}) == 1  # claves uniformes
        for r in batch:
            assert r["first_seen"] and r["last_seen"] and r["status"]
            self.rows.setdefault((r["source"], r["source_id"]), {}).update(r)
        return httpx.Response(201)


def _run(monkeypatch, cfg, fake, *args):
    monkeypatch.setattr(cli, "load_config", lambda: cfg)
    monkeypatch.setattr(cli, "_http_client", httpx.Client(transport=httpx.MockTransport(fake)))
    return runner.invoke(cli.app, ["migrate-sqlite", *args])


def test_migra_todo_y_cuenta_por_estado(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    _seed(cfg.db_path)
    fake = Fake()
    res = _run(monkeypatch, cfg, fake)
    assert res.exit_code == 0, res.output
    assert "3 anuncios (descartado: 1, ok: 2); avisados: 1" in res.output
    assert KEY not in res.output
    assert fake.rows[("pisoscom", "A2")]["status"] == "descartado"
    assert fake.rows[("pisoscom", "A2")]["reason"] == "caro"
    a3 = fake.rows[("pisoscom", "A3")]
    assert a3["notified_at"] and a3["last_notified_price"] == 60000
    assert a3["first_seen"].startswith("2026-01-01")
    assert fake.rows[("pisoscom", "A1")]["notified_at"] is None


def test_dry_run_no_envia_ni_necesita_credenciales(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    cfg.supabase_url = cfg.supabase_service_key = None
    _seed(cfg.db_path)
    fake = Fake()
    res = _run(monkeypatch, cfg, fake, "--dry-run")
    assert res.exit_code == 0, res.output
    assert "[dry-run]" in res.output and "descartado: 1, ok: 2" in res.output
    assert fake.rows == {} and fake.posts == 0


def test_sin_credenciales_falla(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    cfg.supabase_service_key = None
    _seed(cfg.db_path)
    res = _run(monkeypatch, cfg, Fake())
    assert res.exit_code == 1 and "SUPABASE_SERVICE_KEY" in res.output


def test_reejecutar_no_duplica_ni_borra_avisos(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    _seed(cfg.db_path)
    fake = Fake()
    assert _run(monkeypatch, cfg, fake).exit_code == 0
    antes = copy.deepcopy(fake.rows)
    assert _run(monkeypatch, cfg, fake).exit_code == 0
    assert fake.rows == antes and len(fake.rows) == 3


def test_no_pisa_avisos_existentes_con_null(tmp_path, monkeypatch):
    """Las filas ya subidas con `pisos sync` (avisos a NULL) se rellenan; los avisos de Supabase se conservan."""
    cfg = _cfg(tmp_path)
    _seed(cfg.db_path)
    # A1: en Supabase ya avisada (más reciente) pero en SQLite sin aviso; A3: sin aviso en Supabase
    fake = Fake(
        [
            {
                "source": "pisoscom",
                "source_id": "A1",
                "first_seen": "2025-12-01T00:00:00+00:00",
                "last_seen": "2099-01-01T00:00:00+00:00",
                "notified_at": "2026-06-01T00:00:00+00:00",
                "last_notified_price": 55000,
            },
            {
                "source": "pisoscom",
                "source_id": "A3",
                "first_seen": "2026-02-01T00:00:00+00:00",
                "last_seen": "2026-02-01T00:00:00+00:00",
                "notified_at": None,
                "last_notified_price": None,
            },
        ]
    )
    assert _run(monkeypatch, cfg, fake).exit_code == 0
    a1, a3 = fake.rows[("pisoscom", "A1")], fake.rows[("pisoscom", "A3")]
    assert a1["notified_at"] == "2026-06-01T00:00:00+00:00" and a1["last_notified_price"] == 55000
    assert a1["first_seen"] == "2025-12-01T00:00:00+00:00"
    assert a1["last_seen"] == "2099-01-01T00:00:00+00:00"
    assert a3["notified_at"] and a3["last_notified_price"] == 60000
    assert a3["first_seen"].startswith("2026-01-01")


def test_tras_migrar_no_se_notifica_lo_ya_avisado(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    _seed(cfg.db_path)
    fake = Fake()
    assert _run(monkeypatch, cfg, fake).exit_code == 0
    sb = SupabaseStorage(URL, KEY, client=httpx.Client(transport=httpx.MockTransport(fake)))
    prev = sb.get("pisoscom", "A3")
    assert prev is not None and prev.notified_at
    assert not SupabaseStorage.should_notify(prev, _lst("A3"), 0.05)
    assert sb.get("pisoscom", "A2").status == "descartado"


def test_error_http_sin_claves(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    _seed(cfg.db_path)
    res = _run(monkeypatch, cfg, lambda r: httpx.Response(401, text="no"))
    assert res.exit_code == 1
    assert "HTTP 401" in res.output and KEY not in res.output


def test_error_de_red_en_español(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    _seed(cfg.db_path)

    def boom(req):
        raise httpx.ConnectError(f"fallo {KEY}")

    res = _run(monkeypatch, cfg, boom)
    assert res.exit_code == 1
    assert "Error de red" in res.output and KEY not in res.output


def test_normaliza_geografia_y_avisa_si_falta_csv(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    st = Storage(cfg.db_path)
    st.record(_lst("B1", municipio="LA ADRADA", provincia="Ávila"), "ok")
    st.close()
    fake = Fake()
    res = _run(monkeypatch, cfg, fake)
    assert "no existe" in res.output and fake.rows[("pisoscom", "B1")]["provincia"] == "Ávila"
    (tmp_path / "municipios.csv").write_text(
        'ine_code,nombre,provincia,poblacion,es_capital\n05002,"Adrada, La",05,2847,0\n',
        encoding="utf-8",
    )
    assert _run(monkeypatch, cfg, fake).exit_code == 0
    fila = fake.rows[("pisoscom", "B1")]
    assert (fila["provincia"], fila["municipio"]) == ("05", "La Adrada")


def test_fila_sin_data_se_migra_con_columnas(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    Storage(cfg.db_path).close()
    db = sqlite3.connect(cfg.db_path)
    db.execute(
        "INSERT INTO listings (source, source_id, url, status, reason, first_seen, last_seen, data)"
        " VALUES ('pisoscom','Z1','u','descartado','x','2026-01-01T00:00:00+00:00',"
        "'2026-01-02T00:00:00+00:00','{corrupto')"
    )
    db.commit()
    db.close()
    fake = Fake()
    res = _run(monkeypatch, cfg, fake)
    assert res.exit_code == 0 and "sin datos completos" in res.output
    assert fake.rows[("pisoscom", "Z1")]["status"] == "descartado"


def test_lotes_con_claves_uniformes(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    st = Storage(cfg.db_path)
    for i in range(5):
        st.record(_lst(f"L{i}"), "ok" if i % 2 else "descartado", "x")
    st.close()
    monkeypatch.setattr("pisos_baratos.migrate.BATCH_SIZE", 2)
    fake = Fake()
    assert _run(monkeypatch, cfg, fake).exit_code == 0
    assert len(fake.rows) == 5
