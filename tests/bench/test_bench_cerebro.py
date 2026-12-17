"""B01 (TST-21): performance of the cerebro on the reference machine (SPEC-cerebro-prestazioni §16).

Not for CI: it needs the real, shared Ollama (default model ``embeddinggemma``, never pulled here)
and the Docker Qdrant, so it carries the markers ``ollama`` and ``qdrant``. It only creates
``CRB_l2c_test_<run>_*`` collections (AMB-02). Run it with ``-s`` to see the measured values:

    pytest tests/bench -m "ollama and qdrant" -s
"""

from __future__ import annotations

import json
import random
import statistics
import time
import urllib.request

import pytest

from ambiente_qdrant import amb_reale, corpo, paragrafo  # noqa: F401  (the fixture is used by name)

pytestmark = [pytest.mark.ollama, pytest.mark.qdrant, pytest.mark.slow]

# Targets for a machine with CPU only: the plugin cannot assume a GPU (SUPERVISORE, 2026-12-17)
SEARCH_P95_MS = 600
FIRST_SEARCH_S = 5.0
BIG_FILE_CHUNKS = 2_000
SOURCES_POINTS = 5_529
SOURCES_MS = 50
CHANGED_PARAGRAPH_MAX_EMBEDDINGS = 5


def _report(label: str, value: str) -> None:
    print(f"BENCH {label}: {value}")


def _unload_model(url: str, model: str) -> None:
    """Evict the model from memory (the real Ollama is shared; it reloads on the next request)."""
    body = json.dumps({"model": model, "input": "x", "keep_alive": 0}).encode()
    request = urllib.request.Request(url + "/api/embed", body, {"Content-Type": "application/json"})
    urllib.request.urlopen(request, timeout=60).read()


def _percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(len(ordered) * fraction))]


def domanda(i: int, tag: str, parole: int = 8) -> str:
    """A realistic question: a few words of a paragraph (embedding time grows with the text length)."""
    return " ".join(paragrafo(i, tag).split()[:parole])


def test_ricerca_su_tre_collection(amb_reale):
    """First (cold) search and p95 of the following ones over three collections, with short questions."""
    amb = amb_reale
    amb.progetto("b", n=50)
    amb.progetto("c", n=50)
    nome = amb.progetto("a", n=50, linked=("b", "c"))
    server = amb.server()

    _unload_model(amb.config["infra.ollama.url"], "embeddinggemma")
    tick = time.perf_counter()
    errore, dati = amb.cerca(server, domanda(7, "a"), project=nome)
    prima = time.perf_counter() - tick
    assert errore is False and dati["errors"] == [] and dati["results"]
    _report("prima ricerca a freddo", f"{prima:.2f} s (limite {FIRST_SEARCH_S} s)")

    tempi = []
    for i in range(40):
        tick = time.perf_counter()
        errore, dati = amb.cerca(server, domanda(i % 50, "bc"[i % 2]), project=nome, limit=10)
        tempi.append((time.perf_counter() - tick) * 1000)
        assert errore is False and dati["errors"] == []
    p95 = _percentile(tempi, 0.95)
    _report("ricerca 3 collection", f"p50 {statistics.median(tempi):.0f} ms, p95 {p95:.0f} ms (limite {SEARCH_P95_MS} ms)")

    lunghe = []
    for i in range(5):
        tick = time.perf_counter()
        amb.cerca(server, paragrafo(i, "a"), project=nome, limit=10)
        lunghe.append((time.perf_counter() - tick) * 1000)
    _report("ricerca con testo di 60 parole (solo informativo)", f"mediana {statistics.median(lunghe):.0f} ms")

    assert p95 < SEARCH_P95_MS
    assert prima < FIRST_SEARCH_S


def test_file_grande_e_reindex_invariato(amb_reale):
    """One file of 2,000 chunks indexes without errors; a second run embeds nothing."""
    amb = amb_reale
    amb.progetto("a", n=1, indicizza=False)
    amb.scrivi("a", "a.md", corpo(BIG_FILE_CHUNKS, "a"))

    tick = time.perf_counter()
    primo = amb.ingest("a")
    durata = time.perf_counter() - tick
    _report("file di 2.000 chunk", f"{durata:.0f} s, {primo.embedding} embedding, {len(primo.errori)} errori")
    assert not primo.errori and primo.embedding == BIG_FILE_CHUNKS
    assert amb.conteggio("a") == BIG_FILE_CHUNKS

    tick = time.perf_counter()
    secondo = amb.ingest("a")
    durata = time.perf_counter() - tick
    _report("re-index invariato", f"{durata:.1f} s, {secondo.embedding} embedding")
    assert secondo.embedding == 0 and secondo.chunks_riusati == BIG_FILE_CHUNKS and not secondo.errori


def test_un_paragrafo_cambiato(amb_reale):
    """One paragraph changed at the same length in 100 chunks: at most 5 embeddings."""
    amb = amb_reale
    amb.progetto("a", n=100)
    assert amb.conteggio("a") == 100

    testo = corpo(100, "a").replace(paragrafo(50, "a"), paragrafo(50, "z"))
    amb.scrivi("a", "a.md", testo)
    tick = time.perf_counter()
    risultato = amb.ingest("a")
    durata = time.perf_counter() - tick
    _report("un paragrafo cambiato", f"{risultato.embedding} embedding, {durata:.1f} s")
    assert not risultato.errori and 1 <= risultato.embedding <= CHANGED_PARAGRAPH_MAX_EMBEDDINGS
    assert amb.conteggio("a") == 100


def test_elenco_sorgenti_su_5529_punti(amb_reale):
    """``sources`` (what ``cerebro_list`` uses) on 5,529 points with synthetic vectors."""
    amb = amb_reale
    amb.progetto("a", n=1, indicizza=False)
    collezione = amb.collezione("a")
    dimensione = amb.config.get("infra.ollama.dim", 768)
    amb.client.ensure_collection(collezione, dimensione)
    caso = random.Random(21)
    punti = [
        {
            "id": i + 1,
            "vector": [caso.random() for _ in range(dimensione)],
            "payload": {
                "text": f"punto {i}",
                "source": f"docs/file_{i % 120}.md",
                "chunk_index": i,
                "total_chunks": SOURCES_POINTS,
                "root": "x",
            },
        }
        for i in range(SOURCES_POINTS)
    ]
    amb.client.upsert(collezione, punti)
    assert amb.conteggio("a") == SOURCES_POINTS

    tempi = []
    for _ in range(10):
        tick = time.perf_counter()
        sorgenti = amb.client.sources(collezione)
        tempi.append((time.perf_counter() - tick) * 1000)
    assert sum(sorgenti.values()) == SOURCES_POINTS and len(sorgenti) == 120
    migliore, mediano = min(tempi), statistics.median(tempi)
    _report("sources su 5.529 punti", f"min {migliore:.0f} ms, mediana {mediano:.0f} ms (limite {SOURCES_MS} ms)")
    assert mediano < SOURCES_MS
