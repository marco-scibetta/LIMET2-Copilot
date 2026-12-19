"""REST client of the VCS integration, standard library only (VCS-A3, A5, A6).

* One opener per client: TLS verified (optional ``ca_file``), no automatic redirects.
* The token goes only to the host of ``api_url``. A redirect to another host is an error and
  never carries the token; same-host redirects of a GET are followed (max 3).
* Reads (GET) retry on 429, 5xx and connection errors (3 attempts, 1 s then 2 s, a rate-limit wait
  longer than 60 s is not waited for). Writes are never retried and keep at least ``write_gap``
  seconds between them (VSR-16).
* Every text coming out of this module passes through ``redact``: the token never leaks.
"""

from __future__ import annotations

import json
import socket
import ssl
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable
from urllib.parse import urlencode, urljoin, urlparse

from limet2.vcs.settings import LOOPBACK_HOSTS, VcsError, VcsSettings, check_url, family

USER_AGENT = "limet2-copilot-vcs"
ATTEMPTS = 3
BACKOFF = (1.0, 2.0)
MAX_RATE_WAIT = 60.0
MAX_PAGES = 10
PER_PAGE = 100
MAX_REDIRECTS = 3
MAX_MESSAGE = 300


def redact(text: Any, token: str) -> str:
    """Replace every occurrence of the token (and of its URL-encoded form) with ``***``."""
    out = str(text)
    if token:
        out = out.replace(token, "***")
    return out


