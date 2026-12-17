"""I04: the REST client on the real Qdrant (marker ``qdrant``). Only ``CRB_l2c_test_<run>_*`` is touched."""

import pytest

from limet2 import qdrant

pytestmark = pytest.mark.qdrant

DIM = 4


def punto(i: int, source: str, **extra) -> dict:
    return {
        "id": i,
        "vector": [1.0, float(i % 5), 0.5, 0.25],
        "payload": {"text": f"chunk {i}", "source": source, "chunk_index": i, "total_chunks": 3, **extra},
    }


def test_client_su_qdrant_vero(qdrant_test_client):
    nome = qdrant_test_client.controlla_nome(f"CRB_l2c_test_{qdrant_test_client.run_id}_client")
    client = qdrant.Client(qdrant_test_client.url)
    assert client.ready()
    try:
        assert client.ensure_collection(nome, DIM) is True
        assert client.ensure_collection(nome, DIM) is False
        assert client.collection_exists(nome) and client.vector_size(nome) == DIM

        grande = (1 << 63) - 7  # largest ids we generate (DC-04)
        puntini = [punto(i, "a.md", image_paths=["x.png"]) for i in range(1, 301)]
        puntini += [punto(1000 + i, "b.md") for i in range(5)] + [punto(grande, "c.md")]
        assert client.upsert(nome, puntini) == 306
        assert client.count(nome) == 306

        assert client.facet(nome, "source") == {"a.md": 300, "b.md": 5, "c.md": 1}
        assert client.sources(nome) == {"a.md": 300, "b.md": 5, "c.md": 1}
        assert sorted(client.scroll_ids(nome, "b.md")) == [1000 + i for i in range(5)]
        assert client.scroll_ids(nome, "c.md") == [grande]
        assert len(client.scroll_ids(nome, "a.md")) == 300

        assert client.set_payload(nome, [([1, 2], {"chunk_index": 40}), ([3], {"total_chunks": 9})]) == 2
        hits = client.search(nome, [1.0, 1.0, 0.5, 0.25], 3)
        assert len(hits) == 3 and all("vector" not in h for h in hits)
        for h in hits:
            assert "image_paths" not in h["payload"] and set(h["payload"]) <= set(qdrant.SEARCH_FIELDS)
        por = {h["id"]: h["payload"] for h in client.search(nome, [1.0, 1.0, 0.5, 0.25], 300)}
        assert por[1]["chunk_index"] == 40 and por[3]["total_chunks"] == 9 and por[4]["chunk_index"] == 4

        client.delete_points(nome, [1, 2, 3])
        assert client.count(nome) == 303
        assert sorted(client.sources(nome).items()) == [("a.md", 297), ("b.md", 5), ("c.md", 1)]

        with pytest.raises(qdrant.QdrantError) as e:
            client.upsert(nome, [{"id": 5, "vector": [1.0], "payload": {}}])
        assert e.value.status == 400
    finally:
        client.delete_collection(nome)
    assert not client.collection_exists(nome)
