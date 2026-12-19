"""Network guard for tests (TST-24): only loopback addresses may be resolved or connected.

``install(monkeypatch)`` patches ``socket.getaddrinfo``, ``socket.create_connection`` and
``socket.socket.connect``; every attempt is recorded in ``attempts`` (host strings) and a
non-loopback one raises ``OSError`` so that a test fails instead of reaching a real server.
"""

from __future__ import annotations

import socket

LOOPBACK = {"127.0.0.1", "localhost", "::1"}


class NetGuard:
    def __init__(self) -> None:
        self.attempts: list[str] = []
        self.refused: list[str] = []

    def _check(self, host) -> None:
        host = str(host)
        self.attempts.append(host)
        if host not in LOOPBACK:
            self.refused.append(host)
            raise OSError(f"netguard: non-loopback network access refused: {host}")

    @property
    def sockets_opened(self) -> int:
        return len(self.attempts)


def install(monkeypatch) -> NetGuard:
    guard = NetGuard()
    real_getaddrinfo = socket.getaddrinfo
    real_connect = socket.socket.connect
    real_create = socket.create_connection

    def getaddrinfo(host, *args, **kwargs):
        if host not in LOOPBACK:
            guard._check(host)
        return real_getaddrinfo(host, *args, **kwargs)

    def create_connection(address, *args, **kwargs):
        guard._check(address[0])
        return real_create(address, *args, **kwargs)

    def connect(self, address):
        if isinstance(address, tuple) and address:
            guard._check(address[0])
        return real_connect(self, address)

    monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)
    monkeypatch.setattr(socket, "create_connection", create_connection)
    monkeypatch.setattr(socket.socket, "connect", connect)
    return guard
