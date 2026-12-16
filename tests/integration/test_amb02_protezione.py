"""AMB-02 protection tests (AC-02): the client only touches its own collections, the snapshot sees changes.

Tests without the ``qdrant`` marker talk to a FAKE Qdrant started here, so they also run in CI.
Tests marked ``qdrant`` run against the real Docker Qdrant (E2E-09) and only use ``CRB_l2c_test_<run>_*``.
"""

import json
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import pytest

import amb02
from amb02 import PREFISSO, PROTETTE, ProtectedCollectionError, QdrantTestClient

RUN = "0a1b2c3d"
ALTRA_RUN = "ffffffff"


class FakeQdrant:
    """In-memory Qdrant REST subset. ``richieste`` records every call."""

    def __init__(self, collezioni: dict[str, int] | None = None):
        self.collezioni = dict(collezioni or {})
        self.fantasmi: set[str] = set()  # listed, but gone when the detail is requested
        self.richieste: list[tuple[str, str]] = []
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _rispondi(self, corpo, stato=200):
                dati = json.dumps(corpo).encode("utf-8")
                self.send_response(stato)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(dati)))
                self.end_headers()
                self.wfile.write(dati)

            def _istruzione(self):
                fake.richieste.append((self.command, self.path))
                parti = [urllib.parse.unquote(p) for p in urllib.parse.urlsplit(self.path).path.strip("/").split("/")]
                lunghezza = int(self.headers.get("Content-Length") or 0)
                corpo = json.loads(self.rfile.read(lunghezza)) if lunghezza else {}
                return parti, corpo

            def do_GET(self):
                parti, _ = self._istruzione()
                if parti == ["collections"]:
                    self._rispondi({"result": {"collections": [{"name": n} for n in (*fake.collezioni, *fake.fantasmi)]}})
                elif len(parti) == 2 and parti[1] in fake.collezioni:
                    self._rispondi({"result": {"points_count": fake.collezioni[parti[1]]}})
                else:
                    self._rispondi({"status": "not found"}, 404)

            def do_PUT(self):
                parti, corpo = self._istruzione()
                if len(parti) == 2:
                    fake.collezioni.setdefault(parti[1], 0)
                elif len(parti) == 3 and parti[2] == "points" and parti[1] in fake.collezioni:
                    fake.collezioni[parti[1]] += len(corpo["points"])
                else:
                    return self._rispondi({"status": "not found"}, 404)
                self._rispondi({"result": True})

            def do_POST(self):
                parti, _ = self._istruzione()
                if len(parti) == 4 and parti[2:] == ["points", "count"] and parti[1] in fake.collezioni:
                    self._rispondi({"result": {"count": fake.collezioni[parti[1]]}})
                else:
                    self._rispondi({"status": "not found"}, 404)

            def do_DELETE(self):
                parti, _ = self._istruzione()
                if len(parti) == 2 and fake.collezioni.pop(parti[1], None) is not None:
                    self._rispondi({"result": True})
                else:
                    self._rispondi({"status": "not found"}, 404)

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._server.server_address[1]}"
        self._thread = threading.Thread(target=lambda: self._server.serve_forever(poll_interval=0.02), daemon=True)
        self._thread.start()

    def chiudi(self):
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=5)


@pytest.fixture
def fake_qdrant():
    fake = FakeQdrant({nome: 10 + i for i, nome in enumerate(PROTETTE)})
    yield fake
    fake.chiudi()


@pytest.fixture
def client(fake_qdrant):
    c = QdrantTestClient(fake_qdrant.url, RUN)
    yield c
    c.chiudi()


NOMI_RIFIUTATI = [
    *PROTETTE,
    "",
    "CRB_l2c_test_",
    f"{PREFISSO}{ALTRA_RUN}_docs",
    f"{PREFISSO}{RUN}",
    f"{PREFISSO}{RUN}_",
    f"{PREFISSO}{RUN}_Maiuscole",
    f"{PREFISSO}{RUN}_../CRB_helios",
    f"{PREFISSO}{RUN}_docs\n",
    f"x{PREFISSO}{RUN}_docs",
]
OPERAZIONI = ["crea", "inserisci", "conteggio", "esiste", "elimina"]


