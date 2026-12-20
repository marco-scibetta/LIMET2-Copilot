"""Setup base tests: options, isolation, S1, S2, --check (ST-03, ST-04, ST-05; U27)."""

import ast
import importlib.util
import json
import os
import sys
from pathlib import Path

import pytest

from limet2 import home as home_mod
from limet2 import qdrant_ctl

SETUP = Path(home_mod.PLUGIN_DIR) / "scripts" / "setup.py"
UV_OK = "uv 0.9.5 (abcdef 2025-01-01)"


@pytest.fixture(scope="module")
def st():
    spec = importlib.util.spec_from_file_location("limet2_setup_under_test", SETUP)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = modulo
    spec.loader.exec_module(modulo)
    yield modulo
    sys.modules.pop(spec.name, None)


@pytest.fixture(autouse=True)
def solo_passi_base(st, monkeypatch):
    # These tests cover S1 and S2 only; S3 and S4 have their own file.
    monkeypatch.setattr(st, "PASSI", st.PASSI[:2])


@pytest.fixture(autouse=True)
def senza_variabili(monkeypatch):
    for nome in list(os.environ):
        if nome.startswith(("LIMET2_", "QDRANT__")):
            monkeypatch.delenv(nome)


@pytest.fixture
def home(tmp_path) -> Path:
    return tmp_path / "dati l2c è"  # spaces and a non-ASCII character, not created (TST-22)


def finto_run(st, *, uv=UV_OK, git=0, copilot=0):
    chiamate = []

    def run(cmd, env=None):
        chiamate.append(list(cmd))
        programma = cmd[0]
        if programma == "uv":
            return st.Risultato(0, uv, "")
        if programma == "git":
            return st.Risultato(git, "git version 2.50.0" if git == 0 else "", "")
        if programma == "copilot":
            return st.Risultato(copilot, "1.0.127" if copilot == 0 else "", "")
        raise AssertionError(f"comando inatteso: {cmd}")

    run.chiamate = chiamate
    return run


def lancia(st, argv, home, *, occupate=(), run=None, **extra):
    parametri = dict(
        run=run or finto_run(st),
        port_free=lambda porta: porta not in occupate,
        pid_alive=lambda pid: False,
        system="Windows",
        machine="AMD64",
    )
    parametri.update(extra)
    return st.main(argv, home=home, **parametri)


def test_chiave_piattaforma(st):
    lock = json.loads((home_mod.PLUGIN_DIR / "qdrant.lock").read_text(encoding="utf-8"))["assets"]
    casi = {
        ("Windows", "AMD64"): "windows-x86_64",
        ("Linux", "x86_64"): "linux-x86_64",
        ("Linux", "aarch64"): "linux-aarch64",
        ("Darwin", "x86_64"): "darwin-x86_64",
        ("Darwin", "arm64"): "darwin-aarch64",
        ("Windows", "ARM64"): "windows-aarch64",
    }
    for (sistema, macchina), atteso in casi.items():
        assert st.chiave_piattaforma(sistema, macchina) == atteso
        assert (atteso in lock) == (atteso in {"windows-x86_64", "linux-x86_64", "linux-aarch64"})


def test_windows_arm_si_ferma_col_rimedio(st, home, capsys):
    assert lancia(st, [], home, machine="ARM64") == 1
    fuori = capsys.readouterr().out
    assert "windows-aarch64" in fuori and "infra.qdrant.managed: no" in fuori
    assert not home.exists()


def test_setup_solo_stdlib():
    permessi = set(sys.stdlib_module_names)
    radici, da_limet2 = set(), set()
    for nodo in ast.walk(ast.parse(SETUP.read_text(encoding="utf-8"))):
        if isinstance(nodo, ast.Import):
            radici |= {a.name.split(".")[0] for a in nodo.names}
        elif isinstance(nodo, ast.ImportFrom) and nodo.level == 0 and nodo.module:
            radici.add(nodo.module.split(".")[0])
            if nodo.module == "limet2":
                da_limet2 |= {a.name for a in nodo.names}
    assert radici - {"limet2"} <= permessi, radici - permessi
    assert da_limet2 == {"fsutil", "home", "qdrant_ctl"}


