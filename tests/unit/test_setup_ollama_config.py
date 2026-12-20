"""Setup S6 (Ollama), S7 (configuration, registry) and S8 (summary) tests (ST-08, ST-09, ST-10; U30)."""

import importlib.util
import io
import json
import os
import socket
import subprocess
import sys
from pathlib import Path

import pytest
from fake_ollama import MODELLO, FakeOllama

from limet2 import config as config_mod
from limet2 import home as home_mod

PLUGIN = Path(home_mod.PLUGIN_DIR)
SETUP = PLUGIN / "scripts" / "setup.py"


@pytest.fixture(scope="module")
def st():
    spec = importlib.util.spec_from_file_location("limet2_setup_ollama_under_test", SETUP)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = modulo
    spec.loader.exec_module(modulo)
    yield modulo
    sys.modules.pop(spec.name, None)


@pytest.fixture(autouse=True)
def ambiente_pulito(monkeypatch):
    for nome in list(os.environ):
        if nome.startswith(("LIMET2_", "QDRANT__")) or nome.lower() in ("http_proxy", "https_proxy", "no_proxy"):
            monkeypatch.delenv(nome)


@pytest.fixture
def home(tmp_path) -> Path:
    return tmp_path / "dati l2c è"


@pytest.fixture
def ollama():
    avviati: list[FakeOllama] = []

    def crea(**opzioni) -> FakeOllama:
        fake = FakeOllama(**opzioni).start()
        avviati.append(fake)
        return fake

    yield crea
    for fake in avviati:
        fake.stop()


def url_chiuso() -> str:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        porta = s.getsockname()[1]
    return f"http://127.0.0.1:{porta}"


def rapporto_doctor(*controlli: dict) -> dict:
    """A doctor ``--json`` report; each check is ``{"status", "title", "cause", ...}``."""
    conteggi = {s: sum(c["status"] == s for c in controlli) for s in ("ok", "warn", "error", "info")}
    return {"home": "x", "project": None, "checks": list(controlli), "summary": conteggi,
            "exit_code": 1 if conteggi["error"] else 0}  # fmt: skip


class Amb:
    """A context with a controllable terminal, installer, ``which``, clock and venv interpreter."""

    def __init__(self, st, home, monkeypatch, *, sistema="Linux", macchina="x86_64"):
        self.st, self.home, self.monkeypatch = st, home, monkeypatch
        self.sistema, self.macchina = sistema, macchina
        self.uscita = io.StringIO()
        self.tty, self.risposta, self.codice_install = True, "s", 0
        self.installato: str | None = None
        self.installazioni: list[tuple[str, ...]] = []
        self.domande: list[str] = []
        self.attese: list[float] = []
        self.dopo_install = None
        self.su_attesa = None
        self.http = st.richiesta_http
        self.chiamate: list[list[str]] = []
        self.doctor = None  # canned doctor report (dict) or a ready ``Risultato``; None = all ok
        # a refused loopback connection takes ~2 s on Windows: keep the post-install polling short
        monkeypatch.setattr(st, "ATTESA_OLLAMA", 3.0)

    def punta_a(self, url: str) -> None:
        self.monkeypatch.setenv("LIMET2_INFRA__OLLAMA__URL", url)

    def chiedi(self, testo: str) -> str:
        self.domande.append(testo)
        if isinstance(self.risposta, BaseException):
            raise self.risposta
        return self.risposta

    def installa(self, argv) -> int:
        self.installazioni.append(tuple(argv))
        if self.dopo_install:
            self.dopo_install()
        return self.codice_install

    def attendi(self, secondi: float) -> None:
        self.attese.append(secondi)
        if self.su_attesa:
            self.su_attesa()

    def run(self, cmd, env=None, **opzioni):
        """The venv interpreter: ``limet2.config`` runs in this process instead of a subprocess."""
        self.chiamate.append(list(cmd))
        if cmd[1:2] == ["-c"] and "limet2.config" in cmd[2]:
            assert cmd[3] == str(PLUGIN / "lib")
            out, err = io.StringIO(), io.StringIO()
            from contextlib import redirect_stderr, redirect_stdout

            with redirect_stdout(out), redirect_stderr(err):
                codice = config_mod.main(cmd[4:])
            return self.st.Risultato(codice, out.getvalue(), err.getvalue())
        if cmd[1:2] == ["-c"] and "limet2.doctor" in cmd[2]:
            assert cmd[3] == str(PLUGIN / "lib") and cmd[4:] == ["--json"]
            if isinstance(self.doctor, self.st.Risultato):
                return self.doctor
            rapporto = self.doctor or rapporto_doctor()
            return self.st.Risultato(1 if rapporto["summary"]["error"] else 0, json.dumps(rapporto), "")
        raise AssertionError(f"comando inatteso: {cmd}")

    def ctx(self, **opzioni):
        ctx = self.st.Ctx(
            paths=home_mod.paths(self.home),
            opts=self.st.Opzioni(**opzioni),
            log=self.st.Log(out=self.uscita),
            plugin_dir=PLUGIN,
            run=self.run,
            http=lambda *a, **k: self.http(*a, **k),
            port_free=lambda porta: True,
            system=self.sistema,
            machine=self.macchina,
            interattivo=lambda: self.tty,
            chiedi=self.chiedi,
            installa=self.installa,
            trova=lambda nome: self.installato,
            attendi=self.attendi,
        )
        return ctx

    def con_venv(self, ctx):
        home_mod.ensure_dirs(ctx.paths)
        python = self.st.python_venv(ctx)
        python.parent.mkdir(parents=True, exist_ok=True)
        python.write_bytes(b"")
        return ctx

    @property
    def testo(self) -> str:
        return self.uscita.getvalue()


