"""Tests of the MCP server ``cerebro`` (SPEC-cerebro-server CS-01…CS-07)."""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest

from limet2 import embed, home as home_mod, ingest as ing, qdrant, registry
from limet2.mcp import cerebro, rpc

DIM = 8
QUERY_SEGRETA = "QUERYSEGRETA42"


def parola(i: int, k: int, tag: str) -> str:
    return f"{tag}{i}w{k}"


def paragrafo(i: int, tag: str, parole: int = 60) -> str:
    return " ".join([f"{tag}{i}"] + [parola(i, k, tag) for k in range(parole - 1)])


def corpo(n: int, tag: str) -> str:
    """``n`` paragraphs of unique words: each one is a chunk of its own."""
    return "\n\n".join(paragrafo(i, tag) for i in range(n)) + "\n"


CONFIG_YAML = """\
infra:
  qdrant:
    url: {qdrant}
    managed: false
  ollama:
    url: {ollama}
    model: embeddinggemma
    dim: 8
cerebro:
  embedding:
    document_prefix: "X: "
    query_prefix: "X: "
"""


class Ambiente:
    def __init__(self, tmp_path: Path, fake_ollama, fake_qdrant):
        fake_ollama.dimension = DIM
        self.tmp = tmp_path
        self.ollama = fake_ollama
        self.qdrant = fake_qdrant
        self.home = tmp_path / "home"
        home_mod.ensure_dirs(home_mod.paths(self.home))
        self.scrivi_config()
        self.config = {
            "infra.ollama.url": fake_ollama.url,
            "infra.ollama.model": "embeddinggemma",
            "infra.ollama.dim": DIM,
            "infra.qdrant.url": fake_qdrant.url,
            "cerebro.embedding.document_prefix": "X: ",
            "cerebro.embedding.query_prefix": "X: ",
        }
        self.root: dict[str, Path] = {}
        self.avvii: list[bool] = []

    def scrivi_config(self) -> None:
        testo = CONFIG_YAML.format(qdrant=self.qdrant.url, ollama=self.ollama.url)
        home_mod.paths(self.home).config.write_text(testo, encoding="utf-8", newline="\n")

    def progetto(self, slug: str, n: int = 4, linked: tuple[str, ...] = (), indicizza: bool = True) -> str:
        root = self.tmp / f"root_{slug}"
        (root / "docs").mkdir(parents=True)
        (root / "docs" / "a.md").write_text(corpo(n, slug), encoding="utf-8", newline="\n")
        self.root[slug] = root
        registry.add(self.home, {"name": slug, "root": str(root), "docs": ["docs"], "linked": list(linked)})
        if indicizza:
            ing.ingest(self.home, self.config, {"name": slug, "root": str(root), "docs": ["docs"]})
        return slug

    def avvio(self, home, config, force=False):
        self.avvii.append(force)

    def server(self, cwd=None, log=None, ensure_running=None, environ=None) -> rpc.Server:
        return cerebro.build_server(
            self.home,
            environ={} if environ is None else environ,
            cwd=cwd or self.tmp,
            log=log,
            ensure_running=ensure_running or self.avvio,
        )

    def ricerche(self) -> list[str]:
        return [p for m, p in self.qdrant.requests if "/points/search" in p]


@pytest.fixture(autouse=True)
def senza_attese(monkeypatch):
    monkeypatch.setattr(embed, "_sleep", lambda s: None)
    monkeypatch.setattr(qdrant, "_sleep", lambda s: None)


@pytest.fixture
def amb(tmp_path, fake_ollama, fake_qdrant):
    return Ambiente(tmp_path, fake_ollama, fake_qdrant)


def chiama(server, nome, argomenti=None, id=1):
    """``(isError, data)`` of a tool call; the raw response if it is a protocol error."""
    r = server.handle_line(
        json.dumps({"jsonrpc": "2.0", "id": id, "method": "tools/call", "params": {"name": nome, "arguments": argomenti or {}}})
    )
    if "error" in r:
        return r
    risultato = r["result"]
    return risultato["isError"], json.loads(risultato["content"][0]["text"])


