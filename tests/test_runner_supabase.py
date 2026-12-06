"""El runner y la CLI contra SupabaseStorage (FakeSupabase sobre httpx.MockTransport)."""

import fcntl

import httpx
import pytest
from typer.testing import CliRunner

from pisos_baratos import cli, runner
from pisos_baratos.config import Config
from pisos_baratos.models import Listing
from tests.test_supabase_storage import KEY, URL, FakeSupabase, row, storage

cli_runner = CliRunner()


def _lst(i: str, price=60000) -> Listing:
    return Listing(
        source="fake",
        source_id=i,
        url="https://x/" + i,
        title="Piso",
        price=price,
        municipio="Toledo",
        m2=90,
    )


def make_source(listings, name="fake"):
    class FakeSource:
        def fetch(self, ctx):
            yield from listings

        def enrich(self, ctx, stub):
            return [stub]

    FakeSource.name = name
    return FakeSource


@pytest.fixture(autouse=True)
def _sin_esperas(monkeypatch):
    monkeypatch.setattr(runner, "FLUSH_RETRY_DELAYS", (0.0, 0.0))


@pytest.fixture
def fuentes(monkeypatch):
    def _set(*classes):
        monkeypatch.setattr(runner, "REGISTRY", {c.name: c for c in classes})
        cfg = Config()
        for name in ("boe", "pisoscom", "solvia"):
            getattr(cfg.fuentes, name).activa = False
        return cfg

    return _set


class Flaky(FakeSupabase):
    """FakeSupabase que responde 503 a las escrituras mientras `down` sea True."""

    down = False

    def __call__(self, req):
        if self.down and req.method != "GET":
            return httpx.Response(503, text="caído")
        return super().__call__(req)


def test_run_guarda_y_avisa_una_vez(fuentes):
    cfg = fuentes(make_source([_lst("A1"), _lst("A2")]))
    fake = FakeSupabase()
    sent = []
    stats = runner.run(cfg, storage(fake), lambda h, p: sent.append(h), only=["fake"])
    assert stats.notificados == 2 and len(sent) == 2 and not stats.errores
    assert fake.stored("fake", "A1")["notified_at"]
    # segunda pasada con el estado ya en Supabase: nada nuevo
    sent.clear()
    runner.run(cfg, storage(fake), lambda h, p: sent.append(h), only=["fake"])
    assert sent == []


def test_dry_run_no_escribe(fuentes):
    cfg = fuentes(make_source([_lst("A1")]))
    fake = FakeSupabase()
    st = storage(fake)
    stats = runner.run(cfg, st, None, only=["fake"], dry_run=True)
    st.close()
    assert len(stats.aceptados) == 1
    assert {r.method for r in fake.requests} == {"GET"}
    assert fake.rows == {}


def test_aviso_se_persiste_aunque_supabase_caiga_despues(fuentes):
    cfg = fuentes(make_source([_lst("A1"), _lst("A2")]))
    fake = Flaky()
    st = storage(fake)
    sent = []

    def send(html, photo):
        sent.append(html)
        fake.down = len(sent) >= 2  # cae justo al enviar el segundo aviso

    stats = runner.run(cfg, st, send, only=["fake"])
    assert stats.notificados == 2
    assert fake.stored("fake", "A1")["notified_at"]  # subido justo tras avisar
    assert "supabase" in stats.errores  # se informa del fallo (la CLI sale con 1)
    assert "avisarse de nuevo" in stats.errores["supabase"]
    # lo pendiente se conserva en memoria y se sube al recuperarse
    fake.down = False
    st.commit()
    assert fake.stored("fake", "A2")["notified_at"]


def test_fallo_de_supabase_no_aborta_otras_fuentes(fuentes):
    cfg = fuentes(make_source([_lst("A1")], "fake"), make_source([_lst("B1")], "otra"))
    fake = Flaky()
    fake.down = True
    sent = []
    stats = runner.run(cfg, storage(fake), lambda h, p: sent.append(h), only=["fake", "otra"])
    assert stats.notificados == 2 and len(sent) == 3  # 2 avisos + resumen de errores
    assert "supabase" in stats.errores


def test_reintento_recupera(fuentes):
    cfg = fuentes(make_source([_lst("A1")]))
    fake = Flaky()
    st = storage(fake)
    intentos = {"n": 0}
    orig = st.commit

    def commit():
        intentos["n"] += 1
        if intentos["n"] < 3:
            raise RuntimeError("red")
        orig()

    st.commit = commit
    stats = runner.run(cfg, st, lambda h, p: None, only=["fake"])
    assert not stats.errores
    assert fake.stored("fake", "A1")["notified_at"]


# --- CLI ---------------------------------------------------------------------------------


def _cfg(tmp_path, creds=True) -> Config:
    cfg = Config()
    cfg.data_dir = tmp_path
    if creds:
        cfg.supabase_url, cfg.supabase_service_key = URL, KEY
    return cfg


