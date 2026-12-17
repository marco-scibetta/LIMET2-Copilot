"""Fake Ollama for tests (TECN §10.1 "Stub"), standard library only.

Endpoints: ``GET /api/tags``, ``GET /api/version``, ``GET /api/ps``, ``POST /api/embed``
(deterministic 768-dimension vectors) and ``POST /api/pull`` (streamed fake progress).

Test controls (T22): ``embed_bodies`` (every ``/api/embed`` body), ``ps_models`` (what ``/api/ps``
reports), ``inject_embed(status, times, error)`` for failures, ``delay`` (seconds before every
answer), ``drop_last_vector`` (answer one vector short), ``max_chars`` (400 "exceeds the context
length" above that size) and ``strict_models`` (404 for a model that is not installed).

Standalone: ``python tests/fixtures/fake_ollama.py --port 11500``
"""

from __future__ import annotations

import argparse
import hashlib
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DIMENSIONE = 768
MODELLO = "embeddinggemma:latest"


def vettore(testo: str, dimensione: int = DIMENSIONE) -> list[float]:
    """Deterministic vector in [-1, 1) derived from the text."""
    valori: list[float] = []
    blocco = 0
    while len(valori) < dimensione:
        digest = hashlib.sha256(f"{blocco}:{testo}".encode("utf-8")).digest()
        valori.extend((b - 128) / 128 for b in digest)
        blocco += 1
    return valori[:dimensione]


class FakeOllama:
    def __init__(self, *, version: str = "0.12.0", models: tuple[str, ...] = (MODELLO,), dimension: int = DIMENSIONE):
        self.version = version
        self.models = list(models)
        self.dimension = dimension
        self.requests: list[tuple[str, str]] = []
        self.embed_bodies: list[dict] = []
        self.ps_models: list[dict] = []
        self.delay = 0.0
        self.drop_last_vector = False
        self.max_chars: int | None = None
        self.strict_models = False
        self._embed_errors: list[dict] = []
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def url(self) -> str:
        assert self._server is not None, "server non avviato"
        return f"http://127.0.0.1:{self._server.server_address[1]}"

    def inject_embed(self, status: int, times: int = 1, error: str = "injected", after: int = 0) -> None:
        """Answer ``status`` with ``{"error": error}`` to ``times`` ``/api/embed`` requests, after ``after`` good ones."""
        self._embed_errors.append({"status": status, "times": times, "error": error, "after": after})

    def embed_inputs(self) -> list[list[str]]:
        """The ``input`` list of every ``/api/embed`` request."""
        return [b["input"] for b in self.embed_bodies]

    def start(self, port: int = 0) -> "FakeOllama":
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):  # silence the default stderr log
                pass

            def _json(self, corpo: dict, stato: int = 200) -> None:
                dati = json.dumps(corpo).encode("utf-8")
                self.send_response(stato)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(dati)))
                self.end_headers()
                self.wfile.write(dati)

            def _corpo(self) -> dict:
                lunghezza = int(self.headers.get("Content-Length") or 0)
                if not lunghezza:
                    return {}
                try:
                    return json.loads(self.rfile.read(lunghezza))
                except ValueError:
                    return {}

            def do_GET(self):
                fake.requests.append(("GET", self.path))
                if self.path == "/api/tags":
                    self._json({"models": [{"name": m, "model": m} for m in fake.models]})
                elif self.path == "/api/version":
                    self._json({"version": fake.version})
                elif self.path == "/api/ps":
                    self._json({"models": fake.ps_models})
                else:
                    self._json({"error": "not found"}, 404)

            def do_POST(self):
                fake.requests.append(("POST", self.path))
                corpo = self._corpo()
                if self.path == "/api/embed":
                    fake.embed_bodies.append(corpo)
                    if fake.delay:
                        time.sleep(fake.delay)
                    ingresso = corpo.get("input", "")
                    testi = ingresso if isinstance(ingresso, list) else [ingresso]
                    for errore in fake._embed_errors:
                        if errore["after"] > 0:
                            errore["after"] -= 1
                            continue
                        if errore["times"] > 0:
                            errore["times"] -= 1
                            return self._json({"error": errore["error"]}, errore["status"])
                    modello = str(corpo.get("model", MODELLO))
                    if fake.strict_models and (modello if ":" in modello else modello + ":latest") not in fake.models:
                        return self._json({"error": f'model "{modello}" not found, try pulling it first'}, 404)
                    if fake.max_chars is not None and any(len(str(t)) > fake.max_chars for t in testi):
                        return self._json({"error": "the input length exceeds the context length"}, 400)
                    vettori = [vettore(str(t), fake.dimension) for t in testi]
                    if fake.drop_last_vector:
                        vettori = vettori[:-1]
                    self._json({"model": modello, "embeddings": vettori})
                elif self.path == "/api/pull":
                    nome = corpo.get("model") or corpo.get("name") or MODELLO
                    self.send_response(200)
                    self.send_header("Content-Type", "application/x-ndjson")
                    self.end_headers()
                    passi = [
                        {"status": "pulling manifest"},
                        {"status": f"pulling {nome}", "total": 100, "completed": 50},
                        {"status": f"pulling {nome}", "total": 100, "completed": 100},
                        {"status": "success"},
                    ]
                    for passo in passi:
                        self.wfile.write((json.dumps(passo) + "\n").encode("utf-8"))
                        self.wfile.flush()
                    registrato = nome if ":" in nome else f"{nome}:latest"  # like Ollama, which tags it
                    if registrato not in fake.models:
                        fake.models.append(registrato)
                else:
                    self._json({"error": "not found"}, 404)

        self._server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self._thread = threading.Thread(target=lambda: self._server.serve_forever(poll_interval=0.02), daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._thread.join(timeout=5)
            self._server = None


def main() -> None:
    parser = argparse.ArgumentParser(description="Ollama finto per i test di LIMET2-Copilot")
    parser.add_argument("--port", type=int, default=11500)
    parser.add_argument("--version", default="0.12.0")
    parser.add_argument("--senza-modello", action="store_true", help="parte senza il modello di embedding")
    argomenti = parser.parse_args()
    fake = FakeOllama(version=argomenti.version, models=() if argomenti.senza_modello else (MODELLO,))
    fake.start(argomenti.port)
    print(f"fake_ollama in ascolto su {fake.url} (Ctrl+C per fermarlo)", flush=True)
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        fake.stop()


if __name__ == "__main__":
    main()
