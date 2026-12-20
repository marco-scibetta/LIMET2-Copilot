"""Command line of CEREBRO: ``scripts/cerebro.py`` (PR-09, DC-05, DC-12).

A thin layer over ``limet2.*``: it indexes, searches and registers projects from the terminal
until skills and dashboard exist. Exit codes: 0 ok; 1 execution error (also files that failed);
2 wrong use (unknown project, bad path or arguments); 3 service not available (Qdrant, Ollama);
4 confirmation needed and missing. Errors go to standard error in Italian with the remedy; the
useful output goes to standard output; ``--json`` prints the result as JSON. It never prints
secrets and never deletes a Qdrant collection or a document (RF-53).
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence, TextIO

from limet2 import config as config_mod
from limet2 import embed, home as home_mod, ingest as ingest_mod, qdrant, registry
from limet2.mcp import cerebro as cerebro_server
from limet2.mcp import project as project_mod
from limet2.mcp import rpc

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_USAGE = 2
EXIT_UNAVAILABLE = 3
EXIT_CONFIRM = 4

UNKNOWN_RATE_CHUNKS = 1000  # above this, an unknown time still needs the confirmation
PROGRESS_MIN_CHUNKS = 100  # smaller files print no embedding progress
PROGRESS_EVERY_S = 10.0
EXCERPT = 400
YES = frozenset({"s", "si", "sì", "y", "yes"})


class CliError(Exception):
    """An expected failure: ``code`` is the exit code, ``message`` goes to standard error."""

    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def _out(text: str = "") -> None:
    print(text, flush=True)


def _err(text: str) -> None:
    print(text, file=sys.stderr, flush=True)


def _json(data: Any) -> None:
    _out(json.dumps(data, ensure_ascii=False, indent=2))


# -- arguments ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="scripts/cerebro.py",
        description="Indicizza e cerca i documenti dei progetti (CEREBRO) e gestisce i progetti registrati.",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="comando")

    def common(p: argparse.ArgumentParser, project: bool = True) -> None:
        if project:
            p.add_argument(
                "project", nargs="?", metavar="progetto",
                help="slug del progetto (se manca, si ricava dalla cartella corrente)",
            )
        p.add_argument("--json", action="store_true", help="stampa il risultato in JSON")

    p = sub.add_parser("ingest", help="indicizza i documenti del progetto")
    common(p)
    p.add_argument("--force", action="store_true", help="ricalcola tutto (con stima e conferma se lungo)")
    p.add_argument("--prune", action="store_true", help="cancella dall'indice le sorgenti non più su disco")
    p.add_argument("--prune-root", metavar="percorso", help="cancella i punti indicizzati con un'altra root")
    p.add_argument("--yes", action="store_true", help="conferma senza chiedere")

    p = sub.add_parser("search", help="cerca nei documenti indicizzati")
    p.add_argument("terms", nargs="+", metavar="[progetto] domanda", help="lo slug (facoltativo) e la domanda")
    p.add_argument("--limit", type=int, default=cerebro_server.DEFAULT_LIMIT, help="risultati (1…20, default 5)")
    p.add_argument("--no-linked", action="store_true", help="non cercare nei progetti collegati")
    p.add_argument("--json", action="store_true", help="stampa il risultato in JSON")

    common(sub.add_parser("count", help="conta i chunk indicizzati"))
    common(sub.add_parser("sources", help="elenca le sorgenti indicizzate"))

    projects = sub.add_parser("projects", help="gestisce il registro dei progetti")
    psub = projects.add_subparsers(dest="action", required=True, metavar="azione")
    common(psub.add_parser("list", help="elenca i progetti registrati"), project=False)
    p = psub.add_parser("add", help="registra un progetto")
    p.add_argument("name", metavar="slug", help="nome del progetto (lo slug si ricava dal nome)")
    p.add_argument("--root", required=True, metavar="percorso", help="cartella principale del progetto")
    p.add_argument("--docs", nargs="+", metavar="cartella", help="cartelle o file dei documenti (default: docs)")
    p.add_argument("--linked", nargs="+", metavar="slug", help="progetti collegati")
    p.add_argument("--json", action="store_true", help="stampa il risultato in JSON")
    p = psub.add_parser("remove", help="toglie un progetto dal registro (non cancella indice né documenti)")
    p.add_argument("name", metavar="slug")
    p.add_argument("--json", action="store_true", help="stampa il risultato in JSON")
    return parser


# -- services ----------------------------------------------------------------------------


def _config(home: Path) -> config_mod.Config:
    try:
        return config_mod.load(home)
    except config_mod.ConfigError as e:
        raise CliError(EXIT_ERROR, str(e)) from None


def _ensure_qdrant(home: Path, config: Mapping[str, Any], ensure: Callable[..., None]) -> None:
    try:
        ensure(home, config)
    except qdrant.QdrantError as e:
        raise CliError(EXIT_UNAVAILABLE, f"Qdrant non disponibile: {e}") from None


def _check_ollama(config: Mapping[str, Any]) -> dict[str, Any]:
    url = str(config.get("infra.ollama.url", "http://127.0.0.1:11434"))
    model = str(config.get("infra.ollama.model", "embeddinggemma"))
    status = embed.ollama_status(url, model)
    if not status["running"]:
        raise CliError(
            EXIT_UNAVAILABLE,
            f"Ollama non risponde su {url}. Avvialo (`ollama serve`, o l'app di Ollama) e rilancia il comando.",
        )
    return status


def _slug(home: Path, environ: Mapping[str, str], cwd: str | os.PathLike[str], explicit: str | None) -> str:
    try:
        return project_mod.resolve(registry.load(home), explicit, environ, cwd)
    except (project_mod.ProjectError, registry.RegistryError) as e:
        raise CliError(EXIT_USAGE, str(e)) from None


# -- projects ----------------------------------------------------------------------------


def _projects_list(args: argparse.Namespace, home: Path) -> int:
    try:
        projects = registry.load(home)
    except registry.RegistryError as e:
        raise CliError(EXIT_ERROR, str(e)) from None
    rows = [
        {
            "slug": slug,
            "root": entry.get("root", ""),
            "docs": list(entry.get("docs") or []),
            "linked": list(entry.get("linked") or []),
            "analyze": entry.get("analyze") is True,
            "collection": qdrant.collection_name(slug),
        }
        for slug, entry in sorted(projects.items())
    ]
    if args.json:
        _json({"projects": rows})
    elif not rows:
        _out("Nessun progetto registrato. Aggiungine uno: cerebro.py projects add <nome> --root <cartella>")
    else:
        for row in rows:
            extra = f" collegati: {', '.join(row['linked'])}" if row["linked"] else ""
            analyze = " analyze: sì" if row["analyze"] else ""
            _out(f"{row['slug']}  {row['root']}  docs: {', '.join(row['docs']) or '-'}{extra}{analyze}")
    return EXIT_OK


def _projects_add(args: argparse.Namespace, home: Path) -> int:
    root = Path(args.root).expanduser()
    if not root.is_absolute():
        root = Path(os.path.abspath(root))
    docs = list(args.docs) if args.docs else (["docs"] if (root / "docs").is_dir() else [])
    entry: dict[str, Any] = {"name": args.name, "root": str(root), "docs": docs}
    if args.linked:
        entry["linked"] = list(args.linked)
    try:
        slug = registry.add(home, entry)
    except registry.RegistryError as e:
        raise CliError(EXIT_USAGE, str(e)) from None
    if args.json:
        _json({"slug": slug, "root": str(root), "docs": docs, "collection": qdrant.collection_name(slug)})
        return EXIT_OK
    _out(f"Progetto registrato: {slug} (root {root})")
    if not docs:
        _err(
            f"Attenzione: nessuna cartella docs ({root / 'docs'} non esiste): "
            f"`ingest {slug}` non potrà indicizzare. Rimuovi il progetto e registralo di nuovo con --docs."
        )
    return EXIT_OK


def _projects_remove(args: argparse.Namespace, home: Path) -> int:
    try:
        registry.remove(home, args.name)
    except registry.RegistryError as e:
        raise CliError(EXIT_USAGE, str(e)) from None
    collection = qdrant.collection_name(args.name)
    if args.json:
        _json({"removed": args.name, "collection_kept": collection})
    else:
        _out(f"Progetto {args.name} tolto dal registro. L'indice {collection} in Qdrant e i documenti non sono stati toccati.")
    return EXIT_OK


# -- ingest ------------------------------------------------------------------------------


class _Progress:
    """Progress lines on standard error; the embedding line carries the measured rate (PR-08)."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self.clock = clock
        self.last = float("-inf")

    def __call__(self, event: str, data: dict[str, Any]) -> None:
        if event == "file" and data["stato"] != "saltato":
            tail = f" ({data['chunks']} chunk, {data['nuovi']} nuovi)" if data["stato"] == "indicizzato" else f": {data['errore']}"
            _err(f"[{data['indice']}/{data['totale']}] {data['stato']} {data['source']}{tail}")
        elif event == "embedding" and data["totali"] >= PROGRESS_MIN_CHUNKS:
            now = self.clock()
            done, total, seconds = data["fatti"], data["totali"], data["secondi"]
            if now - self.last >= PROGRESS_EVERY_S and done < total and seconds > 0:
                self.last = now
                rate = done / seconds
                minutes = max(1, round((total - done) / rate / 60))
                _err(f"  embedding {done}/{total}: {rate:.1f} chunk/s, circa {minutes} min rimasti (misura)")


