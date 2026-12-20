"""Incremental ingest of the project documents into Qdrant (PR-06, PR-07, PR-08).

A chunk id depends only on the relative source and on the chunk text (DC-04), so a file that
changes costs one embedding per new chunk and nothing else. The collection is the source of
truth; the manifest (``cache/manifests/<slug>.json``) is only a cache that avoids reading
unchanged files.

Writes only to the collection ``CRB_<slug>``, to ``assets/<slug>/`` (through ``convert``) and to
the manifest. The code never deletes a collection.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shutil
import tempfile
import time
import urllib.parse
from collections import Counter, defaultdict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import config_schema, convert, embed, qdrant
from . import home as home_mod
from . import registry
from .fsutil import atomic_write_text

CHUNK_SIZE = 100
CHUNK_OVERLAP = 20
MAX_WORDS_PER_CHUNK = 150
MANIFEST_VERSION = 1
MIN_RATE_SAMPLE = embed.BATCH  # fewer embeddings do not update the measured rate
EMBED_SLICE = qdrant.UPSERT_BATCH  # embed and write in slices, so an interrupted file resumes

_IMAGE_ONLY_RE = re.compile(r"^(\s*!\[[^\]]*\]\([^)]+\)\s*)+$")
_H1_RE = re.compile(r"^#[ \t]+(\S.*?)[ \t#]*$")
_ID_MASK = (1 << 63) - 1


class IngestError(Exception):
    """The ingest cannot start or cannot go on (settings, folders, collection)."""


@dataclass
class IngestResult:
    files: int = 0
    saltati: list[tuple[str, str]] = field(default_factory=list)  # (source, reason)
    chunks_nuovi: int = 0
    chunks_riusati: int = 0
    chunks_cancellati: int = 0
    embedding: int = 0
    secondi: float = 0.0
    errori: list[str] = field(default_factory=list)  # "<source>: <message>"


@dataclass(frozen=True)
class Estimate:
    chunks: int
    chunk_per_s: float | None
    minutes: int | None
    fonte: str  # "manifest" or "sconosciuta"


Progress = Callable[[str, dict[str, Any]], None]


# -- chunking and ids (PR-06) ------------------------------------------------------------


def _is_image_only(paragraph: str) -> bool:
    """True for a paragraph made only of image links: it sticks to the text above."""
    return bool(_IMAGE_ONLY_RE.match(paragraph.strip()))


def chunk(text: str) -> list[str]:
    """Paragraphs merged up to 100 words, 20 words of overlap, 150 words at most (as LIMET2)."""
    paragraphs = re.split(r"\n\n+", text)
    chunks: list[str] = []
    current: list[str] = []
    current_len = 0
    for paragraph in paragraphs:
        length = len(paragraph.split())
        if current_len + length > CHUNK_SIZE and current and not _is_image_only(paragraph):
            chunks.append("\n\n".join(current))
            overlap_words, overlap = 0, []
            for previous in reversed(current):
                overlap_words += len(previous.split())
                if overlap_words >= CHUNK_OVERLAP:
                    break
                overlap.insert(0, previous)
            current = overlap
            current_len = sum(len(p.split()) for p in current)
        current.append(paragraph)
        current_len += length
    if current:
        chunks.append("\n\n".join(current))

    result: list[str] = []
    for item in chunks:
        words = item.split()
        if len(words) > MAX_WORDS_PER_CHUNK:
            for start in range(0, len(words), MAX_WORDS_PER_CHUNK):
                result.append(" ".join(words[start : start + MAX_WORDS_PER_CHUNK]))
        else:
            result.append(item)
    return [item.strip() for item in result if item.strip()]


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def chunk_id(source: str, text: str, occurrence: int = 0) -> int:
    """63-bit id from the relative source, the chunk text and the occurrence of identical chunks (DC-04)."""
    raw = f"{source}\0{_digest(text)}\0{occurrence}".encode("utf-8")
    return int.from_bytes(hashlib.sha256(raw).digest()[:8], "big") & _ID_MASK


def chunk_ids(source: str, chunks: Sequence[str]) -> list[int]:
    """Ids of the chunks of one file; identical chunks get occurrence 0, 1, 2…"""
    seen: Counter[str] = Counter()
    ids = []
    for text in chunks:
        key = _digest(text)
        ids.append(chunk_id(source, text, seen[key]))
        seen[key] += 1
    return ids


def title_of(text: str, source: str) -> str:
    """First Markdown H1 outside code fences, or the file name without extension."""
    fenced = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith(("```", "~~~")):
            fenced = not fenced
        elif not fenced:
            found = _H1_RE.match(line.rstrip())
            if found:
                return found.group(1)
    return Path(source).stem


# -- manifest (PR-06) --------------------------------------------------------------------


def _manifest_path(home: Path, slug: str) -> Path:
    return home_mod.paths(home).cache_manifests / f"{slug}.json"


def read_manifest(home: Path, slug: str) -> dict[str, Any] | None:
    """The manifest of a project; a missing, unreadable or malformed file counts as absent."""
    try:
        data = json.loads(_manifest_path(home, slug).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("version") != MANIFEST_VERSION:
        return None
    if not isinstance(data.get("sources"), dict) or not all(
        key in data for key in ("model", "dimension", "doc_prefix", "chunk_words")
    ):
        return None
    for entry in data["sources"].values():
        if not isinstance(entry, dict) or not isinstance(entry.get("sha256"), str) or not isinstance(entry.get("chunks"), int):
            return None
    return data


def write_manifest(home: Path, slug: str, manifest: Mapping[str, Any]) -> None:
    path = _manifest_path(home, slug)
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(path, json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")


def _header(config: Mapping[str, Any]) -> dict[str, Any]:
    doc_prefix, _ = embed.prefixes(config)
    return {
        "version": MANIFEST_VERSION,
        "model": _cfg(config, "infra.ollama.model"),
        "dimension": int(_cfg(config, "infra.ollama.dim")),
        "doc_prefix": doc_prefix,
        "chunk_words": [CHUNK_SIZE, CHUNK_OVERLAP, MAX_WORDS_PER_CHUNK],
    }


def _header_of(manifest: Mapping[str, Any]) -> dict[str, Any]:
    return {key: manifest[key] for key in ("version", "model", "dimension", "doc_prefix", "chunk_words")}


def _cfg(config: Mapping[str, Any], key: str) -> Any:
    return config.get(key, config_schema.SCHEMA[key].default)


# -- project and files -------------------------------------------------------------------


@dataclass(frozen=True)
class _Project:
    slug: str
    collection: str
    root: Path
    folders: list[Path]


def _resolve_project(home: Path, project: str | Mapping[str, Any]) -> _Project:
    if isinstance(project, str):
        entries = registry.load(home)
        if project not in entries:
            raise IngestError(f"progetto sconosciuto: {project}")
        entry, slug = entries[project], project
    else:
        entry = project
        try:
            slug = registry.slugify(str(entry.get("name", "")))
        except registry.RegistryError as e:
            raise IngestError(str(e)) from None
    root_value = entry.get("root")
    if not root_value or not Path(str(root_value)).is_dir():
        raise IngestError(f"{slug}: la root del progetto non esiste: {root_value}")
    root = Path(str(root_value))
    docs = entry.get("docs") or []
    if not docs:
        raise IngestError(f"{slug}: nessuna cartella docs configurata: indica dove stanno i documenti")
    folders = []
    for doc in docs:
        folder = Path(str(doc))
        folder = folder if folder.is_absolute() else root / folder
        if not folder.exists():
            raise IngestError(f"{slug}: la cartella docs non esiste: {folder}")
        folders.append(folder)
    return _Project(slug, qdrant.collection_name(slug), root, folders)


def _source_of(path: Path, root: Path, folder: Path) -> str:
    """Path relative to the project root with ``/``; relative to the docs folder if outside the root."""
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return (path.name if folder.is_file() else path.relative_to(folder).as_posix())


def _scan(project: _Project) -> tuple[list[tuple[str, Path]], list[tuple[str, str]]]:
    """Supported files as ``(source, path)`` without duplicates, plus the unsupported ones."""
    found: dict[str, Path] = {}
    skipped: list[tuple[str, str]] = []
    for folder in project.folders:
        files = convert.candidates(folder)
        if folder.is_file() and not files:
            skipped.append((folder.name, f"formato non supportato: {folder.suffix or folder.name}"))
        for path in files:
            found.setdefault(_source_of(path, project.root, folder), path)
    return sorted(found.items()), skipped


def _sha256(path: Path) -> str:
    sha = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            sha.update(block)
    return sha.hexdigest()


def _client(config: Mapping[str, Any]) -> qdrant.Client:
    try:
        return qdrant.Client(str(_cfg(config, "infra.qdrant.url")))
    except qdrant.QdrantError as e:
        raise IngestError(str(e)) from None


def _check_header(manifest: Mapping[str, Any] | None, header: Mapping[str, Any], force: bool) -> None:
    if manifest is None or force:
        return
    old = _header_of(manifest)
    changed = [key for key in ("model", "dimension", "doc_prefix", "chunk_words") if old[key] != header[key]]
    if changed:
        raise IngestError(
            f"modello cambiato ({', '.join(changed)}): gli embedding esistenti non sono confrontabili; usa `--force`"
        )


def _check_collection(client: qdrant.Client, collection: str, dimension: int) -> bool:
    """True if the collection exists. A different vector size is an error: the code never deletes it."""
    try:
        if not client.collection_exists(collection):
            return False
        size = client.vector_size(collection)
    except qdrant.QdrantError as e:
        raise IngestError(f"Qdrant: {e}") from None
    if size is not None and size != dimension:
        raise IngestError(
            f"la collection {collection} ha vettori da {size} dimensioni, il modello ne produce {dimension}: "
            f"cancella {collection} a mano (il plugin non cancella mai una collection) e rilancia"
        )
    return True


def _image_fields(chunk_text: str, slug: str, source: str, port: int) -> tuple[list[str], list[str]]:
    names = list(dict.fromkeys(convert.extract_image_names(chunk_text)))
    base = f"{slug}/{source}/images"
    quoted = "/".join(urllib.parse.quote(part) for part in base.split("/"))
    paths = [f"{base}/{name}" for name in names]
    urls = [f"http://127.0.0.1:{port}/assets/{quoted}/{urllib.parse.quote(name)}" for name in names]
    return paths, urls


def _emit(progress: Progress | None, event: str, data: dict[str, Any]) -> None:
    if progress is not None:
        progress(event, data)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _norm_root(value: str) -> str:
    return os.path.normcase(os.path.normpath(value))


# -- ingest (PR-07) ----------------------------------------------------------------------


def _ingest_impl(
    home: Path,
    config: Mapping[str, Any],
    project: str | Mapping[str, Any],
    *,
    force: bool = False,
    prune: bool = False,
    prune_root: str | None = None,
    progress: Progress | None = None,
    client: qdrant.Client | None = None,
    embedder: embed.Embedder | None = None,
) -> IngestResult:
    """Index the documents of a project; see the module docstring and SPEC PR-07.

    ``project`` is a slug of the registry or a registry entry. A file that fails goes into
    ``errori`` and the other files go on. Raises ``IngestError`` before any write when the
    settings changed (and ``force`` is off), the folders are missing or the vector size differs.
    """
    started = time.monotonic()
    home = Path(home)
    try:
        from limet2 import playground

        playground.require_service_session(home)
        playground.validate_playground_service_config(home, config)
    except playground.PlaygroundError as e:
        raise IngestError(str(e)) from None
    proj = _resolve_project(home, project)
    header = _header(config)
    manifest = read_manifest(home, proj.slug)
    _check_header(manifest, header, force)
    files, unsupported = _scan(proj)
    if prune and not files:
        raise IngestError(f"{proj.slug}: nessun file supportato sotto le cartelle docs: `--prune` annullato")

    client = client or _client(config)
    embedder = embedder or embed.Embedder.from_config(config)
    exists = _check_collection(client, proj.collection, header["dimension"])
    try:
        counts = client.sources(proj.collection) if exists else {}
        client.ensure_collection(proj.collection, header["dimension"])
        client.ensure_keyword_index(proj.collection, "source")
    except qdrant.QdrantError as e:
        raise IngestError(f"Qdrant: {e}") from None

    fresh = manifest is None
    if fresh:
        manifest = {**header, "rate": None, "sources": {}}
    assets = home_mod.paths(home).assets
    root_value = str(proj.root)
    port = int(_cfg(config, "general.dashboard.port"))
    result = IngestResult(files=len(files), saltati=list(unsupported))
    embed_seconds = 0.0
    _emit(progress, "inizio", {"files": len(files)})

    for index, (source, path) in enumerate(files, start=1):
        info = {"source": source, "indice": index, "totale": len(files)}
        try:
            sha = _sha256(path)
            entry = manifest["sources"].get(source)
            if not force and entry and entry["sha256"] == sha and counts.get(source, 0) == entry["chunks"]:
                result.saltati.append((source, "invariato"))
                result.chunks_riusati += entry["chunks"]
                _emit(progress, "file", {**info, "stato": "saltato"})
                continue

            converted = convert.to_markdown(path, assets, proj.slug, source)
            chunks = chunk(converted.text)
            ids = chunk_ids(source, chunks)
            title = title_of(converted.text, source)
            existing = set(client.scroll_ids(proj.collection, source))
            reusable = set() if force else existing
            missing = [i for i, point_id in enumerate(ids) if point_id not in reusable]

            for start in range(0, len(missing), EMBED_SLICE):
                part = missing[start : start + EMBED_SLICE]
                tick = time.perf_counter()
                vectors = embedder.embed_texts([chunks[i] for i in part], "document")
                embed_seconds += time.perf_counter() - tick
                points = []
                for i, vector in zip(part, vectors):
                    image_paths, image_urls = _image_fields(chunks[i], proj.slug, source, port)
                    points.append(
                        {
                            "id": ids[i],
                            "vector": vector,
                            "payload": {
                                "text": chunks[i],
                                "source": source,
                                "title": title,
                                "chunk_index": i,
                                "total_chunks": len(chunks),
                                "image_paths": image_paths,
                                "image_urls": image_urls,
                                "root": root_value,
                            },
                        }
                    )
                client.upsert(proj.collection, points)
                result.embedding += len(part)
                _emit(progress, "embedding", {**info, "fatti": start + len(part), "totali": len(missing), "secondi": embed_seconds})

            obsolete = sorted(existing - set(ids))
            if obsolete:
                client.delete_points(proj.collection, obsolete)
            new = set(missing)
            groups: dict[int, list[int]] = defaultdict(list)
            for i, point_id in enumerate(ids):
                if i not in new:
                    groups[i].append(point_id)
            client.set_payload(
                proj.collection,
                (
                    (point_ids, {"chunk_index": i, "total_chunks": len(chunks), "title": title, "root": root_value})
                    for i, point_ids in groups.items()
                ),
            )

            manifest["sources"][source] = {"sha256": sha, "chunks": len(chunks), "updated": _now()}
            write_manifest(home, proj.slug, manifest)
            result.chunks_nuovi += len(missing)
            result.chunks_riusati += len(ids) - len(missing)
            result.chunks_cancellati += len(obsolete)
            _emit(progress, "file", {**info, "stato": "indicizzato", "chunks": len(chunks), "nuovi": len(missing)})
        except (convert.ConvertError, embed.EmbedError, qdrant.QdrantError, OSError) as e:
            result.errori.append(f"{source}: {e}")
            _emit(progress, "file", {**info, "stato": "errore", "errore": str(e)})

    try:
        if prune:
            _prune(client, proj, {source for source, _ in files}, counts, manifest, assets, result)
        if prune_root:
            _prune_root(client, proj, prune_root, manifest, result)
    except qdrant.QdrantError as e:
        result.errori.append(f"pulizia: {e}")

    if result.embedding >= MIN_RATE_SAMPLE:
        manifest["rate"] = round(result.embedding / max(embed_seconds, 1e-6), 3)
    if not result.errori:
        manifest.update(header)
    write_manifest(home, proj.slug, manifest)
    result.secondi = round(time.monotonic() - started, 3)
    _emit(progress, "fine", {"embedding": result.embedding, "errori": len(result.errori)})
    return result


def _prune(
    client: qdrant.Client,
    proj: _Project,
    on_disk: set[str],
    counts: Mapping[str, int],
    manifest: dict[str, Any],
    assets: Path,
    result: IngestResult,
) -> None:
    """Delete the sources that are in the collection but no longer under the docs folders."""
    for source in sorted(set(counts) - on_disk):
        ids = client.scroll_ids(proj.collection, source)
        client.delete_points(proj.collection, ids)
        result.chunks_cancellati += len(ids)
        manifest["sources"].pop(source, None)
        try:
            shutil.rmtree(convert.target_dir(assets, proj.slug, source), ignore_errors=True)
        except convert.ConvertError:
            pass


def _prune_root(client: qdrant.Client, proj: _Project, keep: str, manifest: dict[str, Any], result: IngestResult) -> None:
    """Delete the points written under another project root (BUG-04); points without ``root`` stay."""
    wanted = _norm_root(keep)
    stale: list[int] = []
    sources: set[str] = set()
    for point_id, payload in client.scroll_payloads(proj.collection, ("root", "source")):
        root = payload.get("root")
        if isinstance(root, str) and _norm_root(root) != wanted:
            stale.append(point_id)
            sources.add(str(payload.get("source")))
    if stale:
        client.delete_points(proj.collection, stale)
        result.chunks_cancellati += len(stale)
    for source in sources:
        manifest["sources"].pop(source, None)


# -- estimate (PR-08) --------------------------------------------------------------------


def _estimate_impl(
    home: Path,
    config: Mapping[str, Any],
    project: str | Mapping[str, Any],
    force: bool = False,
    *,
    client: qdrant.Client | None = None,
) -> Estimate:
    """Chunks to embed and minutes, without calling Ollama or writing to Qdrant or to the home.

    The rate is the one saved in the manifest by the last ingest; without it ``minutes`` is ``None``.
    """
    home = Path(home)
    try:
        from limet2 import playground

        playground.require_service_session(home)
        playground.validate_playground_service_config(home, config)
    except playground.PlaygroundError as e:
        raise IngestError(str(e)) from None
    proj = _resolve_project(home, project)
    header = _header(config)
    manifest = read_manifest(home, proj.slug)
    _check_header(manifest, header, force)
    files, _ = _scan(proj)
    client = client or _client(config)
    exists = _check_collection(client, proj.collection, header["dimension"])
    entries = (manifest or {}).get("sources", {})
    total = 0
    try:
        counts = client.sources(proj.collection) if exists else {}
        with tempfile.TemporaryDirectory(prefix="limet2-estimate-") as scratch:
            for source, path in files:
                entry = entries.get(source)
                if not force and entry and entry["sha256"] == _sha256(path) and counts.get(source, 0) == entry["chunks"]:
                    continue
                try:
                    chunks = chunk(convert.to_markdown(path, scratch, proj.slug, source).text)
                except convert.ConvertError:
                    continue  # the ingest reports it; it adds nothing to embed
                ids = chunk_ids(source, chunks)
                present = set() if force or not exists else set(client.scroll_ids(proj.collection, source))
                total += sum(1 for point_id in ids if point_id not in present)
    except qdrant.QdrantError as e:
        raise IngestError(f"Qdrant: {e}") from None

    rate = (manifest or {}).get("rate")
    if isinstance(rate, (int, float)) and not isinstance(rate, bool) and rate > 0:
        return Estimate(total, float(rate), math.ceil(total / rate / 60), "manifest")
    return Estimate(total, None, 0 if total == 0 else None, "sconosciuta")


def ingest(
    home: Path,
    config: Mapping[str, Any],
    project: str | Mapping[str, Any],
    *,
    force: bool = False,
    prune: bool = False,
    prune_root: str | None = None,
    progress: Progress | None = None,
    client: qdrant.Client | None = None,
    embedder: embed.Embedder | None = None,
) -> IngestResult:
    """Index while holding the playground lifecycle guard across every Qdrant/file write."""
    try:
        with qdrant.contact_guard(Path(home), config):
            return _ingest_impl(
                Path(home),
                config,
                project,
                force=force,
                prune=prune,
                prune_root=prune_root,
                progress=progress,
                client=client,
                embedder=embedder,
            )
    except qdrant.QdrantError as e:
        raise IngestError(str(e)) from None


def estimate(
    home: Path,
    config: Mapping[str, Any],
    project: str | Mapping[str, Any],
    force: bool = False,
    *,
    client: qdrant.Client | None = None,
) -> Estimate:
    """Estimate while holding the playground lifecycle guard across every read."""
    try:
        with qdrant.contact_guard(Path(home), config):
            return _estimate_impl(
                Path(home),
                config,
                project,
                force,
                client=client,
            )
    except qdrant.QdrantError as e:
        raise IngestError(str(e)) from None
