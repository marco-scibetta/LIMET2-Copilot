"""Security of the local dashboard (DB-02, RF-42, BUG-15).

A pure ASGI middleware, in this order: ``Host`` (400) -> ``OPTIONS`` (405, no CORS) -> static files
(no token) -> health (no token) -> token (401). There is no CORS at all: the page is served by the
same origin, so no other origin has any business calling the API.
"""

from __future__ import annotations

import hmac
from pathlib import Path
from typing import Any

from limet2.dashboard.errors import ApiError, error_response

HEADER = "x-limet-token"
PUBLIC_API = frozenset({"/api/health"})
CSP = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; "
    "connect-src 'self'; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "frame-ancestors 'none'"
)


def confined(base: str | Path, relative: str | Path) -> Path:
    """``base / relative`` after resolving symlinks and ``..``; anything outside ``base`` is a 400."""
    root = Path(base).resolve()
    try:
        target = Path(root, relative).resolve()
    except (OSError, ValueError):
        raise ApiError(400, "Percorso non valido", str(relative), "Indica un percorso dentro la cartella del progetto") from None
    if not target.is_relative_to(root):
        raise ApiError(400, "Percorso fuori dall'area consentita", str(relative), "Indica un percorso dentro la cartella del progetto")
    return target


class SecurityMiddleware:
    def __init__(self, app: Any, token: str, port: int):
        self.app, self.token = app, token
        self.hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await self._deny(scope, receive, send, 400, "Richiesta non consentita")
            return
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}
        if headers.get("host", "").lower() not in self.hosts:
            await self._deny(scope, receive, send, 400, "Host non consentito", "La dashboard risponde solo su 127.0.0.1 e localhost", "Apri l'indirizzo stampato da `limet.py dashboard`")
            return
        if scope["method"] == "OPTIONS":
            await self._deny(scope, receive, send, 405, "Metodo non consentito")
            return
        path = scope["path"]
        if path.startswith("/api/") and path not in PUBLIC_API:
            given = headers.get(HEADER, "")
            if not given or not hmac.compare_digest(given.encode("utf-8"), self.token.encode("utf-8")):
                await self._deny(
                    scope, receive, send, 401, "Token mancante o non valido",
                    "Ogni chiamata all'API richiede l'intestazione X-Limet-Token",
                    "Riapri la dashboard con `limet.py dashboard`",
                )
                return
        async def send_with_csp(message):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                content_type = next(
                    (
                        value.lower()
                        for name, value in headers
                        if name.lower() == b"content-type"
                    ),
                    b"",
                )
                if b"text/html" in content_type:
                    headers.append(
                        (
                            b"content-security-policy",
                            CSP.encode("ascii"),
                        )
                    )
                message = {**message, "headers": headers}
            await send(message)

        await self.app(scope, receive, send_with_csp)

    @staticmethod
    async def _deny(scope: dict, receive: Any, send: Any, status: int, errore: str, causa: str = "", rimedio: str = "") -> None:
        if scope["type"] != "http":
            return
        await error_response(status, errore, causa, rimedio)(scope, receive, send)
