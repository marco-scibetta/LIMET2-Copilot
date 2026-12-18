"""One error shape for the whole API: ``{errore, causa, rimedio}`` (DB-02)."""

from __future__ import annotations

from typing import Any

from starlette.responses import JSONResponse


class ApiError(Exception):
    def __init__(self, status: int, errore: str, causa: str = "", rimedio: str = ""):
        super().__init__(errore)
        self.status, self.errore, self.causa, self.rimedio = status, errore, causa, rimedio

    def body(self) -> dict[str, Any]:
        return {"errore": self.errore, "causa": self.causa, "rimedio": self.rimedio}


def error_response(status: int, errore: str, causa: str = "", rimedio: str = "") -> JSONResponse:
    return JSONResponse(ApiError(status, errore, causa, rimedio).body(), status_code=status)
