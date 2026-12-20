"""Qdrant REST client and lazy start of the managed instance (PR-01, PR-04, CS-05).

Standard library only. The client talks JSON over ``urllib`` with a proxy-less opener
(DC-03): the environment proxy never applies to a local database.

``ensure_running`` receives explicit values (the home folder and a mapping with the
``infra.qdrant.*`` keys) and never imports ``limet2.config``.
"""

from __future__ import annotations

import http.client
import importlib
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterable, Mapping, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from . import home as home_mod
from . import qdrant_ctl

DEFAULT_URL = "http://127.0.0.1:6433"
COLLECTION_PREFIX = "CRB_"
WRITE_TIMEOUT = 60.0
READ_TIMEOUT = 30.0
READY_TIMEOUT = 2.0
RETRIES = 3
BACKOFF = (1.0, 2.0, 4.0)
UPSERT_BATCH = 256
DELETE_BATCH = 1000
PAYLOAD_BATCH = 100
SCROLL_PAGE = 1000
FACET_LIMIT = 10_000
START_WAIT = 10.0

# Payload fields a search returns: no vector and no ``image_paths`` (OPT-57).
SEARCH_FIELDS = ("text", "source", "title", "chunk_index", "total_chunks", "image_urls")

_sleep = time.sleep


class QdrantError(Exception):
    """A Qdrant failure. ``status`` is the HTTP status, or ``None`` for network errors."""

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


def collection_name(slug: str) -> str:
    """The collection of a project: ``CRB_<slug>`` (TECN §9.6)."""
    if not isinstance(slug, str) or not slug:
        raise ValueError("slug vuoto")
    return COLLECTION_PREFIX + slug


def _opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _safe_origin(url: str) -> str:
    """``scheme://host:port`` without credentials, path or query."""
    parts = urllib.parse.urlsplit(url)
    host = parts.hostname or "?"
    if ":" in host:
        host = f"[{host}]"
    try:
        port = f":{parts.port}" if parts.port else ""
    except ValueError:
        port = ""
    return f"{parts.scheme or 'http'}://{host}{port}"


def _detail(raw: bytes) -> str:
    """The error text of a Qdrant response body, if any."""
    try:
        body = json.loads(raw)
        status = body.get("status")
        text = status.get("error") if isinstance(status, dict) else status
        return str(text or "").strip()
    except (ValueError, AttributeError):
        return raw[:200].decode("utf-8", "replace").strip()


def ready(url: str, timeout: float = READY_TIMEOUT) -> bool:
    """True if ``GET /readyz`` answers 2xx. Never raises."""
    try:
        with _opener().open(url.rstrip("/") + "/readyz", timeout=timeout) as response:
            return 200 <= response.status < 300
    except (OSError, ValueError, http.client.HTTPException):
        return False


