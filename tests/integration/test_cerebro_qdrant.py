"""I02, I03: ingest and search of the cerebro on the real Qdrant (marker ``qdrant``, TST-08).

Only ``CRB_l2c_test_<run>_*`` collections are touched (AMB-02). Embeddings: fake Ollama.
"""

from __future__ import annotations

import pytest

from ambiente_qdrant import amb_qdrant, paragrafo  # noqa: F401  (the fixture is used by name)

pytestmark = pytest.mark.qdrant


def test_ingest_e_ricerca(amb_qdrant):
    """I02: ingest, exact search, incremental re-ingest with no new embeddings."""
    amb = amb_qdrant
    nome = amb.progetto("a", n=6, indicizza=False)
    primo = amb.ingest("a")
    assert not primo.errori and primo.embedding == 6
    assert amb.conteggio("a") == 6
    assert amb.client.sources(amb.collezione("a")) == {"docs/a.md": 6}

    server = amb.server()
    errore, dati = amb.cerca(server, paragrafo(3, "a"), project=nome)
    assert errore is False and dati["errors"] == []
    migliore = dati["results"][0]
    assert migliore["chunk_index"] == 3 and migliore["source"] == "docs/a.md"
    assert migliore["score"] == pytest.approx(1.0, abs=1e-4)
    assert len(dati["results"]) == 5  # default limit

    richieste = amb.embedding_richiesti()
    secondo = amb.ingest("a")
    assert secondo.embedding == 0 and secondo.chunks_riusati == 6
    assert amb.embedding_richiesti() == richieste and amb.conteggio("a") == 6


def test_linked_e_errori(amb_qdrant):
    """I03: two projects linked; when the collection of the second one goes away the first one still answers."""
    amb = amb_qdrant
    amb.progetto("b", n=3, indicizza=True)
    nome_a = amb.progetto("a", n=3, linked=("b",))
    server = amb.server()

    errore, dati = amb.cerca(server, paragrafo(1, "a"), project=nome_a, limit=20)
    assert errore is False and dati["errors"] == []
    assert {r["project"] for r in dati["results"]} == {nome_a, amb.nome("b")} and len(dati["results"]) == 6
    assert dati["results"][0]["project"] == nome_a

    amb.cliente_test.elimina(amb.collezione("b"))
    errore, dati = amb.cerca(server, paragrafo(1, "a"), project=nome_a, limit=20)
    assert errore is False
    assert {r["project"] for r in dati["results"]} == {nome_a}
    assert [e["project"] for e in dati["errors"]] == [amb.nome("b")]
    assert amb.collezione("a") != amb.collezione("b") and amb.conteggio("a") == 3
