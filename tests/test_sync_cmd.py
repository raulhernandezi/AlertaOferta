import json

import httpx
from typer.testing import CliRunner

from pisos_baratos import cli
from pisos_baratos.config import Config
from pisos_baratos.models import Listing
from pisos_baratos.storage import Storage

runner = CliRunner()


def _lst(i="A1", **kw) -> Listing:
    return Listing(source="pisoscom", source_id=i, url="https://x/" + i, price=60000, **kw)


def _seed(path):
    st = Storage(path)
    st.record(_lst("A1", m2=80, municipio="Toledo"), "ok")
    st.record(_lst("A2"), "descartado", "caro")
    st.record(_lst("A3", tags=["ventaflash"]), "ok")
    st.close()


def _cfg(tmp_path, creds=True) -> Config:
    cfg = Config()
    cfg.db_path = tmp_path / "t.db"
    if creds:
        cfg.supabase_url = "https://abc.supabase.co"
        cfg.supabase_service_key = "SECRET-KEY"
    return cfg


def test_from_dict_ignora_desconocidas_y_defaults():
    lst = Listing.from_dict({"source": "s", "source_id": "1", "url": "u", "nueva": 1})
    assert lst.price is None and lst.tags == []


def test_all_ok_y_reconstruccion():
    st = Storage(":memory:")
    original = _lst("A1", m2=80, tags=["t"], auction_fields={"origen": "judicial"})
    st.record(original, "ok")
    st.record(_lst("A2"), "descartado", "x")
    rows = st.all_ok()
    assert [r["source_id"] for r in rows] == ["A1"]
    assert rows[0]["first_seen"] and rows[0]["last_seen"]
    assert Storage.listing_from_row(rows[0]) == original


def test_sync_envia_solo_ok(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    _seed(cfg.db_path)
    reqs: list[httpx.Request] = []

    def handler(req):
        reqs.append(req)
        return httpx.Response(201)

    monkeypatch.setattr(cli, "load_config", lambda: cfg)
    monkeypatch.setattr(cli, "_http_client", httpx.Client(transport=httpx.MockTransport(handler)))
    res = runner.invoke(cli.app, ["sync"])
    assert res.exit_code == 0, res.output
    assert "2 anuncios sincronizados" in res.output
    body = json.loads(reqs[0].content)
    assert sorted(r["source_id"] for r in body) == ["A1", "A3"]
    assert all(r["first_seen"] and r["last_seen"] for r in body)
    assert "SECRET-KEY" not in res.output
    # idempotente: segunda ejecución envía lo mismo (el upsert evita duplicados)
    assert runner.invoke(cli.app, ["sync"]).exit_code == 0
    assert len(reqs) == 2


def test_sync_sin_credenciales(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path, creds=False)
    monkeypatch.setattr(cli, "load_config", lambda: cfg)
    res = runner.invoke(cli.app, ["sync"])
    assert res.exit_code != 0
    assert "SUPABASE_URL" in res.output and "SUPABASE_SERVICE_KEY" in res.output


def test_sync_dry_run_sin_credenciales(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path, creds=False)
    _seed(cfg.db_path)
    monkeypatch.setattr(cli, "load_config", lambda: cfg)
    res = runner.invoke(cli.app, ["sync", "--dry-run"])
    assert res.exit_code == 0
    assert "2 anuncios" in res.output


def test_sync_error_http_sin_claves(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    _seed(cfg.db_path)
    client = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(401, text="no")))
    monkeypatch.setattr(cli, "load_config", lambda: cfg)
    monkeypatch.setattr(cli, "_http_client", client)
    res = runner.invoke(cli.app, ["sync"])
    assert res.exit_code == 1
    assert "HTTP 401" in res.output and "SECRET-KEY" not in res.output


def test_sync_normaliza_filas_antiguas(tmp_path, monkeypatch):
    """Filas guardadas con provincia en texto o vacía se suben con el código INE."""
    cfg = _cfg(tmp_path)
    cfg.data_dir = tmp_path
    (tmp_path / "municipios.csv").write_text(
        'ine_code,nombre,provincia,poblacion,es_capital\n05002,"Adrada, La",05,2847,0\n',
        encoding="utf-8",
    )
    st = Storage(cfg.db_path)
    st.record(_lst("B1", municipio="LA ADRADA", provincia="Ávila"), "ok")
    st.close()
    bodies: list[list[dict]] = []

    def handler(req):
        bodies.append(json.loads(req.content))
        return httpx.Response(201)

    monkeypatch.setattr(cli, "load_config", lambda: cfg)
    monkeypatch.setattr(cli, "_http_client", httpx.Client(transport=httpx.MockTransport(handler)))
    assert runner.invoke(cli.app, ["sync"]).exit_code == 0
    fila = bodies[0][0]
    assert (fila["provincia"], fila["municipio"]) == ("05", "La Adrada")


def _sync_con_csv(tmp_path, monkeypatch, contenido):
    cfg = _cfg(tmp_path)
    cfg.data_dir = tmp_path
    if contenido is not None:
        (tmp_path / "municipios.csv").write_text(contenido, encoding="utf-8")
    st = Storage(cfg.db_path)
    st.record(_lst("C1", municipio="LA ADRADA", provincia="Ávila"), "ok")
    st.close()
    bodies: list[list[dict]] = []

    def handler(req):
        bodies.append(json.loads(req.content))
        return httpx.Response(201)

    monkeypatch.setattr(cli, "load_config", lambda: cfg)
    monkeypatch.setattr(cli, "_http_client", httpx.Client(transport=httpx.MockTransport(handler)))
    return CliRunner(), bodies


def test_sync_avisa_si_falta_municipios_csv_y_sigue(tmp_path, monkeypatch):
    r, bodies = _sync_con_csv(tmp_path, monkeypatch, None)
    res = r.invoke(cli.app, ["sync"])
    assert res.exit_code == 0
    assert "no existe" in res.output and "sin normalizar" in res.output
    assert bodies[0][0]["provincia"] == "Ávila"


def test_sync_avisa_si_municipios_csv_corrupto_y_sigue(tmp_path, monkeypatch):
    r, bodies = _sync_con_csv(tmp_path, monkeypatch, "columna,rara\n1,2\n")
    res = r.invoke(cli.app, ["sync"])
    assert res.exit_code == 0
    assert "corrupto" in res.output
    assert len(bodies) == 1
