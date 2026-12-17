"""Launcher tests (ML-02…ML-05, GF-01 command; BUG-12, BUG-34, BUG-36)."""

import hashlib
import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path
from types import SimpleNamespace

import pytest

from limet2 import home as home_mod
from limet2 import launcher

RADICE = Path(__file__).resolve().parents[2]
PLUGIN_REALE = RADICE / "plugins" / "limet2-copilot"
LAUNCH = PLUGIN_REALE / "mcp" / "launch.py"
LIB = PLUGIN_REALE / "lib"


def _scrivi_marcatore(paths, impronta: str) -> None:
    paths.venv_marker.write_text(json.dumps({"uv_lock_sha256": impronta}), encoding="utf-8")


@pytest.fixture
def amb(tmp_path, monkeypatch):
    """A fake plugin and a fake installed home; no real process is started by default."""
    plugin = tmp_path / "plugin è"  # spaces and a non-ASCII character (TST-22)
    plugin.mkdir()
    (plugin / "uv.lock").write_bytes(b"lock\n")
    home = tmp_path / "home l2c"
    home.mkdir()
    monkeypatch.setenv("LIMET2_HOME", str(home))
    for nome in ("VIRTUAL_ENV", "PYTHONHOME", "COPILOT_SESSION_CWD", "COPILOT_PROJECT_DIR"):
        monkeypatch.delenv(nome, raising=False)
    paths = home_mod.paths(home)
    ns = SimpleNamespace(tmp=tmp_path, plugin=plugin, home=home, paths=paths, chiamate=[])

    def installa(python=True, graphify=False, impronta=None):
        paths.venv.mkdir(exist_ok=True)
        paths.logs.mkdir(exist_ok=True)
        _scrivi_marcatore(paths, impronta or hashlib.sha256(b"lock\n").hexdigest())
        for flag, percorso in ((python, launcher.venv_python(paths)), (graphify, launcher.venv_graphify(paths))):
            if flag:
                percorso.parent.mkdir(parents=True, exist_ok=True)
                percorso.write_bytes(b"")

    def runner(cmd, env):
        ns.chiamate.append((list(cmd), dict(env)))
        return 0

    ns.installa, ns.runner = installa, runner
    return ns


def avvia(amb, nome="cerebro", **kw):
    return launcher.main(["launch.py", nome], plugin_root=amb.plugin, runner=amb.runner, **kw)


def test_nome_valido_costruisce_comando(amb):
    amb.installa()
    for nome in ("cerebro", "db"):
        assert avvia(amb, nome) == 0
        cmd, env = amb.chiamate[-1]
        assert cmd == [str(launcher.venv_python(amb.paths)), "-m", f"limet2.mcp.{nome}"]
        assert env["PYTHONPATH"] == str(amb.plugin / "lib")
    assert len(amb.chiamate) == 2


def test_nome_sconosciuto_exit_2(amb, capsys):
    for argv in (["launch.py", "foo"], ["launch.py"], ["launch.py", ""]):
        assert launcher.main(argv, plugin_root=amb.plugin, runner=amb.runner) == 2
        fuori = capsys.readouterr()
        assert fuori.out == ""
        assert "cerebro, db, graphify" in fuori.err
    assert amb.chiamate == []


def test_home_relativa_exit_2(amb, monkeypatch, capsys):
    monkeypatch.setenv("LIMET2_HOME", "relativo")
    assert avvia(amb) == 2
    fuori = capsys.readouterr()
    assert fuori.out == "" and "relativo" in fuori.err
    assert amb.chiamate == []


def test_cwd_diversa_dal_plugin(amb, monkeypatch, albero_plugin_invariato, tmp_path):
    altrove = tmp_path / "altrove"
    altrove.mkdir()
    r = subprocess.run(
        [sys.executable, str(LAUNCH), "foo"], cwd=altrove, capture_output=True, text=True, encoding="utf-8"
    )
    assert r.returncode == 2 and r.stdout == ""
    assert "cerebro, db, graphify" in r.stderr  # BUG-12: imports resolve from the file location
    amb.installa()
    monkeypatch.chdir(altrove)
    assert avvia(amb) == 0
    assert amb.chiamate[-1][0][-1] == "limet2.mcp.cerebro"