@pytest.fixture
def amb(st, home, monkeypatch):
    return Amb(st, home, monkeypatch)


def passo(st, id_passo):
    return next(p for p in st.PASSI if p.id == id_passo)


# --- the reader reads the Ollama keys too ---------------------------------------


def test_lettore_chiavi_ollama_dal_file(st, tmp_path):
    file = tmp_path / "config.yaml"
    file.write_text(
        "infra:\n  ollama:\n    url: 'http://127.0.0.1:11555'\n    model: nomic-embed-text\n    dim: 384\n", encoding="utf-8"
    )
    infra = st.leggi_infra(file, {})
    assert (infra.ollama_url, infra.ollama_model, infra.ollama_dim) == ("http://127.0.0.1:11555", "nomic-embed-text", 384)
    assert infra.avvisi == ()


def test_lettore_default_ollama(st, tmp_path):
    infra = st.leggi_infra(tmp_path / "manca.yaml", {})
    assert (infra.ollama_url, infra.ollama_model, infra.ollama_dim) == ("http://127.0.0.1:11434", "embeddinggemma", 768)


def test_lettore_variabili_ollama(st, tmp_path):
    ambiente = {
        "LIMET2_INFRA__OLLAMA__URL": "http://127.0.0.1:1",
        "LIMET2_INFRA__OLLAMA__MODEL": "bge-m3",
        "LIMET2_INFRA__OLLAMA__DIM": "1024",
    }
    infra = st.leggi_infra(tmp_path / "manca.yaml", ambiente)
    assert (infra.ollama_url, infra.ollama_model, infra.ollama_dim) == ("http://127.0.0.1:1", "bge-m3", 1024)


@pytest.mark.parametrize("riga", ["dim: 0", "dim: abc", "dim: -3", "model: ''", "url: ftp://x"])
def test_lettore_valori_ollama_non_validi_danno_il_predefinito(st, tmp_path, riga):
    file = tmp_path / "config.yaml"
    file.write_text(f"infra:\n  ollama:\n    {riga}\n", encoding="utf-8")
    infra = st.leggi_infra(file, {})
    assert (infra.ollama_url, infra.ollama_model, infra.ollama_dim) == ("http://127.0.0.1:11434", "embeddinggemma", 768)
    assert any("infra.ollama" in a for a in infra.avvisi)


# --- S6 -------------------------------------------------------------------------


def test_s6_nei_passi_dopo_s5(st):
    ids = [p.id for p in st.PASSI]
    assert ids == ["S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8"]
    assert passo(st, "S6").dipende == ("S2",) and passo(st, "S7").dipende == ("S2", "S3")


def test_ollama_presente_nessun_pull(st, amb, ollama):
    fake = ollama()
    amb.punta_a(fake.url)
    ctx = amb.ctx()
    esito = passo(st, "S6").check(ctx)
    assert esito.stato == st.OK, esito
    assert esito.messaggi == (
        f"Ollama 0.12.0 su {fake.url}",
        "modello embeddinggemma presente",
        "embedding di prova: 768 dimensioni",
    )
    assert ("POST", "/api/pull") not in fake.requests and ("POST", "/api/embed") in fake.requests
    assert passo(st, "S6").apply(ctx).stato == st.OK
    assert ("POST", "/api/pull") not in fake.requests and amb.installazioni == []


@pytest.mark.parametrize("versione", ["0.11.9", "0.10.0", "0.9.99"])
def test_ollama_versione_minima(st, amb, ollama, versione):
    fake = ollama(version=versione)
    amb.punta_a(fake.url)
    esito = passo(st, "S6").apply(amb.ctx())
    assert esito.stato == st.ERRORE
    assert esito.messaggi == (f"Ollama ≥ 0.11.10 richiesto, trovato {versione}",)
    assert any("non aggiorna Ollama da solo" in r for r in esito.rimedi)
    assert amb.installazioni == [] and ("POST", "/api/pull") not in fake.requests


@pytest.mark.parametrize("versione", ["0.11.10", "0.12.0", "0.40.16", "1.0.0", "0.12.0-rc1"])
def test_ollama_versioni_accettate(st, amb, ollama, versione):
    fake = ollama(version=versione)
    amb.punta_a(fake.url)
    assert passo(st, "S6").check(amb.ctx()).stato == st.OK