def test_ambiente_figli_ripulito(st, monkeypatch):
    for nome, valore in {
        "PYTHONPATH": r"C:\evil",
        "PYTHONHOME": r"C:\evil",
        "VIRTUAL_ENV": r"C:\evil",
        "CONDA_PREFIX": r"C:\evil",
        "QDRANT__SERVICE__HTTP_PORT": "1",
        "PYTHONNOUSERSITE": "0",
    }.items():
        monkeypatch.setenv(nome, valore)
    r = st.esegui_comando([sys.executable, "-c", "import os, json; print(json.dumps(dict(os.environ)))"])
    assert r.returncode == 0, r.stderr
    visto = {k.upper(): v for k, v in json.loads(r.stdout).items()}
    for nome in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV", "CONDA_PREFIX", "QDRANT__SERVICE__HTTP_PORT"):
        assert nome not in visto
    assert visto["PYTHONNOUSERSITE"] == "1" and visto["UV_NO_ENV_FILE"] == "1"


def test_proxy_conservati(st, monkeypatch):
    for nome in ("HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY"):
        monkeypatch.setenv(nome, f"valore-{nome}")
    r = st.esegui_comando([sys.executable, "-c", "import os, json; print(json.dumps(dict(os.environ)))"])
    visto = {k.upper(): v for k, v in json.loads(r.stdout).items()}
    for nome in ("HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY"):
        assert visto[nome] == f"valore-{nome}"
    assert "PATH" in visto


def test_ambiente_figli_ignora_maiuscole(st):
    base = {"pythonpath": "x", "Conda_Prefix": "x", "qdrant__service__grpc_port": "1", "Path": "p", "HTTPS_PROXY": "h"}
    pulito = st.ambiente_figli(base)
    assert set(pulito) == {"HTTPS_PROXY", "Path", "PYTHONNOUSERSITE", "UV_NO_ENV_FILE"}


def test_programma_cercato_nel_path_dell_ambiente_passato(st, tmp_path):
    if os.name != "nt":
        pytest.skip("solo Windows: serve un .cmd")
    (tmp_path / "solo-qui-l2c.cmd").write_text("@echo trovato\r\n", encoding="utf-8")
    assert st.esegui_comando(["solo-qui-l2c"]).returncode == 127
    r = st.esegui_comando(["solo-qui-l2c"], env={"PATH": str(tmp_path), "SystemRoot": os.environ["SystemRoot"]})
    assert r.returncode == 0 and "trovato" in r.stdout


def test_programma_mancante_e_127(st):
    assert st.esegui_comando(["programma-che-non-esiste-l2c"]).returncode == 127


def test_programma_con_estensione_di_windows_trovato(st, tmp_path, monkeypatch):
    if os.name != "nt":
        pytest.skip("solo Windows: PATHEXT")
    (tmp_path / "finto-l2c.cmd").write_text("@echo versione-finta\r\n", encoding="utf-8")
    monkeypatch.setenv("PATH", str(tmp_path) + os.pathsep + os.environ["PATH"])
    r = st.esegui_comando(["finto-l2c", "--version"])
    assert r.returncode == 0 and "versione-finta" in r.stdout


def test_nessun_bytecode_nella_cartella_del_plugin(tmp_path):
    import shutil
    import subprocess

    copia = tmp_path / "plugin"
    (copia / "scripts").mkdir(parents=True)
    shutil.copy2(SETUP, copia / "scripts" / "setup.py")
    shutil.copy2(home_mod.PLUGIN_DIR / "qdrant.lock", copia / "qdrant.lock")
    shutil.copytree(home_mod.PLUGIN_DIR / "lib", copia / "lib", ignore=shutil.ignore_patterns("__pycache__"))
    env = {k: v for k, v in os.environ.items() if k != "PYTHONDONTWRITEBYTECODE"}
    env["LIMET2_HOME"] = str(tmp_path / "dati")
    r = subprocess.run(
        [sys.executable, str(copia / "scripts" / "setup.py"), "--check"], env=env, capture_output=True, text=True
    )
    assert "Setup LIMET2-Copilot" in r.stdout, r.stderr
    assert list(copia.rglob("__pycache__")) == []


def test_check_non_scrive_nulla(st, home, tmp_path, capsys):
    assert lancia(st, ["--check"], home) == 0
    fuori = capsys.readouterr().out
    assert "[S1] OK" in fuori and "[S2] DA FARE" in fuori
    assert not home.exists()
    assert [p.name for p in tmp_path.iterdir()] == []


def test_check_con_ambiente_vero(st, tmp_path, monkeypatch):
    monkeypatch.setenv("LIMET2_HOME", str(tmp_path / "nuova"))
    assert st.main(["--check"], run=finto_run(st), port_free=lambda p: True, system="Linux", machine="x86_64") == 0
    assert not (tmp_path / "nuova").exists()


