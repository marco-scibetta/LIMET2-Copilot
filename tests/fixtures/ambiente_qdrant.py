"""Shared pieces of the integration tests with the real Qdrant (I02, I03, I07).

Qdrant is the real one; the embeddings come from the fake Ollama (deterministic vectors: the
exact text of a chunk finds that chunk with score 1). Every project is named
``l2c_test_<run>_<token><suffix>``, so its collection is ``CRB_l2c_test_<run>_<token><suffix>``:
the only names the protected client of AMB-02 accepts.
"""

from __future__ import annotations

import json
import types
import uuid
from pathlib import Path

import httpx
import pytest

from limet2 import embed, home as home_mod, ingest as ing, qdrant, registry
from limet2.mcp import cerebro

DIM = 8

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


CONFIG_YAML_REALE = """\
infra:
  qdrant:
    url: {qdrant}
    managed: false
  ollama:
    url: {ollama}
"""


def paragrafo(i: int, tag: str, parole: int = 60) -> str:
    return " ".join([f"{tag}{i}"] + [f"{tag}{i}w{k}" for k in range(parole - 1)])


def corpo(n: int, tag: str, parole: int = 60) -> str:
    """``n`` paragraphs of unique words: each one is a chunk of its own."""
    return "\n\n".join(paragrafo(i, tag, parole) for i in range(n)) + "\n"


class AmbienteQdrant:
    """``reale=True``: ``ollama`` only needs ``.url`` and the model, dimension and prefixes are the defaults."""

    def __init__(self, tmp_path: Path, ollama, cliente_test, *, reale: bool = False):
        self.tmp, self.ollama, self.cliente_test = tmp_path, ollama, cliente_test
        self.token = uuid.uuid4().hex[:6]
        self.home = tmp_path / "home"
        home_mod.ensure_dirs(home_mod.paths(self.home))
        if reale:
            testo = CONFIG_YAML_REALE.format(qdrant=cliente_test.url, ollama=ollama.url)
            self.config = {"infra.ollama.url": ollama.url, "infra.qdrant.url": cliente_test.url}
        else:
            ollama.dimension = DIM
            testo = CONFIG_YAML.format(qdrant=cliente_test.url, ollama=ollama.url)
            self.config = {
                "infra.ollama.url": ollama.url,
                "infra.ollama.model": "embeddinggemma",
                "infra.ollama.dim": DIM,
                "infra.qdrant.url": cliente_test.url,
                "cerebro.embedding.document_prefix": "X: ",
                "cerebro.embedding.query_prefix": "X: ",
            }
        home_mod.paths(self.home).config.write_text(testo, encoding="utf-8", newline="\n")
        self.client = qdrant.Client(cliente_test.url)
        self.progetti: dict[str, dict] = {}

    def nome(self, suffisso: str) -> str:
        return f"l2c_test_{self.cliente_test.run_id}_{self.token}{suffisso}"

    def collezione(self, suffisso: str) -> str:
        return self.cliente_test.controlla_nome(qdrant.collection_name(self.nome(suffisso)))

    def progetto(self, suffisso: str, n: int = 4, linked: tuple[str, ...] = (), indicizza: bool = True) -> str:
        nome = self.nome(suffisso)
        root = self.tmp / f"root_{suffisso}"
        (root / "docs").mkdir(parents=True)
        (root / "docs" / "a.md").write_text(corpo(n, suffisso), encoding="utf-8", newline="\n")
        voce = {"name": nome, "root": str(root), "docs": ["docs"], "linked": [self.nome(s) for s in linked]}
        registry.add(self.home, voce)
        self.progetti[suffisso] = voce
        self.collezione(suffisso)
        if indicizza:
            self.ingest(suffisso)
        return nome

    def scrivi(self, suffisso: str, relativo: str, testo: str) -> Path:
        percorso = Path(self.progetti[suffisso]["root"]) / "docs" / relativo
        percorso.parent.mkdir(parents=True, exist_ok=True)
        percorso.write_text(testo, encoding="utf-8", newline="\n")
        return percorso

    def ingest(self, suffisso: str, **kw):
        voce = self.progetti[suffisso]
        return ing.ingest(self.home, self.config, {k: voce[k] for k in ("name", "root", "docs")}, **kw)

    def conteggio(self, suffisso: str) -> int:
        return self.cliente_test.conteggio(self.collezione(suffisso))

    def payload(self, suffisso: str) -> dict[int, dict]:
        return dict(self.client.scroll_payloads(self.collezione(suffisso), ["text", "source", "root", "chunk_index"]))

    def embedding_richiesti(self) -> int:
        return sum(len(x) for x in self.ollama.embed_inputs())

    def server(self, cwd: Path | None = None) -> cerebro.rpc.Server:
        return cerebro.build_server(
            self.home, environ={}, cwd=cwd or self.tmp, log=None, ensure_running=lambda home, config, force=False: None
        )

    def cerca(self, server, query: str, **argomenti):
        """``(isError, data)`` of ``cerebro_search``."""
        r = server.handle_line(json.dumps({
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "cerebro_search", "arguments": {"query": query, **argomenti}},
        }))
        risultato = r["result"]
        return risultato["isError"], json.loads(risultato["content"][0]["text"])

    def pulisci(self) -> None:
        """Best effort: the session cleanup of ``qdrant_test_client`` removes what is left."""
        for voce in self.progetti.values():
            nome = self.cliente_test.controlla_nome(qdrant.collection_name(registry.slugify(voce["name"])))
            try:
                if self.cliente_test.esiste(nome):
                    self.cliente_test.elimina(nome)
            except httpx.HTTPError:
                pass  # seen once: a transient 500 of Qdrant 1.18.2 on GET right after an ingest


@pytest.fixture
def amb_qdrant(tmp_path, fake_ollama, qdrant_test_client, monkeypatch):
    """Project factory on the real Qdrant. Deletes its own collections at the end of the test."""
    monkeypatch.setattr(embed, "_sleep", lambda s: None)
    ambiente = AmbienteQdrant(tmp_path, fake_ollama, qdrant_test_client)
    yield ambiente
    ambiente.pulisci()


@pytest.fixture
def amb_reale(tmp_path, qdrant_test_client):
    """Like ``amb_qdrant`` but with the real, shared Ollama and its default model (bench TST-21). Never pulls."""
    import amb02

    ollama = types.SimpleNamespace(url=amb02.url_ollama())
    ambiente = AmbienteQdrant(tmp_path, ollama, qdrant_test_client, reale=True)
    yield ambiente
    ambiente.pulisci()
