"""T46: doctor, the read-only diagnosis (CL-04; U359-U380)."""

import json
import re
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from limet2 import config, doctor, home as home_mod, registry

REPO = Path(__file__).resolve().parents[2]
PLUGIN = REPO / "plugins" / "limet2-copilot"
SECRET = "S3cr3t-pw-9911"


# --- helpers ------------------------------------------------------------------------------


class _Qdrant(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b'{"version":"1.20.4"}' if self.path == "/" else b"ok"
        self.send_response(200)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture
def qdrant_server():
    server = HTTPServer(("127.0.0.1", 0), _Qdrant)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def fake_http(up=True, version="0.40.23", models=("embeddinggemma:latest",), dim=768, embed_ok=True):
    def http(method, url, body, timeout):
        if not up:
            return None
        if url.endswith("/api/version"):
            return 200, json.dumps({"version": version}).encode()
        if url.endswith("/api/tags"):
            return 200, json.dumps({"models": [{"name": m} for m in models]}).encode()
        if url.endswith("/api/embed"):
            return (200, json.dumps({"embeddings": [[0.1] * dim]}).encode()) if embed_ok else (500, b"{}")
        return None

    return http


def fake_run(uv="uv 0.9.1", graphify=doctor.GRAPHIFY_VERSION, copilot="Installed plugins:\n  • limet2-copilot@limet2-marketplace (v0.1.0)\n"):
    def run(argv, timeout):
        if argv[0] == "uv":
            return (0, uv) if uv else (127, "command not found: uv")
        if argv[0] == "copilot":
            return (0, copilot) if copilot is not None else (127, "command not found: copilot")
        if "graphifyy" in argv[-1]:
            return (0, graphify + "\n") if graphify else (1, "no such package")
        raise AssertionError(argv)

    return run


@pytest.fixture
def env(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    plugin = tmp_path / "plugin"
    plugin.mkdir()
    (plugin / "uv.lock").write_text("lock-v1", encoding="utf-8")
    paths = home_mod.paths(home)
    python = doctor.venv_python(paths)
    python.parent.mkdir(parents=True)
    python.write_text("", encoding="utf-8")
    doctor.venv_graphify_mcp(paths).write_text("", encoding="utf-8")
    import hashlib

    marker = {"uv_lock_sha256": hashlib.sha256(b"lock-v1").hexdigest(), "python": "3.12.1"}
    paths.venv_marker.write_text(json.dumps(marker), encoding="utf-8")
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    return {"home": home, "plugin": plugin, "cwd": cwd, "tmp": tmp_path}


REAL_CONTEXT = doctor.Context


def make_ctx(env, **over):
    base = dict(
        home=env["home"], plugin_dir=env["plugin"], cwd=env["cwd"], environ={},
        run=fake_run(), http=fake_http(), which=lambda name: None, tcp_open=lambda port: False,
    )  # fmt: skip
    base.update(over)
    return REAL_CONTEXT(**base)


def _ctx_factory(env, args, **over):
    return make_ctx(env, project=args[4], **over)


def set_qdrant(home, url, managed="no"):
    (home / "config.yaml").write_text(f"infra:\n  qdrant:\n    managed: {managed}\n    url: {url}\n", encoding="utf-8")


def by_id(checks, check_id):
    [found] = [c for c in checks if c.id == check_id]
    return found


def add_project(env, **extra):
    root = env["tmp"] / "proj"
    root.mkdir(exist_ok=True)
    return registry.add(env["home"], {"name": "demo", "root": str(root), **extra})


# --- single checks ------------------------------------------------------------------------


def test_u359_uv_ok_assente_e_troppo_vecchio(env):
    assert doctor.check_uv(make_ctx(env)).status == "ok"
    absent = doctor.check_uv(make_ctx(env, run=fake_run(uv="")))
    assert (absent.status, absent.remedy) == ("error", "install uv: https://docs.astral.sh/uv/")
    old = doctor.check_uv(make_ctx(env, run=fake_run(uv="uv 0.8.22")))
    assert old.status == "error" and "0.9" in old.cause and old.command == "uv self update"


def test_u360_cartella_dati_mancante_dice_come_rimediare(env):
    assert doctor.check_data_dir(make_ctx(env)).status == "ok"
    missing = doctor.check_data_dir(make_ctx(env, home=env["tmp"] / "nope"))
    assert missing.status == "error"
    assert "setup.py" in missing.command and str(env["plugin"]) in missing.command


def test_u361_venv_assente_allineato_e_non_allineato(env):
    assert doctor.check_venv(make_ctx(env)).status == "ok"
    (env["plugin"] / "uv.lock").write_text("lock-v2", encoding="utf-8")
    stale = doctor.check_venv(make_ctx(env))
    assert stale.status == "warn" and "uv.lock" in stale.cause
    absent = doctor.check_venv(make_ctx(env, home=env["tmp"] / "nope"))
    assert absent.status == "error" and "setup.py" in absent.command


def test_u362_configurazione_non_valida_nomina_la_chiave(env):
    assert doctor.check_config(make_ctx(env)).status == "ok"
    (env["home"] / "config.yaml").write_text("infra:\n  qdrant:\n    port: abc\n", encoding="utf-8")
    bad = doctor.check_config(make_ctx(env))
    assert bad.status == "error" and "infra.qdrant.port" in bad.cause


def test_u363_qdrant_esterno_raggiungibile_e_non(env, qdrant_server):
    set_qdrant(env["home"], qdrant_server)
    ctx = make_ctx(env)
    ok = doctor.check_qdrant(ctx, config.load(env["home"]).values)
    assert ok.status == "ok" and "1.20.4" in ok.cause
    set_qdrant(env["home"], f"http://127.0.0.1:{_free_port()}")
    down = doctor.check_qdrant(ctx, config.load(env["home"]).values)
    assert down.status == "error" and "infra.qdrant.url" in down.remedy


def test_u364_qdrant_fermo_e_porta_occupata_da_estraneo(env):
    port = _free_port()
    set_qdrant(env["home"], f"http://127.0.0.1:{port}", managed="yes")
    values = config.load(env["home"]).values
    stopped = doctor.check_qdrant(make_ctx(env), values)
    assert stopped.status == "warn" and "starts by itself" in stopped.remedy
    with socket.socket() as holder:
        holder.bind(("127.0.0.1", port))
        holder.listen()
        foreign = doctor.check_qdrant(make_ctx(env), values)
    assert foreign.status == "error" and str(port) in foreign.cause


def test_u365_ollama_spento_da_errore_con_causa_e_rimedio(env):
    down = doctor.check_ollama(make_ctx(env, http=fake_http(up=False)), None)
    assert down.status == "error"
    assert "11434" in down.cause and "ollama serve" in down.remedy and down.command == "ollama serve"


@pytest.mark.parametrize(
    "kwargs, expected",
    [
        ({"version": "0.10.0"}, "required"),
        ({"models": ("llama3:latest",)}, "not installed"),
        ({"dim": 512}, "512 dimensions"),
        ({"embed_ok": False}, "test embedding"),
    ],
)
def test_u366_ollama_versione_modello_dimensione_e_prova(env, kwargs, expected):
    result = doctor.check_ollama(make_ctx(env, http=fake_http(**kwargs)), None)
    assert result.status == "error" and expected in result.cause


def test_u367_ollama_ok_e_localhost_diventa_127(env):
    seen = []
    inner = fake_http()

    def http(method, url, body, timeout):
        seen.append(url)
        return inner(method, url, body, timeout)

    config_values = {"infra.ollama.url": "http://localhost:11434"}
    result = doctor.check_ollama(make_ctx(env, http=http), config_values)
    assert result.status == "ok" and "768" in result.cause
    assert all(u.startswith("http://127.0.0.1:11434") for u in seen)


def test_u368_graphify_versione_fissata(env):
    assert doctor.check_graphify(make_ctx(env)).status == "ok"
    wrong = doctor.check_graphify(make_ctx(env, run=fake_run(graphify="0.9.31")))
    assert wrong.status == "error" and "0.9.31" in wrong.cause and "--repair" in wrong.command
    missing = doctor.check_graphify(make_ctx(env, run=fake_run(graphify="")))
    assert missing.status == "error" and "missing" in missing.cause
    doctor.venv_graphify_mcp(home_mod.paths(env["home"])).unlink()
    assert doctor.check_graphify(make_ctx(env)).status == "error"


def test_u369_plugin_installato_disabilitato_assente_e_senza_copilot(env):
    assert doctor.check_plugin(make_ctx(env)).status == "ok"
    disabled = doctor.check_plugin(make_ctx(env, run=fake_run(copilot="  • limet2-copilot@m (v0.1.0) [disabled]\n")))
    assert disabled.status == "warn" and "enable" in disabled.command
    absent = doctor.check_plugin(make_ctx(env, run=fake_run(copilot="Installed plugins:\n  • other (v1)\n")))
    assert absent.status == "warn" and "install" in absent.command
    nocli = doctor.check_plugin(make_ctx(env, run=fake_run(copilot=None)))
    assert nocli.status == "warn" and "not found" in nocli.cause


# --- database -----------------------------------------------------------------------------


class _Conn:
    def __init__(self):
        self.executed, self.readonly, self.closed = [], None, False

    def set_session(self, readonly):
        self.readonly = readonly

    def cursor(self):
        return self

    def execute(self, sql):
        self.executed.append(sql)

    def close(self):
        self.closed = True


DB = {"db": {"enabled": True, "database": "app", "user": "ro", "host": "127.0.0.1", "port": 5432}}


def test_u370_db_non_abilitato_e_info(env):
    slug = add_project(env)
    entry = registry.load(env["home"])[slug]
    assert doctor.check_db(make_ctx(env), slug, entry).status == "info"


def test_u371_db_senza_password_e_errore(env, monkeypatch):
    monkeypatch.delenv(config.env_name("db.demo.password"), raising=False)
    slug = add_project(env, **DB)
    entry = registry.load(env["home"])[slug]
    result = doctor.check_db(make_ctx(env), slug, entry)
    assert result.status == "error" and "password" in result.cause


def test_u372_db_connessione_riuscita_e_solo_lettura(env, monkeypatch):
    monkeypatch.setenv(config.env_name("db.demo.password"), SECRET)
    slug = add_project(env, **DB)
    entry = registry.load(env["home"])[slug]
    conn, params = _Conn(), {}

    def connect(**kw):
        params.update(kw)
        return conn

    result = doctor.check_db(make_ctx(env, connect=connect), slug, entry)
    assert result.status == "ok"
    assert conn.readonly is True and conn.executed == ["SELECT 1"] and conn.closed
    assert params["password"] == SECRET and params["connect_timeout"] <= 10


def test_u373_db_errore_non_mostra_mai_la_password(env, monkeypatch):
    monkeypatch.setenv(config.env_name("db.demo.password"), SECRET)
    slug = add_project(env, **DB)
    entry = registry.load(env["home"])[slug]

    def connect(**kw):
        raise RuntimeError(f"FATAL password {kw['password']} rejected")

    result = doctor.check_db(make_ctx(env, connect=connect), slug, entry)
    assert result.status == "error" and "RuntimeError" in result.cause
    assert SECRET not in json.dumps(result.__dict__)


# --- search -------------------------------------------------------------------------------


class _Client:
    def __init__(self, exists=True, count=3, hits=None):
        self.exists, self._count, self.hits = exists, count, hits if hits is not None else []

    def collection_exists(self, name):
        return self.exists

    def count(self, name):
        return self._count

    def search(self, name, vector, limit):
        assert limit == 1
        return self.hits


class _Embedder:
    def embed_texts(self, texts, kind):
        assert kind == "query"
        return [[0.1, 0.2]]


def _search(env, client):
    return doctor.check_search(make_ctx(env, make_client=lambda url: client, make_embedder=lambda cfg: _Embedder()), None, "demo")


def test_u374_ricerca_di_controllo_mostra_il_primo_risultato(env):
    hit = {"score": 0.8123, "payload": {"source": "docs/a.md"}}
    result = _search(env, _Client(hits=[hit]))
    assert result.status == "ok" and "docs/a.md" in result.cause and "0.812" in result.cause


def test_u375_indice_assente_o_vuoto_e_warn_con_comando(env):
    missing = _search(env, _Client(exists=False))
    empty = _search(env, _Client(count=0))
    nothing = _search(env, _Client(hits=[]))
    for result in (missing, empty, nothing):
        assert result.status == "warn" and "ingest demo" in result.remedy


def test_u376_ricerca_non_parte_se_qdrant_o_ollama_non_sono_sani(env, qdrant_server):
    set_qdrant(env["home"], qdrant_server)
    add_project(env)
    checks = doctor.run_checks(make_ctx(env, http=fake_http(up=False), project="demo"))
    assert by_id(checks, "search").status == "info"
    assert by_id(checks, "ollama").status == "error"


# --- foreign installations ----------------------------------------------------------------


def test_u377_installazioni_estranee_solo_info_e_valori_non_mostrati(env):
    (env["cwd"] / ".env").write_text("X=1\n", encoding="utf-8")
    ctx = make_ctx(
        env,
        environ={"QDRANT_URL": "http://user:tok3n@evil:1/", "OLLAMA_URL": "http://x", "EMBEDDING_MODEL": "m", "PROJECT": "p"},
        which=lambda name: "/usr/bin/graphify" if name == "graphify" else None,
        tcp_open=lambda port: port == 6333,
    )
    found = doctor.foreign_checks(ctx, None, None)
    ids = {c.id for c in found}
    assert ids == {
        "foreign-graphify", "foreign-qdrant", "foreign-dotenv", "foreign-env-qdrant_url", "foreign-env-ollama_url",
        "foreign-env-embedding_model", "foreign-env-project",
    }  # fmt: skip
    assert {c.status for c in found} == {"info"}
    assert "tok3n" not in json.dumps([c.__dict__ for c in found])


def test_u378_variabili_generiche_non_cambiano_dove_si_guarda(env, qdrant_server):
    set_qdrant(env["home"], qdrant_server)
    ctx = make_ctx(env, environ={"QDRANT_URL": f"http://127.0.0.1:{_free_port()}", "OLLAMA_URL": "http://127.0.0.1:1"})
    checks = doctor.run_checks(ctx)
    assert by_id(checks, "qdrant").status == "ok"
    assert by_id(checks, "ollama").status == "ok"


def test_u379_nessuna_estranea_nessun_controllo_estraneo(env):
    assert doctor.foreign_checks(make_ctx(env), None, None) == []


# --- running, timeouts, output ------------------------------------------------------------


def test_u380_un_controllo_che_si_blocca_o_fallisce_non_ferma_gli_altri(env, qdrant_server, monkeypatch):
    set_qdrant(env["home"], qdrant_server)
    monkeypatch.setattr(doctor, "TIMEOUT_FAST", 1.0)

    def hang(ctx):
        time.sleep(3)

    def explode(ctx):
        raise RuntimeError(f"boom {SECRET}")

    monkeypatch.setattr(doctor, "check_uv", hang)
    monkeypatch.setattr(doctor, "check_venv", explode)
    checks = doctor.run_checks(make_ctx(env))
    assert by_id(checks, "uv").status == "error" and "timed out" in by_id(checks, "uv").cause
    venv = by_id(checks, "venv")
    assert venv.status == "error" and "RuntimeError" in venv.cause and SECRET not in venv.cause
    assert by_id(checks, "qdrant").status == "ok" and by_id(checks, "ollama").status == "ok"


def test_u380b_progetto_esplicito_sconosciuto_e_errore_e_da_cartella_e_scelto(env):
    add_project(env)
    unknown = by_id(doctor.run_checks(make_ctx(env, project="nope")), "project")
    assert unknown.status == "error" and "nope" in unknown.cause
    inside = env["tmp"] / "proj"
    chosen = by_id(doctor.run_checks(make_ctx(env, cwd=inside)), "project")
    assert chosen.status == "info" and "demo" in chosen.cause


def test_u380c_exit_code_solo_con_error_e_json_valido(env, monkeypatch, capsys, qdrant_server):
    set_qdrant(env["home"], qdrant_server)
    monkeypatch.setenv("LIMET2_HOME", str(env["home"]))
    monkeypatch.setattr(doctor.home_mod, "PLUGIN_DIR", env["plugin"])
    monkeypatch.setattr(doctor, "_run", fake_run())
    monkeypatch.setattr(doctor, "_http", fake_http())
    monkeypatch.setattr(doctor, "Context", lambda *a: _ctx_factory(env, a))
    assert doctor.main(["--json"], cwd=env["cwd"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["exit_code"] == 0 and report["summary"]["error"] == 0
    assert {"id", "title", "status", "cause", "remedy", "command"} <= set(report["checks"][0])
    monkeypatch.setattr(doctor, "Context", lambda *a: _ctx_factory(env, a, http=fake_http(up=False)))
    assert doctor.main([], cwd=env["cwd"]) == 1
    assert "[FAIL] Ollama" in capsys.readouterr().out


def test_u380d_home_non_valida_e_un_solo_errore_con_exit_1(monkeypatch, capsys):
    monkeypatch.setenv("LIMET2_HOME", "relative/path")
    assert doctor.main(["--json"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert [c["id"] for c in report["checks"]] == ["home"] and report["checks"][0]["status"] == "error"


def test_u380e_sola_lettura_nulla_viene_creato_o_modificato(env, qdrant_server):
    set_qdrant(env["home"], qdrant_server)
    add_project(env)
    missing_home = env["tmp"] / "never-created"

    def snapshot():
        return {p: (p.stat().st_mtime_ns, p.stat().st_size) for p in env["tmp"].rglob("*") if p.is_file()}

    before = snapshot()
    doctor.run_checks(make_ctx(env, project="demo"))
    doctor.run_checks(make_ctx(env, home=missing_home))
    assert snapshot() == before
    assert not missing_home.exists()


def test_u380f_render_mostra_rimedio_comando_e_riepilogo(env):
    report = doctor.collect(make_ctx(env, run=fake_run(uv="")))
    text = doctor.render(report)
    assert "[FAIL] uv: uv not found in PATH" in text
    assert "Remedy: install uv" in text
    assert re.search(r"Summary: \d+ ok, \d+ warn, 1 error, \d+ info", text)
    assert report["exit_code"] == 1


def test_u380g_solo_warn_non_fa_fallire_l_exit_code(env):
    set_qdrant(env["home"], f"http://127.0.0.1:{_free_port()}", managed="yes")
    report = doctor.collect(make_ctx(env))
    assert report["summary"]["warn"] >= 1 and report["summary"]["error"] == 0
    assert report["exit_code"] == 0


def test_u380h_costanti_allineate_a_setup_e_pyproject():
    setup = (PLUGIN / "scripts" / "setup.py").read_text(encoding="utf-8")
    pyproject = (PLUGIN / "pyproject.toml").read_text(encoding="utf-8")
    uv_min = tuple(int(x) for x in re.search(r"^UV_MINIMO = \((\d+), (\d+)\)", setup, re.M).groups())
    ollama_min = tuple(int(x) for x in re.search(r"^OLLAMA_VERSIONE_MINIMA = \((\d+), (\d+), (\d+)\)", setup, re.M).groups())
    assert doctor.UV_MIN == uv_min
    assert doctor.OLLAMA_MIN == ollama_min
    assert f"graphifyy[mcp]=={doctor.GRAPHIFY_VERSION}" in pyproject
    assert f'GRAPHIFY_VERSIONE = "{doctor.GRAPHIFY_VERSION}"' in setup


# --- coexistence with LIMET2 (previous version): U940-U952 ---------------------------------

PREVIOUS = "limet@limet-marketplace"


def _write(root, relative, text):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _settings(plugins):
    return json.dumps({"enabledPlugins": plugins})


def test_u940_nessun_segnale_ok_e_senza_radice_nessun_controllo(tmp_path):
    check = doctor.check_coexistence(tmp_path)
    assert check.id == "coexistence" and check.status == "ok" and check.remedy == ""
    assert doctor.check_coexistence(None) is None


@pytest.mark.parametrize("name", ["settings.json", "settings.local.json"])
def test_u941_plugin_precedente_abilitato_avvisa_in_entrambi_i_file(tmp_path, name):
    _write(tmp_path, f".claude/{name}", _settings({PREVIOUS: True}))
    check = doctor.check_coexistence(tmp_path)
    assert check.status == "warn"
    assert PREVIOUS in check.cause and name in check.cause
    assert "disable LIMET2 (previous version)" in check.remedy


@pytest.mark.parametrize(
    "plugins", [{PREVIOUS: False}, {"other@market": True}, {}, [PREVIOUS], {PREVIOUS: "true"}],
)
def test_u942_non_e_un_segnale_se_non_e_abilitato(tmp_path, plugins):
    _write(tmp_path, ".claude/settings.json", _settings(plugins))
    assert doctor.check_coexistence(tmp_path).status == "ok"


def test_u943_server_mcp_con_i_nomi_del_plugin(tmp_path):
    _write(tmp_path, ".mcp.json", json.dumps({"mcpServers": {"cerebro": {}, "mine": {}, "db": {}}}))
    check = doctor.check_coexistence(tmp_path)
    assert check.status == "warn" and "cerebro, db" in check.cause and "mine" not in check.cause
    _write(tmp_path, ".mcp.json", json.dumps({"mcpServers": {"mine": {}}}))
    assert doctor.check_coexistence(tmp_path).status == "ok"
    _write(tmp_path, ".mcp.json", json.dumps({"servers": {"graphify": {}}}))
    assert "graphify" in doctor.check_coexistence(tmp_path).cause


@pytest.mark.parametrize("relative", ["CLAUDE.md", ".claude/rules/limet.md", ".claude/rules/sub/deep.md"])
def test_u944_blocco_istruzioni_del_plugin_precedente(tmp_path, relative):
    _write(tmp_path, relative, "intro\n<!-- LIMET:START -->\nrules\n<!-- LIMET:END -->\n")
    check = doctor.check_coexistence(tmp_path)
    assert check.status == "warn" and relative in check.cause


def test_u945_il_blocco_di_questo_plugin_o_altri_file_non_sono_segnali(tmp_path):
    _write(tmp_path, "CLAUDE.md", "<!-- LIMET2-COPILOT:START -->\nx\n<!-- LIMET2-COPILOT:END -->\n")
    _write(tmp_path, "AGENTS.md", "<!-- LIMET:START -->\nx\n")
    _write(tmp_path, ".claude/rules/notes.txt", "<!-- LIMET:START -->\n")
    assert doctor.check_coexistence(tmp_path).status == "ok"


def test_u946_file_illeggibili_o_malformati_non_fanno_fallire(tmp_path):
    _write(tmp_path, ".claude/settings.json", "{not json")
    _write(tmp_path, ".claude/settings.local.json", "[1, 2]")
    _write(tmp_path, ".mcp.json", '"just a string"')
    (tmp_path / "CLAUDE.md").write_bytes(b"\xff\xfe\x00<!-- LIMET:START -->")
    (tmp_path / ".claude" / "rules").mkdir(parents=True)
    (tmp_path / ".claude" / "rules" / "dir.md").mkdir()
    assert doctor.check_coexistence(tmp_path).status == "ok"


def test_u947_piu_segnali_un_solo_avviso_con_tutte_le_cause(tmp_path):
    _write(tmp_path, ".claude/settings.json", _settings({PREVIOUS: True}))
    _write(tmp_path, ".mcp.json", json.dumps({"mcpServers": {"db": {}}}))
    _write(tmp_path, "CLAUDE.md", "<!-- LIMET:START -->")
    check = doctor.check_coexistence(tmp_path)
    assert check.status == "warn" and check.cause.count("; ") == 2
    assert PREVIOUS in check.cause and "db" in check.cause and "CLAUDE.md" in check.cause


def test_u948_run_checks_include_il_controllo_con_la_radice_del_progetto(env):
    add_project(env)
    root = Path(json.loads((env["home"] / "projects.json").read_text(encoding="utf-8"))["demo"]["root"])
    _write(root, ".claude/settings.json", _settings({PREVIOUS: True}))
    found = by_id(doctor.run_checks(make_ctx(env, project="demo")), "coexistence")
    assert found.status == "warn"
    quiet = doctor.run_checks(make_ctx(env))
    assert not [c for c in quiet if c.id == "coexistence" and c.status != "ok"]