"""Fake GitHub REST and GitLab v4 server for tests (TST-24, TVC-02), standard library only.

It listens on 127.0.0.1 only. Providers: ``github`` (paths like ``/repos/<owner>/<repo>/...``) and
``gitlab`` (paths like ``/projects/<url-encoded path>/...``), both under ``prefix`` (default
``/api/v3`` for GitHub, ``/api/v4`` for GitLab).

Test controls: ``requests`` (every request as ``Req``), ``token`` (the only accepted token; 401
otherwise), ``inject(status, times, method, contains, headers)`` for failures, ``redirect_to``
(301 for every GET to the given URL), ``issues`` / ``pulls`` / ``branches`` state, ``private`` and
``plan`` ("free"/"paid"), ``version`` and ``rate_remaining``.
"""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse


@dataclass
class Req:
    method: str
    path: str
    query: dict
    headers: dict
    body: dict | None


@dataclass
class _Injection:
    status: int
    times: int
    method: str | None
    contains: str | None
    headers: dict


class FakeVcs:
    def __init__(self, provider: str = "github", *, repo: str = "acme/widgets", token: str = "tok-secret-123",
                 prefix: str | None = None, version: str = "3.12.0"):
        assert provider in ("github", "gitlab")
        self.provider = provider
        self.repo = repo
        self.token = token
        self.prefix = prefix if prefix is not None else ("/api/v3" if provider == "github" else "/api/v4")
        self.version = version
        self.default_branch = "main"
        self.private = False
        self.plan = "paid"
        self.can_push = True
        self.rate_remaining = 4321
        self.redirect_to: str | None = None
        self.page_size = 100
        self.requests: list[Req] = []
        self.issues: dict[int, dict] = {
            7: {"number": 7, "title": "Crash on save", "state": "open", "labels": ["bug"],
                "body": "Steps:\n1. Save\n2. Boom", "author": "alice"},
        }
        self.pulls: dict[int, dict] = {}
        self.comments: list[dict] = []
        self.branches: set[str] = {"main", "feature/x"}
        self._next = 100
        self._injections: list[_Injection] = []
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def host_url(self) -> str:
        assert self._server is not None, "server not started"
        return f"http://127.0.0.1:{self._server.server_address[1]}"

    @property
    def url(self) -> str:
        return self.host_url + self.prefix

    def inject(self, status: int, times: int = 1, method: str | None = None, contains: str | None = None,
               headers: dict | None = None) -> None:
        self._injections.append(_Injection(status, times, method, contains, headers or {}))

    def writes(self) -> list[Req]:
        return [r for r in self.requests if r.method != "GET"]

    def start(self) -> "FakeVcs":
        fake = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):
                pass

            def _serve(self, method: str) -> None:
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length) if length else b""
                body = json.loads(raw) if raw else None
                parsed = urlparse(self.path)
                req = Req(method, parsed.path, {k: v[0] for k, v in parse_qs(parsed.query).items()},
                          {k.lower(): v for k, v in self.headers.items()}, body)
                fake.requests.append(req)
                status, payload, extra = fake._handle(req)
                data = json.dumps(payload).encode("utf-8") if payload is not None else b""
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                for k, v in extra.items():
                    self.send_header(k, str(v))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                self._serve("GET")

            def do_POST(self):
                self._serve("POST")

            def do_PATCH(self):
                self._serve("PATCH")

            def do_PUT(self):
                self._serve("PUT")

            def do_DELETE(self):
                self._serve("DELETE")

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._thread = threading.Thread(target=lambda: self._server.serve_forever(poll_interval=0.02), daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None

    def __enter__(self) -> "FakeVcs":
        return self.start()

    def __exit__(self, *exc) -> None:
        self.stop()

    # -- routing -----------------------------------------------------------------

    def _rate_headers(self) -> dict:
        name = "X-RateLimit-Remaining" if self.provider == "github" else "RateLimit-Remaining"
        return {name: self.rate_remaining}

    def _authorized(self, req: Req) -> bool:
        if self.provider == "github":
            return req.headers.get("authorization") == f"Bearer {self.token}"
        return req.headers.get("private-token") == self.token

    def _handle(self, req: Req):
        for inj in self._injections:
            if inj.times <= 0:
                continue
            if inj.method and inj.method != req.method:
                continue
            if inj.contains and inj.contains not in req.path:
                continue
            inj.times -= 1
            return inj.status, {"message": f"injected {inj.status}"}, dict(inj.headers)
        if self.redirect_to and req.method == "GET" and (
                urlparse(self.redirect_to).path != req.path
                or urlparse(self.redirect_to).netloc != urlparse(self.host_url).netloc):
            return 301, None, {"Location": self.redirect_to}
        if not self._authorized(req):
            return 401, {"message": "Bad credentials"}, {}
        path = req.path
        if not path.startswith(self.prefix):
            return 404, {"message": "Not Found"}, {}
        path = path[len(self.prefix):]
        handler = self._github if self.provider == "github" else self._gitlab
        status, payload = handler(req, path)
        return status, payload, self._rate_headers()

    def _new(self) -> int:
        self._next += 1
        return self._next

    def _paged(self, req: Req, items: list):
        page = int(req.query.get("page", 1))
        return items[(page - 1) * self.page_size: page * self.page_size]

    def _github(self, req: Req, path: str):
        m = req.method
        if path == "/user" and m == "GET":
            return 200, {"login": "bot", "id": 1}
        if path == "/meta" and m == "GET":
            return 200, {"installed_version": self.version}
        base = f"/repos/{self.repo}"
        if path == base and m == "GET":
            perms = {"push": self.can_push, "pull": True}
            return 200, {"full_name": self.repo, "default_branch": self.default_branch,
                         "private": self.private, "permissions": perms,
                         "owner": {"type": "User"}}
        if not path.startswith(base + "/"):
            return 404, {"message": "Not Found"}
        rest = path[len(base):]
        if rest == "/issues" and m == "POST":
            n = self._new()
            issue = {"number": n, "title": req.body["title"], "state": "open", "labels": [],
                     "body": req.body.get("body", ""), "author": "bot"}
            self.issues[n] = issue
            return 201, self._gh_issue(issue)
        if rest.startswith("/issues/"):
            parts = rest.split("/")
            n = int(parts[2])
            if n not in self.issues and n not in self.pulls:
                return 404, {"message": "Not Found"}
            if len(parts) == 3 and m == "GET":
                return 200, self._gh_issue(self.issues[n])
            if len(parts) == 4 and parts[3] == "comments" and m == "POST":
                self.comments.append({"on": n, "body": req.body["body"]})
                return 201, {"id": self._new(), "html_url": f"https://example.test/{n}#c"}
        if rest.startswith("/branches/") and m == "GET":
            return (200, {"name": unquote(rest[10:])}) if unquote(rest[10:]) in self.branches else (404, {"message": "Branch not found"})
        if rest == "/pulls" and m == "GET":
            head_q = req.query.get("head", "")
            if head_q and not head_q.startswith(self.repo.split("/")[0] + ":"):
                return 200, []
            head = head_q.split(":")[-1]
            found = [self._gh_pull(p) for p in self.pulls.values()
                     if p["state"] == "open" and (not head or p["head"] == head)]
            return 200, self._paged(req, found)
        if rest == "/pulls" and m == "POST":
            if self.private and self.plan == "free" and req.body.get("draft"):
                return 422, {"message": "Draft pull requests are not supported in this repository"}
            if req.body["head"] not in self.branches:
                return 422, {"message": "Validation Failed", "errors": [{"field": "head", "code": "invalid"}]}
            n = self._new()
            pull = {"number": n, "title": req.body["title"], "body": req.body.get("body", ""), "state": "open",
                    "head": req.body["head"], "base": req.body["base"], "draft": bool(req.body.get("draft"))}
            self.pulls[n] = pull
            return 201, self._gh_pull(pull)
        if rest.startswith("/pulls/"):
            parts = rest.split("/")
            n = int(parts[2])
            if n not in self.pulls:
                return 404, {"message": "Not Found"}
            if len(parts) == 3 and m == "GET":
                return 200, self._gh_pull(self.pulls[n])
            if len(parts) == 3 and m == "PATCH":
                self.pulls[n].update({k: v for k, v in req.body.items() if k in ("title", "body")})
                return 200, self._gh_pull(self.pulls[n])
            if len(parts) == 4 and parts[3] == "files" and m == "GET":
                return 200, self._paged(req, [{"filename": "a.py", "patch": "@@ -1 +1 @@\n-a\n+b"}])
        return 404, {"message": "Not Found"}

    def _gh_issue(self, i: dict) -> dict:
        return {"number": i["number"], "title": i["title"], "state": i["state"], "body": i["body"],
                "labels": [{"name": n} for n in i["labels"]], "user": {"login": i["author"]},
                "html_url": f"https://example.test/{self.repo}/issues/{i['number']}"}

    def _gh_pull(self, p: dict) -> dict:
        return {"number": p["number"], "title": p["title"], "body": p["body"], "state": p["state"],
                "draft": p["draft"], "head": {"ref": p["head"]}, "base": {"ref": p["base"]},
                "html_url": f"https://example.test/{self.repo}/pull/{p['number']}"}

    def _gitlab(self, req: Req, path: str):
        m = req.method
        if path == "/user" and m == "GET":
            return 200, {"username": "bot", "id": 1}
        if path == "/version" and m == "GET":
            return 200, {"version": self.version, "revision": "abc"}
        base = "/projects/" + self.repo.replace("/", "%2F")
        # The path keeps its percent-encoding: the server does not decode it.
        raw = path
        if raw == base and m == "GET":
            level = 30 if self.can_push else 20
            return 200, {"path_with_namespace": self.repo, "default_branch": self.default_branch,
                         "visibility": "private" if self.private else "public",
                         "permissions": {"project_access": {"access_level": level}}}
        if not raw.startswith(base + "/"):
            return 404, {"message": "404 Project Not Found"}
        rest = raw[len(base):]
        if rest == "/issues" and m == "GET":
            return 200, self._paged(req, [self._gl_issue(i) for i in self.issues.values()])
        if rest == "/issues" and m == "POST":
            n = self._new()
            issue = {"number": n, "title": req.body["title"], "state": "opened", "labels": [],
                     "body": req.body.get("description", ""), "author": "bot"}
            self.issues[n] = issue
            return 201, self._gl_issue(issue)
        if rest.startswith("/issues/"):
            parts = rest.split("/")
            n = int(parts[2])
            if n not in self.issues:
                return 404, {"message": "404 Not found"}
            if len(parts) == 3 and m == "GET":
                return 200, self._gl_issue(self.issues[n])
            if len(parts) == 4 and parts[3] == "notes" and m == "POST":
                self.comments.append({"on": n, "body": req.body["body"]})
                return 201, {"id": self._new()}
        if rest.startswith("/repository/branches/") and m == "GET":
            name = unquote(rest[len("/repository/branches/"):])
            return (200, {"name": name}) if name in self.branches else (404, {"message": "404 Branch Not Found"})
        if rest == "/merge_requests" and m == "GET":
            src = req.query.get("source_branch")
            found = [self._gl_mr(p) for p in self.pulls.values()
                     if p["state"] == "opened" and (not src or p["head"] == src)]
            return 200, self._paged(req, found)
        if rest == "/merge_requests" and m == "POST":
            if req.body["source_branch"] not in self.branches:
                return 400, {"message": "source_branch does not exist"}
            n = self._new()
            pull = {"number": n, "title": req.body["title"], "body": req.body.get("description", ""),
                    "state": "opened", "head": req.body["source_branch"], "base": req.body["target_branch"],
                    "draft": req.body["title"].startswith("Draft: ")}
            self.pulls[n] = pull
            return 201, self._gl_mr(pull)
        if rest.startswith("/merge_requests/"):
            parts = rest.split("/")
            n = int(parts[2])
            if n not in self.pulls:
                return 404, {"message": "404 Not found"}
            if len(parts) == 3 and m == "GET":
                return 200, self._gl_mr(self.pulls[n])
            if len(parts) == 3 and m == "PUT":
                if "title" in req.body:
                    self.pulls[n]["title"] = req.body["title"]
                if "description" in req.body:
                    self.pulls[n]["body"] = req.body["description"]
                return 200, self._gl_mr(self.pulls[n])
            if len(parts) == 4 and parts[3] == "diffs" and m == "GET":
                return 200, self._paged(req, [{"new_path": "a.py", "diff": "@@ -1 +1 @@\n-a\n+b"}])
            if len(parts) == 4 and parts[3] == "notes" and m == "POST":
                self.comments.append({"on": n, "body": req.body["body"]})
                return 201, {"id": self._new()}
        return 404, {"message": "404 Not found"}

    def _gl_issue(self, i: dict) -> dict:
        return {"iid": i["number"], "title": i["title"], "state": i["state"], "description": i["body"],
                "labels": list(i["labels"]), "author": {"username": i["author"]},
                "web_url": f"https://example.test/{self.repo}/-/issues/{i['number']}"}

    def _gl_mr(self, p: dict) -> dict:
        return {"iid": p["number"], "title": p["title"], "description": p["body"], "state": p["state"],
                "draft": p["draft"], "source_branch": p["head"], "target_branch": p["base"],
                "web_url": f"https://example.test/{self.repo}/-/merge_requests/{p['number']}"}