def test_check_con_prerequisiti_mancanti_esce_1(st, home, capsys):
    assert lancia(st, ["--check"], home, run=finto_run(st, git=127)) == 1
    fuori = capsys.readouterr().out
    assert "[S1] ERRORE" in fuori and "[S2] DA FARE" in fuori
    assert not home.exists()


@pytest.mark.parametrize("uv", ["uv 0.8.0 (x)", "uv 0.8.99", "", "boh"])
def test_uv_versione_troppo_vecchia(st, home, capsys, uv):
    assert lancia(st, [], home, run=finto_run(st, uv=uv)) == 1
    fuori = capsys.readouterr().out
    assert "uv ≥ 0.9 richiesto" in fuori and "uv self update" in fuori
    assert not home.exists()


@pytest.mark.parametrize("uv", ["uv 0.9.0", "uv 0.10.2 (x)", "uv 1.0.0"])
def test_uv_versione_ammessa(st, home, uv):
    assert lancia(st, ["--check"], home, run=finto_run(st, uv=uv)) == 0


def test_git_assente_e_ripristino(st, home, capsys):
    assert lancia(st, [], home, run=finto_run(st, git=127)) == 1
    assert "https://git-scm.com/downloads" in capsys.readouterr().out
    assert lancia(st, [], home) == 0  # after installing git the second run passes S1


def test_copilot_assente_solo_avviso(st, home, capsys):
    assert lancia(st, [], home, run=finto_run(st, copilot=127)) == 0
    assert "avviso" in capsys.readouterr().out


def test_porta_occupata(st, home, capsys, monkeypatch):
    def vietato(*a, **k):
        raise AssertionError("il processo che occupa la porta non va contattato")

    monkeypatch.setattr(qdrant_ctl, "_http_get", vietato)
    assert lancia(st, [], home, occupate=(6433,)) == 1
    fuori = capsys.readouterr().out
    assert "porta 6433 occupata" in fuori and "--qdrant-port" in fuori
    assert not home.exists()


def test_porta_scelta_con_opzione(st, home, capsys):
    assert lancia(st, ["--qdrant-port", "7001"], home, occupate=(6433,)) == 0
    assert lancia(st, ["--qdrant-port", "7001"], home, occupate=(7001,)) == 1
    assert "porta 7001 occupata" in capsys.readouterr().out


def test_porta_della_dashboard_occupata(st, home, capsys):
    assert lancia(st, [], home, occupate=(8787,)) == 1
    fuori = capsys.readouterr().out
    assert "porta 8787 occupata" in fuori and "general.dashboard.port" in fuori
    assert "[S2] SALTATO" in fuori
    assert not home.exists()


def test_porta_del_nostro_qdrant_non_e_un_errore(st, home, monkeypatch):
    def stato(qdir, url, managed=True):
        return qdrant_ctl.QdrantStatus(qdrant_ctl.ATTIVO, url, pid=1, ready=True)

    monkeypatch.setattr(qdrant_ctl, "status", stato)
    assert lancia(st, [], home, occupate=(6433,)) == 0


def test_porta_con_qdrant_nostro_non_pronto_e_occupata(st, home, monkeypatch):
    def stato(qdir, url, managed=True):
        return qdrant_ctl.QdrantStatus(qdrant_ctl.ATTIVO, url, pid=1, ready=False)

    monkeypatch.setattr(qdrant_ctl, "status", stato)
    assert lancia(st, [], home, occupate=(6433,)) == 1


def test_porta_con_processo_estraneo_e_occupata(st, home, monkeypatch):
    def stato(qdir, url, managed=True):
        return qdrant_ctl.QdrantStatus(qdrant_ctl.ESTRANEO, url, pid=None, ready=True)

    monkeypatch.setattr(qdrant_ctl, "status", stato)
    assert lancia(st, [], home, occupate=(6433,)) == 1


def test_cartelle_create(st, home, monkeypatch):
    visto = {}

    class Controllo(st.Passo):
        id, titolo, dipende = "S9", "controllo", ("S2",)

        def check(self, ctx):
            return st.Esito(st.DA_FARE)

        def apply(self, ctx):
            visto["lock"] = ctx.paths.setup_lock.is_file()
            visto["pid"] = json.loads(ctx.paths.setup_lock.read_text(encoding="utf-8"))["pid"]
            return st.Esito(st.OK)

    ctx = st.Ctx(
        paths=home_mod.paths(home),
        opts=st.Opzioni(),
        log=st.Log(),
        run=finto_run(st),
        port_free=lambda p: True,
        system="Linux",
        machine="x86_64",
    )
    assert st.esegui_passi(ctx, (*st.PASSI, Controllo())) == 0
    assert visto == {"lock": True, "pid": os.getpid()}
    for nome in ("venv", "qdrant", "cache", "assets", "jobs", "backups", "logs"):
        assert (home / nome).is_dir(), nome
    assert not (home / "setup.lock").exists()  # released at the end of the run
    log = list((home / "logs").glob("setup-*.log"))
    assert len(log) == 1
    assert "[S1]" not in log[0].name and log[0].name[6:14].isdigit()


