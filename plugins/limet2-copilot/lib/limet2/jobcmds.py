"""Long-running commands that the dashboard runs as jobs and that also work from a terminal (T63, DB-03, DB-05, DB-06).

``init``, ``reindex``, ``graphify`` and ``ollama-pull`` report their phase and n/N progress through
:func:`limet2.jobs.report_progress`: inside a job it lands in ``progress.json`` and in the log, from a
terminal it is plain output. Exit codes follow CEREBRO: 0 ok, 1 error, 2 wrong use, 3 service not available.
"""

from __future__ import annotations

import argparse
import dataclasses
import http.client
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from limet2 import cerebro_cli as cc
from limet2 import config as config_mod
from limet2 import embed, graph, home as home_mod, ingest as ingest_mod, instructions, qdrant, registry
from limet2.jobs import report_progress

EXIT_OK, EXIT_ERROR, EXIT_USAGE, EXIT_UNAVAILABLE = cc.EXIT_OK, cc.EXIT_ERROR, cc.EXIT_USAGE, cc.EXIT_UNAVAILABLE
MODES = ("incremental", "force", "clean")
GRAPHIFY_TIMEOUT = 1800
PULL_TIMEOUT = 3600
PROGRESS_EVERY_S = 1.0


def _err(text: str) -> None:
    print(text, file=sys.stderr, flush=True)


def _out(text: str) -> None:
    print(text, flush=True)