def test_cli_sin_credenciales(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "load_config", lambda: _cfg(tmp_path, creds=False))
    for args in (["run", "--dry-run"], ["run"], ["list"]):
        r = cli_runner.invoke(cli.app, args)
        assert r.exit_code == 1
        assert "SUPABASE_URL" in r.output


def test_cli_list_con_dicts(tmp_path, monkeypatch):
    fut = "2099-01-01T00:00:00+00:00"
    fake = FakeSupabase(
        [
            row(
                "pisoscom",
                "A1",
                60000.0,
                notified_at="2026-12-01T10:00:00+00:00",
                url="https://x/1",
                municipio="Toledo",
                first_seen=fut,
            ),
            row(
                "pisoscom",
                "A2",
                70000.0,
                status="descartado",
                reason="caro",
                url="https://x/2",
                municipio=None,
                first_seen=fut,
            ),
        ]
    )
    monkeypatch.setattr(cli, "load_config", lambda: _cfg(tmp_path))
    monkeypatch.setattr(cli, "_http_client", httpx.Client(transport=httpx.MockTransport(fake)))
    r = cli_runner.invoke(cli.app, ["list", "--days", "7"])
    assert r.exit_code == 0, r.output
    assert "Toledo" in r.output and "1 registros" in r.output and "caro" not in r.output
    r = cli_runner.invoke(cli.app, ["list", "--all"])
    assert "2 registros" in r.output and "caro" in r.output


def test_cli_run_sale_con_1_si_falla_supabase(tmp_path, monkeypatch, fuentes):
    cfg = _cfg(tmp_path)
    fuentes(make_source([_lst("A1")]))
    cfg.fuentes.pisoscom.activa = False
    fake = Flaky()
    fake.down = True
    monkeypatch.setattr(cli, "load_config", lambda: cfg)
    monkeypatch.setattr(cli, "_http_client", httpx.Client(transport=httpx.MockTransport(fake)))

    def fake_run(cfg, st, **kw):
        st.record(_lst("Z"), "ok")  # pendiente que no se podrá subir al cerrar
        return runner.RunStats()

    monkeypatch.setattr(cli, "run_once", fake_run)
    r = cli_runner.invoke(cli.app, ["run"])
    assert r.exit_code == 1
    assert "Supabase" in r.output