def _confirm(
    estimate: ingest_mod.Estimate,
    status: Mapping[str, Any],
    config: Mapping[str, Any],
    args: argparse.Namespace,
    stdin: TextIO,
) -> None:
    """Ask before a long ``--force`` (RF-51). Raises ``CliError(4)`` without a yes."""
    limit = int(config.get("cerebro.reindex.confirm_minutes", 10))
    if estimate.minutes is None:
        needed = estimate.chunks > UNKNOWN_RATE_CHUNKS
    else:
        needed = estimate.minutes > limit
    if not needed:
        return
    processor = {"gpu": "GPU", "cpu": "CPU", "misto": "CPU e GPU"}.get(status.get("processor"), "non ancora noto")
    when = f"circa {estimate.minutes} min (da {estimate.chunk_per_s:.1f} chunk/s)" if estimate.minutes is not None else "tempo non noto"
    _err(f"Re-index completo: {estimate.chunks} chunk da calcolare, {when}, processore: {processor}.")
    if args.yes:
        return
    if not stdin.isatty():
        raise CliError(EXIT_CONFIRM, "Conferma necessaria e nessun terminale: non ho scritto nulla. Rilancia con --yes per procedere.")
    _err("Continuare? [s/N] ")
    if stdin.readline().strip().lower() not in YES:
        raise CliError(EXIT_CONFIRM, "Annullato: non ho scritto nulla.")


