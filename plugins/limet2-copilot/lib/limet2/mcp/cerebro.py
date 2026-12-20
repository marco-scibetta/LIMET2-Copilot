"""MCP server ``cerebro``: read-only search in the indexed documents (CS-01…CS-07).

Three tools: ``cerebro_search``, ``cerebro_count`` and ``cerebro_list``. The server never
indexes and never registers projects (CS-06). It reads its settings only from
``limet2.config`` (CS-07) and starts the managed Qdrant at the first call that needs it
(CS-05): ``initialize`` opens no connection. Neither the query nor the text of a chunk
is ever written to the log (RF-20).
"""

from __future__ import annotations

import concurrent.futures
import os
import sys
import time
from pathlib import Path
from typing import Any, Callable, Mapping

from limet2 import config as config_mod
from limet2 import embed, home as home_mod, ingest, qdrant, registry
from limet2.mcp import project as project_mod
from limet2.mcp import rpc

SERVER_NAME = "limet2-cerebro"
LOG_NAME = "cerebro"
DEFAULT_LIMIT = 5
MIN_LIMIT = 1
MAX_LIMIT = 20
MAX_WORKERS = 4
LIST_MAX = 1000

SEARCH_SCHEMA = {
    "type": "object",
    "properties": {
        "query": {"type": "string", "minLength": 1, "description": "Domanda o argomento da cercare."},
        "project": {"type": "string", "description": "Slug del progetto (facoltativo: si ricava dalla cartella di lavoro)."},
        "limit": {
            "type": "integer",
            "minimum": MIN_LIMIT,
            "maximum": MAX_LIMIT,
            "default": DEFAULT_LIMIT,
            "description": "Numero massimo di risultati (1…20).",
        },
        "include_linked": {
            "type": "boolean",
            "default": True,
            "description": "Cerca anche nei progetti collegati.",
        },
    },
    "required": ["query"],
}
PROJECT_SCHEMA = {
    "type": "object",
    "properties": {
        "project": {"type": "string", "description": "Slug del progetto (facoltativo: si ricava dalla cartella di lavoro)."}
    },
}


def _no_index(slug: str) -> str:
    return f"nessun indice per {slug}: esegui `scripts/cerebro.py ingest {slug}`"


def _qdrant_message(slug: str, error: qdrant.QdrantError) -> str:
    return _no_index(slug) if error.status == 404 else str(error)


