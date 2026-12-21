"""Tests for the native Qdrant control (CD-07; BUG-35; RSK-11; U26)."""

import ast
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

from limet2 import qdrant_ctl as qc

SERVER = r'''
import http.server, json, sys

class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/readyz":
            body = b"all shards are ready"
        elif self.path == "/":
            body = json.dumps({"title": "qdrant - fake", "version": "9.9.9"}).encode()
        else:
            self.send_response(404); self.end_headers(); return
        self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers()
        self.wfile.write(body)
    def log_message(self, *a): pass

http.server.ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
'''


def libera_porta() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def url_di(porta: int) -> str:
    return f"http://127.0.0.1:{porta}"


def attendi(condizione, secondi=15.0) -> bool:
    fine = time.monotonic() + secondi
    while time.monotonic() < fine:
        if condizione():
            return True
        time.sleep(0.1)
    return False


def viva(proc: subprocess.Popen) -> bool:
    return proc.poll() is None


@pytest.fixture
def server_py(tmp_path) -> Path:
    path = tmp_path / "fake_server.py"
    path.write_text(SERVER, encoding="utf-8")
    return path


@pytest.fixture
def ambiente(tmp_path, server_py):
    qdir = tmp_path / "qdrant"
    qdir.mkdir()
    (tmp_path / "logs").mkdir()
    porta = libera_porta()
    yield qdir, porta, server_py
    try:
        qc.stop(qdir, timeout=5)
    except qc.QdrantCtlError:
        pass


@pytest.fixture
def estraneo(ambiente):
    """A server not started by qdrant_ctl, holding the port."""
    _, porta, server_py = ambiente
    proc = subprocess.Popen([sys.executable, str(server_py), str(porta)])
    assert attendi(lambda: qc._ready(url_di(porta)))
    yield proc
    proc.kill()
    proc.wait()


def avvia(ambiente, **kw):
    qdir, porta, server_py = ambiente
    return qc.start(
        qdir,
        Path(sys.executable),
        qdir / "config.yaml",
        url_di(porta),
        args=[str(server_py), str(porta)],
        timeout=20,
        **kw,
    )


def test_fermo_senza_pid(ambiente):
    qdir, porta, _ = ambiente
    st = qc.status(qdir, url_di(porta))
    assert (st.state, st.pid, st.ready) == (qc.FERMO, None, False)
    assert list(qdir.iterdir()) == []


def test_ciclo_avvio_stato_stop(ambiente):
    qdir, porta, _ = ambiente
    st = avvia(ambiente)
    assert (st.state, st.ready, st.version) == (qc.ATTIVO, True, "9.9.9")
    rec = json.loads((qdir / "qdrant.pid").read_text(encoding="utf-8"))
    assert set(rec) == {"pid", "exe", "started"} and rec["pid"] == st.pid

    # a second start is idempotent: same process, no new one
    assert avvia(ambiente).pid == st.pid

    assert qc.stop(qdir) is True
    assert not (qdir / "qdrant.pid").exists()
    assert attendi(lambda: qc.status(qdir, url_di(porta)).state == qc.FERMO)
    assert qc.stop(qdir) is False


def test_record_started_usa_il_clock_del_sistema_non_il_post_spawn(
    ambiente, monkeypatch
):
    real_popen = qc.subprocess.Popen

    def delayed_popen(*args, **kwargs):
        proc = real_popen(*args, **kwargs)
        time.sleep(1.5)
        return proc

    monkeypatch.setattr(qc.subprocess, "Popen", delayed_popen)
    state = avvia(ambiente)
    record = json.loads(
        (ambiente[0] / "qdrant.pid").read_text(encoding="utf-8")
    )
    actual = qc.process_started(state.pid)
    recorded = __import__("datetime").datetime.fromisoformat(record["started"]).timestamp()
    assert actual is not None and abs(actual - recorded) <= 1.1


def test_pid_vecchio_fermo(ambiente):
    qdir, porta, _ = ambiente
    morto = subprocess.Popen([sys.executable, "-c", "pass"])
    morto.wait()
    (qdir / "qdrant.pid").write_text(
        json.dumps({"pid": morto.pid, "exe": sys.executable, "started": "2020-01-01T00:00:00+00:00"}),
        encoding="utf-8",
    )
    assert qc.status(qdir, url_di(porta)).state == qc.FERMO
    st = avvia(ambiente)  # a stale record does not prevent a new start
    assert st.state == qc.ATTIVO and st.pid != morto.pid


@pytest.mark.parametrize("contenuto", ["", "non json", "[]", '{"pid": "x"}', '{"pid": 1, "exe": 2, "started": "a"}'])
def test_pid_illeggibile_fermo(ambiente, contenuto):
    qdir, porta, _ = ambiente
    (qdir / "qdrant.pid").write_text(contenuto, encoding="utf-8")
    assert qc.status(qdir, url_di(porta)).state == qc.FERMO


def test_bug_35_porta_estranea_non_riusata(ambiente, estraneo):
    qdir, porta, _ = ambiente
    st = qc.status(qdir, url_di(porta))
    assert st.state == qc.ESTRANEO and st.pid is None  # it answers /readyz, but it is not ours
    with pytest.raises(qc.QdrantCtlError, match="processo estraneo"):
        avvia(ambiente)
    assert viva(estraneo)
    assert not (qdir / "qdrant.pid").exists()


