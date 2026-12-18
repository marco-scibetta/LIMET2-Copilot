"""Single source of truth for every configuration key (CFG-01 ... CFG-08, CD-03).

Standard library only. Two schemas:

* ``SCHEMA``: global keys, stored in ``config.yaml``.
* ``PROJECT_SCHEMA``: per-project keys (CFG-03, CFG-04, CFG-05), stored in
  ``projects.json``. Keys flagged ``secret`` never go there: they live in
  ``secrets.yaml`` (RF-20).

Keys are dotted paths. Defaults live only here (DESIGN 2.4).
"""

from __future__ import annotations

import copy
import getpass
import re
from dataclasses import dataclass
from typing import Any, Callable, Mapping
from urllib.parse import urlparse

Validator = Callable[[Any], "str | None"]


@dataclass(frozen=True)
class Key:
    cfg_id: str
    type: str  # "bool", "int", "str" or "list[str]"
    default: Any  # a value or a zero-argument callable
    validate: Validator | None = None
    restart: bool = False
    secret: bool = False

    def default_value(self) -> Any:
        value = self.default() if callable(self.default) else self.default
        return copy.deepcopy(value)


def _port(v: int) -> str | None:
    return None if 1024 <= v <= 65535 else "porta tra 1024 e 65535"


def _positive(v: int) -> str | None:
    return None if v >= 1 else "numero intero maggiore di 0"


def _url(v: str) -> str | None:
    parsed = urlparse(v)
    if parsed.scheme in ("http", "https") and parsed.netloc:
        return None
    return "URL che inizia con http:// o https://"


def _non_empty(v: str) -> str | None:
    return None if v.strip() else "testo non vuoto"


def _one_of(*allowed: str) -> Validator:
    def check(v: str) -> str | None:
        return None if v in allowed else "uno tra: " + ", ".join(allowed)

    return check


_KEEP_ALIVE = re.compile(r"^(-1|0|\d+(ms|s|m|h))$")


def _keep_alive(v: str) -> str | None:
    return None if _KEEP_ALIVE.match(v) else "durata come 30m, 90s, 1h, 0 oppure -1"


def _os_user() -> str:
    try:
        return getpass.getuser() or "utente"
    except Exception:
        return "utente"


SCHEMA: dict[str, Key] = {
    # CFG-01 General
    "general.display_name": Key("CFG-01", "str", _os_user, _non_empty),
    "general.language": Key("CFG-01", "str", "it", _one_of("it", "en")),
    "general.command_target": Key("CFG-01", "str", "copilot-cli", _one_of("copilot-cli", "vscode")),
    "general.shell": Key("CFG-01", "str", "auto", _one_of("auto", "powershell", "bash")),
    "general.dashboard.port": Key("CFG-01", "int", 8787, _port, restart=True),
    "general.dashboard.open_browser": Key("CFG-01", "bool", True),
    "general.playground": Key("CFG-01", "bool", False),
    # CFG-02 Infrastructure
    "infra.qdrant.managed": Key("CFG-02", "bool", True),
    "infra.qdrant.port": Key("CFG-02", "int", 6433, _port, restart=True),
    "infra.qdrant.autostart": Key("CFG-02", "bool", False),
    "infra.qdrant.url": Key("CFG-02", "str", "http://127.0.0.1:6433", _url),
    "infra.ollama.url": Key("CFG-02", "str", "http://127.0.0.1:11434", _url),
    "infra.ollama.model": Key("CFG-02", "str", "embeddinggemma", _non_empty),
    "infra.ollama.dim": Key("CFG-02", "int", 768, _positive),
    "cerebro.embedding.document_prefix": Key("CFG-02", "str", "title: none | text: "),
    "cerebro.embedding.query_prefix": Key("CFG-02", "str", "task: search result | query: "),
    "cerebro.ollama.keep_alive": Key("CFG-02", "str", "30m", _keep_alive),
    "cerebro.reindex.confirm_minutes": Key("CFG-02", "int", 10, _positive),
    # CFG-06 Hooks
    "hooks.reminder": Key("CFG-06", "bool", True),
    "hooks.intent": Key("CFG-06", "bool", True),
    "hooks.changelog": Key("CFG-06", "bool", True),
}

_VCS_PROVIDERS = ("github", "github-enterprise", "gitlab", "gitlab-self-managed")
_SSL_MODES = ("disable", "allow", "prefer", "require", "verify-ca", "verify-full")