def cerca(server, query, **kw):
    return chiama(server, "cerebro_search", {"query": query, **kw})


# --- CS-02: search -------------------------------------------------------------------------


def test_search_ordinata(amb):
    """U60: results by decreasing score; the exact text comes first."""
    amb.progetto("alfa")
    errore, dati = cerca(amb.server(), paragrafo(2, "alfa"), project="alfa")
    assert errore is False
    punteggi = [r["score"] for r in dati["results"]]
    assert punteggi == sorted(punteggi, reverse=True) and len(punteggi) == 4
    assert dati["results"][0]["chunk_index"] == 2 and dati["results"][0]["score"] == 1.0
    assert dati["results"][0]["source"] == "docs/a.md" and dati["results"][0]["total_chunks"] == 4


def test_search_limit(amb):
    """U61: ``limit`` cuts the results; the default is 5."""
    amb.progetto("alfa", n=7)
    assert len(cerca(amb.server(), "x", project="alfa", limit=2)[1]["results"]) == 2
    assert len(cerca(amb.server(), "x", project="alfa")[1]["results"]) == 5


@pytest.mark.parametrize("limit", [0, 21, -1, "x", "3", 2.5, True, [1]])
def test_bug_03_limit_fuori_intervallo(amb, limit):
    """U62: an invalid ``limit`` is an error that names the range; nothing is searched."""
    amb.progetto("alfa")
    errore, dati = cerca(amb.server(), "x", project="alfa", limit=limit)
    assert errore is True and "1 e 20" in dati["error"]
    assert amb.ricerche() == [] and amb.avvii == []


def test_limit_estremi_ammessi(amb):
    amb.progetto("alfa", n=3)
    assert len(cerca(amb.server(), "x", project="alfa", limit=1)[1]["results"]) == 1
    assert cerca(amb.server(), "x", project="alfa", limit=20)[0] is False


@pytest.mark.parametrize("query", ["", "   ", None, 5, ["a"]])
def test_query_vuota(amb, query):
    """U63: an empty or non-text query is an error before any connection."""
    amb.progetto("alfa")
    errore, dati = chiama(amb.server(), "cerebro_search", {"query": query, "project": "alfa"})
    assert errore is True and "query" in dati["error"]
    assert amb.avvii == [] and amb.ricerche() == []
    errore, dati = chiama(amb.server(), "cerebro_search", {"project": "alfa"})
    assert errore is True and "query" in dati["error"]


def test_include_linked_non_booleano(amb):
    amb.progetto("alfa")
    errore, dati = cerca(amb.server(), "x", project="alfa", include_linked="no")
    assert errore is True and "include_linked" in dati["error"]


def test_risultato_senza_vettori(amb):
    """U64: the result has only the documented fields: no vector and no paths on disk."""
    amb.progetto("alfa")
    risultati = cerca(amb.server(), "x", project="alfa")[1]["results"]
    assert risultati
    for r in risultati:
        assert set(r) == {"score", "text", "source", "title", "chunk_index", "total_chunks", "project", "image_urls"}
        assert r["project"] == "alfa" and r["image_urls"] == []
    assert "image_paths" not in json.dumps(risultati) and "vector" not in json.dumps(risultati)


def test_log_senza_query(amb, capsys):
    """U65: neither the query nor the text of a chunk is written to the log (RF-20)."""
    amb.progetto("alfa")
    log = rpc.make_logger(home_mod.paths(amb.home).logs, "cerebro")
    server = amb.server(log=log)
    errore, dati = cerca(server, f"{QUERY_SEGRETA} " + paragrafo(1, "alfa"), project="alfa")
    assert errore is False and dati["results"]
    amb.ollama.inject_embed(400, times=9, error=f"input {QUERY_SEGRETA} troppo lungo")
    errore, _ = cerca(server, f"{QUERY_SEGRETA} altro", project="alfa")
    assert errore is True
    file = (home_mod.paths(amb.home).logs / "mcp-cerebro.log").read_text(encoding="utf-8")
    stderr = capsys.readouterr().err
    for testo in (file, stderr):
        assert QUERY_SEGRETA not in testo and "alfa1w5" not in testo
    assert "cerebro_search project=alfa" in file and "ms=" in file


