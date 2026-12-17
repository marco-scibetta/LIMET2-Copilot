"""Ollama embedding client against the fake server (T22: U47…U58 and friends)."""

import socket

import pytest

from fake_ollama import MODELLO, vettore
from limet2 import embed
from limet2.embed import Embedder, EmbedError, ollama_status, prefixes

GEMMA_DOC = "title: none | text: "
GEMMA_QUERY = "task: search result | query: "


@pytest.fixture
def pause(monkeypatch):
    """Records the retry waits instead of sleeping."""
    attese: list[float] = []
    monkeypatch.setattr(embed, "_sleep", attese.append)
    return attese


@pytest.fixture
def emb(fake_ollama, pause):
    return Embedder(fake_ollama.url, "embeddinggemma", 768, "30m", GEMMA_DOC, GEMMA_QUERY)


def porta_chiusa() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


# --- PR-02 -------------------------------------------------------------------------------


def test_lotti_da_32(fake_ollama, emb):
    """BUG-39: 70 texts go out as 32, 32, 6, and the vectors come back in order."""
    testi = [f"testo {i}" for i in range(70)]
    vettori = emb.embed_texts(testi, "document")
    assert [len(x) for x in fake_ollama.embed_inputs()] == [32, 32, 6]
    assert vettori == [vettore(GEMMA_DOC + t, 768) for t in testi]


def test_bug_32_solo_api_embed(fake_ollama, emb):
    """BUG-32: only ``/api/embed`` is ever called."""
    emb.embed_texts(["a", "b"], "query")
    emb.warmup()
    assert {r for r in fake_ollama.requests} == {("POST", "/api/embed")}


def test_keep_alive(fake_ollama, emb):
    emb.embed_texts(["a"], "document")
    corpo = fake_ollama.embed_bodies[0]
    assert corpo["keep_alive"] == "30m"
    assert corpo["model"] == "embeddinggemma"
    assert corpo["truncate"] is True


def test_retry_500(fake_ollama, emb, pause):
    fake_ollama.inject_embed(500, times=2)
    assert len(emb.embed_texts(["a"], "document")) == 1
    assert len(fake_ollama.embed_bodies) == 3
    assert pause == [1.0, 2.0]


def test_retry_esauriti_dopo_tre(fake_ollama, emb, pause):
    fake_ollama.inject_embed(503, times=99)
    with pytest.raises(EmbedError, match="503"):
        emb.embed_texts(["a"], "document")
    assert len(fake_ollama.embed_bodies) == 4
    assert pause == [1.0, 2.0, 4.0]


def test_errore_4xx_senza_retry(fake_ollama, emb, pause):
    fake_ollama.inject_embed(401, times=99, error="no")
    with pytest.raises(EmbedError, match="401"):
        emb.embed_texts(["a"], "document")
    assert len(fake_ollama.embed_bodies) == 1 and pause == []


def test_lotto_fallito_indice(fake_ollama, emb):
    """The error names the batch that kept failing (the second one here)."""
    fake_ollama.inject_embed(500, times=99, after=1)
    with pytest.raises(EmbedError) as e:
        emb.embed_texts([f"t{i}" for i in range(40)], "document")
    assert e.value.batch == 1
    assert "lotto 2 di 2" in str(e.value)


def test_numero_vettori_errato(fake_ollama, emb):
    fake_ollama.drop_last_vector = True
    with pytest.raises(EmbedError, match="1 vettori per 2 testi"):
        emb.embed_texts(["a", "b"], "document")


def test_dimensione_errata(fake_ollama, pause):
    e = Embedder(fake_ollama.url, "embeddinggemma", 1024)
    with pytest.raises(EmbedError, match="768 invece di 1024"):
        e.embed_texts(["a"], "document")


def test_modello_assente_messaggio(fake_ollama, pause):
    """The message names ``ollama pull`` but the client never runs it."""
    fake_ollama.strict_models = True
    e = Embedder(fake_ollama.url, "nomic-embed-text", 768)
    with pytest.raises(EmbedError, match="ollama pull nomic-embed-text"):
        e.embed_texts(["a"], "document")
    assert ("POST", "/api/pull") not in fake_ollama.requests


def test_modello_con_tag_presente(fake_ollama, pause):
    fake_ollama.strict_models = True
    assert Embedder(fake_ollama.url, MODELLO, 768).embed_texts(["a"], "document")


def test_testo_troppo_lungo_dimezza_il_lotto(fake_ollama, emb):
    """A 400 about the length halves the batch down to the single text, which then fails clearly."""
    fake_ollama.max_chars = 100
    with pytest.raises(EmbedError, match="troppo lungo"):
        emb.embed_texts(["a", "b", "x" * 500, "c"], "query")
    assert [len(x) for x in fake_ollama.embed_inputs()] == [4, 2, 2, 1]


def test_400_senza_lunghezza_non_dimezza(fake_ollama, emb):
    fake_ollama.inject_embed(400, times=99, error="invalid request")
    with pytest.raises(EmbedError, match="400"):
        emb.embed_texts(["a", "b"], "query")
    assert len(fake_ollama.embed_bodies) == 1