class Service:
    """State of the server: the home, the environment and the logger. Nothing is cached about results."""

    def __init__(
        self,
        home: Path,
        *,
        environ: Mapping[str, str] | None = None,
        cwd: str | os.PathLike[str] | None = None,
        log: Callable[[str, str], None] | None = None,
        ensure_running: Callable[..., None] | None = None,
    ) -> None:
        self.home = Path(home)
        self.environ = os.environ if environ is None else environ
        self._cwd = cwd
        self.log = log or (lambda level, message: None)
        self._ensure = ensure_running or qdrant.ensure_running
        self._embedders: dict[tuple, embed.Embedder] = {}
        self._clients: dict[str, qdrant.Client] = {}

    # -- shared steps ------------------------------------------------------------------

    def _config(self) -> config_mod.Config:
        try:
            return config_mod.load(self.home)
        except config_mod.ConfigError as e:
            raise rpc.ToolError(str(e)) from None

    def _resolve(self, explicit: Any) -> tuple[str, dict[str, dict[str, Any]]]:
        if explicit is not None and not isinstance(explicit, str):
            raise rpc.ToolError("project deve essere una stringa (lo slug del progetto)")
        try:
            projects = registry.load(self.home)
            slug = project_mod.resolve(projects, explicit, self.environ, self._cwd or os.getcwd())
        except (registry.RegistryError, project_mod.ProjectError) as e:
            raise rpc.ToolError(str(e)) from None
        return slug, projects

    def _client(self, config: config_mod.Config) -> qdrant.Client:
        """One client per URL: building one takes ~80 ms on Windows (the opener creates an SSL context)."""
        url = str(config.get("infra.qdrant.url", qdrant.DEFAULT_URL))
        if url not in self._clients:
            try:
                self._clients[url] = qdrant.Client(url)
            except qdrant.QdrantError as e:
                raise rpc.ToolError(str(e)) from None
        return self._clients[url]

    def _embedder(self, config: config_mod.Config) -> embed.Embedder:
        doc, query = embed.prefixes(config)
        key = (
            config.get("infra.ollama.url"),
            config.get("infra.ollama.model"),
            config.get("infra.ollama.dim"),
            config.get("cerebro.ollama.keep_alive"),
            doc,
            query,
        )
        if key not in self._embedders:
            try:
                self._embedders[key] = embed.Embedder.from_config(
                    config, log=lambda message: self.log("WARNING", message)
                )
            except embed.EmbedError as e:
                raise rpc.ToolError(str(e)) from None
        return self._embedders[key]

    def _start_qdrant(self, config: config_mod.Config) -> None:
        """First call that needs Qdrant: make sure it answers (CS-05)."""
        try:
            self._ensure(self.home, config)
        except qdrant.QdrantError as e:
            raise rpc.ToolError(str(e)) from None

    def _call(self, config: config_mod.Config, func: Callable[[], Any]) -> Any:
        """Run a Qdrant request; a connection error re-checks the service once and retries."""
        try:
            with qdrant.contact_guard(self.home, config):
                return func()
        except qdrant.QdrantError as e:
            if e.status is not None:
                raise
            self._ensure(self.home, config, force=True)
            with qdrant.contact_guard(self.home, config):
                return func()

    def _model_mismatch(self, slug: str, embedder: embed.Embedder) -> str | None:
        """Why the collection of ``slug`` cannot be searched with the configured model (DC-13)."""
        manifest = ingest.read_manifest(self.home, slug)
        if manifest is None:
            return None
        if manifest["model"] == embedder.model and manifest["dimension"] == embedder.dim:
            return None
        return (
            f"modello diverso: indicizzata con {manifest['model']} ({manifest['dimension']}), "
            f"configurato {embedder.model} ({embedder.dim}); reindicizza con "
            f"`scripts/cerebro.py ingest {slug} --force`"
        )

    # -- tools -------------------------------------------------------------------------

    def search(self, arguments: dict) -> dict:
        started = time.perf_counter()
        query = arguments.get("query")
        if not isinstance(query, str) or not query.strip():
            raise rpc.ToolError("query obbligatoria: serve un testo non vuoto")
        limit = _limit(arguments.get("limit"))
        include_linked = arguments.get("include_linked")
        if include_linked is None:
            include_linked = True
        if not isinstance(include_linked, bool):
            raise rpc.ToolError("include_linked deve essere true o false")

        config = self._config()
        slug, projects = self._resolve(arguments.get("project"))
        names = [slug]
        if include_linked:
            for other in projects[slug].get("linked") or []:
                if isinstance(other, str) and other != slug and other not in names:
                    names.append(other)

        self._start_qdrant(config)
        client = self._client(config)
        embedder = self._embedder(config)

        errors: list[dict[str, str]] = []
        targets: list[str] = []
        for name in names:
            if name not in projects:
                errors.append({"project": name, "error": f"progetto collegato non registrato: {name}"})
                continue
            mismatch = self._model_mismatch(name, embedder)
            if mismatch:
                errors.append({"project": name, "error": mismatch})
                continue
            targets.append(name)

        results: list[dict[str, Any]] = []
        if targets:
            try:
                vector = embedder.embed_texts([query], "query")[0]
            except embed.EmbedError as e:
                self.log("ERROR", f"cerebro_search project={slug}: embedding non riuscito ({type(e).__name__})")
                raise rpc.ToolError(str(e)) from None

            def one(name: str) -> tuple[str, list[dict[str, Any]] | None, str | None]:
                collection = qdrant.collection_name(name)
                try:
                    return name, self._call(config, lambda: client.search(collection, vector, limit)), None
                except qdrant.QdrantError as e:
                    return name, None, _qdrant_message(name, e)

            if len(targets) == 1:
                answers = [one(targets[0])]
            else:
                with concurrent.futures.ThreadPoolExecutor(max_workers=min(MAX_WORKERS, len(targets))) as pool:
                    answers = list(pool.map(one, targets))
            for name, hits, error in answers:
                if error is not None:
                    errors.append({"project": name, "error": error})
                    continue
                results.extend(_result(name, hit) for hit in hits or [])
            results.sort(key=lambda item: -item["score"])
            del results[limit:]

        elapsed = int((time.perf_counter() - started) * 1000)
        self.log(
            "INFO",
            f"cerebro_search project={slug} collezioni={len(names)} risultati={len(results)} "
            f"errori={len(errors)} ms={elapsed}",
        )
        if len(errors) == len(names):
            if len(errors) == 1:
                raise rpc.ToolError(errors[0]["error"])
            raise rpc.ToolError("tutte le collection hanno dato errore: " + "; ".join(
                f"{e['project']}: {e['error']}" for e in errors
            ))
        return {"project": slug, "results": results, "errors": errors}

    def count(self, arguments: dict) -> dict:
        config = self._config()
        slug, _ = self._resolve(arguments.get("project"))
        self._start_qdrant(config)
        client = self._client(config)
        collection = qdrant.collection_name(slug)
        try:
            points = self._call(config, lambda: client.count(collection))
        except qdrant.QdrantError as e:
            raise rpc.ToolError(_qdrant_message(slug, e)) from None
        self.log("INFO", f"cerebro_count project={slug} punti={points}")
        return {"project": slug, "collection": collection, "points": points}

    def list(self, arguments: dict) -> dict:
        config = self._config()
        slug, _ = self._resolve(arguments.get("project"))
        self._start_qdrant(config)
        client = self._client(config)
        collection = qdrant.collection_name(slug)
        try:
            counts = self._call(config, lambda: client.sources(collection))
        except qdrant.QdrantError as e:
            raise rpc.ToolError(_qdrant_message(slug, e)) from None
        ordered = sorted(counts.items())
        self.log("INFO", f"cerebro_list project={slug} sorgenti={len(ordered)}")
        return {
            "project": slug,
            "collection": collection,
            "sources": [{"source": source, "chunks": chunks} for source, chunks in ordered[:LIST_MAX]],
            "total_sources": len(ordered),
            "truncated": len(ordered) > LIST_MAX,
        }


