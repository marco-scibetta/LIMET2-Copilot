"""Secrets: passwords and tokens kept in ``secrets.yaml``, readable only by the user (CD-05).

Rules:

* ``set`` and ``remove`` write; nothing here ever returns or logs a value, except
  ``resolve_for_runtime``, which is meant for runtime consumers (for example the
  ``db`` server) and never for the dashboard.
* ``secrets.yaml`` is created at the first ``set``: ``0600`` on POSIX, an ACL with
  only the current user on Windows (DC-08). The restriction is applied to the
  temporary file before any content is written, then the file is renamed.
* A ``LIMET2_*`` variable wins over the file (C4, DC-04). Keys follow the
  configuration naming: ``db.my_app.password`` -> ``LIMET2_DB__MY_APP__PASSWORD``.
* Error messages carry the key, never the value (TST-25). This module does not
  use the builtin ``set``: the function below shadows it.
"""

from __future__ import annotations

import os
import re
import stat
import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from limet2 import home as home_mod
from limet2.config import env_name
from limet2.fsutil import atomic_write_text

_KEY = re.compile(r"^[a-z0-9_]+(\.[a-z0-9_]+)+$")
_MASK = re.compile(r"^[*\u2022]+$")  # "*" and "•" (OPT-41)
_FILE_HEADER = "# LIMET2-Copilot secrets. Do not share or commit this file.\n"
_TIMEOUT = 20


class SecretError(Exception):
    """A secret cannot be read or written. The message never contains a value."""


@dataclass(frozen=True)
class SecretStatus:
    """What is known about one key, without its value."""

    key: str
    is_set: bool
    origin: str | None  # "env", "file" or None
    updated: str | None  # ISO time of the last ``set`` in the file


def project_keys(slug: str) -> tuple[str, str]:
    """Secret keys of one project: database password and VCS token (CFG-04, CFG-05)."""
    return (f"db.{slug}.password", f"vcs.{slug}.token")


def _check_key(key: str) -> None:
    if not isinstance(key, str) or not _KEY.match(key):
        raise SecretError(f"chiave non valida: {key!r}. Forma attesa: db.mio_progetto.password")


def _check_value(key: str, value: Any) -> None:
    if not isinstance(value, str) or not value.strip() or _MASK.match(value.strip()):
        raise SecretError(f"{key}: valore vuoto o fatto di sola maschera (****): non si salva")


def _path(home: Path) -> Path:
    return home_mod.paths(Path(home)).secrets


def _load(path: Path) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        line = f" riga {mark.line + 1}" if mark else ""
        # No chaining: the parser message can quote the text of the file.
        raise SecretError(f"secrets.yaml non leggibile{line}") from None
    except (OSError, UnicodeDecodeError) as e:
        raise SecretError(f"secrets.yaml non leggibile: {type(e).__name__}") from None
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise SecretError("secrets.yaml: ci si aspetta una mappa chiave -> voce")
    entries: dict[str, dict[str, str]] = {}
    for key, entry in data.items():
        if (
            not isinstance(key, str)
            or not isinstance(entry, dict)
            or not isinstance(entry.get("value"), str)
        ):
            raise SecretError(f"secrets.yaml: voce non valida per la chiave {key!r}")
        entries[key] = {"value": entry["value"], "updated": str(entry.get("updated", ""))}
    return entries


def _windows_user() -> str:
    run = _run_windows(["whoami"])
    user = run.stdout.strip()
    if run.returncode != 0 or "\\" not in user:
        raise SecretError("utente di Windows non determinabile (whoami)")
    return user


def _run_windows(args: list[str]) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(
            args, capture_output=True, text=True, encoding="oem", errors="replace", timeout=_TIMEOUT
        )
    except (OSError, subprocess.SubprocessError) as e:
        raise SecretError(f"{args[0]} non eseguibile: {type(e).__name__}") from None


def _acl_entries(path: Path) -> tuple[int, str]:
    """Return the number of ACL entries of ``path`` and the icacls text."""
    run = _run_windows(["icacls", str(path)])
    if run.returncode != 0:
        raise SecretError("lettura dei permessi (icacls) fallita")
    return run.stdout.count(":("), run.stdout


