"""Fake Qdrant for tests (TECN §10.1 "Stub"), standard library only.

An in-memory HTTP server with the REST routes ``limet2.qdrant`` uses: collections, keyword
index, points (upsert, scroll with filter, delete, count, search), payload updates (single
and batch), ``facet`` and ``/readyz``. It records every request, the size of every upsert
group, and can answer injected errors.

Standalone: ``python tests/fixtures/fake_qdrant.py --port 6499``
"""

from __future__ import annotations

import argparse
import json
import math
import re
import threading
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit


class FakeQdrant:
    def __init__(self) -> None:
        self.collections: dict[str, dict] = {}
        self.requests: list[tuple[str, str]] = []  # (method, path without query)
        self.routes: Counter[str] = Counter()  # "METHOD <route pattern>"
        self.upsert_sizes: list[int] = []
        self.search_bodies: list[dict] = []
        self.ready = True
        self._errors: list[dict] = []
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

    @property
    def url(self) -> str:
        assert self._server is not None, "server non avviato"
        return f"http://127.0.0.1:{self._server.server_address[1]}"

    @property
    def port(self) -> int:
        assert self._server is not None, "server non avviato"
        return self._server.server_address[1]

    # -- test controls -------------------------------------------------------------------

    def inject(self, fragment: str, status: int, times: int = 1, method: str | None = None) -> None:
        """Answer ``status`` to the next ``times`` requests whose path contains ``fragment``."""
        self._errors.append({"fragment": fragment, "status": status, "times": times, "method": method})

    def count_requests(self, method: str, fragment: str) -> int:
        return sum(1 for m, p in self.requests if m == method and fragment in p)

    def points(self, collection: str) -> dict[int, dict]:
        return self.collections[collection]["points"]

    # -- lifecycle -----------------------------------------------------------------------

    def start(self, port: int = 0) -> "FakeQdrant":
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):  # silence the default stderr log
                pass

            def _send(self, status: int, body: dict | None = None) -> None:
                data = json.dumps(body if body is not None else {}).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def _handle(self, method: str) -> None:
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length) if length else b""
                try:
                    body = json.loads(raw) if raw else {}
                except ValueError:
                    return self._send(400, {"status": {"error": "invalid JSON"}})
                path = urlsplit(self.path).path
                with fake._lock:
                    status, answer = fake._dispatch(method, path, body)
                self._send(status, answer)

            def do_GET(self):
                self._handle("GET")

            def do_POST(self):
                self._handle("POST")

            def do_PUT(self):
                self._handle("PUT")

            def do_DELETE(self):
                self._handle("DELETE")

        self._server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self._server.daemon_threads = True
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None

    # -- request handling ----------------------------------------------------------------

    def _injected(self, method: str, path: str) -> int | None:
        for error in self._errors:
            if error["times"] > 0 and error["fragment"] in path and error["method"] in (None, method):
                error["times"] -= 1
                return error["status"]
        return None

    def _dispatch(self, method: str, path: str, body: dict) -> tuple[int, dict]:
        self.requests.append((method, path))
        forced = self._injected(method, path)
        if forced is not None:
            return forced, {"status": {"error": f"injected {forced}"}}
        if path == "/readyz":
            self.routes["GET /readyz"] += 1
            return (200, {}) if self.ready else (503, {})
        found = re.fullmatch(r"/collections/([^/]+)(/.*)?", path)
        if not found:
            return 404, {"status": {"error": "not found"}}
        name, rest = unquote(found.group(1)), found.group(2) or ""
        self.routes[f"{method} {rest or '/'}"] += 1
        return self._collection_route(method, name, rest, body)

    @staticmethod
    def _ok(result=None) -> tuple[int, dict]:
        return 200, {"result": result, "status": "ok"}

    def _collection_route(self, method: str, name: str, rest: str, body: dict) -> tuple[int, dict]:
        col = self.collections.get(name)
        if (method, rest) == ("PUT", ""):
            if col is not None:
                return 409, {"status": {"error": f"Collection `{name}` already exists!"}}
            vectors = body.get("vectors") or {}
            if not vectors.get("size") or vectors.get("distance") != "Cosine":
                return 400, {"status": {"error": "bad vectors config"}}
            self.collections[name] = {"dim": int(vectors["size"]), "points": {}, "indexes": set()}
            return self._ok(True)
        if (method, rest) == ("GET", "/exists"):
            return self._ok({"exists": col is not None})
        if col is None:
            return 404, {"status": {"error": f"Collection `{name}` doesn't exist!"}}
        if (method, rest) == ("GET", ""):
            return self._ok({"config": {"params": {"vectors": {"size": col["dim"], "distance": "Cosine"}}}})
        if (method, rest) == ("DELETE", ""):
            del self.collections[name]
            return self._ok(True)
        if (method, rest) == ("PUT", "/index"):
            if body.get("field_schema") != "keyword" or not body.get("field_name"):
                return 400, {"status": {"error": "bad index"}}
            col["indexes"].add(body["field_name"])
            return self._ok({"status": "completed"})
        handler = {
            ("PUT", "/points"): self._upsert,
            ("POST", "/points/count"): self._count,
            ("POST", "/points/scroll"): self._scroll,
            ("POST", "/points/delete"): self._delete,
            ("POST", "/points/payload"): self._payload,
            ("POST", "/points/batch"): self._batch,
            ("POST", "/points/search"): self._search,
            ("POST", "/facet"): self._facet,
        }.get((method, rest))
        if handler is None:
            return 404, {"status": {"error": "not found"}}
        return handler(col, body)

    # -- points --------------------------------------------------------------------------

    def _upsert(self, col: dict, body: dict) -> tuple[int, dict]:
        points = body.get("points")
        if not isinstance(points, list):
            return 400, {"status": {"error": "points required"}}
        self.upsert_sizes.append(len(points))
        for point in points:
            if len(point.get("vector") or []) != col["dim"]:
                return 400, {"status": {"error": "wrong vector size"}}
        for point in points:
            col["points"][int(point["id"])] = {"vector": point["vector"], "payload": dict(point.get("payload") or {})}
        return self._ok({"status": "completed"})

    def _count(self, col: dict, body: dict) -> tuple[int, dict]:
        return self._ok({"count": len(col["points"])})

    @staticmethod
    def _matches(point: dict, flt: dict | None) -> bool:
        for cond in (flt or {}).get("must", []):
            if point["payload"].get(cond["key"]) != cond["match"]["value"]:
                return False
        return True

    @staticmethod
    def _shape(payload: dict, selector) -> dict:
        if selector is True:
            return dict(payload)
        if isinstance(selector, dict) and "include" in selector:
            return {k: v for k, v in payload.items() if k in selector["include"]}
        return {}

    def _scroll(self, col: dict, body: dict) -> tuple[int, dict]:
        limit = int(body.get("limit", 10))
        offset = body.get("offset")
        ids = sorted(i for i, p in col["points"].items() if self._matches(p, body.get("filter")))
        if offset is not None:
            ids = [i for i in ids if i >= int(offset)]
        page, rest = ids[:limit], ids[limit:]
        selector = body.get("with_payload", True)
        out = []
        for i in page:
            item: dict = {"id": i}
            if selector:
                item["payload"] = self._shape(col["points"][i]["payload"], selector)
            out.append(item)
        return self._ok({"points": out, "next_page_offset": rest[0] if rest else None})

    def _delete(self, col: dict, body: dict) -> tuple[int, dict]:
        for i in body.get("points", []):
            col["points"].pop(int(i), None)
        return self._ok({"status": "completed"})

    def _payload(self, col: dict, body: dict) -> tuple[int, dict]:
        for i in body.get("points", []):
            if int(i) in col["points"]:
                col["points"][int(i)]["payload"].update(body.get("payload") or {})
        return self._ok({"status": "completed"})

    def _batch(self, col: dict, body: dict) -> tuple[int, dict]:
        results = []
        for operation in body.get("operations", []):
            if "set_payload" not in operation:
                return 400, {"status": {"error": "unsupported operation"}}
            self._payload(col, operation["set_payload"])
            results.append({"status": "completed"})
        return self._ok(results)

    def _facet(self, col: dict, body: dict) -> tuple[int, dict]:
        key = body.get("key")
        if key not in col["indexes"]:
            return 400, {"status": {"error": f"no index for `{key}`"}}
        counts: Counter = Counter(p["payload"][key] for p in col["points"].values() if key in p["payload"])
        hits = [{"value": v, "count": c} for v, c in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]
        return self._ok({"hits": hits[: int(body.get("limit", 10))]})

    def _search(self, col: dict, body: dict) -> tuple[int, dict]:
        self.search_bodies.append(body)
        query = body.get("vector") or []
        if len(query) != col["dim"]:
            return 400, {"status": {"error": "wrong vector size"}}

        def cosine(a: list[float], b: list[float]) -> float:
            norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
            return sum(x * y for x, y in zip(a, b)) / norm if norm else 0.0

        scored = sorted(
            ((cosine(query, p["vector"]), i) for i, p in col["points"].items()), key=lambda s: (-s[0], s[1])
        )
        selector = body.get("with_payload", True)
        hits = []
        for score, i in scored[: int(body.get("limit", 10))]:
            hit: dict = {"id": i, "score": score}
            if selector:
                hit["payload"] = self._shape(col["points"][i]["payload"], selector)
            if body.get("with_vector"):
                hit["vector"] = col["points"][i]["vector"]
            hits.append(hit)
        return self._ok(hits)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args()
    fake = FakeQdrant().start(args.port)
    print(f"fake qdrant su {fake.url}", flush=True)
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        fake.stop()


if __name__ == "__main__":
    main()