def test_risposta_ha_progetto(amb):
    """U66: the answer has ``project``, ``results`` and ``errors``; the project comes from the working folder."""
    amb.progetto("alfa")
    amb.progetto("beta")
    errore, dati = cerca(amb.server(cwd=amb.root["beta"] / "docs"), "x")
    assert errore is False and set(dati) == {"project", "results", "errors"}
    assert dati["project"] == "beta" and dati["errors"] == []
    assert {r["project"] for r in dati["results"]} == {"beta"}


def test_progetto_non_indovinabile_non_ripiega_sul_primo(amb):
    """BUG-03/33: a folder that matches no project is an error, never the first project."""
    amb.progetto("alfa")
    amb.progetto("beta")
    errore, dati = cerca(amb.server(cwd=amb.tmp / "altrove"), "x")
    assert errore is True and "alfa" in dati["error"] and "beta" in dati["error"]
    assert amb.ricerche() == []
    errore, dati = cerca(amb.server(), "x", project="gamma")
    assert errore is True and "gamma" in dati["error"]
    errore, dati = cerca(amb.server(), "x", project=5)
    assert errore is True and "project" in dati["error"]


def test_senza_progetti_registrati(amb):
    errore, dati = cerca(amb.server(), "x")
    assert errore is True and "projects add" in dati["error"]


# --- CS-03: count and list -----------------------------------------------------------------


def test_list_sorgenti(amb):
    """U67: sources with their chunks, sorted by name."""
    amb.progetto("alfa", n=3)
    root = amb.root["alfa"]
    (root / "docs" / "sub").mkdir()
    (root / "docs" / "sub" / "b.md").write_text(corpo(2, "bb"), encoding="utf-8", newline="\n")
    ing.ingest(amb.home, amb.config, {"name": "alfa", "root": str(root), "docs": ["docs"]})
    errore, dati = chiama(amb.server(), "cerebro_list", {"project": "alfa"})
    assert errore is False
    assert dati == {
        "project": "alfa",
        "collection": "CRB_alfa",
        "sources": [{"source": "docs/a.md", "chunks": 3}, {"source": "docs/sub/b.md", "chunks": 2}],
        "total_sources": 2,
        "truncated": False,
    }
    assert chiama(amb.server(), "cerebro_count", {"project": "alfa"})[1] == {
        "project": "alfa",
        "collection": "CRB_alfa",
        "points": 5,
    }


def test_count_zero_punti_ok(amb):
    """U68: an existing empty collection answers 0 points, not an error."""
    amb.progetto("alfa", indicizza=False)
    amb.qdrant.collections["CRB_alfa"] = {"dim": DIM, "points": {}, "indexes": {"source"}}
    assert chiama(amb.server(), "cerebro_count", {"project": "alfa"}) == (
        False,
        {"project": "alfa", "collection": "CRB_alfa", "points": 0},
    )
    errore, dati = chiama(amb.server(), "cerebro_list", {"project": "alfa"})
    assert errore is False and dati["sources"] == [] and dati["total_sources"] == 0


@pytest.mark.parametrize("nome", ["cerebro_count", "cerebro_list"])
def test_bug_44_collection_assente(amb, nome):
    """U69: a project that was never indexed gets the remedy, not "0 points"."""
    amb.progetto("alfa", indicizza=False)
    errore, dati = chiama(amb.server(), nome, {"project": "alfa"})
    assert errore is True and "nessun indice per alfa" in dati["error"] and "scripts/cerebro.py ingest" in dati["error"]


def test_search_collection_assente(amb):
    amb.progetto("alfa", indicizza=False)
    errore, dati = cerca(amb.server(), "x", project="alfa")
    assert errore is True and "nessun indice per alfa" in dati["error"]