def _acl_principals(path: Path, text: str) -> list[str]:
    """Return the account names that icacls lists for ``path``."""
    names = []
    for riga in text.replace(str(path), "").splitlines():
        if ":(" in riga:
            names.append(riga.split(":(")[0].strip())
    return names


def _restrict_windows(path: Path) -> None:
    user = _windows_user()
    run = _run_windows(["icacls", str(path), "/inheritance:r", "/grant:r", f"{user}:(F)"])
    if run.returncode != 0:
        raise SecretError("permessi del solo utente non applicabili (icacls): nessun segreto scritto")
    # An elevated token can leave its own entries on the file (SYSTEM, Administrators, OWNER RIGHTS):
    # /grant:r replaces only the user's one, so the others are removed one by one.
    for name in _acl_principals(path, _acl_entries(path)[1]):
        if name.casefold() != user.casefold():
            run = _run_windows(["icacls", str(path), "/remove:g", name])
            if run.returncode != 0:
                raise SecretError("permessi del solo utente non applicabili (icacls): nessun segreto scritto")
    count, text = _acl_entries(path)
    if count != 1 or user.casefold() not in text.casefold():
        # The ACL text holds account names and rights only, never the secrets.
        acl = " | ".join(riga.strip() for riga in text.replace(str(path), "<file>").splitlines() if riga.strip())
        raise SecretError(
            f"permessi del solo utente non verificati: nessun segreto scritto "
            f"(voci: {count}, atteso 1 per {user}; icacls: {acl})"
        )


def _restrict_posix(path: Path) -> None:
    try:
        os.chmod(path, 0o600)
        mode = stat.S_IMODE(os.stat(path).st_mode)
    except OSError as e:
        raise SecretError(f"permessi 0600 non applicabili: {type(e).__name__}") from None
    if mode != 0o600:
        raise SecretError("permessi 0600 non verificati: nessun segreto scritto")


def _restrict_to_owner(path: Path) -> None:
    if os.name == "nt":
        _restrict_windows(path)
    else:
        _restrict_posix(path)


def _save(path: Path, entries: dict[str, dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = _FILE_HEADER + yaml.safe_dump(
        {k: entries[k] for k in sorted(entries)}, allow_unicode=True, default_flow_style=False
    )
    try:
        atomic_write_text(path, text, prepare=_restrict_to_owner)
    except SecretError:
        raise
    except OSError as e:
        raise SecretError(f"secrets.yaml non scrivibile: {type(e).__name__}") from None


def set(home: Path, key: str, value: str) -> None:  # noqa: A001 - the name is part of CD-05
    """Store ``value`` under ``key``. The previous value stays if anything fails."""
    _check_key(key)
    _check_value(key, value)
    path = _path(home)
    entries = _load(path)
    entries[key] = {"value": value, "updated": datetime.now().astimezone().isoformat(timespec="seconds")}
    _save(path, entries)


def remove(home: Path, key: str) -> bool:
    """Delete ``key``. Return False if it was not in the file."""
    _check_key(key)
    path = _path(home)
    entries = _load(path)
    if key not in entries:
        return False
    del entries[key]
    _save(path, entries)
    return True


def status(home: Path, keys: tuple[str, ...] | list[str] = ()) -> dict[str, SecretStatus]:
    """Report, for the keys in the file and in ``keys``, whether each is set and where from."""
    entries = _load(_path(home))
    result: dict[str, SecretStatus] = {}
    for key in sorted({*entries, *keys}):
        _check_key(key)
        from_env = bool(os.environ.get(env_name(key), ""))
        in_file = key in entries
        origin = "env" if from_env else ("file" if in_file else None)
        updated = entries[key]["updated"] or None if in_file else None
        result[key] = SecretStatus(key, origin is not None, origin, updated)
    return result


def resolve_for_runtime(home: Path, key: str) -> str | None:
    """Return the value of ``key`` (variable first, then file) or None. Runtime use only."""
    _check_key(key)
    from_env = os.environ.get(env_name(key), "")
    if from_env:
        return from_env
    entry = _load(_path(home)).get(key)
    return entry["value"] if entry else None