def test_ollama_versione_illeggibile(st, amb, ollama):
    fake = ollama(version="dev")
    amb.punta_a(fake.url)
    esito = passo(st, "S6").check(amb.ctx())
    assert esito.stato == st.ERRORE and "non è leggibile" in esito.messaggi[0]


def test_ollama_pull_modello_mancante(st, amb, ollama):
    fake = ollama(models=())
    amb.punta_a(fake.url)
    ctx = amb.ctx()
    esito = passo(st, "S6").check(ctx)
    assert esito.stato == st.DA_FARE and ("POST", "/api/pull") not in fake.requests
    esito = passo(st, "S6").apply(ctx)
    assert esito.stato == st.OK, esito
    assert ("POST", "/api/pull") in fake.requests
    assert "modello embeddinggemma scaricato" in esito.messaggi
    assert "pulling embeddinggemma: 50%" in amb.testo and "pulling embeddinggemma: 100%" in amb.testo
    assert "embeddinggemma:latest" in fake.models


def test_ollama_pull_richiede_conferma_se_non_tty(st, amb, ollama):
    fake = ollama(models=())
    amb.punta_a(fake.url)
    amb.tty = False
    esito = passo(st, "S6").apply(amb.ctx(yes=True))
    assert esito.stato == st.ERRORE
    assert any("non confermato" in m for m in esito.messaggi)
    assert ("POST", "/api/pull") not in fake.requests
    assert amb.domande == []


def test_ollama_pull_richiede_flag_o_risposta_esplicita(st, amb, ollama):
    fake = ollama(models=())
    amb.punta_a(fake.url)
    amb.risposta = "n"
    esito = passo(st, "S6").apply(amb.ctx())
    assert esito.stato == st.ERRORE
    assert ("POST", "/api/pull") not in fake.requests

    amb.tty = False
    esito = passo(st, "S6").apply(amb.ctx(confirm_model_download=True))
    assert esito.stato == st.OK
    assert ("POST", "/api/pull") in fake.requests


def test_setup_parser_conferma_download_modello_separata(st):
    assert st.analizza([]).confirm_model_download is False
    assert st.analizza(["--confirm-model-download"]).confirm_model_download is True


def test_pull_interrotto_si_ripete_al_riavvio(st, amb, ollama):
    fake = ollama(models=())
    amb.punta_a(fake.url)
    chiamate = []

    def interrotto(url, modello, avanza):
        chiamate.append(modello)
        avanza({"status": "pulling x", "total": 100, "completed": 10})
        return "connection reset"

    ctx = amb.ctx()
    ctx.scarica = interrotto
    esito = passo(st, "S6").apply(ctx)
    assert esito.stato == st.ERRORE and any("connection reset" in m for m in esito.messaggi)
    assert any("il download riparte" in r for r in esito.rimedi)
    ctx.scarica = st.scarica_modello
    assert passo(st, "S6").apply(ctx).stato == st.OK
    assert chiamate == ["embeddinggemma"] and ("POST", "/api/pull") in fake.requests


def test_dimensione_768(st, amb, ollama):
    fake = ollama(dimension=384)
    amb.punta_a(fake.url)
    esito = passo(st, "S6").check(amb.ctx())
    assert esito.stato == st.ERRORE
    assert "384 dimensioni, ma infra.ollama.dim è 768" in esito.messaggi[0]
    assert any("--force" in r for r in esito.rimedi)


def test_dimensione_configurata(st, amb, ollama, monkeypatch):
    fake = ollama(dimension=384)
    amb.punta_a(fake.url)
    monkeypatch.setenv("LIMET2_INFRA__OLLAMA__DIM", "384")
    assert passo(st, "S6").check(amb.ctx()).stato == st.OK


def test_modello_con_tag_e_senza(st, amb, ollama, monkeypatch):
    fake = ollama(models=("nomic-embed-text:latest", "embeddinggemma:300m"))
    amb.punta_a(fake.url)
    monkeypatch.setenv("LIMET2_INFRA__OLLAMA__MODEL", "nomic-embed-text")
    assert passo(st, "S6").check(amb.ctx()).stato == st.OK
    monkeypatch.setenv("LIMET2_INFRA__OLLAMA__MODEL", "embeddinggemma:300m")
    assert passo(st, "S6").check(amb.ctx()).stato == st.OK
    monkeypatch.setenv("LIMET2_INFRA__OLLAMA__MODEL", "embeddinggemma")  # = embeddinggemma:latest, not installed
    assert passo(st, "S6").check(amb.ctx()).stato == st.DA_FARE