def test_list_troncata(amb):
    """U70: over 1000 sources the list is cut and says so."""
    amb.progetto("alfa", n=1)
    punti = amb.qdrant.points("CRB_alfa")
    for i in range(1100):
        punti[10_000 + i] = {"vector": [0.1] * DIM, "payload": {"source": f"docs/s{i:04d}.md", "text": "t"}}
    errore, dati = chiama(amb.server(), "cerebro_list", {"project": "alfa"})
    assert errore is False and len(dati["sources"]) == 1000
    assert dati["total_sources"] == 1101 and dati["truncated"] is True
    nomi = [s["source"] for s in dati["sources"]]
    assert nomi == sorted(nomi)


# --- CS-04: linked projects ----------------------------------------------------------------


def test_linked_risultati_di_entrambi(amb):
    """U71: the results of the linked project are there too, each one with its ``project``."""
    amb.progetto("beta", n=3)
    amb.progetto("alfa", n=3, linked=("beta",))
    errore, dati = cerca(amb.server(), "x", project="alfa", limit=20)
    assert errore is False and dati["errors"] == []
    assert {r["project"] for r in dati["results"]} == {"alfa", "beta"} and len(dati["results"]) == 6
    punteggi = [r["score"] for r in dati["results"]]
    assert punteggi == sorted(punteggi, reverse=True)


def test_linked_limit_totale(amb):
    amb.progetto("beta", n=3)
    amb.progetto("alfa", n=3, linked=("beta",))
    assert len(cerca(amb.server(), "x", project="alfa", limit=4)[1]["results"]) == 4


def test_no_linked(amb):
    """U72: ``include_linked: false`` searches only the project."""
    amb.progetto("beta")
    amb.progetto("alfa", linked=("beta",))
    errore, dati = cerca(amb.server(), "x", project="alfa", include_linked=False)
    assert {r["project"] for r in dati["results"]} == {"alfa"}
    assert len(amb.ricerche()) == 1 and "CRB_beta" not in amb.ricerche()[0]


def test_linked_mancante_in_errors(amb):
    """U73: a linked project that is not registered goes to ``errors``; the rest is answered."""
    amb.progetto("beta")
    amb.progetto("alfa", linked=("beta",))
    registro = registry.load(amb.home)
    del registro["beta"]
    registry.save(amb.home, registro)
    errore, dati = cerca(amb.server(), "x", project="alfa")
    assert errore is False and {r["project"] for r in dati["results"]} == {"alfa"}
    assert [e["project"] for e in dati["errors"]] == ["beta"] and "beta" in dati["errors"][0]["error"]


def test_linked_senza_indice_in_errors(amb):
    amb.progetto("beta", indicizza=False)
    amb.progetto("alfa", linked=("beta",))
    errore, dati = cerca(amb.server(), "x", project="alfa")
    assert errore is False and dati["results"]
    assert dati["errors"] == [{"project": "beta", "error": "nessun indice per beta: esegui `scripts/cerebro.py ingest beta`"}]


def test_linked_non_transitivo(amb):
    """U74: the links of a linked project are not followed."""
    amb.progetto("gamma")
    amb.progetto("beta", linked=("gamma",))
    amb.progetto("alfa", linked=("beta",))
    dati = cerca(amb.server(), "x", project="alfa", limit=20)[1]
    assert {r["project"] for r in dati["results"]} == {"alfa", "beta"}
    ricerche = amb.ricerche()
    assert len(ricerche) == 2 and not any("CRB_gamma" in p for p in ricerche)


def test_linked_ripetuto_o_su_se_stesso_si_cerca_una_volta(amb):
    amb.progetto("beta")
    amb.progetto("alfa", linked=("beta",))
    registro = registry.load(amb.home)
    registro["alfa"]["linked"] = ["alfa", "beta", "beta"]
    registry.save(amb.home, registro)
    cerca(amb.server(), "x", project="alfa")
    assert len(amb.ricerche()) == 2


def _manifest_con_modello(amb, slug: str, modello: str) -> None:
    percorso = ing._manifest_path(amb.home, slug)
    dati = json.loads(percorso.read_text(encoding="utf-8"))
    dati["model"] = modello
    percorso.write_text(json.dumps(dati), encoding="utf-8")


