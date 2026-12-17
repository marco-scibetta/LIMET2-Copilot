"""Qdrant REST client against the fake server (T21: U40…U46, U59 and friends)."""

import socket
import time

import pytest

from limet2 import qdrant
from limet2.qdrant import Client, QdrantError

DIM = 4


def punto(i: int, **payload) -> dict:
    return {"id": i, "vector": [1.0, float(i % 7), 0.5, 0.25], "payload": payload}


@pytest.fixture
def cl(fake_qdrant):
    return Client(fake_qdrant.url, backoff=(0, 0, 0))


@pytest.fixture
def col(fake_qdrant, cl):
    cl.ensure_collection("CRB_prova", DIM)
    return "CRB_prova"


def porta_chiusa() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


# --- PR-01 -------------------------------------------------------------------------------


def test_upsert_a_gruppi_256(fake_qdrant, cl, col):
    """BUG-40: 600 points go out as 256, 256, 88."""
    assert cl.upsert(col, [punto(i, source="a.md") for i in range(600)]) == 600
    assert fake_qdrant.upsert_sizes == [256, 256, 88]
    assert cl.count(col) == 600


def test_upsert_usa_wait_true(fake_qdrant, cl, col):
    cl.upsert(col, [punto(1)])
    assert any(m == "PUT" and p.endswith("/points") for m, p in fake_qdrant.requests)
    assert fake_qdrant.routes["PUT /points"] == 1


def test_retry_503(fake_qdrant, cl, col):
    fake_qdrant.inject("/points", 503, times=2, method="PUT")
    cl.upsert(col, [punto(1, source="a.md")])
    assert fake_qdrant.count_requests("PUT", "/points") == 3
    assert cl.count(col) == 1


def test_503_persistente_dopo_i_tentativi(fake_qdrant, cl, col):
    fake_qdrant.inject("/points", 503, times=99, method="PUT")
    with pytest.raises(QdrantError) as e:
        cl.upsert(col, [punto(1)])
    assert e.value.status == 503
    assert fake_qdrant.count_requests("PUT", "/points") == 4  # first try + 3 retries


def test_400_senza_retry(fake_qdrant, cl, col):
    bad = {"id": 1, "vector": [1.0], "payload": {}}  # wrong dimension
    with pytest.raises(QdrantError) as e:
        cl.upsert(col, [bad])
    assert e.value.status == 400
    assert "wrong vector size" in str(e.value)
    assert fake_qdrant.count_requests("PUT", "/points") == 1


def test_404_senza_retry(fake_qdrant, cl):
    with pytest.raises(QdrantError) as e:
        cl.count("CRB_non_esiste")
    assert e.value.status == 404
    assert fake_qdrant.count_requests("POST", "/points/count") == 1


def test_proxy_ignorato(fake_qdrant, monkeypatch):
    from fake_qdrant import FakeQdrant

    proxy = FakeQdrant().start()
    try:
        for nome in ("NO_PROXY", "no_proxy"):
            monkeypatch.delenv(nome, raising=False)
        for nome in ("HTTP_PROXY", "http_proxy"):
            monkeypatch.setenv(nome, proxy.url)
        client = Client(fake_qdrant.url, backoff=(0, 0, 0))
        client.ensure_collection("CRB_p", DIM)
        assert client.ready() and qdrant.ready(fake_qdrant.url)
        assert proxy.requests == []
        assert fake_qdrant.count_requests("PUT", "/collections/CRB_p") >= 1
    finally:
        proxy.stop()


def test_non_raggiungibile_errore_rapido(monkeypatch):
    """Connection refused is not retried: no waits, one attempt."""
    attese: list[float] = []
    monkeypatch.setattr(qdrant, "_sleep", attese.append)
    inizio = time.monotonic()
    client = Client(f"http://127.0.0.1:{porta_chiusa()}")
    with pytest.raises(QdrantError) as e:
        client.count("CRB_x")
    assert e.value.status is None
    assert "non raggiungibile" in str(e.value)
    assert attese == []
    assert time.monotonic() - inizio < 5


def test_attese_di_ritentativo(monkeypatch):
    attese: list[float] = []
    monkeypatch.setattr(qdrant, "_sleep", attese.append)
    client = Client("http://127.0.0.1:1")

    def scaduto(*args, **kw):
        raise socket.timeout("scaduto")

    monkeypatch.setattr(client._opener, "open", scaduto)
    with pytest.raises(QdrantError) as e:
        client.count("CRB_x")
    assert e.value.status is None
    assert attese == [1.0, 2.0, 4.0]


def test_errore_senza_credenziali():
    client = Client(f"http://utente:segreto@127.0.0.1:{porta_chiusa()}/prefisso", backoff=(0, 0, 0))
    with pytest.raises(QdrantError) as e:
        client.count("CRB_x")
    assert "segreto" not in str(e.value) and "utente" not in str(e.value)
    with pytest.raises(QdrantError) as e2:
        Client("ftp://utente:segreto@host/")
    assert "segreto" not in str(e2.value)


def test_search_payload_ridotto(fake_qdrant, cl, col):
    """OPT-57: reduced payload, no vector, no ``image_paths``."""
    cl.upsert(
        col,
        [
            punto(
                1,
                text="ciao",
                source="a.md",
                title="T",
                chunk_index=0,
                total_chunks=1,
                image_paths=["x.png"],
                image_urls=["http://127.0.0.1:1/assets/x.png"],
                root="C:/p",
            )
        ],
    )
    hits = cl.search(col, [1.0, 1.0, 0.5, 0.25], 3)
    corpo = fake_qdrant.search_bodies[-1]
    assert corpo["with_vector"] is False
    assert corpo["with_payload"] == {"include": list(qdrant.SEARCH_FIELDS)}
    assert "image_paths" not in corpo["with_payload"]["include"]
    assert len(hits) == 1 and "vector" not in hits[0]
    assert set(hits[0]["payload"]) == {"text", "source", "title", "chunk_index", "total_chunks", "image_urls"}