def test_log_senza_variabili_e_con_i_passi(st, home, monkeypatch):
    monkeypatch.setenv("LIMET2_DB__X__PASSWORD", "segretissimo-123")
    monkeypatch.setenv("MIA_VARIABILE_L2C", "valore-riservato-456")
    assert lancia(st, [], home) == 0
    (log,) = (home / "logs").glob("setup-*.log")
    testo = log.read_text(encoding="utf-8")
    assert "[S1] OK" in testo and "[S2] OK" in testo and "uv --version" in testo
    assert "segretissimo-123" not in testo and "valore-riservato-456" not in testo


def test_seconda_esecuzione_non_cambia_le_cartelle(st, home):
    assert lancia(st, [], home) == 0
    prima = sorted(p.relative_to(home).as_posix() for p in home.rglob("*") if "logs" not in p.parts[-2:-1])
    assert lancia(st, [], home) == 0
    dopo = sorted(p.relative_to(home).as_posix() for p in home.rglob("*") if "logs" not in p.parts[-2:-1])
    assert dopo[: len(prima)] == prima
    assert len(list((home / "logs").glob("setup-*.log"))) >= 1


def test_lock_concorrente(st, home, capsys):
    home.mkdir()
    lock = home / "setup.lock"
    lock.write_text(json.dumps({"pid": 4242, "started": "2026-01-01T00:00:00+00:00"}), encoding="utf-8")
    assert lancia(st, [], home, pid_alive=lambda pid: pid == 4242) == 3
    assert "setup già in corso (pid 4242)" in capsys.readouterr().err
    assert json.loads(lock.read_text(encoding="utf-8"))["pid"] == 4242
    assert [p.name for p in home.iterdir()] == ["setup.lock"]


def test_lock_vecchio_rimosso(st, home):
    home.mkdir()
    (home / "setup.lock").write_text(json.dumps({"pid": 4242, "started": "x"}), encoding="utf-8")
    assert lancia(st, [], home, pid_alive=lambda pid: False) == 0
    (log,) = (home / "logs").glob("setup-*.log")
    assert "non più attivo (pid 4242)" in log.read_text(encoding="utf-8")
    assert not (home / "setup.lock").exists()


def test_lock_con_il_nostro_pid_e_vecchio(st, home):
    home.mkdir()
    (home / "setup.lock").write_text(json.dumps({"pid": os.getpid(), "started": "x"}), encoding="utf-8")
    assert lancia(st, [], home, pid_alive=lambda pid: True) == 0
    assert not (home / "setup.lock").exists()


def test_lock_preso_anche_con_cartelle_gia_presenti(st, home, capsys):
    assert lancia(st, [], home) == 0
    (home / "setup.lock").write_text(json.dumps({"pid": 4242, "started": "x"}), encoding="utf-8")
    assert lancia(st, [], home, pid_alive=lambda pid: pid == 4242) == 3


def test_seconda_esecuzione_scrive_un_nuovo_log(st, home, monkeypatch):
    class Orologio(st.datetime):
        n = 0

        @classmethod
        def now(cls, tz=None):
            cls.n += 1
            return st.datetime(2026, 1, 1, 10, 0, cls.n)

    monkeypatch.setattr(st, "datetime", Orologio)
    assert lancia(st, [], home) == 0
    assert lancia(st, [], home) == 0
    assert len(list((home / "logs").glob("setup-*.log"))) == 2


def test_lock_di_un_altro_processo_non_si_tocca_al_rilascio(st, home):
    home.mkdir()
    lock = home / "setup.lock"
    lock.write_text(json.dumps({"pid": os.getpid() + 1, "started": "x"}), encoding="utf-8")
    ctx = st.Ctx(paths=home_mod.paths(home), opts=st.Opzioni(), log=st.Log(), run=finto_run(st), port_free=lambda p: True)
    ctx.lock_preso = True
    st.rilascia_lock(ctx)
    assert lock.exists() and ctx.lock_preso is False