def _chiama(client, operazione, nome):
    args = (nome, 1) if operazione == "inserisci" else (nome,)
    return getattr(client, operazione)(*args)


@pytest.mark.parametrize("operazione", OPERAZIONI)
@pytest.mark.parametrize("nome", NOMI_RIFIUTATI)
def test_client_rifiuta_nome_protetto(client, fake_qdrant, nome, operazione):
    with pytest.raises(ProtectedCollectionError):
        _chiama(client, operazione, nome)
    assert fake_qdrant.richieste == []  # rejected before any HTTP call


def test_client_accetta_nome_proprio(client, fake_qdrant):
    nome = f"{PREFISSO}{RUN}_docs_1"
    client.crea(nome)
    client.inserisci(nome, 3)
    assert client.conteggio(nome) == 3
    assert client.esiste(nome)
    client.elimina(nome)
    assert not client.esiste(nome)


def test_pulizia_solo_run_corrente(client, fake_qdrant):
    proprie = [f"{PREFISSO}{RUN}_a", f"{PREFISSO}{RUN}_b_2"]
    altra = f"{PREFISSO}{ALTRA_RUN}_a"
    for nome in (*proprie, altra):
        fake_qdrant.collezioni[nome] = 1
    protette_prima = {n: fake_qdrant.collezioni[n] for n in PROTETTE}

    assert client.avanzi_di_altre_sessioni() == [altra]
    assert sorted(client.pulisci()) == sorted(proprie)

    assert altra in fake_qdrant.collezioni
    assert not any(n in fake_qdrant.collezioni for n in proprie)
    assert {n: fake_qdrant.collezioni[n] for n in PROTETTE} == protette_prima
    assert [m for m, _ in fake_qdrant.richieste if m == "DELETE"] == ["DELETE", "DELETE"]


def test_snapshot_rileva_modifica(fake_qdrant):
    with amb02.nuovo_http() as http:
        snapshot = amb02.Snapshot.scatta(http, fake_qdrant.url)
        assert snapshot.differenze(http) == []

        fake_qdrant.collezioni["CRB_helios"] += 5
        assert snapshot.differenze(http) == ["CRB_helios: 12 punti prima, 17 dopo"]

        fake_qdrant.collezioni["CRB_helios"] -= 5
        del fake_qdrant.collezioni["project_docs"]
        fake_qdrant.collezioni["nuova"] = 1
        assert snapshot.differenze(http) == [
            "nuova: comparsa (ora 1 punti)",
            "project_docs: sparita (prima 16 punti)",
        ]


def test_snapshot_ignora_collection_di_test(fake_qdrant):
    with amb02.nuovo_http() as http:
        snapshot = amb02.Snapshot.scatta(http, fake_qdrant.url)
        fake_qdrant.collezioni[f"{PREFISSO}{RUN}_x"] = 4
        assert snapshot.differenze(http) == []


def test_snapshot_usa_solo_get(fake_qdrant):
    with amb02.nuovo_http() as http:
        amb02.Snapshot.scatta(http, fake_qdrant.url).differenze(http)
    assert {metodo for metodo, _ in fake_qdrant.richieste} == {"GET"}


def test_snapshot_tollera_collection_rimossa_tra_le_due_chiamate(fake_qdrant):
    fake_qdrant.fantasmi.add("sparisce")
    with amb02.nuovo_http() as http:
        assert "sparisce" not in amb02.Snapshot.scatta(http, fake_qdrant.url).prima


def test_client_http_ignora_il_proxy_dell_ambiente(fake_qdrant, monkeypatch):
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:9")
    monkeypatch.setenv("http_proxy", "http://127.0.0.1:9")
    monkeypatch.delenv("NO_PROXY", raising=False)
    monkeypatch.delenv("no_proxy", raising=False)
    with amb02.nuovo_http() as http:
        assert "CRB_helios" in amb02.leggi_collezioni(http, fake_qdrant.url)