def _ingest(
    args: argparse.Namespace,
    home: Path,
    slug: str,
    ensure: Callable[..., None],
    stdin: TextIO,
) -> int:
    config = _config(home)
    _ensure_qdrant(home, config, ensure)
    status = _check_ollama(config)
    try:
        if args.force:
            estimate = ingest_mod.estimate(home, config, slug, True)
            _confirm(estimate, status, config, args, stdin)
        result = ingest_mod.ingest(
            home, config, slug,
            force=args.force, prune=args.prune, prune_root=args.prune_root,
            progress=_Progress(),
        )
    except ingest_mod.IngestError as e:
        raise CliError(EXIT_ERROR, str(e)) from None
    if args.json:
        _json(dataclasses.asdict(result))
    else:
        _out(
            f"{slug}: {result.files} file ({len(result.saltati)} saltati), "
            f"chunk nuovi {result.chunks_nuovi}, riusati {result.chunks_riusati}, cancellati {result.chunks_cancellati}, "
            f"embedding {result.embedding}, in {result.secondi:.1f} s"
        )
    for error in result.errori:
        _err(f"Errore: {error}")
    return EXIT_ERROR if result.errori else EXIT_OK


# -- search, count, sources --------------------------------------------------------------


def _search(
    args: argparse.Namespace,
    home: Path,
    environ: Mapping[str, str],
    cwd: str | os.PathLike[str],
    ensure: Callable[..., None],
) -> int:
    if len(args.terms) > 2:
        raise CliError(EXIT_USAGE, "uso: search [progetto] \"domanda\" (la domanda va tra virgolette)")
    explicit, query = (args.terms[0], args.terms[1]) if len(args.terms) == 2 else (None, args.terms[0])
    if not query.strip():
        raise CliError(EXIT_USAGE, "la domanda è vuota")
    if not cerebro_server.MIN_LIMIT <= args.limit <= cerebro_server.MAX_LIMIT:
        raise CliError(EXIT_USAGE, f"--limit deve essere tra {cerebro_server.MIN_LIMIT} e {cerebro_server.MAX_LIMIT}")
    slug = _slug(home, environ, cwd, explicit)
    config = _config(home)
    _ensure_qdrant(home, config, ensure)
    _check_ollama(config)
    service = cerebro_server.Service(home, environ=environ, cwd=cwd, ensure_running=ensure)
    try:
        data = service.search(
            {"query": query, "project": slug, "limit": args.limit, "include_linked": not args.no_linked}
        )
    except rpc.ToolError as e:
        raise CliError(EXIT_ERROR, str(e)) from None
    if args.json:
        _json(data)
        return EXIT_OK
    if not data["results"]:
        _out("Nessun risultato.")
    for hit in data["results"]:
        text = " ".join(str(hit["text"]).split())
        text = text if len(text) <= EXCERPT else text[:EXCERPT] + "…"
        _out(f"[{hit['score']:.4f}] {hit['project']}: {hit['source']} (chunk {hit['chunk_index']}/{hit['total_chunks']})")
        _out(f"  {text}")
    for error in data["errors"]:
        _err(f"Errore su {error['project']}: {error['error']}")
    return EXIT_OK