@pytest.mark.parametrize("contenuto", ["", "non json", "[]", '{"pid": "x"}'])
def test_lock_illeggibile_trattato_come_vecchio(st, home, contenuto):
    home.mkdir()
    (home / "setup.lock").write_text(contenuto, encoding="utf-8")
    assert lancia(st, [], home) == 0


def test_lock_rilasciato_se_un_passo_fallisce(st, home):
    class Rotto(st.Passo):
        id, titolo, dipende = "S9", "rotto", ("S2",)

        def check(self, ctx):
            return st.Esito(st.DA_FARE)

        def apply(self, ctx):
            raise RuntimeError("guasto di prova")

    ctx = st.Ctx(paths=home_mod.paths(home), opts=st.Opzioni(), log=st.Log(), run=finto_run(st), port_free=lambda p: True)
    with pytest.raises(RuntimeError):
        st.esegui_passi(ctx, (*st.PASSI, Rotto()))
    assert not (home / "setup.lock").exists()


@pytest.mark.parametrize(
    "argv",
    [
        ["--purge"],
        ["--check", "--purge"],
        ["--check", "--sync"],
        ["--sync", "--uninstall"],
        ["--qdrant-port", "80"],
        ["--qdrant-port", "1023"],
        ["--qdrant-port", "65536"],
        ["--qdrant-port", "abc"],
        ["--non-esiste"],
    ],
)
def test_opzioni_non_valide_esce_2(st, argv, capsys):
    with pytest.raises(SystemExit) as e:
        st.analizza(argv)
    assert e.value.code == 2
    assert "opzioni non valide" in capsys.readouterr().err


def test_opzioni_valide(st):
    assert st.analizza([]) == st.Opzioni()
    assert st.analizza(["--uninstall", "--purge", "--yes"]) == st.Opzioni("uninstall", True, True, None)
    assert st.analizza(["--qdrant-port", "1024"]).qdrant_port == 1024
    assert st.analizza(["--check", "--qdrant-port", "65535"]).qdrant_port == 65535


def test_intervallo_porta_nel_messaggio(st, capsys):
    with pytest.raises(SystemExit):
        st.analizza(["--qdrant-port", "80"])
    assert "1024–65535" in capsys.readouterr().err


def test_home_non_valida_esce_2(st, monkeypatch, capsys):
    monkeypatch.setenv("LIMET2_HOME", "relativo/non/ammesso")
    assert st.main([], run=finto_run(st)) == 2
    assert "LIMET2_HOME non valido" in capsys.readouterr().err


def test_process_alive():
    assert qdrant_ctl.process_alive(os.getpid()) is True
    for pid in (0, -1, True, "1"):
        assert qdrant_ctl.process_alive(pid) is False


def test_process_alive_processo_terminato():
    import subprocess

    figlio = subprocess.Popen([sys.executable, "-c", "pass"])
    figlio.wait()
    assert qdrant_ctl.process_alive(figlio.pid) is False


@pytest.mark.skipif(os.name == "nt", reason="solo POSIX: /proc e zombie")
def test_process_alive_non_conta_uno_zombie():
    import subprocess
    import time

    figlio = subprocess.Popen([sys.executable, "-c", "pass"])
    try:
        deadline = time.monotonic() + 5.0
        state = None
        while time.monotonic() < deadline:
            state = qdrant_ctl._proc_state(figlio.pid)
            if state == "Z":
                break
            time.sleep(0.02)
        assert state == "Z"
        assert qdrant_ctl.process_alive(figlio.pid) is False
    finally:
        figlio.wait()


@pytest.mark.skipif(os.name == "nt", reason="solo POSIX: os.kill(pid, 0)")
def test_process_alive_processo_di_un_altro_utente():
    if os.geteuid() == 0:
        pytest.skip("come root il processo 1 è sempre accessibile")
    assert qdrant_ctl.process_alive(1) is True


def test_porta_con_connessioni_chiuse_risulta_libera():
    import socket

    server = socket.socket()
    if os.name != "nt":  # real servers (Qdrant, http.server) set it, and TIME_WAIT inherits it
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("127.0.0.1", 0))
    server.listen()
    porta = server.getsockname()[1]
    client = socket.create_connection(("127.0.0.1", porta))
    accettata, _ = server.accept()
    assert qdrant_ctl.port_free(porta) is False
    # the side that closes first keeps the connection in TIME_WAIT
    accettata.close()
    client.close()
    server.close()
    assert qdrant_ctl.port_free(porta) is True