def test_localhost_diventa_127_0_0_1(st, amb, ollama):
    fake = ollama()
    assert st._url_ollama("http://localhost:11434/") == "http://127.0.0.1:11434"
    assert st._url_ollama("http://LOCALHOST/") == "http://127.0.0.1"
    assert st._url_ollama("http://altro.example:1/") == "http://altro.example:1"
    amb.punta_a(fake.url.replace("127.0.0.1", "localhost"))
    esito = passo(st, "S6").check(amb.ctx())
    assert esito.stato == st.OK and esito.messaggi[0] == f"Ollama 0.12.0 su {fake.url}"


@pytest.mark.parametrize(
    ("sistema", "macchina", "comando"),
    [
        ("Linux", "x86_64", "curl -fsSL https://ollama.com/install.sh | sh"),
        ("Windows", "AMD64", "irm https://ollama.com/install.ps1 | iex"),
    ],
)
def test_ollama_assente_yes_non_installa(st, home, monkeypatch, sistema, macchina, comando):
    amb = Amb(st, home, monkeypatch, sistema=sistema, macchina=macchina)
    amb.punta_a(url_chiuso())
    amb.tty = False
    esito = passo(st, "S6").apply(amb.ctx(yes=True))
    assert esito.stato == st.ERRORE
    assert "Ollama non è installato" in esito.messaggi[0] and any("--yes non basta" in m for m in esito.messaggi)
    assert any(comando in r for r in esito.rimedi)
    assert amb.installazioni == [] and amb.domande == []


def test_ollama_assente_con_yes_e_terminale_non_installa(st, amb):
    amb.punta_a(url_chiuso())
    esito = passo(st, "S6").apply(amb.ctx(yes=True))  # a terminal is available: --yes is still not a confirmation
    assert len(amb.domande) == 1 and amb.installazioni == [("sh", "-c", "curl -fsSL https://ollama.com/install.sh | sh")]
    assert esito.stato == st.ERRORE  # nothing answers after the fake installer


def test_ollama_assente_check_non_chiede_ne_installa(st, amb):
    amb.punta_a(url_chiuso())
    esito = passo(st, "S6").check(amb.ctx())
    assert esito.stato == st.DA_FARE and any("install.sh" in m for m in esito.messaggi)
    assert amb.installazioni == [] and amb.domande == []


def test_ollama_installato_dopo_conferma(st, amb, ollama, monkeypatch):
    fake = ollama()
    amb.punta_a(fake.url)
    pronto = {"si": False}
    reale = st.richiesta_http
    amb.http = lambda *a, **k: reale(*a, **k) if pronto["si"] else None
    amb.dopo_install = lambda: None
    amb.su_attesa = lambda: pronto.update(si=len(amb.attese) >= 2)  # the service needs a few seconds
    monkeypatch.setattr(st, "ATTESA_OLLAMA", 30.0)
    esito = passo(st, "S6").apply(amb.ctx())
    assert esito.stato == st.OK, esito
    assert amb.installazioni == [("sh", "-c", "curl -fsSL https://ollama.com/install.sh | sh")]
    assert "Ollama installato" in esito.messaggi and amb.attese == [3.0, 3.0]
    assert "curl -fsSL https://ollama.com/install.sh | sh" in amb.testo  # shown before running


def test_installazione_windows_usa_il_comando_ufficiale(st, home, monkeypatch, ollama):
    amb = Amb(st, home, monkeypatch, sistema="Windows", macchina="AMD64")
    fake = ollama()
    amb.punta_a(fake.url)
    pronto = {"si": False}
    reale = st.richiesta_http
    amb.http = lambda *a, **k: reale(*a, **k) if pronto["si"] else None
    amb.dopo_install = lambda: pronto.update(si=True)
    assert passo(st, "S6").apply(amb.ctx()).stato == st.OK
    (argv,) = amb.installazioni
    assert argv[0] == "powershell" and argv[-1] == "irm https://ollama.com/install.ps1 | iex"


@pytest.mark.parametrize("risposta", ["", "n", "no", "N", "forse", EOFError(), KeyboardInterrupt()])
def test_installazione_non_confermata(st, amb, risposta):
    amb.punta_a(url_chiuso())
    amb.risposta = risposta
    esito = passo(st, "S6").apply(amb.ctx())
    assert esito.stato == st.ERRORE and "non confermata" in esito.messaggi[0]
    assert amb.installazioni == [] and any("install.sh" in r for r in esito.rimedi)


@pytest.mark.parametrize("risposta", ["s", "S", "si", "sì", "y", "yes", " s "])
def test_installazione_risposte_di_conferma(st, amb, risposta):
    amb.punta_a(url_chiuso())
    amb.risposta = risposta
    passo(st, "S6").apply(amb.ctx())
    assert len(amb.installazioni) == 1


def test_installatore_fallito(st, amb):
    amb.punta_a(url_chiuso())
    amb.codice_install = 7
    esito = passo(st, "S6").apply(amb.ctx())
    assert esito.stato == st.ERRORE and "codice 7" in esito.messaggi[0] and amb.attese == []