def test_sessione_fallisce_se_collection_cambia(tmp_path, fake_qdrant):
    sorgente = (
        "import httpx, pytest\n\n"
        "@pytest.mark.qdrant\n"
        "def test_x():\n"
        f"    httpx.put('{fake_qdrant.url}/collections/CRB_helios/points', json={{'points': [{{'id': 1, 'vector': [0]}}]}})\n"
    )
    r = amb02.lancia_pytest_isolato(tmp_path, sorgente, {"LIMET2_TEST_QDRANT_URL": fake_qdrant.url})
    uscita = r.stdout + r.stderr
    assert r.returncode != 0, uscita
    assert "CRB_helios: 12 punti prima, 13 dopo" in uscita


def test_sessione_senza_modifiche_passa(tmp_path, fake_qdrant):
    sorgente = (
        "import pytest\n\n"
        "@pytest.mark.qdrant\n"
        "def test_x(qdrant_test_client):\n"
        "    nome = f'CRB_l2c_test_{qdrant_test_client.run_id}_prova'\n"
        "    qdrant_test_client.crea(nome)\n"
        "    qdrant_test_client.inserisci(nome, 2)\n"
    )
    r = amb02.lancia_pytest_isolato(tmp_path, sorgente, {"LIMET2_TEST_QDRANT_URL": fake_qdrant.url})
    assert r.returncode == 0, r.stdout + r.stderr
    assert not [n for n in fake_qdrant.collezioni if n.startswith(PREFISSO)]  # cleaned up at session end


def test_sessione_senza_test_qdrant_non_tocca_qdrant(tmp_path, fake_qdrant):
    sorgente = "def test_x():\n    pass\n"
    r = amb02.lancia_pytest_isolato(tmp_path, sorgente, {"LIMET2_TEST_QDRANT_URL": fake_qdrant.url})
    assert r.returncode == 0, r.stdout + r.stderr
    assert fake_qdrant.richieste == []


def test_avanzi_di_altre_sessioni_solo_avviso(tmp_path, fake_qdrant):
    avanzo = f"{PREFISSO}{ALTRA_RUN}_vecchia"
    fake_qdrant.collezioni[avanzo] = 1
    sorgente = "import pytest\n\n@pytest.mark.qdrant\ndef test_x(qdrant_test_client):\n    pass\n"
    r = amb02.lancia_pytest_isolato(tmp_path, sorgente, {"LIMET2_TEST_QDRANT_URL": fake_qdrant.url})
    uscita = r.stdout + r.stderr
    assert r.returncode == 0, uscita
    assert avanzo in uscita
    assert avanzo in fake_qdrant.collezioni  # never deleted by another session


SORGENTE_RUN_ID = (
    "import os, re\n\n"
    "def test_x(run_id):\n"
    "    assert re.fullmatch('[0-9a-f]{8}', run_id)\n"
    "    assert os.environ['PYTHONDONTWRITEBYTECODE'] == '1'\n"
)


def test_run_id_e_niente_bytecode(tmp_path):
    r = amb02.lancia_pytest_isolato(tmp_path, SORGENTE_RUN_ID, {"PYTHONDONTWRITEBYTECODE": "0"})
    assert r.returncode == 0, r.stdout + r.stderr


def _sessione_con_plugin(tmp_path, corpo_test: str):
    """tmp/plugins/limet2-copilot/ + tmp/tests/ with a copy of the conftest, as in the repo layout."""
    plugin = tmp_path / "plugins" / "limet2-copilot"
    plugin.mkdir(parents=True)
    (plugin / "a.txt").write_text("uno", encoding="utf-8")
    (plugin / "b.txt").write_text("due", encoding="utf-8")
    cartella = tmp_path / "tests"
    cartella.mkdir()
    sorgente = f"def test_x(albero_plugin_invariato):\n    p = albero_plugin_invariato\n{corpo_test}\n"
    return amb02.lancia_pytest_isolato(cartella, sorgente, {}), plugin