class _IngestProgress:
    """Maps the ingest events to job progress: files first, then the embedding of the current file."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self.clock = clock
        self.last = float("-inf")

    def __call__(self, event: str, data: dict[str, Any]) -> None:
        if event == "file":
            report_progress("file", data["indice"], data["totale"])
            if data["stato"] == "errore":
                _err(f"Errore su {data['source']}: {data.get('errore')}")
        elif event == "embedding" and self.clock() - self.last >= PROGRESS_EVERY_S:
            self.last = self.clock()
            report_progress("embedding", data["fatti"], data["totali"])


def reindex(
    home: Path,
    slug: str,
    mode: str,
    *,
    ensure: Callable[..., None] | None = None,
    progress: Callable[[str, dict[str, Any]], None] | None = None,
) -> int:
    """Index the documents of ``slug``. ``clean`` is ``force`` plus the removal of what is no longer on disk."""
    if mode not in MODES:
        raise cc.CliError(EXIT_USAGE, f"modalità sconosciuta: {mode} (usa {', '.join(MODES)})")
    config = cc._config(home)
    cc._ensure_qdrant(home, config, ensure or qdrant.ensure_running)
    cc._check_ollama(config)
    report_progress("avvio")
    try:
        result = ingest_mod.ingest(
            home, config, slug, force=mode != "incremental", prune=mode == "clean",
            progress=progress or _IngestProgress(),
        )
    except ingest_mod.IngestError as e:
        raise cc.CliError(EXIT_ERROR, str(e)) from None
    _out(
        f"{slug}: {result.files} file ({len(result.saltati)} saltati), chunk nuovi {result.chunks_nuovi}, "
        f"riusati {result.chunks_riusati}, cancellati {result.chunks_cancellati}, in {result.secondi:.1f} s"
    )
    for error in result.errori:
        _err(f"Errore: {error}")
    return EXIT_ERROR if result.errori else EXIT_OK


def graphify_binary(home: Path) -> Path:
    venv = home_mod.paths(home).venv
    return venv / ("Scripts/graphify.exe" if os.name == "nt" else "bin/graphify")


def run_graphify(
    home: Path,
    slug: str,
    *,
    runner: Callable[..., subprocess.CompletedProcess] = subprocess.run,
) -> int:
    """Re-extract the code graph of a project with Graphify (no LLM) and record the version that made it."""
    try:
        root = Path(registry.load(home)[slug]["root"])
    except KeyError:
        raise cc.CliError(EXIT_USAGE, f"progetto sconosciuto: {slug}") from None
    binary = graphify_binary(home)
    if not binary.is_file():
        raise cc.CliError(EXIT_UNAVAILABLE, f"Graphify non trovato in {binary}: esegui `setup.py --sync`")
    if not root.is_dir():
        raise cc.CliError(EXIT_ERROR, f"la cartella {root} non esiste")
    report_progress("graphify update")
    try:
        done = runner([str(binary), "update", str(root)], cwd=root, timeout=GRAPHIFY_TIMEOUT, text=True,
                      encoding="utf-8", errors="replace", stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    except subprocess.TimeoutExpired:
        raise cc.CliError(EXIT_ERROR, f"Graphify non ha finito entro {GRAPHIFY_TIMEOUT // 60} minuti") from None
    except OSError as e:
        raise cc.CliError(EXIT_ERROR, f"Graphify non si avvia: {e}") from None
    if done.stdout:
        _out(done.stdout.rstrip())
    if done.returncode != 0:
        raise cc.CliError(EXIT_ERROR, f"Graphify è terminato con codice {done.returncode}")
    version = graph.environment_version(home)
    if version is None:
        _err("Versione di Graphify non leggibile: il marcatore non è stato scritto.")
    else:
        graph.write_marker(home, slug, version, graph.graph_json(root))
    report_progress("graphify completato", 1, 1)
    return EXIT_OK


def ollama_pull(
    home: Path,
    model: str | None = None,
    *,
    opener: urllib.request.OpenerDirector | None = None,
) -> int:
    """Download a model with ``POST /api/pull`` (never the ``ollama`` command line)."""
    config = cc._config(home)
    url = str(config.get("infra.ollama.url", "http://127.0.0.1:11434")).rstrip("/")
    name = (model or str(config.get("infra.ollama.model", "embeddinggemma"))).strip()
    if not name:
        raise cc.CliError(EXIT_USAGE, "nome del modello vuoto")
    request = urllib.request.Request(
        url + "/api/pull", data=json.dumps({"model": name, "stream": True}).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST",
    )
    last = (None, -1.0)
    try:
        with (opener or embed._opener()).open(request, timeout=PULL_TIMEOUT) as response:
            for raw in response:
                try:
                    event = json.loads(raw)
                except ValueError:
                    continue
                if not isinstance(event, dict):
                    continue
                if event.get("error"):
                    raise cc.CliError(EXIT_ERROR, f"Ollama: {event['error']}")
                status = str(event.get("status") or "")
                total, done = event.get("total"), event.get("completed")
                if isinstance(total, int) and isinstance(done, int) and total > 0:
                    step = done / total
                    if status != last[0] or step - last[1] >= 0.01 or done == total:
                        last = (status, step)
                        report_progress(status, done, total)
                elif status != last[0]:
                    last = (status, -1.0)
                    report_progress(status)
    except urllib.error.HTTPError as e:
        raise cc.CliError(EXIT_ERROR, f"Ollama ha risposto {e.code} al download di {name}") from None
    except (OSError, http.client.HTTPException) as e:
        raise cc.CliError(
            EXIT_UNAVAILABLE, f"Ollama non risponde su {url} ({e}). Avvialo (`ollama serve`) e rilancia."
        ) from None
    _out(f"Modello {name} pronto.")
    return EXIT_OK


def init(
    home: Path,
    name: str,
    root: Path,
    docs: Sequence[str] | None,
    *,
    use_graphify: bool = False,
    analyze: bool = False,
    target: str = "copilot",
    ensure: Callable[..., None] | None = None,
    runner: Callable[..., subprocess.CompletedProcess] = subprocess.run,
) -> int:
    """Register a project, write its instructions block, index it and (optionally) build its graph."""
    root = Path(root).expanduser()
    if not root.is_absolute():
        root = Path(os.path.abspath(root))
    chosen = list(docs) if docs else (["docs"] if (root / "docs").is_dir() else [])
    entry: dict[str, Any] = {"name": name, "root": str(root), "docs": chosen, "graphify": use_graphify, "analyze": analyze}
    report_progress("registrazione", 1, 4)
    try:
        slug = registry.add(home, entry)
    except registry.RegistryError as e:
        raise cc.CliError(EXIT_USAGE, str(e)) from None
    _out(f"Progetto registrato: {slug} (root {root})")
    report_progress("istruzioni", 2, 4)
    try:
        path, changed = instructions.write(root, slug, target)
    except instructions.InstructionsError as e:
        raise cc.CliError(EXIT_ERROR, f"progetto registrato ma istruzioni non scritte: {e}") from None
    _out(f"{'Aggiornato' if changed else 'Già aggiornato'}: {path}")
    report_progress("indicizzazione", 3, 4)
    if chosen:
        code = reindex(home, slug, "incremental", ensure=ensure)
        if code != EXIT_OK:
            return code
    else:
        _err(f"Nessuna cartella docs in {root}: l'indicizzazione è saltata.")
    if use_graphify:
        report_progress("graphify", 4, 4)
        run_graphify(home, slug, runner=runner)
    report_progress("completato", 4, 4)
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="limet.py", description="Comandi lunghi della dashboard (job).")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("init", help="registra un progetto, scrive le istruzioni, indicizza")
    p.add_argument("name")
    p.add_argument("--root", required=True)
    p.add_argument("--docs", nargs="+")
    p.add_argument("--graphify", action="store_true")
    p.add_argument("--analyze", action="store_true")
    p.add_argument("--target", default="copilot", choices=sorted(instructions.TARGETS))
    p = sub.add_parser("reindex", help="re-indicizza un progetto")
    p.add_argument("project", nargs="?")
    p.add_argument("--project", dest="project_opt")
    p.add_argument("--mode", choices=MODES, default="incremental")
    p = sub.add_parser("graphify", help="aggiorna il grafo del codice")
    p.add_argument("project", nargs="?")
    p.add_argument("--project", dest="project_opt")
    p = sub.add_parser("ollama-pull", help="scarica il modello di embedding via API di Ollama")
    p.add_argument("--model")
    return parser


def main(argv: Sequence[str], cwd: Path | None = None, *, ensure: Callable[..., None] | None = None) -> int:
    try:
        args = build_parser().parse_args(list(argv))
    except SystemExit as e:
        return int(e.code) if isinstance(e.code, int) else EXIT_USAGE
    try:
        home = home_mod.resolve()
    except home_mod.HomeError as e:
        _err(str(e))
        return EXIT_USAGE
    try:
        from limet2 import playground

        with playground.service_guard(home):
            if args.command == "init":
                return init(home, args.name, Path(args.root), args.docs, use_graphify=args.graphify,
                            analyze=args.analyze, target=args.target, ensure=ensure)
            if args.command == "ollama-pull":
                return ollama_pull(home, args.model)
            slug = cc._slug(home, os.environ, cwd or os.getcwd(), args.project_opt or args.project)
            if args.command == "reindex":
                return reindex(home, slug, args.mode, ensure=ensure)
            return run_graphify(home, slug)
    except cc.CliError as e:
        _err(e.message)
        return e.code
    except playground.PlaygroundError as e:
        _err(str(e))
        return EXIT_ERROR