def test_nome_collection():
    assert qdrant.collection_name("limet2_copilot") == "CRB_limet2_copilot"
    with pytest.raises(ValueError):
        qdrant.collection_name("")


# --- operations --------------------------------------------------------------------------


def test_ensure_collection_idempotente(fake_qdrant, cl):
    assert cl.ensure_collection("CRB_a", DIM) is True
    assert cl.ensure_collection("CRB_a", DIM) is False
    assert cl.collection_exists("CRB_a") and not cl.collection_exists("CRB_b")
    assert cl.vector_size("CRB_a") == DIM
    assert fake_qdrant.collections["CRB_a"]["indexes"] == {"source"}
    cl.delete_collection("CRB_a")
    assert not cl.collection_exists("CRB_a")


def test_scroll_ids_filtra_e_pagina(monkeypatch, fake_qdrant, cl, col):
    monkeypatch.setattr(qdrant, "SCROLL_PAGE", 3)
    cl.upsert(col, [punto(i, source="a.md") for i in range(10)] + [punto(100 + i, source="b.md") for i in range(4)])
    assert sorted(cl.scroll_ids(col, "a.md")) == list(range(10))
    assert sorted(cl.scroll_ids(col, "b.md")) == [100, 101, 102, 103]
    assert cl.scroll_ids(col, "assente.md") == []


def test_ids_a_63_bit_arrivano_interi(fake_qdrant, cl, col):
    grande = (1 << 63) - 1
    cl.upsert(col, [punto(grande, source="a.md")])
    assert cl.scroll_ids(col, "a.md") == [grande]


def test_delete_points(fake_qdrant, cl, col):
    cl.upsert(col, [punto(i, source="a.md") for i in range(5)])
    cl.delete_points(col, [1, 2])
    assert sorted(cl.scroll_ids(col, "a.md")) == [0, 3, 4]


def test_set_payload_a_gruppi_in_una_richiesta(fake_qdrant, cl, col):
    cl.upsert(col, [punto(i, source="a.md", chunk_index=i, total_chunks=5) for i in range(5)])
    applicati = cl.set_payload(col, [([0, 1], {"chunk_index": 7}), ([2], {"total_chunks": 9}), ([], {"x": 1})])
    assert applicati == 2
    assert fake_qdrant.count_requests("POST", "/points/batch") == 1
    punti = fake_qdrant.points(col)
    assert [punti[i]["payload"]["chunk_index"] for i in (0, 1, 2)] == [7, 7, 2]
    assert punti[2]["payload"]["total_chunks"] == 9 and punti[0]["payload"]["total_chunks"] == 5
    assert punti[0]["vector"] == [1.0, 0.0, 0.5, 0.25]  # vectors untouched


# --- PR-04 -------------------------------------------------------------------------------


def test_indice_keyword_e_facet(fake_qdrant, cl):
    cl.ensure_collection("CRB_f", DIM)
    assert "source" in fake_qdrant.collections["CRB_f"]["indexes"]
    cl.upsert("CRB_f", [punto(i, source="a.md") for i in range(3)] + [punto(10 + i, source="b.md") for i in range(2)])
    assert cl.facet("CRB_f", "source") == {"a.md": 3, "b.md": 2}
    assert cl.sources("CRB_f") == {"a.md": 3, "b.md": 2}
    assert fake_qdrant.routes["POST /points/scroll"] == 0


def test_sources_facet_troncata_ricade_sullo_scroll(monkeypatch, fake_qdrant, cl, col):
    monkeypatch.setattr(qdrant, "FACET_LIMIT", 2)
    cl.upsert(col, [punto(1, source="a.md"), punto(2, source="a.md"), punto(3, source="b.md"), punto(4, source="c.md")])
    assert cl.facet(col, "source", 2) == {"a.md": 2, "b.md": 1}  # truncated
    assert cl.sources(col) == {"a.md": 2, "b.md": 1, "c.md": 1}
    assert fake_qdrant.routes["POST /points/scroll"] >= 1


def test_sources_facet_non_disponibile_ricade_sullo_scroll(fake_qdrant, cl, col):
    fake_qdrant.inject("/facet", 404, times=9)
    cl.upsert(col, [punto(1, source="a.md"), punto(2, source="b.md")])
    assert cl.sources(col) == {"a.md": 1, "b.md": 1}
    assert fake_qdrant.count_requests("POST", "/facet") == 1


def test_sources_errore_di_rete_non_nasconde_il_guasto(fake_qdrant, cl, col):
    fake_qdrant.inject("/facet", 503, times=99)
    with pytest.raises(QdrantError) as e:
        cl.sources(col)
    assert e.value.status == 503
    assert fake_qdrant.routes["POST /points/scroll"] == 0


def test_solo_libreria_standard_e_senza_config():
    import ast
    import sys
    from pathlib import Path

    albero = ast.parse(Path(qdrant.__file__).read_text(encoding="utf-8"))
    radici, locali = set(), set()
    for nodo in ast.walk(albero):
        if isinstance(nodo, ast.Import):
            radici.update(a.name.split(".")[0] for a in nodo.names)
        elif isinstance(nodo, ast.ImportFrom):
            if nodo.level:
                locali.update(a.name for a in nodo.names)
            else:
                radici.add((nodo.module or "").split(".")[0])
    assert radici <= set(sys.stdlib_module_names) | {"__future__"}
    assert locali == {"home", "qdrant_ctl"}  # ensure_running never imports config (T21 §4)