def test_installato_ma_non_risponde_non_reinstalla(st, amb):
    amb.punta_a(url_chiuso())
    amb.installato = "/usr/local/bin/ollama"
    esito = passo(st, "S6").apply(amb.ctx())
    assert esito.stato == st.ERRORE and "installato ma non risponde" in esito.messaggi[0]
    assert amb.installazioni == [] and amb.domande == []


def test_ollama_esterno_non_raggiungibile_non_installa(st, amb):
    amb.punta_a("http://ollama.example.invalid:11434")
    amb.http = lambda *a, **k: None
    esito = passo(st, "S6").apply(amb.ctx())
    assert esito.stato == st.ERRORE and any("infra.ollama.url" in r for r in esito.rimedi)
    assert amb.installazioni == [] and amb.domande == []


def test_ollama_macos_solo_il_link(st, home, monkeypatch):
    # macOS is not supported (DC-31): no official command, only the download link.
    amb = Amb(st, home, monkeypatch, sistema="Darwin", macchina="arm64")
    amb.punta_a(url_chiuso())
    esito = passo(st, "S6").apply(amb.ctx())
    assert esito.stato == st.ERRORE and any(st.LINK_OLLAMA in r for r in esito.rimedi)
    assert amb.installazioni == [] and amb.domande == []


def test_risposta_che_non_e_ollama(st, amb):
    amb.punta_a("http://127.0.0.1:9")
    amb.http = lambda metodo, url, corpo=None, **k: (200, b"<html>benvenuto</html>")
    esito = passo(st, "S6").check(amb.ctx())
    assert esito.stato == st.ERRORE and "non sembra Ollama" in esito.messaggi[0]


def test_embedding_di_prova_in_errore(st, amb, ollama):
    fake = ollama()
    amb.punta_a(fake.url)
    reale = st.richiesta_http

    def http(metodo, url, corpo=None, **k):
        if url.endswith("/api/embed"):
            return 400, b'{"error": "model does not support embeddings"}'
        return reale(metodo, url, corpo, **k)

    amb.http = http
    esito = passo(st, "S6").check(amb.ctx())
    assert esito.stato == st.ERRORE and "does not support embeddings" in esito.messaggi[0]


def test_embedding_ha_timeout_lungo(st, amb, ollama):
    fake = ollama()
    amb.punta_a(fake.url)
    reale = st.richiesta_http
    timeout = {}

    def http(metodo, url, corpo=None, **k):
        timeout[url.rsplit("/", 1)[1]] = k.get("timeout")
        return reale(metodo, url, corpo, **k)

    amb.http = http
    passo(st, "S6").check(amb.ctx())
    assert timeout["embed"] == st.TIMEOUT_EMBED and timeout["embed"] > 60 and timeout["tags"] is None


def test_loopback_senza_proxy(st, ollama, monkeypatch):
    fake = ollama()
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:9")  # nothing listens there
    monkeypatch.setenv("http_proxy", "http://127.0.0.1:9")
    stato, corpo = st.richiesta_http("GET", fake.url + "/api/tags")
    assert stato == 200 and MODELLO in corpo.decode("utf-8")


def test_richiesta_http_senza_risposta_e_errori(st, ollama):
    assert st.richiesta_http("GET", url_chiuso() + "/api/tags") is None
    fake = ollama()
    stato, corpo = st.richiesta_http("GET", fake.url + "/api/inesistente")
    assert stato == 404 and b"not found" in corpo


def test_scarica_modello_in_streaming(st, ollama):
    fake = ollama(models=())
    eventi = []
    assert st.scarica_modello(fake.url, "embeddinggemma", eventi.append) is None
    assert [e["status"] for e in eventi][-1] == "success" and eventi[1]["completed"] == 50
    assert st.scarica_modello(url_chiuso(), "x", eventi.append) is not None


def test_avanzamento_una_riga_ogni_10_percento(st):
    uscita = io.StringIO()
    avanza = st._Avanzamento(st.Log(out=uscita))
    avanza({"status": "pulling manifest"})
    avanza({"status": "pulling manifest"})
    for fatto in range(0, 101):
        avanza({"status": "pulling abc", "total": 622_000_000, "completed": fatto * 6_220_000})
    righe = uscita.getvalue().splitlines()
    assert righe[0].endswith("pulling manifest") and len(righe) == 1 + 11
    assert "100% (622 di 622 MB)" in righe[-1]


# --- S7 -------------------------------------------------------------------------

DEFAULT_ATTESI = {
    "infra.qdrant.port": 6433,
    "infra.qdrant.managed": True,
    "infra.ollama.url": "http://127.0.0.1:11434",
    "infra.ollama.model": "embeddinggemma",
    "infra.ollama.dim": 768,
}


