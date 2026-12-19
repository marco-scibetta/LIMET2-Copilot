"""Write previews: every remote write is first saved here and applied only by id (VCS-C1, C2).

A preview lives in ``LIMET2_HOME/cache/vcs/<id>.json``. ``apply`` accepts it only when it is
fresh (10 minutes), unused and its SHA-256 fingerprint, recomputed from the stored operation and
arguments, matches the stored one. It is marked as used before the call, so a failed write needs a
new preview: there is no automatic retry (VSR-16). The token is never stored here.
"""

from __future__ import annotations

import hashlib
import json
import re
import secrets
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from limet2 import home as home_mod
from limet2.fsutil import atomic_write_text
from limet2.vcs.settings import VcsError

TTL_SECONDS = 600
KEEP_SECONDS = 86400
_ID = re.compile(r"^p-[0-9a-f]{12}$")


@dataclass(frozen=True)
class Preview:
    id: str
    slug: str
    op: str
    args: dict[str, Any]
    summary: str
    created: float
    fingerprint: str


def fingerprint(slug: str, op: str, args: dict[str, Any]) -> str:
    canonical = json.dumps({"slug": slug, "op": op, "args": args}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def folder(home: Path) -> Path:
    return home_mod.paths(home).cache / "vcs"


def _path(home: Path, preview_id: str) -> Path:
    if not _ID.match(preview_id or ""):
        raise VcsError("invalid preview id", f"{preview_id!r} is not an id given by a preview", "run the operation again to get a new preview")
    return folder(home) / f"{preview_id}.json"


def _purge(home: Path, now: float) -> None:
    for p in folder(home).glob("p-*.json"):
        try:
            if now - p.stat().st_mtime > KEEP_SECONDS:
                p.unlink()
        except OSError:
            pass


def save(home: Path, slug: str, op: str, args: dict[str, Any], summary: str, *,
         now: Callable[[], float] = time.time) -> Preview:
    t = now()
    folder(home).mkdir(parents=True, exist_ok=True)
    _purge(home, t)
    pid = "p-" + secrets.token_hex(6)
    fp = fingerprint(slug, op, args)
    record = {"id": pid, "slug": slug, "op": op, "args": args, "summary": summary, "created": t,
              "fingerprint": fp, "used": False}
    atomic_write_text(_path(home, pid), json.dumps(record, indent=2, ensure_ascii=False) + "\n")
    return Preview(pid, slug, op, args, summary, t, fp)


def _read(home: Path, preview_id: str) -> dict[str, Any]:
    path = _path(home, preview_id)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise VcsError("preview not found", f"no saved preview {preview_id}",
                       "run the operation again to get a new preview") from None


def take(home: Path, preview_id: str, slug: str, *, now: Callable[[], float] = time.time) -> Preview:
    """Return a fresh preview and mark it as used, or raise ``VcsError`` (no remote call)."""
    rec = _read(home, preview_id)
    remedy = "run the operation again, check the new preview and confirm it"
    if rec.get("slug") != slug:
        raise VcsError("this preview belongs to another project", "", remedy)
    if rec.get("used"):
        raise VcsError("this preview was already applied", "a preview works once", remedy)
    if now() - float(rec.get("created", 0)) > TTL_SECONDS:
        raise VcsError("the preview expired", f"it is older than {TTL_SECONDS // 60} minutes", remedy)
    args = rec.get("args")
    if not isinstance(args, dict) or fingerprint(slug, str(rec.get("op")), args) != rec.get("fingerprint"):
        raise VcsError("the preview was changed after it was shown", "the fingerprint does not match", remedy)
    rec["used"] = True
    atomic_write_text(_path(home, preview_id), json.dumps(rec, indent=2, ensure_ascii=False) + "\n")
    return Preview(rec["id"], slug, rec["op"], args, str(rec.get("summary", "")), float(rec["created"]), rec["fingerprint"])
