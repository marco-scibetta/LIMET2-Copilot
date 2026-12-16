"""fake_ollama: the stub that stands in for Ollama in tests (AC-01, TECN §10.1)."""

import json
import subprocess
import sys
from pathlib import Path

import httpx
import pytest

import amb02
from fake_ollama import DIMENSIONE, MODELLO, FakeOllama, vettore

SCRIPT = Path(__file__).resolve().parents[1] / "fixtures" / "fake_ollama.py"


def _http():
    return amb02.nuovo_http()


def test_tags_version_ps(fake_ollama):
    with _http() as http:
        assert http.get(fake_ollama.url + "/api/tags").json()["models"][0]["name"] == MODELLO
        assert http.get(fake_ollama.url + "/api/version").json() == {"version": "0.12.0"}
        assert http.get(fake_ollama.url + "/api/ps").json() == {"models": []}
        assert http.get(fake_ollama.url + "/api/sconosciuto").status_code == 404


def test_embed_deterministico_768(fake_ollama):
    with _http() as http:
        r1 = http.post(fake_ollama.url + "/api/embed", json={"model": "embeddinggemma", "input": ["ciao", "mondo"]})
        r2 = http.post(fake_ollama.url + "/api/embed", json={"model": "embeddinggemma", "input": ["ciao", "mondo"]})
    a = r1.json()["embeddings"]
    assert r1.json()["model"] == "embeddinggemma"
    assert a == r2.json()["embeddings"]
    assert [len(v) for v in a] == [DIMENSIONE, DIMENSIONE]
    assert a[0] != a[1]
    assert all(-1 <= x < 1 for x in a[0])


def test_embed_testo_singolo_e_vettore(fake_ollama):
    with _http() as http:
        r = http.post(fake_ollama.url + "/api/embed", json={"input": "ciao"})
    assert r.json()["model"] == MODELLO
    assert r.json()["embeddings"] == [vettore("ciao")]


def test_pull_streaming_e_modello_aggiunto():
    fake = FakeOllama(models=()).start()
    try:
        with _http() as http:
            assert http.get(fake.url + "/api/tags").json()["models"] == []
            with http.stream("POST", fake.url + "/api/pull", json={"model": MODELLO}) as r:
                righe = [json.loads(riga) for riga in r.iter_lines() if riga]
            assert righe[0] == {"status": "pulling manifest"}
            assert righe[-1] == {"status": "success"}
            assert any(riga.get("completed") == riga.get("total") == 100 for riga in righe)
            assert http.get(fake.url + "/api/tags").json()["models"][0]["name"] == MODELLO
    finally:
        fake.stop()


def test_versione_configurabile():
    fake = FakeOllama(version="0.11.9").start()
    try:
        with _http() as http:
            assert http.get(fake.url + "/api/version").json() == {"version": "0.11.9"}
    finally:
        fake.stop()


def _avvia(*argomenti):
    p = subprocess.Popen([sys.executable, str(SCRIPT), "--port", "0", *argomenti], stdout=subprocess.PIPE, text=True)
    riga = p.stdout.readline()
    return p, riga.split("in ascolto su ")[1].split()[0]


def test_avvio_da_riga_di_comando_con_porta():
    p, url = _avvia()
    try:
        with _http() as http:
            assert http.get(url + "/api/version").status_code == 200
    finally:
        p.terminate()
        p.wait(timeout=10)


def test_senza_modello_da_riga_di_comando():
    p, url = _avvia("--senza-modello", "--version", "0.11.9")
    try:
        with _http() as http:
            assert http.get(url + "/api/tags").json() == {"models": []}
            assert http.get(url + "/api/version").json() == {"version": "0.11.9"}
    finally:
        p.terminate()
        p.wait(timeout=10)


def test_post_sconosciuta_404(fake_ollama):
    with _http() as http:
        assert http.post(fake_ollama.url + "/api/altro", json={}).status_code == 404


def test_fixture_isolati_tra_test(fake_ollama):
    # a fresh fake per test: no request history carried over
    assert fake_ollama.requests == []


@pytest.mark.parametrize("fixture", ["limet2_home_tmp"])
def test_home_tmp_con_spazi_e_non_ascii(fixture, request):
    casa = request.getfixturevalue(fixture)
    assert " " in casa.name and "è" in casa.name and casa.is_dir()
