"""The single client of Ollama: embeddings and processor status (PR-02, PR-03).

Standard library only. The one entry point is ``POST <url>/api/embed`` (never
``/api/embeddings``, BUG-32), sent in batches of 32 texts (BUG-39). Like ``limet2.qdrant``
it talks over ``urllib`` with a proxy-less opener: a local server never goes through the
environment proxy.
"""

from __future__ import annotations

import http.client
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from . import config_schema

BATCH = 32
TIMEOUT = 300.0
STATUS_TIMEOUT = 5.0
RETRIES = 3
BACKOFF = (1.0, 2.0, 4.0)
LOCAL_HOSTS = ("127.0.0.1", "localhost", "::1")
KINDS = ("document", "query")

# Words in a 400 body that mean "the text is too long for the model": the batch is halved.
_TOO_LONG = ("length", "context", "too long", "exceed", "token")

# Per-model prefixes (PR-03): model name without tag -> (document, query).
PREFIX_TABLE: dict[str, tuple[str, str]] = {
    "embeddinggemma": ("title: none | text: ", "task: search result | query: "),
    "nomic-embed-text": ("search_document: ", "search_query: "),
}

_sleep = time.sleep


class EmbedError(Exception):
    """An Ollama failure. ``batch`` is the 0-based index of the failing batch, if any."""

    def __init__(self, message: str, batch: int | None = None):
        super().__init__(message)
        self.batch = batch


def _opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _origin(url: str) -> str:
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


def base_name(model: str) -> str:
    """The model name without its tag: ``embeddinggemma:latest`` -> ``embeddinggemma``."""
    return model.strip().split(":", 1)[0]


def _detail(raw: bytes) -> str:
    try:
        body = json.loads(raw)
        return str(body.get("error") or "").strip() if isinstance(body, dict) else ""
    except ValueError:
        return raw[:200].decode("utf-8", "replace").strip()


def prefixes(config: Mapping[str, Any]) -> tuple[str, str]:
    """``(document, query)`` prefixes for the configured model (PR-03).

    A configured value that differs from the schema default is the user's choice and always
    wins (an empty string means "no prefix"). A value equal to the default follows the model:
    the table above, or no prefix for a model that is not in it.
    """
    model = base_name(str(config.get("infra.ollama.model", config_schema.SCHEMA["infra.ollama.model"].default)))
    table = PREFIX_TABLE.get(model, ("", ""))
    chosen = []
    for position, key in enumerate(("cerebro.embedding.document_prefix", "cerebro.embedding.query_prefix")):
        default = config_schema.SCHEMA[key].default
        value = config.get(key, default)
        chosen.append(table[position] if value == default else value)
    return chosen[0], chosen[1]