def test_linked_modello_diverso(amb):
    """U75: a collection built with another model is reported in ``errors`` and not mixed in (DC-13)."""
    amb.progetto("beta")
    amb.progetto("alfa", linked=("beta",))
    _manifest_con_modello(amb, "beta", "altro-modello")
    errore, dati = cerca(amb.server(), "x", project="alfa", limit=20)
    assert errore is False and {r["project"] for r in dati["results"]} == {"alfa"}
    assert len(dati["errors"]) == 1 and dati["errors"][0]["project"] == "beta"
    assert "modello diverso" in dati["errors"][0]["error"] and "--force" in dati["errors"][0]["error"]
    assert not any("CRB_beta" in p for p in amb.ricerche())


def test_modello_diverso_sul_progetto_corrente(amb):
    """The same check holds for the project itself: with nothing else to search it is an error."""
    amb.progetto("alfa")
    _manifest_con_modello(amb, "alfa", "altro-modello")
    errore, dati = cerca(amb.server(), "x", project="alfa")
    assert errore is True and "modello diverso" in dati["error"]
    assert amb.ricerche() == []


def test_tutte_le_collection_in_errore(amb):
    amb.progetto("beta", indicizza=False)
    amb.progetto("alfa", linked=("beta",), indicizza=False)
    errore, dati = cerca(amb.server(), "x", project="alfa")
    assert errore is True and "tutte le collection" in dati["error"]
    assert "alfa" in dati["error"] and "beta" in dati["error"]


def test_errore_di_una_collection_non_ferma_le_altre(amb):
    amb.progetto("beta")
    amb.progetto("alfa", linked=("beta",))
    amb.qdrant.inject("CRB_beta/points/search", 500, times=9)
    errore, dati = cerca(amb.server(), "x", project="alfa")
    assert errore is False and {r["project"] for r in dati["results"]} == {"alfa"}
    assert [e["project"] for e in dati["errors"]] == ["beta"]


def test_embedding_una_sola_volta(amb):
    amb.progetto("beta")
    amb.progetto("alfa", linked=("beta",))
    prima = len(amb.ollama.embed_bodies)
    cerca(amb.server(), "x", project="alfa")
    assert len(amb.ollama.embed_bodies) - prima == 1


# --- CS-05: start on demand ----------------------------------------------------------------


def test_initialize_senza_connessioni(amb):
    """``initialize`` and ``tools/list`` neither start Qdrant nor open connections."""
    server = amb.server()
    prima = len(amb.qdrant.requests)
    server.handle_line(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}))
    server.handle_line(json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}))
    assert amb.avvii == [] and len(amb.qdrant.requests) == prima and amb.ollama.embed_bodies == []


def test_avvio_al_primo_uso(amb):
    amb.progetto("alfa")
    server = amb.server()
    cerca(server, "x", project="alfa")
    chiama(server, "cerebro_count", {"project": "alfa"})
    assert amb.avvii == [False, False]


def test_errore_di_avvio_diventa_errore_del_tool(amb):
    amb.progetto("alfa")

    def guasto(home, config, force=False):
        raise qdrant.QdrantError("Qdrant non risponde su http://127.0.0.1:1")

    errore, dati = cerca(amb.server(ensure_running=guasto), "x", project="alfa")
    assert errore is True and "Qdrant non risponde" in dati["error"]
    # the next call tries again
    assert cerca(amb.server(), "x", project="alfa")[0] is False


def test_gia_attivo_non_avviare(amb, monkeypatch):
    """With the real ``ensure_running`` and a service that answers, nothing is started (CS-05)."""
    amb.progetto("alfa")
    monkeypatch.setattr(qdrant, "_ready_urls", set())
    server = cerebro.build_server(amb.home, environ={}, cwd=amb.tmp)
    errore, dati = cerca(server, "x", project="alfa")
    assert errore is False and dati["results"]
    assert amb.qdrant.count_requests("GET", "/readyz") >= 1