def test_ollama_spento_non_riprova(pause):
    e = Embedder(f"http://127.0.0.1:{porta_chiusa()}", "embeddinggemma", 768)
    with pytest.raises(EmbedError, match="avvia Ollama"):
        e.embed_texts(["a"], "document")
    assert pause == []


def test_proxy_ignorato(fake_ollama, pause, monkeypatch):
    for nome in ("HTTP_PROXY", "http_proxy", "HTTPS_PROXY", "https_proxy"):
        monkeypatch.setenv(nome, "http://127.0.0.1:9")
    monkeypatch.setenv("NO_PROXY", "")
    monkeypatch.setenv("no_proxy", "")
    e = Embedder(fake_ollama.url, "embeddinggemma", 768)
    assert len(e.embed_texts(["a"], "document")) == 1
    assert ollama_status(fake_ollama.url, "embeddinggemma")["running"]


def test_host_remoto_avvisa_host_locale_no(fake_ollama):
    avvisi: list[str] = []
    Embedder("http://127.0.0.1:11434", "m", 768, log=avvisi.append)
    Embedder("http://localhost:11434", "m", 768, log=avvisi.append)
    Embedder("http://[::1]:11434", "m", 768, log=avvisi.append)
    assert avvisi == []
    Embedder("http://gpu-box.example:11434", "m", 768, log=avvisi.append)
    assert len(avvisi) == 1 and "gpu-box.example:11434" in avvisi[0]


def test_url_non_valido():
    with pytest.raises(EmbedError, match="URL"):
        Embedder("ftp://x", "m", 768)


def test_kind_sconosciuto_e_lista_vuota(fake_ollama, emb):
    with pytest.raises(ValueError):
        emb.embed_texts(["a"], "altro")
    assert emb.embed_texts([], "document") == []
    assert fake_ollama.embed_bodies == []


def test_from_config(fake_ollama, pause):
    config = {
        "infra.ollama.url": fake_ollama.url,
        "infra.ollama.model": "nomic-embed-text",
        "cerebro.ollama.keep_alive": "5m",
    }
    e = Embedder.from_config(config)
    e.embed_texts(["a"], "query")
    corpo = fake_ollama.embed_bodies[0]
    assert corpo["keep_alive"] == "5m"
    assert corpo["input"] == ["search_query: a"]


# --- ollama_status -----------------------------------------------------------------------


@pytest.mark.parametrize(
    "vram, atteso",
    [(0, "cpu"), (1000, "gpu"), (400, "misto")],
)
def test_ps_cpu_gpu_misto(fake_ollama, vram, atteso):
    fake_ollama.ps_models = [{"name": MODELLO, "size": 1000, "size_vram": vram}]
    stato = ollama_status(fake_ollama.url, "embeddinggemma")
    assert stato["processor"] == atteso
    assert stato["running"] and stato["model_loaded"]
    assert (stato["size"], stato["size_vram"]) == (1000, vram)


def test_ps_modello_non_caricato(fake_ollama):
    fake_ollama.ps_models = [{"name": "altro:latest", "size": 10, "size_vram": 10}]
    stato = ollama_status(fake_ollama.url, "embeddinggemma")
    assert stato["running"] and not stato["model_loaded"] and stato["processor"] == "sconosciuto"


def test_ps_ollama_spento():
    stato = ollama_status(f"http://127.0.0.1:{porta_chiusa()}", "embeddinggemma", timeout=1)
    assert stato["running"] is False and stato["processor"] == "sconosciuto"


# --- PR-03 -------------------------------------------------------------------------------


def test_prefisso_documento_gemma(fake_ollama, emb):
    emb.embed_texts(["ciao"], "document")
    assert fake_ollama.embed_inputs() == [[GEMMA_DOC + "ciao"]]
    assert prefixes({})[0] == GEMMA_DOC


def test_prefisso_query_nomic():
    config = {"infra.ollama.model": "nomic-embed-text:latest"}
    assert prefixes(config) == ("search_document: ", "search_query: ")


def test_prefisso_utente_vince():
    config = {
        "infra.ollama.model": "nomic-embed-text",
        "cerebro.embedding.document_prefix": "doc> ",
        "cerebro.embedding.query_prefix": "q> ",
    }
    assert prefixes(config) == ("doc> ", "q> ")


def test_prefisso_vuoto_esplicito_vuol_dire_nessuno():
    config = {"cerebro.embedding.document_prefix": "", "cerebro.embedding.query_prefix": ""}
    assert prefixes(config) == ("", "")


def test_nomic_con_predefiniti_usa_tabella():
    """The gemma defaults do not leak onto another model."""
    doc, query = prefixes({"infra.ollama.model": "nomic-embed-text"})
    assert GEMMA_DOC not in doc and GEMMA_QUERY not in query


def test_modello_senza_tabella_nessun_prefisso():
    assert prefixes({"infra.ollama.model": "mxbai-embed-large"}) == ("", "")


def test_gemma_con_tag_mantiene_i_prefissi():
    assert prefixes({"infra.ollama.model": "embeddinggemma:latest"}) == (GEMMA_DOC, GEMMA_QUERY)