def _limit(value: Any) -> int:
    if value is None:
        return DEFAULT_LIMIT
    if isinstance(value, bool) or not isinstance(value, int) or not MIN_LIMIT <= value <= MAX_LIMIT:
        raise rpc.ToolError(f"limit deve essere un intero tra {MIN_LIMIT} e {MAX_LIMIT} (ricevuto {value!r})")
    return value


def _result(project: str, hit: Mapping[str, Any]) -> dict[str, Any]:
    """One search result: reduced payload, never the vector or the paths on disk (OPT-57)."""
    payload = hit.get("payload") or {}
    return {
        "score": round(float(hit.get("score") or 0.0), 4),
        "text": payload.get("text", ""),
        "source": payload.get("source", ""),
        "title": payload.get("title", ""),
        "chunk_index": payload.get("chunk_index"),
        "total_chunks": payload.get("total_chunks"),
        "project": project,
        "image_urls": payload.get("image_urls") or [],
    }


def build_server(
    home: Path,
    *,
    environ: Mapping[str, str] | None = None,
    cwd: str | os.PathLike[str] | None = None,
    log: Callable[[str, str], None] | None = None,
    ensure_running: Callable[..., None] | None = None,
) -> rpc.Server:
    """The ``cerebro`` server. ``environ``, ``cwd`` and ``ensure_running`` are parameters for the tests."""
    service = Service(home, environ=environ, cwd=cwd, log=log, ensure_running=ensure_running)
    tools = [
        rpc.Tool(
            "cerebro_search",
            "Cerca nei documenti indicizzati del progetto (e dei progetti collegati) i passaggi più "
            "pertinenti alla domanda. Sola lettura.",
            SEARCH_SCHEMA,
            service.search,
        ),
        rpc.Tool(
            "cerebro_count",
            "Conta i chunk indicizzati del progetto.",
            PROJECT_SCHEMA,
            service.count,
        ),
        rpc.Tool(
            "cerebro_list",
            "Elenca le sorgenti indicizzate del progetto con il numero di chunk di ciascuna.",
            PROJECT_SCHEMA,
            service.list,
        ),
    ]
    return rpc.Server(SERVER_NAME, rpc.plugin_version(), tools, log=service.log)


def main(argv: list[str] | None = None) -> int:
    try:
        home = home_mod.resolve()
    except home_mod.HomeError as e:
        print(f"{rpc.PREFIX} {e}", file=sys.stderr, flush=True)
        return 2
    log = rpc.make_logger(home_mod.paths(home).logs, LOG_NAME)
    return rpc.serve_stdio(build_server(home, log=log))


if __name__ == "__main__":
    sys.exit(main())