def test_servizio_che_non_risponde_con_managed_no(amb, monkeypatch):
    amb.progetto("alfa")
    monkeypatch.setattr(qdrant, "_ready_urls", set())
    amb.qdrant.ready = False
    errore, dati = cerca(cerebro.build_server(amb.home, environ={}, cwd=amb.tmp), "x", project="alfa")
    assert errore is True and "Qdrant non risponde" in dati["error"]


def test_errore_di_connessione_ricontrolla_e_riprova(amb, monkeypatch):
    amb.progetto("alfa")
    originale = qdrant.Client.search
    chiamate = []

    def instabile(self, collection, vector, limit):
        chiamate.append(collection)
        if len(chiamate) == 1:
            raise qdrant.QdrantError("connessione rifiutata")
        return originale(self, collection, vector, limit)

    monkeypatch.setattr(qdrant.Client, "search", instabile)
    errore, dati = cerca(amb.server(), "x", project="alfa")
    assert errore is False and dati["results"]
    assert amb.avvii == [False, True] and len(chiamate) == 2


def test_client_qdrant_riusato_tra_le_chiamate(amb, monkeypatch):
    amb.progetto("alfa")
    creati = []
    originale = qdrant.Client.__init__

    def conta(self, *a, **k):
        creati.append(a)
        originale(self, *a, **k)

    monkeypatch.setattr(qdrant.Client, "__init__", conta)
    server = amb.server()
    for _ in range(3):
        errore, _dati = cerca(server, "x", project="alfa")
        assert errore is False
    assert len(creati) == 1


def test_errore_di_connessione_persistente(amb, monkeypatch):
    amb.progetto("alfa")

    def sempre(self, *a, **k):
        raise qdrant.QdrantError("connessione rifiutata")

    monkeypatch.setattr(qdrant.Client, "count", sempre)
    errore, dati = chiama(amb.server(), "cerebro_count", {"project": "alfa"})
    assert errore is True and "connessione rifiutata" in dati["error"]
    assert amb.avvii == [False, True]


def test_ollama_non_risponde(amb):
    amb.progetto("alfa")
    amb.ollama.inject_embed(500, times=99)
    errore, dati = cerca(amb.server(), "x", project="alfa")
    assert errore is True and dati["error"]


# --- CS-06: the tools ---------------------------------------------------------------------


def test_tools_list_tre(amb):
    """U82: only the three read-only tools."""
    r = amb.server().handle_line(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}))
    tools = r["result"]["tools"]
    assert [t["name"] for t in tools] == ["cerebro_search", "cerebro_count", "cerebro_list"]
    ricerca = tools[0]["inputSchema"]
    assert ricerca["required"] == ["query"]
    assert ricerca["properties"]["limit"]["minimum"] == 1 and ricerca["properties"]["limit"]["maximum"] == 20
    assert ricerca["properties"]["include_linked"]["default"] is True
    assert all(t["inputSchema"]["type"] == "object" and t["description"] for t in tools)
    assert all("additionalProperties" not in t["inputSchema"] for t in tools)


def test_ingest_sconosciuto(amb):
    """U83: ``cerebro_ingest`` does not exist; the server answers with the protocol error -32602."""
    r = chiama(amb.server(), "cerebro_ingest", {"project": "alfa"})
    assert r["error"]["code"] == -32602 and "cerebro_ingest" in r["error"]["message"]


def test_eccezione_inattesa_messaggio_generico(amb, monkeypatch):
    amb.progetto("alfa")
    righe = []

    def guasto(self, *a, **k):
        raise RuntimeError("dettaglio-interno")

    monkeypatch.setattr(qdrant.Client, "count", guasto)
    server = amb.server(log=lambda livello, testo: righe.append((livello, testo)))
    errore, dati = chiama(server, "cerebro_count", {"project": "alfa"})
    assert errore is True and dati == {"error": rpc.GENERIC_ERROR}
    assert any("dettaglio-interno" in testo for _, testo in righe)
    monkeypatch.undo()
    assert chiama(server, "cerebro_count", {"project": "alfa"})[0] is False


