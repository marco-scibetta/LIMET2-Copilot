"""I07: stability of the incremental ingest on the real Qdrant (marker ``qdrant``, PR-02, PR-04, DC-14).

Only ``CRB_l2c_test_<run>_*`` collections are touched (AMB-02). Embeddings: fake Ollama.
"""

from __future__ import annotations

import pytest

from ambiente_qdrant import DIM, amb_qdrant, corpo, paragrafo  # noqa: F401  (the fixture is used by name)
from limet2 import ingest as ing, qdrant, registry
from limet2.ingest import IngestError

pytestmark = pytest.mark.qdrant


def test_un_paragrafo_cambiato_al_massimo_5_embedding(amb_qdrant):
    """A paragraph edited without changing the length of the text, in 100 chunks."""
    amb = amb_qdrant
    amb.progetto("a", n=1, indicizza=False)
    percorso = amb.scrivi("a", "a.md", corpo(100, "a"))
    amb.ingest("a")
    testo = percorso.read_text(encoding="utf-8")
    percorso.write_text(testo.replace("a37w5 ", "a37w9 "), encoding="utf-8", newline="\n")
    assert len(percorso.read_text(encoding="utf-8")) == len(testo)
    richieste = amb.embedding_richiesti()
    risultato = amb.ingest("a")
    assert 1 <= amb.embedding_richiesti() - richieste <= 5
    assert (risultato.chunks_nuovi, risultato.chunks_riusati, risultato.chunks_cancellati) == (1, 99, 1)
    assert amb.conteggio("a") == 100


def test_inserimento_all_inizio_ricalcola_i_successivi(amb_qdrant):
    """DC-14: with fixed windows, an insertion at the start moves the boundaries: the next chunks are recomputed."""
    amb = amb_qdrant
    amb.progetto("a", n=1, indicizza=False)
    percorso = amb.scrivi("a", "a.md", corpo(12, "a", parole=30))
    amb.ingest("a")
    assert amb.conteggio("a") == 4
    nuovo = paragrafo(99, "nuovo", 30) + "\n\n" + percorso.read_text(encoding="utf-8")
    percorso.write_text(nuovo, encoding="utf-8", newline="\n")
    risultato = amb.ingest("a")
    assert risultato.embedding == 5 and risultato.chunks_riusati == 0 and risultato.chunks_cancellati == 4
    assert amb.conteggio("a") == 5


def test_force_interrotto_lascia_la_vecchia_intestazione(amb_qdrant):
    """A ``--force`` that fails leaves the old header and the old points: the next run still asks for ``--force``."""
    amb = amb_qdrant
    amb.progetto("a", n=3)
    slug = registry.slugify(amb.nome("a"))
    amb.config["infra.ollama.model"] = "nomic-embed-text"
    amb.ollama.inject_embed(500, times=50)
    guasto = amb.ingest("a", force=True)
    assert guasto.errori
    assert ing.read_manifest(amb.home, slug)["model"] == "embeddinggemma"
    with pytest.raises(IngestError, match="--force"):
        amb.ingest("a")
    assert amb.conteggio("a") == 3


def test_prune_root_su_progetto_spostato(amb_qdrant):
    """``prune_root`` removes only the points of another root; points without ``root`` stay."""
    amb = amb_qdrant
    amb.progetto("a", n=3)
    radice = amb.progetti["a"]["root"]
    vettore = [0.1] * DIM
    amb.client.upsert(amb.collezione("a"), [
        {"id": 1, "vector": vettore, "payload": {"text": "vecchio", "source": "docs/vecchio.md", "root": "Z:\\altra"}},
        {"id": 2, "vector": vettore, "payload": {"text": "vecchio 2", "source": "docs/vecchio.md", "root": "Z:\\altra"}},
        {"id": 3, "vector": vettore, "payload": {"text": "senza", "source": "docs/senza.md"}},
    ])
    amb.ingest("a")
    assert amb.conteggio("a") == 6  # without prune_root nothing is touched
    risultato = amb.ingest("a", prune_root=radice)
    assert risultato.chunks_cancellati == 2
    punti = amb.payload("a")
    assert {1, 2}.isdisjoint(punti) and 3 in punti and len(punti) == 4


def test_sources_oltre_il_limite_del_facet(amb_qdrant, monkeypatch):
    """With more sources than the facet limit, ``sources`` falls back to the scroll and still counts them all."""
    amb = amb_qdrant
    amb.progetto("a", n=1, indicizza=False)
    for i in range(5):
        amb.scrivi("a", f"f{i}.md", corpo(i + 1, f"f{i}"))
    amb.ingest("a")
    atteso = {"docs/a.md": 1, **{f"docs/f{i}.md": i + 1 for i in range(5)}}
    assert amb.client.sources(amb.collezione("a")) == atteso
    monkeypatch.setattr(qdrant, "FACET_LIMIT", 3)
    assert len(amb.client.facet(amb.collezione("a"), "source", 3)) == 3
    assert amb.client.sources(amb.collezione("a")) == atteso