PROJECT_SCHEMA: dict[str, Key] = {
    # CFG-03 Projects (the slug is derived from the name and read-only)
    "name": Key("CFG-03", "str", "", _non_empty),
    "root": Key("CFG-03", "str", "", _non_empty),
    "docs": Key("CFG-03", "list[str]", list),
    "include_changes": Key("CFG-03", "bool", True),
    "include_archive": Key("CFG-03", "bool", True),
    "modules": Key("CFG-03", "list[str]", list),
    "linked": Key("CFG-03", "list[str]", list),
    "graphify": Key("CFG-03", "bool", False),
    "analyze": Key("CFG-03", "bool", False),
    # CFG-04 Database
    "db.enabled": Key("CFG-04", "bool", False),
    "db.engine": Key("CFG-04", "str", "postgresql", _one_of("postgresql")),
    "db.host": Key("CFG-04", "str", "127.0.0.1"),
    "db.port": Key("CFG-04", "int", 5432, lambda v: None if 1 <= v <= 65535 else "porta tra 1 e 65535"),
    "db.database": Key("CFG-04", "str", ""),
    "db.user": Key("CFG-04", "str", ""),
    "db.password": Key("CFG-04", "str", "", secret=True),
    "db.sslmode": Key("CFG-04", "str", "prefer", _one_of(*_SSL_MODES)),
    "db.row_limit": Key("CFG-04", "int", 100, _positive),
    "db.timeout_seconds": Key("CFG-04", "int", 30, _positive),
    # CFG-05 Remote repositories (opt-in)
    "vcs.enabled": Key("CFG-05", "bool", False),
    "vcs.provider": Key("CFG-05", "str", "github", _one_of(*_VCS_PROVIDERS)),
    "vcs.api_url": Key("CFG-05", "str", "https://api.github.com", _url),
    "vcs.repo": Key("CFG-05", "str", ""),
    "vcs.default_branch": Key("CFG-05", "str", ""),
    "vcs.token": Key("CFG-05", "str", "", secret=True),
    "vcs.token_env": Key("CFG-05", "str", "LIMET2_GITHUB_TOKEN", _non_empty),
    "vcs.mode": Key("CFG-05", "str", "read", _one_of("read", "write")),
    "vcs.labels": Key("CFG-05", "list[str]", lambda: ["bug"]),
    "vcs.sync_tasks": Key("CFG-05", "bool", False),
    "vcs.ca_file": Key("CFG-05", "str", ""),
    "vcs.timeout_seconds": Key("CFG-05", "int", 20, _positive),
}

# Per-project override of the global infrastructure (CFG-03, advanced).
PROJECT_SCHEMA.update(
    {k: Key("CFG-03", v.type, v.default, v.validate, v.restart) for k, v in SCHEMA.items() if k.startswith("infra.")}
)


def flatten(data: Mapping[str, Any], prefix: str = "") -> dict[str, Any]:
    """Turn nested mappings into dotted keys. Empty mappings disappear."""
    flat: dict[str, Any] = {}
    for k, v in data.items():
        key = f"{prefix}{k}"
        if isinstance(v, Mapping):
            flat.update(flatten(v, key + "."))
        else:
            flat[key] = v
    return flat


def unflatten(flat: Mapping[str, Any]) -> dict[str, Any]:
    nested: dict[str, Any] = {}
    for dotted, value in flat.items():
        node = nested
        *parents, leaf = dotted.split(".")
        for part in parents:
            node = node.setdefault(part, {})
        node[leaf] = value
    return nested


def check_type(key: Key, value: Any) -> str | None:
    """Return the broken rule, or None if ``value`` has the right type."""
    if key.type == "bool":
        return None if isinstance(value, bool) else "valore sì/no (true o false)"
    if key.type == "int":
        ok = isinstance(value, int) and not isinstance(value, bool)
        return None if ok else "numero intero"
    if key.type == "str":
        return None if isinstance(value, str) else "testo"
    if key.type == "list[str]":
        ok = isinstance(value, list) and all(isinstance(x, str) for x in value)
        return None if ok else "elenco di testi"
    raise ValueError(f"tipo sconosciuto nello schema: {key.type}")


def check_value(key: Key, value: Any) -> str | None:
    """Return the broken rule for ``value`` (type first, then the key rule)."""
    broken = check_type(key, value)
    if broken is None and key.validate is not None:
        broken = key.validate(value)
    return broken