class Embedder:
    """Embeds texts with one Ollama model. Holds only settings."""

    def __init__(
        self,
        url: str,
        model: str,
        dim: int,
        keep_alive: str = "30m",
        doc_prefix: str = "",
        query_prefix: str = "",
        *,
        retries: int = RETRIES,
        backoff: Sequence[float] = BACKOFF,
        timeout: float = TIMEOUT,
        log: Callable[[str], None] | None = None,
    ):
        parts = urllib.parse.urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise EmbedError(f"URL di Ollama non valido: {_origin(url)}")
        self.url = url.rstrip("/")
        self.origin = _origin(url)
        self.model = model
        self.dim = int(dim)
        self.keep_alive = keep_alive
        self.doc_prefix = doc_prefix
        self.query_prefix = query_prefix
        self.retries = retries
        self.backoff = tuple(backoff)
        self.timeout = timeout
        self._log = log or (lambda message: print(message, file=sys.stderr))
        self._opener = _opener()
        if parts.hostname not in LOCAL_HOSTS:
            self._log(f"avviso: Ollama su {self.origin} non è locale; i testi dei documenti escono da questo computer")

    @classmethod
    def from_config(cls, config: Mapping[str, Any], **kw: Any) -> "Embedder":
        schema = config_schema.SCHEMA

        def value(key: str) -> Any:
            return config.get(key, schema[key].default)

        doc, query = prefixes(config)
        return cls(
            value("infra.ollama.url"),
            value("infra.ollama.model"),
            value("infra.ollama.dim"),
            value("cerebro.ollama.keep_alive"),
            doc,
            query,
            **kw,
        )

    # -- public ------------------------------------------------------------------------

    def embed_texts(self, texts: Sequence[str], kind: str) -> list[list[float]]:
        """One vector per text, in order. ``kind`` is ``document`` or ``query`` (it picks the prefix)."""
        if kind not in KINDS:
            raise ValueError(f"kind deve essere uno tra: {', '.join(KINDS)}")
        prefix = self.doc_prefix if kind == "document" else self.query_prefix
        prepared = [prefix + text for text in texts]
        batches = [prepared[start : start + BATCH] for start in range(0, len(prepared), BATCH)]
        vectors: list[list[float]] = []
        for index, batch in enumerate(batches):
            try:
                vectors.extend(self._embed_batch(batch))
            except EmbedError as e:
                if e.batch is not None:
                    raise
                raise EmbedError(f"lotto {index + 1} di {len(batches)}: {e}", index) from None
        return vectors

    def warmup(self) -> None:
        """Load the model with a one-word embedding (used by the command line before the batches)."""
        self._embed_batch(["ciao"])

    # -- transport ---------------------------------------------------------------------

    def _embed_batch(self, texts: list[str]) -> list[list[float]]:
        try:
            return self._post(texts)
        except _TooLong as e:
            if len(texts) == 1:
                raise EmbedError(f"testo troppo lungo per il modello: {e}") from None
            middle = len(texts) // 2
            return self._embed_batch(texts[:middle]) + self._embed_batch(texts[middle:])

    def _post(self, texts: list[str]) -> list[list[float]]:
        body = {"model": self.model, "input": texts, "keep_alive": self.keep_alive, "truncate": True}
        data = json.dumps(body).encode("utf-8")
        attempts = self.retries + 1
        for attempt in range(attempts):
            request = urllib.request.Request(
                self.url + "/api/embed", data=data, method="POST", headers={"Content-Type": "application/json"}
            )
            try:
                with self._opener.open(request, timeout=self.timeout) as response:
                    return self._vectors(response.read(), len(texts))
            except urllib.error.HTTPError as e:
                detail = _detail(e.read())
                if e.code == 404:
                    raise self._not_found(detail) from None
                if e.code == 400 and any(word in detail.lower() for word in _TOO_LONG):
                    raise _TooLong(detail) from None
                error = EmbedError(f"Ollama ha risposto {e.code}" + (f": {detail}" if detail else ""))
                if e.code < 500:
                    raise error from None
            except (OSError, http.client.HTTPException) as e:
                reason = getattr(e, "reason", e)
                error = EmbedError(f"Ollama non risponde su {self.origin} ({type(reason).__name__}): avvia Ollama")
                if isinstance(reason, ConnectionRefusedError):
                    raise error from None  # nothing listens: waiting does not help
            if attempt + 1 < attempts:
                _sleep(self.backoff[min(attempt, len(self.backoff) - 1)] if self.backoff else 0)
        raise error

    def _not_found(self, detail: str) -> EmbedError:
        if "model" in detail.lower():
            return EmbedError(f"modello `{self.model}` non scaricato: esegui `ollama pull {self.model}`")
        return EmbedError("Ollama non ha la rotta /api/embed: aggiorna Ollama")

    def _vectors(self, raw: bytes, expected: int) -> list[list[float]]:
        try:
            vectors = json.loads(raw)["embeddings"]
        except (ValueError, KeyError, TypeError):
            raise EmbedError("risposta di Ollama senza `embeddings`") from None
        if not isinstance(vectors, list) or len(vectors) != expected:
            got = len(vectors) if isinstance(vectors, list) else "?"
            raise EmbedError(f"Ollama ha restituito {got} vettori per {expected} testi")
        for vector in vectors:
            if not isinstance(vector, list) or len(vector) != self.dim:
                size = len(vector) if isinstance(vector, list) else "?"
                raise EmbedError(
                    f"vettore di dimensione {size} invece di {self.dim}: correggi infra.ollama.dim o il modello"
                )
        return vectors


class _TooLong(Exception):
    """Internal: a 400 that says the text exceeds the model's context."""


def ollama_status(url: str, model: str, timeout: float = STATUS_TIMEOUT) -> dict[str, Any]:
    """What ``GET /api/ps`` says about the model (RF-51). Never raises.

    ``processor``: ``gpu`` (all in video memory), ``cpu`` (none), ``misto`` (in between),
    ``sconosciuto`` (Ollama is down or the model is not loaded).
    """
    status: dict[str, Any] = {
        "running": False,
        "model_loaded": False,
        "processor": "sconosciuto",
        "size_vram": None,
        "size": None,
    }
    try:
        with _opener().open(url.rstrip("/") + "/api/ps", timeout=timeout) as response:
            loaded = json.loads(response.read()).get("models") or []
    except (OSError, ValueError, http.client.HTTPException, AttributeError):
        return status
    status["running"] = True
    wanted = base_name(model)
    for entry in loaded:
        if not isinstance(entry, dict) or base_name(str(entry.get("name") or entry.get("model") or "")) != wanted:
            continue
        size, vram = entry.get("size"), entry.get("size_vram")
        status.update(model_loaded=True, size=size, size_vram=vram)
        if isinstance(size, int) and isinstance(vram, int) and size > 0:
            status["processor"] = "cpu" if vram <= 0 else "gpu" if vram >= size else "misto"
        break
    return status