def test_su_stdin_e_stdout(amb):
    amb.progetto("alfa")
    richieste = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "cerebro_count", "arguments": {"project": "alfa"}}},
    ]
    ingresso = io.StringIO("".join(json.dumps(r) + "\n" for r in richieste))
    uscita = io.StringIO()
    rpc.serve(amb.server(), ingresso, uscita)
    righe = [json.loads(r) for r in uscita.getvalue().splitlines()]
    assert len(righe) == 2 and righe[0]["result"]["serverInfo"]["name"] == "limet2-cerebro"
    assert json.loads(righe[1]["result"]["content"][0]["text"])["points"] == 4


# --- CS-07: configuration ------------------------------------------------------------------


def test_bug_36_env_ignorato(amb, monkeypatch):
    """U84: the variables ``QDRANT_URL`` and ``PROJECT`` of the environment mean nothing here."""
    amb.progetto("alfa")
    amb.progetto("beta")
    monkeypatch.setenv("QDRANT_URL", "http://127.0.0.1:1")
    monkeypatch.setenv("PROJECT", "beta")
    server = cerebro.build_server(amb.home, cwd=amb.root["alfa"], ensure_running=amb.avvio)
    errore, dati = cerca(server, "x")
    assert errore is False and dati["project"] == "alfa"


def test_bug_25_yaml_rotto(amb):
    """U85: a broken config.yaml is an error that names the file and the line."""
    amb.progetto("alfa")
    home_mod.paths(amb.home).config.write_text("infra:\n  qdrant:\n    url: [da chiudere\n", encoding="utf-8")
    for nome in ("cerebro_search", "cerebro_count", "cerebro_list"):
        errore, dati = chiama(amb.server(), nome, {"query": "x", "project": "alfa"})
        assert errore is True and "config.yaml:" in dati["error"] and "YAML non valido" in dati["error"]
    assert amb.avvii == []


def test_chiave_di_config_non_valida(amb):
    amb.progetto("alfa")
    home_mod.paths(amb.home).config.write_text("infra:\n  qdrant:\n    managed: forse\n", encoding="utf-8")
    errore, dati = chiama(amb.server(), "cerebro_count", {"project": "alfa"})
    assert errore is True and "config.yaml:3" in dati["error"]


def test_config_assente_default_127(amb):
    """U86: without config.yaml the defaults apply, and they point to 127.0.0.1."""
    amb.progetto("alfa")
    home_mod.paths(amb.home).config.unlink()
    visti = []

    def spia(home, config, force=False):
        visti.append((config.get("infra.qdrant.url"), config.get("infra.ollama.url")))
        raise qdrant.QdrantError("fermo qui")

    errore, dati = cerca(amb.server(ensure_running=spia), "x", project="alfa")
    assert errore is True and dati["error"] == "fermo qui"
    assert visti == [("http://127.0.0.1:6433", "http://127.0.0.1:11434")]


def test_non_scrive_nulla(amb):
    """The server only reads: the home is the same after the calls."""
    amb.progetto("alfa")

    def albero():
        return sorted((str(p.relative_to(amb.home)), p.stat().st_size) for p in amb.home.rglob("*") if p.is_file())

    prima = albero()
    server = amb.server()
    cerca(server, "x", project="alfa")
    chiama(server, "cerebro_count", {"project": "alfa"})
    chiama(server, "cerebro_list", {"project": "alfa"})
    assert albero() == prima


# --- main ----------------------------------------------------------------------------------


def test_main_senza_home(monkeypatch, capsys):
    def senza(*a, **k):
        raise home_mod.HomeError("LIMET2_HOME non valido")

    monkeypatch.setattr(home_mod, "resolve", senza)
    assert cerebro.main() == 2
    assert "LIMET2_HOME non valido" in capsys.readouterr().err


def test_main_serve_su_stdio(amb, monkeypatch):
    amb.progetto("alfa")
    monkeypatch.setattr(home_mod, "resolve", lambda *a, **k: amb.home)
    visti = {}

    def finto(server):
        visti["nomi"] = list(server.tools)
        return 0

    monkeypatch.setattr(rpc, "serve_stdio", finto)
    assert cerebro.main() == 0
    assert visti["nomi"] == ["cerebro_search", "cerebro_count", "cerebro_list"]