def test_solo_stdlib(albero_plugin_invariato):
    codice = textwrap.dedent(
        f"""
        import sys
        prima = set(sys.modules)  # .pth files of site-packages may import modules at startup
        sys.path.insert(0, {str(LIB)!r})
        from limet2 import launcher
        for nome in sorted(set(sys.modules) - prima):
            print(nome)
        """
    )
    r = subprocess.run([sys.executable, "-I", "-B", "-c", codice], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    moduli = r.stdout.split()
    assert "limet2.launcher" in moduli
    estranei = sorted({m.split(".")[0] for m in moduli} - set(sys.stdlib_module_names) - {"limet2"})
    estranei = [m for m in estranei if not m.startswith("_")]
    assert estranei == []
    for vietato in ("yaml", "limet2.config", "limet2.secrets"):
        assert vietato not in moduli


def test_ambiente_non_installato(amb, capsys):
    assert avvia(amb) == 1
    fuori = capsys.readouterr()
    assert fuori.out == ""
    assert "ambiente non installato" in fuori.err
    assert str(amb.plugin / "scripts" / "setup.py") in fuori.err
    assert amb.chiamate == []


def test_impronta_diversa(amb, capsys):
    amb.installa(impronta="0" * 64)
    assert avvia(amb) == 1
    fuori = capsys.readouterr()
    assert "non allineato" in fuori.err and "--sync" in fuori.err and fuori.out == ""
    assert amb.chiamate == []


def test_marcatore_illeggibile(amb, capsys):
    for contenuto in ("{non json", "[]", json.dumps({"python": "3.12"})):
        amb.installa()
        amb.paths.venv_marker.write_text(contenuto, encoding="utf-8")
        assert avvia(amb) == 1
        assert "ambiente non installato" in capsys.readouterr().err
    assert amb.chiamate == []


def test_bug_34_graphify_del_path(amb, monkeypatch, capsys):
    finto = amb.tmp / "bin finto"
    finto.mkdir()
    (finto / ("graphify-mcp.exe" if launcher.is_windows() else "graphify-mcp")).write_bytes(b"")
    monkeypatch.setenv("PATH", str(finto) + os.pathsep + os.environ["PATH"])
    # venv missing: nothing is started
    assert avvia(amb, "graphify") == 1
    assert amb.chiamate == []
    # venv present but without graphify-mcp, project with a graph: still no PATH fallback
    amb.installa(graphify=False)
    radice = amb.tmp / "app"
    (radice / "graphify-out").mkdir(parents=True)
    (radice / "graphify-out" / "graph.json").write_text("{}", encoding="utf-8")
    (amb.home / "projects.json").write_text(json.dumps({"app": {"name": "app", "root": str(radice)}}), encoding="utf-8")
    monkeypatch.setenv("COPILOT_SESSION_CWD", str(radice))
    capsys.readouterr()
    assert avvia(amb, "graphify") == 1
    assert "--repair" in capsys.readouterr().err
    assert amb.chiamate == []


def test_env_pulito():
    env = launcher.build_env(
        {"PYTHONPATH": "x", "PYTHONHOME": "y", "VirtualEnv": "z", "HTTPS_PROXY": "p", "LIMET2_HOME": "h", "PATH": "q"},
        Path("C:/p"),
    )
    assert env["PYTHONPATH"] == str(Path("C:/p") / "lib")
    assert "PYTHONHOME" not in env and not any(k.upper() == "VIRTUAL_ENV" for k in env)
    assert env["PYTHONNOUSERSITE"] == "1" and env["PYTHONDONTWRITEBYTECODE"] == "1"
    assert env["PYTHONUTF8"] == "1" and env["PYTHONIOENCODING"] == "utf-8"
    assert env["LIMET2_PLUGIN_ROOT"] == str(Path("C:/p"))
    assert env["HTTPS_PROXY"] == "p" and env["LIMET2_HOME"] == "h" and env["PATH"] == "q"


def test_bug_36_variabili_ignorate():
    # The launcher adds six variables and does not read or forward URLs as configuration.
    originale = {"QDRANT_URL": "http://x:1", "OLLAMA_URL": "http://y:2", "PROJECT": "p"}
    env = launcher.build_env(originale, Path("/p"))
    aggiunte = set(env) - set(originale)
    assert aggiunte == {
        "PYTHONPATH", "PYTHONNOUSERSITE", "PYTHONDONTWRITEBYTECODE", "PYTHONUTF8",
        "PYTHONIOENCODING", "LIMET2_PLUGIN_ROOT",
    }  # fmt: skip
    sorgente = (LIB / "limet2" / "launcher.py").read_text(encoding="utf-8")
    for nome in ("QDRANT_URL", "OLLAMA_URL", "PROJECT"):
        assert f'"{nome}"' not in sorgente
    # The server half of BUG-36 (limet2.config ignores these variables) is tested with T25.


def test_nessun_pycache_nel_plugin(albero_plugin_invariato, tmp_path):
    home = tmp_path / "h"
    home.mkdir()
    ambiente = {k: v for k, v in os.environ.items() if k != "PYTHONDONTWRITEBYTECODE"}
    r = subprocess.run(
        [sys.executable, str(LAUNCH), "cerebro"],
        capture_output=True, text=True, encoding="utf-8",
        env={**ambiente, "LIMET2_HOME": str(home)},
    )  # fmt: skip
    assert r.returncode == 1 and r.stdout == ""
    assert "ambiente non installato" in r.stderr
    # The fixture fails if the run left a __pycache__ in the plugin (ML-02, ML-04).


SERVER_ECO = textwrap.dedent(
    """
    import sys
    if len(sys.argv) > 1:
        sys.exit(int(sys.argv[1]))
    while True:
        riga = sys.stdin.buffer.readline()
        if not riga:
            break
        sys.stdout.buffer.write(riga)
        sys.stdout.buffer.flush()
    """
)


def _lancia(amb, args_server=()):
    server = amb.tmp / "eco.py"
    server.write_text(SERVER_ECO, encoding="utf-8")
    codice = textwrap.dedent(
        f"""
        import sys
        sys.path.insert(0, {str(LIB)!r})
        from limet2 import launcher
        cmd = [sys.executable, {str(server)!r}, *{list(args_server)!r}]
        sys.exit(launcher.main(["launch.py", "cerebro"], plugin_root={str(amb.plugin)!r}, commands={{"cerebro": cmd}}))
        """
    )
    return subprocess.Popen(
        [sys.executable, "-c", codice],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )  # fmt: skip


def test_passthrough_stdio(amb):
    amb.installa()
    p = _lancia(amb)
    try:
        messaggio = '{"jsonrpc":"2.0","id":1,"method":"ping","params":{"t":"è"}}\n'.encode("utf-8")
        p.stdin.write(messaggio)
        p.stdin.flush()
        assert p.stdout.readline() == messaggio
        p.stdin.close()
        assert p.wait(timeout=20) == 0
        assert p.stdout.read() == b""  # no byte added by the launcher
    finally:
        if p.poll() is None:
            p.kill()
        for flusso in (p.stdout, p.stderr):
            flusso.close()


def test_exit_code_propagato(amb):
    amb.installa()
    p = _lancia(amb, ["3"])
    try:
        assert p.wait(timeout=20) == 3
        assert p.stdout.read() == b""
    finally:
        for flusso in (p.stdin, p.stdout, p.stderr):
            flusso.close()


def test_errori_su_stderr(amb, capsys):
    def controlla(codice_atteso, **kw):
        assert kw.pop("chiama", lambda: avvia(amb))() == codice_atteso
        fuori = capsys.readouterr()
        assert fuori.out == "" and fuori.err.strip()

    controlla(2, chiama=lambda: launcher.main(["launch.py", "foo"], plugin_root=amb.plugin))
    controlla(1)  # not installed
    amb.installa(impronta="0" * 64)
    controlla(1)  # not aligned
    amb.installa()
    launcher.venv_python(amb.paths).unlink()
    controlla(1)  # python missing
    amb.installa()
    controlla(1, chiama=lambda: launcher.main(["launch.py", "cerebro"], plugin_root=amb.plugin, runner=_fallisce))


def _fallisce(cmd, env):
    raise FileNotFoundError("assente")


def test_python_del_venv_mancante(amb, capsys):
    amb.installa(python=False)
    assert avvia(amb) == 1
    fuori = capsys.readouterr()
    assert "--repair" in fuori.err and fuori.out == ""
    assert amb.chiamate == []


def test_comando_graphify_nel_venv(amb, tmp_path):
    amb.installa(graphify=True)
    radice = tmp_path / "progetto è"
    (radice / "graphify-out").mkdir(parents=True)
    grafo = radice / "graphify-out" / "graph.json"
    grafo.write_text("{}", encoding="utf-8")
    cmd = launcher.build_command("graphify", amb.paths, amb.plugin, radice)
    assert cmd == [str(launcher.venv_graphify(amb.paths)), "--graph", str(grafo)]
    assert Path(cmd[0]).is_relative_to(amb.paths.venv)
    # No graph, or no project: the minimal server of the venv, never graphify-mcp (DC-09).
    for senza in (None, tmp_path / "altro"):
        cmd = launcher.build_command("graphify", amb.paths, amb.plugin, senza)
        assert cmd == [str(launcher.venv_python(amb.paths)), "-m", "limet2.mcp.graphify"]


def test_graphify_main_risolve_il_progetto(amb, monkeypatch):
    amb.installa(graphify=True)
    radice = amb.tmp / "app"
    (radice / "graphify-out").mkdir(parents=True)
    grafo = radice / "graphify-out" / "graph.json"
    grafo.write_text("{}", encoding="utf-8")
    (amb.home / "projects.json").write_text(json.dumps({"app": {"name": "app", "root": str(radice)}}), encoding="utf-8")
    monkeypatch.setenv("COPILOT_SESSION_CWD", str(radice / "src"))
    assert avvia(amb, "graphify") == 0
    assert amb.chiamate[-1][0][1:] == ["--graph", str(grafo)]
    # Unknown folder: no guess, minimal server, reason in the log.
    monkeypatch.setenv("COPILOT_SESSION_CWD", str(amb.tmp / "altrove"))
    assert avvia(amb, "graphify") == 0
    assert amb.chiamate[-1][0][1:] == ["-m", "limet2.mcp.graphify"]
    assert "progetto non risolto per graphify" in (amb.paths.logs / "mcp-graphify.log").read_text(encoding="utf-8")


def lancia_script(amb, *args, runner=None):
    return launcher.script_main("limet2.cerebro_cli", list(args), plugin_root=amb.plugin, runner=runner or amb.runner)


def test_script_main_costruisce_comando(amb):
    """U187: python of the venv, ``-m <module>``, the arguments as they are, the clean environment."""
    amb.installa()
    assert lancia_script(amb, "search", "una domanda", "--json") == 0
    cmd, env = amb.chiamate[-1]
    assert cmd == [str(launcher.venv_python(amb.paths)), "-m", "limet2.cerebro_cli", "search", "una domanda", "--json"]
    assert env["PYTHONPATH"] == str(amb.plugin / "lib")


def test_script_main_exit_code_propagato(amb):
    amb.installa()
    assert lancia_script(amb, "count", runner=lambda cmd, env: 4) == 4


def test_script_main_ambiente_non_pronto(amb, capsys, monkeypatch):
    """U188: missing environment or python give exit 1 with the remedy; an invalid home gives exit 2."""
    assert lancia_script(amb, "count") == 1
    assert "ambiente non installato" in capsys.readouterr().err
    amb.installa(python=False)
    assert lancia_script(amb, "count") == 1
    fuori = capsys.readouterr()
    assert "--repair" in fuori.err and fuori.out == ""
    amb.installa()
    monkeypatch.setenv("LIMET2_HOME", "relativo")
    assert lancia_script(amb, "count") == 2
    assert "relativo" in capsys.readouterr().err
    assert amb.chiamate == []


def test_script_main_processo_non_avviabile(amb, capsys):
    """U189: an OSError of the launch gives exit 1 and a message, not a traceback."""
    amb.installa()
    assert lancia_script(amb, "count", runner=_fallisce) == 1
    assert "impossibile avviare limet2.cerebro_cli" in capsys.readouterr().err


def test_log_e_rotazione(amb):
    log = amb.paths.logs / "mcp-cerebro.log"
    assert avvia(amb) == 1  # not installed; logs/ missing: no file and no error
    assert not amb.paths.logs.exists()
    amb.installa()
    assert avvia(amb) == 0
    riga = log.read_text(encoding="utf-8").splitlines()[-1]
    assert " INFO launcher avvio del server cerebro" in riga
    log.write_bytes(b"x" * (launcher.LOG_MAX_BYTES + 1))
    assert avvia(amb) == 0
    assert (amb.paths.logs / "mcp-cerebro.log.1").stat().st_size == launcher.LOG_MAX_BYTES + 1
    assert log.stat().st_size < 1000