def test_stop_solo_processo_registrato(ambiente, estraneo):
    qdir, porta, _ = ambiente
    # the record points to a live process whose executable is not the recorded one
    (qdir / "qdrant.pid").write_text(
        json.dumps({"pid": estraneo.pid, "exe": str(qdir / "altro-binario"), "started": "2020-01-01T00:00:00+00:00"}),
        encoding="utf-8",
    )
    assert qc.stop(qdir) is False
    assert viva(estraneo)
    assert not (qdir / "qdrant.pid").exists()


def test_stop_gentile_rimuove_il_registro(ambiente, monkeypatch):
    qdir, _, _ = ambiente
    avvia(ambiente)
    forza = qc._terminate
    chiamate = []

    def terminate(pid, force):
        chiamate.append(force)
        return forza(pid, True)  # the graceful request succeeds: no second, forced call

    monkeypatch.setattr(qc, "_terminate", terminate)
    assert qc.stop(qdir) is True
    assert chiamate == [False]
    assert not (qdir / "qdrant.pid").exists()


def test_stop_senza_registro_non_tocca_nessuno(ambiente, estraneo):
    qdir, _, _ = ambiente
    assert qc.stop(qdir) is False
    assert viva(estraneo)


def test_managed_no_solo_raggiungibilita(ambiente, estraneo):
    qdir, porta, _ = ambiente
    st = qc.status(qdir, url_di(porta), managed=False)
    assert (st.state, st.ready, st.pid, st.version) == (qc.ATTIVO, True, None, "9.9.9")
    estraneo.kill()
    estraneo.wait()
    assert attendi(lambda: qc.status(qdir, url_di(porta), managed=False).state == qc.FERMO)
    assert list(qdir.iterdir()) == []


def test_processo_che_muore_subito(ambiente):
    qdir, porta, _ = ambiente
    with pytest.raises(qc.QdrantCtlError, match="si è fermato subito"):
        qc.start(
            qdir,
            Path(sys.executable),
            qdir / "config.yaml",
            url_di(porta),
            args=["-c", "print('errore di prova'); raise SystemExit(3)"],
            timeout=20,
        )
    assert not (qdir / "qdrant.pid").exists()
    assert "errore di prova" in (qdir.parent / "logs" / "qdrant.log").read_text(encoding="utf-8")


def test_senza_risposta_entro_il_tempo(ambiente):
    qdir, porta, _ = ambiente
    with pytest.raises(qc.QdrantCtlError, match="non risponde"):
        qc.start(
            qdir,
            Path(sys.executable),
            qdir / "config.yaml",
            url_di(porta),
            args=["-c", "import time; time.sleep(60)"],
            timeout=1.0,
        )
    assert not (qdir / "qdrant.pid").exists()  # the stuck process was stopped too


def test_binario_o_config_mancanti(ambiente):
    qdir, porta, _ = ambiente
    with pytest.raises(qc.QdrantCtlError, match="binario"):
        qc.start(qdir, qdir / "non-esiste", qdir / "config.yaml", url_di(porta))
    with pytest.raises(qc.QdrantCtlError, match="configurazione"):
        qc.start(qdir, Path(sys.executable), qdir / "config.yaml", url_di(porta))
    assert list(qdir.iterdir()) == []


def test_comando_e_ambiente(tmp_path):
    cmd = qc.build_command(tmp_path / "qdrant.exe", tmp_path / "config.yaml")
    assert cmd == [str(tmp_path / "qdrant.exe"), "--config-path", str(tmp_path / "config.yaml")]
    env = qc._child_env({"PATH": "p", "QDRANT__SERVICE__HTTP_PORT": "1", "qdrant__x": "2", "HTTPS_PROXY": "h"})
    assert env == {"PATH": "p", "HTTPS_PROXY": "h"}


def test_proxy_ignorato_verso_qdrant(ambiente, estraneo, monkeypatch):
    _, porta, _ = ambiente
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:9")
    monkeypatch.setenv("http_proxy", "http://127.0.0.1:9")
    assert qc._ready(url_di(porta))


def test_porta_libera_e_occupata(ambiente, estraneo):
    _, porta, _ = ambiente
    assert qc.port_free(porta) is False
    estraneo.kill()
    estraneo.wait()
    assert attendi(lambda: qc.port_free(porta))


def test_url_non_valido(tmp_path):
    with pytest.raises(qc.QdrantCtlError, match="URL"):
        qc.status(tmp_path, "non-un-url")


def test_solo_libreria_standard():
    sorgente = Path(qc.__file__).read_text(encoding="utf-8")
    permessi = set(sys.stdlib_module_names) | {"limet2"}
    radici = set()
    for nodo in ast.walk(ast.parse(sorgente)):
        if isinstance(nodo, ast.Import):
            radici |= {a.name.split(".")[0] for a in nodo.names}
        elif isinstance(nodo, ast.ImportFrom) and nodo.level == 0 and nodo.module:
            radici.add(nodo.module.split(".")[0])
    assert radici <= permessi, radici - permessi