def test_cli_run_bloqueo_concurrente(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    monkeypatch.setattr(cli, "load_config", lambda: cfg)
    with open(tmp_path / ".run.lock", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        r = cli_runner.invoke(cli.app, ["run"])
    assert r.exit_code == 1 and "otro `pisos run`" in r.output


def test_cli_run_sin_credenciales_libera_el_lock(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "load_config", lambda: _cfg(tmp_path, creds=False))
    r = cli_runner.invoke(cli.app, ["run"])
    assert r.exit_code == 1
    with open(tmp_path / ".run.lock", "w") as f:  # si el lock siguiera tomado, fallaría
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)


def test_dry_run_con_cache_tampoco_escribe(fuentes):
    cfg = fuentes(make_source([_lst("A1"), _lst("A2", price=500000)]))
    fake = FakeSupabase()
    st = storage(fake)
    stats = runner.run(cfg, st, None, only=["fake"], dry_run=True, cache=True)
    st.close()
    assert len(stats.aceptados) == 1 and stats.descartados
    assert {r.method for r in fake.requests} == {"GET"}
    assert fake.rows == {}


def test_error_de_supabase_llega_al_resumen_de_telegram(fuentes):
    cfg = fuentes(make_source([_lst("A1")]))
    fake = Flaky()
    fake.down = True
    sent = []
    stats = runner.run(cfg, storage(fake), lambda h, p: sent.append(h), only=["fake"])
    assert "supabase" in stats.errores
    assert "supabase" in sent[-1].lower() and "avisarse de nuevo" in sent[-1]


def test_flush_de_aviso_fallido_se_recupera_en_la_misma_fuente(fuentes, monkeypatch):
    cfg = fuentes(make_source([_lst("A1")]))
    fake = Flaky()
    st = storage(fake)

    def send(html, photo):
        fake.down = True  # el flush justo tras avisar falla

    orig_flush = runner._flush

    def flush(storage_, label, stats=None, retry=True):
        if retry:
            fake.down = False  # al acabar la fuente Supabase ya responde
        return orig_flush(storage_, label, stats, retry)

    monkeypatch.setattr(runner, "_flush", flush)
    stats = runner.run(cfg, st, send, only=["fake"])
    assert not stats.errores
    assert fake.stored("fake", "A1")["notified_at"]


# --- reevaluar (AO-32)

SUBASTA = "PROPIEDAD EN PROCESO DE SUBASTA judicial. Accede a la web."
FICHA_WARN = "ficha sin descripción: ocupación no verificada"


def _fila(source_id, status, texto, price=60000.0, warn=False, **kw):
    return row(
        "pisoscom",
        source_id,
        price,
        status=status,
        url="https://x/" + source_id,
        title="Piso en venta",
        municipio="Talavera de la Reina",
        ine_code="45165",
        m2=90.0,
        description=texto,
        is_auction=False,
        warnings=[FICHA_WARN] if warn else [],
        **kw,
    )


def test_reevaluar_reclasifica_sin_reenviar_avisos_ya_enviados():
    avisado = "2026-12-01T10:00:00+00:00"
    fake = FakeSupabase(
        [
            _fila("OK_AVISADO", "ok", SUBASTA, notified_at=avisado, last_notified_price=60000.0),
            _fila("OK_SIN_AVISO", "ok", SUBASTA),
            _fila("DESCARTADO", "descartado", SUBASTA, price=100000.0, reason="precio"),
            _fila("NORMAL", "ok", "Piso normal reformado"),
            _fila("DESC_OCUP", "descartado", SUBASTA, price=100000.0, reason="ocupado («…»)"),
            _fila("DESC_RECORTE", "descartado", SUBASTA + "...", price=100000.0, reason="precio"),
            _fila("OCUPADO", "ok", SUBASTA + " Está okupado.", notified_at=avisado),
        ]
    )
    cfg = Config()
    sent = []
    stats = runner.reevaluar(cfg, storage(fake), lambda h, p: sent.append(h))
    assert stats.vistos == 6  # el NORMAL no se toca
    assert stats.notificados == 1 and len(sent) == 1
    assert sent[0].startswith("#subasta #judicial") and "100.000 €" in sent[0]
    s = fake.stored
    assert s("pisoscom", "OK_AVISADO")["is_auction"] is True
    assert s("pisoscom", "OK_AVISADO")["notified_at"] == avisado  # intacto
    assert s("pisoscom", "OK_SIN_AVISO")["notified_at"] is None  # no se avisa en silencio
    assert s("pisoscom", "DESCARTADO")["status"] == "ok"
    assert s("pisoscom", "DESCARTADO")["notified_at"]
    assert "sin descargar la ficha" in " ".join(s("pisoscom", "DESCARTADO")["warnings"])
    assert s("pisoscom", "OCUPADO")["status"] == "descartado"
    assert s("pisoscom", "OCUPADO")["notified_at"] == avisado
    assert s("pisoscom", "NORMAL")["is_auction"] is False
    # descartados por ocupación o con solo el recorte del listado: ok, pero sin avisar y marcados
    for sid in ("DESC_OCUP", "DESC_RECORTE"):
        assert s("pisoscom", sid)["status"] == "ok" and s("pisoscom", sid)["notified_at"] is None
    marcadas = [x for x in stats.reclasificados if "SIN AVISAR" in x]
    assert len(marcadas) == 2 and len(stats.reclasificados) == 6

    # segunda pasada: ya son subasta, no hay nada que re-evaluar ni avisar
    sent.clear()
    stats = runner.reevaluar(cfg, storage(fake), lambda h, p: sent.append(h))
    assert stats.vistos == 0 and sent == []


def test_reevaluar_quita_el_warning_antiguo_de_intermediario():
    fila = _fila("I", "ok", SUBASTA)
    fila["warnings"] = ["anuncio de subasta vía intermediario: el precio es orientativo"]
    fake = FakeSupabase([fila])
    runner.reevaluar(Config(), storage(fake), None)
    w = fake.stored("pisoscom", "I")["warnings"]
    assert not any("intermediario" in x for x in w) and any("subasta detectada" in x for x in w)


def test_reevaluar_conserva_warnings_previos():
    fake = FakeSupabase([_fila("A", "ok", SUBASTA, warn=True)])
    runner.reevaluar(Config(), storage(fake), None)
    w = fake.stored("pisoscom", "A")["warnings"]
    assert FICHA_WARN in w
    assert any("subasta detectada" in x for x in w)


def test_reevaluar_dry_run_no_escribe_ni_envia():
    fake = FakeSupabase([_fila("D", "descartado", SUBASTA, price=100000.0, reason="precio")])
    sent = []
    st = storage(fake)
    stats = runner.reevaluar(Config(), st, lambda h, p: sent.append(h), dry_run=True)
    st.close()
    assert sent == [] and len(stats.aceptados) == 1 and stats.reclasificados
    assert {r.method for r in fake.requests} == {"GET"}
    assert fake.stored("pisoscom", "D")["status"] == "descartado"


def test_cli_reevaluar_dry_run(tmp_path, monkeypatch):
    fake = FakeSupabase([_fila("D", "descartado", SUBASTA, price=100000.0, reason="precio")])
    cfg = _cfg(tmp_path)
    cfg.data_dir = Config().data_dir  # municipios.csv y precios reales del repo
    monkeypatch.setattr(cli, "load_config", lambda: cfg)
    monkeypatch.setattr(cli, "_http_client", httpx.Client(transport=httpx.MockTransport(fake)))
    r = cli_runner.invoke(cli.app, ["run", "--reevaluar", "--dry-run"])
    assert r.exit_code == 0, r.output
    assert "descartado → ok" in r.output and "#subasta" in r.output
    assert "Re-evaluados: 1" in r.output and "se avisaría de 1" in r.output