class Client:
    """Minimal Qdrant REST client. One instance per URL; no state besides the settings."""

    def __init__(
        self,
        url: str = DEFAULT_URL,
        *,
        retries: int = RETRIES,
        backoff: Sequence[float] = BACKOFF,
        write_timeout: float = WRITE_TIMEOUT,
        read_timeout: float = READ_TIMEOUT,
    ):
        parts = urllib.parse.urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise QdrantError(f"URL di Qdrant non valido: {_safe_origin(url)}")
        self.url = url.rstrip("/")
        self.origin = _safe_origin(url)
        self.retries = retries
        self.backoff = tuple(backoff)
        self.write_timeout = write_timeout
        self.read_timeout = read_timeout
        self._opener = _opener()

    # -- transport ---------------------------------------------------------------------

    def _request(self, method: str, path: str, body: Any = None, *, read: bool = False) -> Any:
        """Send a request and return the ``result`` field. Retries network errors and 5xx."""
        data = None if body is None else json.dumps(body).encode("utf-8")
        headers = {"Accept": "application/json"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        timeout = self.read_timeout if read else self.write_timeout
        attempts = self.retries + 1
        for attempt in range(attempts):
            request = urllib.request.Request(self.url + path, data=data, headers=headers, method=method)
            try:
                with self._opener.open(request, timeout=timeout) as response:
                    return self._result(response.read(), path)
            except urllib.error.HTTPError as e:
                raw = e.read()
                detail = _detail(raw)
                error = QdrantError(
                    f"Qdrant ha risposto {e.code} a {method} {path}" + (f": {detail}" if detail else ""), e.code
                )
                if e.code < 500:
                    raise error from None
            except (OSError, http.client.HTTPException) as e:
                reason = getattr(e, "reason", e)
                error = QdrantError(f"Qdrant non raggiungibile su {self.origin} ({type(reason).__name__})")
                if isinstance(reason, ConnectionRefusedError):
                    raise error from None  # nothing listens: waiting does not help (ensure_running starts it)
            if attempt + 1 < attempts:
                _sleep(self.backoff[min(attempt, len(self.backoff) - 1)] if self.backoff else 0)
        raise error

    def _result(self, raw: bytes, path: str) -> Any:
        if not raw:
            return None
        try:
            body = json.loads(raw)
        except ValueError:
            raise QdrantError(f"Qdrant ha risposto con un corpo non JSON a {path}") from None
        return body.get("result") if isinstance(body, dict) else body

    @staticmethod
    def _path(collection: str, rest: str = "") -> str:
        return "/collections/" + urllib.parse.quote(collection, safe="") + rest

    # -- collection --------------------------------------------------------------------

    def ready(self) -> bool:
        return ready(self.url)

    def collection_exists(self, collection: str) -> bool:
        result = self._request("GET", self._path(collection, "/exists"), read=True)
        return bool(isinstance(result, dict) and result.get("exists"))

    def vector_size(self, collection: str) -> int | None:
        """Dimension of the unnamed vector of an existing collection, or ``None``."""
        result = self._request("GET", self._path(collection), read=True)
        try:
            return int(result["config"]["params"]["vectors"]["size"])
        except (KeyError, TypeError, ValueError):
            return None

    def ensure_collection(self, collection: str, dimension: int) -> bool:
        """Create the collection (cosine distance) and its ``source`` index. True if created."""
        if self.collection_exists(collection):
            return False
        body = {"vectors": {"size": int(dimension), "distance": "Cosine"}}
        self._request("PUT", self._path(collection), body)
        self.ensure_keyword_index(collection, "source")
        return True

    def ensure_keyword_index(self, collection: str, key: str) -> None:
        """Idempotent: Qdrant accepts the same index twice."""
        body = {"field_name": key, "field_schema": "keyword"}
        self._request("PUT", self._path(collection, "/index?wait=true"), body)

    def delete_collection(self, collection: str) -> None:
        """Only for tests: no server or command line calls it (RF-53)."""
        self._request("DELETE", self._path(collection))

    def count(self, collection: str) -> int:
        result = self._request("POST", self._path(collection, "/points/count"), {"exact": True}, read=True)
        return int(result["count"])

    # -- points ------------------------------------------------------------------------

    def upsert(self, collection: str, points: Sequence[Mapping[str, Any]]) -> int:
        """Write points in groups of at most 256 with ``wait=true`` (BUG-40). Returns the count."""
        for start in range(0, len(points), UPSERT_BATCH):
            group = list(points[start : start + UPSERT_BATCH])
            self._request("PUT", self._path(collection, "/points?wait=true"), {"points": group})
        return len(points)

    def scroll_ids(self, collection: str, source: str) -> list[int]:
        """Ids of the points of one source (no payload, no vector)."""
        flt = {"must": [{"key": "source", "match": {"value": source}}]}
        ids: list[int] = []
        for page in self._scroll(collection, flt, False):
            ids.extend(point["id"] for point in page)
        return ids

    def scroll_payloads(self, collection: str, fields: Sequence[str]) -> Iterable[tuple[int, dict[str, Any]]]:
        """Yield ``(id, payload)`` of every point, with only the listed payload fields (no vectors)."""
        for page in self._scroll(collection, None, {"include": list(fields)}):
            for point in page:
                yield point["id"], point.get("payload") or {}

    def _scroll(self, collection: str, flt: Mapping[str, Any] | None, payload: Any):
        """Yield the pages of a scroll until ``next_page_offset`` is empty."""
        offset = None
        while True:
            body: dict[str, Any] = {"limit": SCROLL_PAGE, "with_payload": payload, "with_vector": False}
            if flt is not None:
                body["filter"] = flt
            if offset is not None:
                body["offset"] = offset
            result = self._request("POST", self._path(collection, "/points/scroll"), body, read=True)
            yield result.get("points") or []
            offset = result.get("next_page_offset")
            if offset is None:
                return

    def delete_points(self, collection: str, ids: Sequence[int]) -> int:
        for start in range(0, len(ids), DELETE_BATCH):
            group = list(ids[start : start + DELETE_BATCH])
            self._request("POST", self._path(collection, "/points/delete?wait=true"), {"points": group})
        return len(ids)

    def set_payload(self, collection: str, updates: Iterable[tuple[Sequence[int], Mapping[str, Any]]]) -> int:
        """Merge a payload into groups of points, without touching the vectors.

        ``updates`` is a list of ``(ids, payload)``. Many groups go in one request through
        the batch endpoint. Returns the number of groups applied.
        """
        operations = [{"set_payload": {"payload": dict(payload), "points": list(ids)}} for ids, payload in updates if ids]
        for start in range(0, len(operations), PAYLOAD_BATCH):
            group = operations[start : start + PAYLOAD_BATCH]
            self._request("POST", self._path(collection, "/points/batch?wait=true"), {"operations": group})
        return len(operations)

    def facet(self, collection: str, key: str, limit: int = FACET_LIMIT) -> dict[str, int]:
        """Number of points per distinct value of a payload key (exact counts)."""
        body = {"key": key, "limit": limit, "exact": True}
        result = self._request("POST", self._path(collection, "/facet"), body, read=True)
        return {str(hit["value"]): int(hit["count"]) for hit in (result or {}).get("hits", [])}

    def sources(self, collection: str) -> dict[str, int]:
        """Chunks per source (PR-04): facet, or a payload-only scroll if the facet is unavailable or truncated."""
        try:
            counts = self.facet(collection, "source", FACET_LIMIT)
        except QdrantError as e:
            if e.status is None or e.status >= 500 or e.status in (401, 403):
                raise
            counts = None
        if counts is not None and len(counts) < FACET_LIMIT:
            return counts
        counts = {}
        for page in self._scroll(collection, None, {"include": ["source"]}):
            for point in page:
                source = (point.get("payload") or {}).get("source")
                if source is not None:
                    counts[str(source)] = counts.get(str(source), 0) + 1
        return counts

    def search(self, collection: str, vector: Sequence[float], limit: int) -> list[dict[str, Any]]:
        """Nearest points with the reduced payload and no vector (OPT-57)."""
        body = {
            "vector": list(vector),
            "limit": int(limit),
            "with_payload": {"include": list(SEARCH_FIELDS)},
            "with_vector": False,
        }
        return self._request("POST", self._path(collection, "/points/search"), body, read=True) or []


# -- lazy start (CS-05, DC-07) ----------------------------------------------------------

_ready_urls: set[str] = set()
_start_lock = threading.Lock()


def forget(url: str | None = None) -> None:
    """Drop the "already checked" memory, for one URL or all of them."""
    with _start_lock:
        if url is None:
            _ready_urls.clear()
        else:
            _ready_urls.discard(url)


def _owned_playground_qdrant(
    home: Path,
    manifest: Any,
    url: str,
    ctl: Any,
    state: Any | None = None,
) -> Any:
    playground = importlib.import_module("limet2.playground")
    raw = playground.read_process_record(manifest.qdrant_pid)
    record = playground.normalize_process_record(raw, manifest.home, kind="qdrant")
    pid, _ = playground.assert_owned_process(
        record,
        manifest.home,
        manifest.home / "qdrant",
    )
    current = state or ctl.status(home_mod.paths(home).qdrant, url, True)
    if (
        current.state != qdrant_ctl.ATTIVO
        or not current.ready
        or current.pid != pid
    ):
        raise QdrantError(
            f"Qdrant playground non verificato come proprio e pronto su {url}"
        )
    return current


@contextmanager
def contact_guard(home: Path, config: Mapping[str, Any], *, ctl: Any = qdrant_ctl):
    """Serialize and prove ownership for every playground Qdrant contact."""
    playground = importlib.import_module("limet2.playground")
    target = Path(home)
    try:
        with playground.service_guard(target):
            manifest = playground.validate_playground_service_config(target, config)
            if manifest is not None:
                url = str(
                    config.get("infra.qdrant.url", DEFAULT_URL) or DEFAULT_URL
                ).rstrip("/")
                _owned_playground_qdrant(target, manifest, url, ctl)
            yield manifest
    except playground.PlaygroundError as e:
        raise QdrantError(str(e)) from None
    except qdrant_ctl.QdrantCtlError as e:
        raise QdrantError(str(e)) from None


def _plugin_lock() -> Path:
    return Path(__file__).resolve().parents[2] / "qdrant.lock"


def _binary(paths: home_mod.HomePaths, lock_path: Path) -> Path:
    try:
        version = str(json.loads(lock_path.read_text(encoding="utf-8"))["version"])
    except (OSError, ValueError, KeyError, TypeError):
        raise QdrantError("Qdrant non installato: esegui il setup (qdrant.lock illeggibile)") from None
    if not re.fullmatch(r"[0-9A-Za-z.+_-]+", version):
        raise QdrantError("Qdrant non installato: esegui il setup (versione non valida in qdrant.lock)")
    return paths.qdrant_version_dir(version) / ("qdrant.exe" if os.name == "nt" else "qdrant")


def ensure_running(
    home: Path,
    config: Mapping[str, Any],
    *,
    force: bool = False,
    wait: float = START_WAIT,
    lock_path: Path | None = None,
    ctl: Any = qdrant_ctl,
) -> None:
    """Make sure Qdrant answers, starting the managed instance if it is stopped.

    ``config`` is any mapping with the keys ``infra.qdrant.managed`` and ``infra.qdrant.url``.
    After a success the check is skipped until ``force=True`` (the caller passes it once
    after a connection error). Failures are not remembered: the next call tries again.
    Raises ``QdrantError``.
    """
    playground = importlib.import_module("limet2.playground")

    try:
        with playground.service_guard(home):
            manifest = playground.validate_playground_service_config(home, config)
            url = str(config.get("infra.qdrant.url", DEFAULT_URL) or DEFAULT_URL).rstrip("/")
            managed = bool(config.get("infra.qdrant.managed", True))
            exclusive = manifest is not None
            with _start_lock:
                if force:
                    _ready_urls.discard(url)
                if not exclusive and url in _ready_urls:
                    return
                _check(
                    Path(home),
                    url,
                    managed,
                    wait,
                    lock_path or _plugin_lock(),
                    ctl,
                    exclusive=exclusive,
                    manifest=manifest,
                )
                _ready_urls.add(url)
    except playground.PlaygroundError as e:
        raise QdrantError(str(e)) from None


def invalidate(url: str) -> None:
    """Forget a cached ready URL after a verified stop."""
    _ready_urls.discard(str(url).rstrip("/"))


def _check(
    home: Path,
    url: str,
    managed: bool,
    wait: float,
    lock_path: Path,
    ctl: Any,
    *,
    exclusive: bool = False,
    manifest: Any | None = None,
) -> None:
    origin = _safe_origin(url)
    unreachable = QdrantError(
        f"Qdrant non risponde su {origin}: avvia il servizio o correggi infra.qdrant.url"
    )
    if not managed:
        if ready(url):
            return
        raise unreachable
    paths = home_mod.paths(home)
    state = ctl.status(paths.qdrant, url, True)
    if state.state == qdrant_ctl.ESTRANEO:
        # A foreign process holds the port: never start, never stop. It is usable only if it is a ready Qdrant.
        if exclusive:
            raise QdrantError(
                f"porta playground Qdrant {origin} occupata da un processo estraneo"
            )
        if ready(url):
            return
        raise unreachable
    if state.state == qdrant_ctl.ATTIVO and state.ready:
        if exclusive:
            if manifest is None:
                raise QdrantError("manifest playground mancante per verificare Qdrant")
            _owned_playground_qdrant(home, manifest, url, ctl, state)
        return
    binary = _binary(paths, lock_path)
    if not binary.is_file():
        raise QdrantError("Qdrant non installato: esegui il setup")
    log = paths.logs / "qdrant.log"
    try:
        ctl.start(paths.qdrant, binary, paths.qdrant_config, url, log_path=log, timeout=wait)
    except (qdrant_ctl.QdrantCtlError, OSError) as e:
        # Another session may have started it first: its process then answers /readyz.
        deadline = time.monotonic() + wait
        while time.monotonic() < deadline:
            if ready(url):
                return
            time.sleep(0.2)
        first = str(e).splitlines()[0] if str(e) else type(e).__name__
        raise QdrantError(f"Qdrant non si avvia entro {wait:g} secondi: {first}. Log: {log}") from None