def test_albero_plugin_invariato_passa_se_nulla_cambia(tmp_path):
    r, _ = _sessione_con_plugin(tmp_path, "    assert (p / 'a.txt').read_text() == 'uno'")
    assert r.returncode == 0, r.stdout + r.stderr


@pytest.mark.parametrize(
    ("corpo", "atteso"),
    [
        ("    (p / 'nuovo.txt').write_text('x')", "creato: nuovo.txt"),
        ("    (p / 'a.txt').unlink()", "cancellato: a.txt"),
        ("    (p / 'b.txt').write_text('cambiato')", "modificato: b.txt"),
        ("    (p / 'sub').mkdir(); (p / 'sub' / 'c.txt').write_text('x')", "creato: sub/c.txt"),
    ],
)
def test_albero_plugin_invariato_fallisce_se_cambia(tmp_path, corpo, atteso):
    r, _ = _sessione_con_plugin(tmp_path, corpo)
    uscita = r.stdout + r.stderr
    assert r.returncode != 0, uscita
    assert atteso in uscita


def test_servizio_disponibile_qdrant(fake_qdrant, monkeypatch):
    monkeypatch.setenv("LIMET2_TEST_QDRANT_URL", fake_qdrant.url + "/")
    assert amb02.servizio_disponibile("qdrant") == (True, f"Qdrant non raggiungibile su {fake_qdrant.url}")
    monkeypatch.setenv("LIMET2_TEST_QDRANT_URL", "http://127.0.0.1:9")
    ok, motivo = amb02.servizio_disponibile("qdrant")
    assert not ok and "http://127.0.0.1:9" in motivo


def test_servizio_disponibile_ollama(fake_ollama, monkeypatch):
    monkeypatch.setenv("LIMET2_TEST_OLLAMA_URL", fake_ollama.url)
    assert amb02.servizio_disponibile("ollama")[0] is True
    monkeypatch.setenv("LIMET2_TEST_OLLAMA_URL", "http://127.0.0.1:9")
    assert amb02.servizio_disponibile("ollama")[0] is False


def test_servizio_disponibile_copilot(monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))
    assert amb02.servizio_disponibile("copilot")[0] is False


def test_servizio_disponibile_postgres(fake_qdrant, monkeypatch):
    monkeypatch.delenv("LIMET2_TEST_POSTGRES_URL", raising=False)
    assert amb02.servizio_disponibile("postgres")[0] is False
    porta = fake_qdrant.url.rsplit(":", 1)[1]
    monkeypatch.setenv("LIMET2_TEST_POSTGRES_URL", f"postgresql://u:p@127.0.0.1:{porta}/db")
    assert amb02.servizio_disponibile("postgres")[0] is True
    monkeypatch.setenv("LIMET2_TEST_POSTGRES_URL", "postgresql://u:p@127.0.0.1:9/db")
    assert amb02.servizio_disponibile("postgres")[0] is False


def test_servizio_sconosciuto():
    with pytest.raises(ValueError):
        amb02.servizio_disponibile("redis")


# --- real Qdrant (E2E-09): only GET on the real collections, writes only to own ones ---


@pytest.mark.qdrant
def test_reale_crea_usa_e_pulisce(qdrant_test_client):
    nome = f"{PREFISSO}{qdrant_test_client.run_id}_reale"
    qdrant_test_client.crea(nome)
    qdrant_test_client.inserisci(nome, 3)
    assert qdrant_test_client.conteggio(nome) == 3
    assert qdrant_test_client.pulisci() == [nome]
    assert not qdrant_test_client.esiste(nome)


@pytest.mark.qdrant
@pytest.mark.parametrize("nome", PROTETTE)
def test_reale_rifiuta_collection_protette(qdrant_test_client, nome):
    for operazione in OPERAZIONI:
        with pytest.raises(ProtectedCollectionError):
            _chiama(qdrant_test_client, operazione, nome)