def test_config_scritta_se_assente(st, amb):
    ctx = amb.con_venv(amb.ctx())
    esito = passo(st, "S7").check(ctx)
    assert esito.stato == st.DA_FARE and len(esito.messaggi) == 2
    esito = passo(st, "S7").apply(ctx)
    assert esito.stato == st.OK, esito
    assert esito.messaggi == ("config.yaml scritto con i valori predefiniti", "projects.json creato vuoto")
    cfg = config_mod.load(amb.home)
    for chiave, valore in DEFAULT_ATTESI.items():
        assert cfg[chiave] == valore, chiave
    assert json.loads(ctx.paths.projects.read_text(encoding="utf-8")) == {}
    assert not ctx.paths.secrets.exists()
    assert passo(st, "S7").check(ctx).stato == st.OK


def test_check_non_scrive_nulla(st, amb):
    ctx = amb.ctx()  # no home, no venv
    assert passo(st, "S7").check(ctx).stato == st.DA_FARE
    assert not amb.home.exists() and amb.chiamate == []


def test_config_malformata_stop(st, amb):
    ctx = amb.con_venv(amb.ctx())
    originale = b"infra:\n  qdrant: [\n  porta: {\n"
    ctx.paths.config.write_bytes(originale)
    esito = passo(st, "S7").apply(ctx)
    assert esito.stato == st.ERRORE
    assert any(m.startswith("config.yaml riga 3") or "config.yaml riga" in m for m in esito.messaggi)
    assert any("correggi config.yaml" in r for r in esito.rimedi)
    assert ctx.paths.config.read_bytes() == originale
    assert not ctx.paths.projects.exists()
    assert passo(st, "S7").check(ctx).stato == st.ERRORE  # --check reports it too


def test_config_yaml_non_valido_alla_riga_3(st, amb):
    ctx = amb.con_venv(amb.ctx())
    ctx.paths.config.write_bytes(b"general:\n  dashboard:\n    port: 8787\n  : :\n\t- x\n")
    esito = passo(st, "S7").apply(ctx)
    assert esito.stato == st.ERRORE and any("riga" in m for m in esito.messaggi)


def test_config_esistente_invariata(st, amb):
    ctx = amb.con_venv(amb.ctx())
    personalizzata = b"# la mia\ninfra:\n  ollama:\n    model: nomic-embed-text\n    dim: 768\n"
    ctx.paths.config.write_bytes(personalizzata)
    ctx.paths.projects.write_text('{"mio": {}}\n', encoding="utf-8")
    assert passo(st, "S7").check(ctx).stato == st.OK
    assert ctx.paths.config.read_bytes() == personalizzata
    assert ctx.paths.projects.read_text(encoding="utf-8") == '{"mio": {}}\n'


def test_config_esistente_con_projects_mancante(st, amb):
    ctx = amb.con_venv(amb.ctx())
    personalizzata = b"infra:\n  ollama:\n    model: nomic-embed-text\n"
    ctx.paths.config.write_bytes(personalizzata)
    esito = passo(st, "S7").apply(ctx)
    assert esito.stato == st.OK and esito.messaggi[0] == "config.yaml già presente: non modificato"
    assert ctx.paths.config.read_bytes() == personalizzata and ctx.paths.projects.read_text(encoding="utf-8") == "{}\n"


def test_projects_esistente_non_toccato_da_apply(st, amb):
    ctx = amb.con_venv(amb.ctx())
    ctx.paths.projects.write_text('{"mio": {"root": "x"}}\n', encoding="utf-8")
    esito = passo(st, "S7").apply(ctx)
    assert esito.stato == st.OK and "projects.json creato vuoto" not in esito.messaggi
    assert ctx.paths.projects.read_text(encoding="utf-8") == '{"mio": {"root": "x"}}\n'


def test_porta_richiesta_scritta_nella_config_nuova(st, amb):
    ctx = amb.con_venv(amb.ctx(qdrant_port=6555))
    esito = passo(st, "S7").apply(ctx)
    assert esito.stato == st.OK and esito.avvisi == ()
    cfg = config_mod.load(amb.home)
    assert cfg["infra.qdrant.port"] == 6555 and cfg["infra.qdrant.url"] == "http://127.0.0.1:6555"


def test_porta_diversa_da_config_esistente_avvisa(st, amb):
    ctx = amb.con_venv(amb.ctx(qdrant_port=6555))
    ctx.paths.config.write_text("infra:\n  qdrant:\n    port: 6433\n", encoding="utf-8")
    esito = passo(st, "S7").apply(ctx)
    assert esito.stato == st.OK and any("porta 6555" in a for a in esito.avvisi)
    assert ctx.paths.config.read_text(encoding="utf-8") == "infra:\n  qdrant:\n    port: 6433\n"