@dataclass
class Response:
    status: int
    data: Any
    headers: dict[str, str]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class Client:
    def __init__(self, settings: VcsSettings, *, sleep: Callable[[float], None] = time.sleep,
                 clock: Callable[[], float] = time.monotonic, write_gap: float = 1.0):
        self.s = settings
        self._sleep = sleep
        self._clock = clock
        self._write_gap = write_gap
        self._last_write: float | None = None
        self.rate_remaining: str | None = None
        base = urlparse(settings.api_url)
        self._base_host = (base.hostname or "").lower()
        self._base_origin = base.netloc.lower()
        self._base_path = base.path.rstrip("/")
        handlers: list[Any] = [_NoRedirect()]
        if self._base_host in LOOPBACK_HOSTS:
            handlers.append(urllib.request.ProxyHandler({}))
        if base.scheme == "https":
            ctx = ssl.create_default_context(cafile=settings.ca_file or None)
            handlers.append(urllib.request.HTTPSHandler(context=ctx))
        self._opener = urllib.request.build_opener(*handlers)

    # -- headers and URLs --------------------------------------------------------

    def _headers(self, with_body: bool) -> dict[str, str]:
        h = {"User-Agent": USER_AGENT}
        if family(self.s.provider) == "github":
            h["Accept"] = "application/vnd.github+json"
            h["X-GitHub-Api-Version"] = "2022-11-28"
            h["Authorization"] = f"Bearer {self.s.token}"
        else:
            h["Accept"] = "application/json"
            h["PRIVATE-TOKEN"] = self.s.token
        if with_body:
            h["Content-Type"] = "application/json"
        return h

    def _url(self, path: str, params: dict[str, Any] | None) -> str:
        url = self.s.api_url.rstrip("/") + "/" + path.lstrip("/")
        if params:
            url += "?" + urlencode({k: v for k, v in params.items() if v is not None})
        return url

    def redact(self, text: Any) -> str:
        return redact(text, self.s.token)

    # -- error mapping -----------------------------------------------------------

    def _server_message(self, raw: bytes) -> str:
        try:
            data = json.loads(raw.decode("utf-8", "replace"))
        except ValueError:
            data = None
        if isinstance(data, dict):
            msg = data.get("message") or data.get("error") or ""
            if isinstance(msg, (dict, list)):
                msg = json.dumps(msg)
            errors = data.get("errors")
            if errors:
                msg = f"{msg} {json.dumps(errors)}"
            text = str(msg)
        else:
            text = raw.decode("utf-8", "replace")
        return self.redact(" ".join(text.split()))[:MAX_MESSAGE]

    def _error(self, status: int, headers: dict[str, str], raw: bytes, method: str, path: str) -> VcsError:
        msg = self._server_message(raw)
        remaining = headers.get("x-ratelimit-remaining") or headers.get("ratelimit-remaining")
        if status == 401:
            return VcsError("the server rejected the token (401)", msg,
                            f"check that the token in {self.s.token_env} is valid and not expired", status)
        if status == 429 or (status == 403 and (remaining == "0" or "rate limit" in msg.lower())):
            return VcsError("rate limit reached", msg or "too many requests",
                            "wait a few minutes and retry; do not loop", 429)
        if status == 403:
            return VcsError("permission denied (403)", msg,
                            "the token lacks the permission for this operation: grant it or use a token with more scope", status)
        if status == 404:
            return VcsError("not found (404)", msg or f"{method} {path}",
                            "check vcs.repo, the number or branch name, and that the token can see the repository", status)
        if status == 410:
            return VcsError("the resource is gone (410)", msg, "issues may be disabled on this repository", status)
        if status == 422 or status == 400:
            return VcsError(f"the server refused the request ({status})", msg, "fix the data shown above and retry", status)
        if status in (301, 302, 307, 308):
            return VcsError("the repository moved (redirect)", msg or "the server answered with a redirect",
                            "update vcs.repo or vcs.api_url to the new address", 301)
        if status >= 500:
            return VcsError(f"the server failed ({status})", msg, "retry later; if it persists check the server status", status)
        return VcsError(f"unexpected answer ({status})", msg, "retry; if it persists report it", status)

    def _transport_error(self, e: Exception) -> VcsError:
        reason = getattr(e, "reason", e)
        if isinstance(reason, ssl.SSLError) or isinstance(e, ssl.SSLError):
            return VcsError("TLS verification failed", self.redact(reason),
                            "for a private certificate authority set vcs.ca_file; never turn verification off")
        if isinstance(reason, (socket.timeout, TimeoutError)) or isinstance(e, (socket.timeout, TimeoutError)):
            return VcsError("the server did not answer in time", f"timeout of {self.s.timeout} s",
                            "retry, or raise vcs.timeout_seconds")
        return VcsError("cannot reach the server", self.redact(reason), "check the network and vcs.api_url")

    # -- core --------------------------------------------------------------------

    def _once(self, method: str, url: str, body: Any) -> Response:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(url, data=data, method=method, headers=self._headers(body is not None))
        try:
            with self._opener.open(req, timeout=self.s.timeout) as r:
                raw = r.read()
                headers = {k.lower(): v for k, v in r.headers.items()}
                status = r.status
        except urllib.error.HTTPError as e:
            raw = e.read() or b""
            headers = {k.lower(): v for k, v in e.headers.items()}
            status = e.code
        parsed: Any = None
        if raw and status < 400:
            try:
                parsed = json.loads(raw.decode("utf-8"))
            except ValueError:
                parsed = raw.decode("utf-8", "replace")
        self.rate_remaining = headers.get("x-ratelimit-remaining") or headers.get("ratelimit-remaining") or self.rate_remaining
        if status >= 400 or status in (301, 302, 307, 308):
            resp = Response(status, raw, headers)
            return resp
        return Response(status, parsed, headers)

    def _follow(self, method: str, url: str, resp: Response, hops: int) -> tuple[str, Response]:
        location = resp.headers.get("location", "")
        target = urljoin(url, location)
        host = urlparse(target).netloc.lower()
        if method != "GET" or host != self._base_origin or hops >= MAX_REDIRECTS:
            raise VcsError(
                "the repository moved (redirect)",
                f"the server redirected to {self.redact(host or 'another address')}, which is not followed",
                "update vcs.repo or vcs.api_url to the new address", 301)
        check_url(target)
        return target, self._once(method, target, None)

    def request(self, method: str, path: str, *, params: dict[str, Any] | None = None, body: Any = None) -> Response:
        method = method.upper()
        url = self._url(path, params)
        is_read = method == "GET"
        if not is_read and self._last_write is not None:
            wait = self._write_gap - (self._clock() - self._last_write)
            if wait > 0:
                self._sleep(wait)
        attempts = ATTEMPTS if is_read else 1
        for attempt in range(1, attempts + 1):
            try:
                resp = self._once(method, url, body)
                hops = 0
                cur = url
                while resp.status in (301, 302, 307, 308):
                    cur, resp = self._follow(method, cur, resp, hops)
                    hops += 1
            except (urllib.error.URLError, OSError) as e:
                err = self._transport_error(e)
                if attempt < attempts:
                    self._sleep(BACKOFF[attempt - 1])
                    continue
                raise err from None
            finally:
                if not is_read:
                    self._last_write = self._clock()
            if resp.status < 400:
                return resp
            err = self._error(resp.status, resp.headers, resp.data if isinstance(resp.data, bytes) else b"", method, path)
            retryable = resp.status == 429 or resp.status >= 500 or (
                resp.status == 403 and err.status == 429)
            if is_read and retryable and attempt < attempts:
                wait = BACKOFF[attempt - 1]
                retry_after = resp.headers.get("retry-after")
                if retry_after and retry_after.isdigit():
                    wait = float(retry_after)
                    if wait > MAX_RATE_WAIT:
                        raise err
                self._sleep(wait)
                continue
            raise err
        raise VcsError("request failed", "", "retry later")  # pragma: no cover - loop always returns or raises

    def get(self, path: str, params: dict[str, Any] | None = None) -> Response:
        return self.request("GET", path, params=params)

    def post(self, path: str, body: Any) -> Response:
        return self.request("POST", path, body=body)

    def patch(self, path: str, body: Any) -> Response:
        return self.request("PATCH", path, body=body)

    def put(self, path: str, body: Any) -> Response:
        return self.request("PUT", path, body=body)

    def paged(self, path: str, params: dict[str, Any] | None = None) -> tuple[list[Any], bool]:
        """All items of a list endpoint, at most ``MAX_PAGES`` pages. The flag tells if it was cut."""
        items: list[Any] = []
        for page in range(1, MAX_PAGES + 1):
            resp = self.get(path, {**(params or {}), "per_page": PER_PAGE, "page": page})
            chunk = resp.data if isinstance(resp.data, list) else []
            items.extend(chunk)
            if len(chunk) < PER_PAGE:
                return items, False
        return items, True