def _index_call(home: Path, slug: str, ensure: Callable[..., None], what: Callable[[qdrant.Client, str], Any]) -> Any:
    config = _config(home)
    _ensure_qdrant(home, config, ensure)
    collection = qdrant.collection_name(slug)
    try:
        with qdrant.contact_guard(home, config):
            return what(
                qdrant.Client(str(config.get("infra.qdrant.url", qdrant.DEFAULT_URL))),
                collection,
            )
    except qdrant.QdrantError as e:
        if e.status == 404:
            raise CliError(EXIT_ERROR, f"nessun indice per {slug}: esegui `scripts/cerebro.py ingest {slug}`") from None
        raise CliError(EXIT_UNAVAILABLE if e.status is None else EXIT_ERROR, f"Qdrant: {e}") from None


def _count(args: argparse.Namespace, home: Path, slug: str, ensure: Callable[..., None]) -> int:
    points = _index_call(home, slug, ensure, lambda client, collection: client.count(collection))
    if args.json:
        _json({"project": slug, "collection": qdrant.collection_name(slug), "points": points})
    else:
        _out(f"{slug}: {points} chunk")
    return EXIT_OK


def _sources(args: argparse.Namespace, home: Path, slug: str, ensure: Callable[..., None]) -> int:
    counts = _index_call(home, slug, ensure, lambda client, collection: client.sources(collection))
    ordered = sorted(counts.items())
    if args.json:
        _json({
            "project": slug,
            "collection": qdrant.collection_name(slug),
            "sources": [{"source": source, "chunks": chunks} for source, chunks in ordered],
            "total_sources": len(ordered),
        })
    else:
        for source, chunks in ordered:
            _out(f"{chunks:6d}  {source}")
        _out(f"{len(ordered)} sorgenti")
    return EXIT_OK


# -- entry point -------------------------------------------------------------------------


def main(
    argv: Sequence[str] | None = None,
    *,
    environ: Mapping[str, str] | None = None,
    cwd: str | os.PathLike[str] | None = None,
    stdin: TextIO | None = None,
    ensure_running: Callable[..., None] | None = None,
) -> int:
    """Run the command line. ``environ``, ``cwd``, ``stdin`` and the three services are for the tests."""
    environ = os.environ if environ is None else environ
    cwd = os.getcwd() if cwd is None else cwd
    stdin = sys.stdin if stdin is None else stdin
    ensure = ensure_running or qdrant.ensure_running
    try:
        args = build_parser().parse_args(list(sys.argv[1:] if argv is None else argv))
    except SystemExit as e:
        return int(e.code) if isinstance(e.code, int) else EXIT_USAGE
    try:
        home = home_mod.resolve()
    except home_mod.HomeError as e:
        _err(f"{rpc.PREFIX} {e}")
        return EXIT_USAGE
    try:
        if args.command == "projects":
            return {"list": _projects_list, "add": _projects_add, "remove": _projects_remove}[args.action](args, home)
        if args.command == "search":
            return _search(args, home, environ, cwd, ensure)
        slug = _slug(home, environ, cwd, args.project)
        if args.command == "ingest":
            return _ingest(args, home, slug, ensure, stdin)
        if args.command == "count":
            return _count(args, home, slug, ensure)
        return _sources(args, home, slug, ensure)
    except CliError as e:
        _err(f"{rpc.PREFIX} {e.message}")
        return e.code


if __name__ == "__main__":
    sys.exit(main())