def test_codice_config_reale(st, home):
    """The one-line program of S7 works with a real interpreter (it runs from the venv, not with PYTHONPATH)."""
    r = subprocess.run(
        [sys.executable, "-c", st._CODICE_CONFIG, str(PLUGIN / "lib"), "write-defaults", "--home", str(home)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env={k: v for k, v in os.environ.items() if k != "PYTHONPATH"},
    )
    assert r.returncode == 0, r.stderr
    assert "config.yaml scritto con i default" in r.stdout and home_mod.paths(home).config.is_file()


# --- S8 and the runner ----------------------------------------------------------


def passi_finti(st, stati: dict[str, tuple]):
    """One fake step per entry: ``id -> (stato, messaggi, rimedi)``."""

    class Finto(st.Passo):
        def __init__(self, id_passo, stato, messaggi, rimedi):
            self.id, self.titolo = id_passo, f"Passo {id_passo}"
            self._esito = st.Esito(stato, messaggi, rimedi)
            self.applicato = False

        def check(self, ctx):
            return self._esito

        def apply(self, ctx):
            self.applicato = True
            return self._esito

    return [Finto(i, *v) for i, v in stati.items()]


def test_riepilogo_sette_righe_ok(st, amb):
    passi = passi_finti(st, {f"S{n}": ("OK", ("fatto",), ()) for n in range(1, 8)})
    ctx = amb.ctx()
    assert st.esegui_passi(ctx, [*passi, passo(st, "S8")]) == 0
    righe_riepilogo = [r for r in amb.testo.splitlines() if r.strip().startswith("S") and " OK " in r and "Passo S" in r]
    righe_passi = [r for r in amb.testo.splitlines() if r.startswith("[S") and " OK " in r and "Passo S" in r]
    assert len(righe_riepilogo) == 7 and len(righe_passi) == 7
    assert "Prossimo passo: nessuno" in amb.testo and "Esito: OK" in amb.testo


def test_riepilogo_esito_causa_rimedio(st, amb):
    import re

    passi = passi_finti(
        st,
        {
            "S5": ("OK", ("Qdrant attivo",), ()),
            "S6": ("ERRORE", ("Ollama ≥ 0.11.10 richiesto, trovato 0.11.0",), ("aggiorna Ollama",)),
            "S7": ("SALTATO", ("saltato: S6 non è riuscito",), ()),
        },
    )
    ctx = amb.ctx()
    st.esegui_passi(ctx, [*passi, passo(st, "S8")])
    riepilogo = amb.testo.split("[S8]")[1]
    assert re.search(r"^\s*S5 OK\s+Passo S5$", riepilogo, re.M)
    assert re.search(r"^\s*S6 ERRORE\s+Passo S6$", riepilogo, re.M)
    assert re.search(r"^\s*S7 SALTATO\s+Passo S7$", riepilogo, re.M)
    assert "causa: Ollama ≥ 0.11.10 richiesto, trovato 0.11.0" in riepilogo
    assert "rimedio: aggiorna Ollama" in riepilogo
    assert "Prossimo passo: applica i rimedi indicati e rilancia il setup." in riepilogo
    assert "causa: Qdrant attivo" not in riepilogo  # an OK row has no cause


def test_riepilogo_mostra_al_massimo_tre_cause(st, amb):
    passi = passi_finti(st, {"S6": ("ERRORE", ("uno", "due", "tre", "quattro"), ("rimedio A", "rimedio B"))})
    st.esegui_passi(amb.ctx(), [*passi, passo(st, "S8")])
    riepilogo = amb.testo.split("[S8]")[1]
    righe = [r.strip() for r in riepilogo.splitlines()]
    assert [r for r in righe if r.startswith("causa:")] == ["causa: uno", "causa: due", "causa: tre"]
    assert [r for r in righe if r.startswith("rimedio:")] == ["rimedio: rimedio A", "rimedio: rimedio B"]


def test_riepilogo_nel_log_di_s2(st, amb):
    ctx = amb.ctx()
    home_mod.ensure_dirs(ctx.paths)
    log = ctx.paths.logs / "setup-prova.log"
    ctx.log.collega(log)
    st.esegui_passi(ctx, [*passi_finti(st, {"S1": ("OK", (), ())}), passo(st, "S8")])
    assert "Prossimo passo: nessuno" in log.read_text(encoding="utf-8")


def _problema(stato, titolo, causa, **extra):
    return {"status": stato, "title": titolo, "cause": causa, **extra}


def test_s8_chiama_il_doctor_e_riporta_il_sommario(st, amb):
    amb.doctor = rapporto_doctor(_problema("ok", "uv", "presente"), _problema("info", "Graphify", "non attivo"))
    ctx = amb.con_venv(amb.ctx())
    assert st.esegui_passi(ctx, [*passi_finti(st, {"S1": ("OK", (), ())}), passo(st, "S8")]) == 0
    assert sum("limet2.doctor" in c[2] for c in amb.chiamate if c[1:2] == ["-c"]) == 1
    assert "Doctor: 1 ok, 0 avvisi, 0 errori, 1 info" in amb.testo
    assert "Prossimo passo: nessuno." in amb.testo


def test_s8_doctor_in_errore_e_riportato_senza_cambiare_l_exit(st, amb):
    amb.doctor = rapporto_doctor(
        _problema("error", "Qdrant", "non raggiungibile", remedy="avvia Qdrant", command="docker start qdrant"),
        _problema("warn", "Ollama", "modello assente"),
        _problema("ok", "uv", "presente"),
    )
    ctx = amb.con_venv(amb.ctx())
    assert st.esegui_passi(ctx, [*passi_finti(st, {"S1": ("OK", (), ())}), passo(st, "S8")]) == 0
    riepilogo = amb.testo.split("[S8]")[1]
    assert "Doctor: 1 ok, 1 avvisi, 1 errori, 0 info" in riepilogo
    assert "doctor ERRORE Qdrant: non raggiungibile" in riepilogo
    assert "rimedio: avvia Qdrant" in riepilogo and "comando: docker start qdrant" in riepilogo
    assert "doctor AVVISO Ollama: modello assente" in riepilogo
    assert "uv: presente" not in riepilogo  # an ok check is not detailed
    assert "Prossimo passo: applica i rimedi indicati dal doctor." in riepilogo
    assert "Esito: OK" in amb.testo


def test_s8_doctor_non_eseguito_senza_venv(st, amb):
    ctx = amb.ctx()
    assert st.esegui_passi(ctx, [*passi_finti(st, {"S1": ("OK", (), ())}), passo(st, "S8")]) == 0
    assert amb.chiamate == []
    assert "Doctor: non eseguito" in amb.testo


def test_s8_doctor_che_non_produce_json_non_blocca_il_setup(st, amb):
    amb.doctor = st.Risultato(1, "", "Traceback\nImportError: boom")
    ctx = amb.con_venv(amb.ctx())
    assert st.esegui_passi(ctx, [*passi_finti(st, {"S1": ("OK", (), ())}), passo(st, "S8")]) == 0
    assert "Doctor: non riuscito a produrre il rapporto (ImportError: boom)" in amb.testo


def test_s8_il_testo_non_rimanda_piu_alla_0004(st, amb):
    st.esegui_passi(amb.ctx(), [*passi_finti(st, {"S1": ("OK", (), ())}), passo(st, "S8")])
    assert "0004" not in amb.testo and "arriva con" not in amb.testo


def test_exit_code_su_errore(st, amb, ollama):
    fake = ollama(version="0.11.0")
    amb.punta_a(fake.url)
    ctx = amb.ctx()
    assert st.esegui_passi(ctx, [passo(st, "S6"), passo(st, "S8")]) == st.EXIT_ERRORE
    assert "Esito: ERRORE (S6)" in amb.testo and "causa: Ollama ≥ 0.11.10 richiesto, trovato 0.11.0" in amb.testo


def test_s8_non_cambia_l_exit_se_tutto_ok(st, amb, ollama):
    fake = ollama()
    amb.punta_a(fake.url)
    assert st.esegui_passi(amb.con_venv(amb.ctx()), st.PASSI[5:]) == 0


def test_check_mostra_da_fare_nel_riepilogo(st, amb, ollama):
    fake = ollama(models=())
    amb.punta_a(fake.url)
    ctx = amb.ctx(modo="check")
    assert st.esegui_passi(ctx, st.PASSI[5:]) == 0
    assert "S6 DA FARE" in amb.testo and "Prossimo passo: rilancia il setup senza --check" in amb.testo
    assert not amb.home.exists() and ("POST", "/api/pull") not in fake.requests


def test_s7_saltato_se_s3_non_riesce(st, amb):
    passi = passi_finti(st, {"S3": ("ERRORE", ("uv sync non è riuscito",), ("rilancia",))})
    ctx = amb.ctx()
    assert st.esegui_passi(ctx, [*passi, passo(st, "S7"), passo(st, "S8")]) == st.EXIT_ERRORE
    assert "S7 SALTATO" in amb.testo and amb.chiamate == []
    assert not ctx.paths.config.exists()


def test_pipeline_s6_s7_s8_e_secondo_avvio(st, amb, ollama):
    fake = ollama(models=())
    amb.punta_a(fake.url)
    ctx = amb.con_venv(amb.ctx())
    assert st.esegui_passi(ctx, st.PASSI[5:]) == 0
    assert "Esito: OK" in amb.testo and "nulla da fare" not in amb.testo
    config = ctx.paths.config.read_bytes()
    progetti = ctx.paths.projects.read_bytes()
    stato = {p.name: p.stat().st_mtime_ns for p in (ctx.paths.config, ctx.paths.projects)}
    amb.uscita.truncate(0)
    amb.uscita.seek(0)
    ctx2 = amb.ctx()
    assert st.esegui_passi(ctx2, st.PASSI[5:]) == 0
    assert "Esito: OK, nulla da fare" in amb.testo
    assert ctx.paths.config.read_bytes() == config and ctx.paths.projects.read_bytes() == progetti
    assert {p.name: p.stat().st_mtime_ns for p in (ctx.paths.config, ctx.paths.projects)} == stato
    assert [r for r in fake.requests if r == ("POST", "/api/pull")] == [("POST", "/api/pull")]
