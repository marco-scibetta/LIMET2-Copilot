"""preCompact snapshot and its re-injection (HK-07; RF-11).

``preCompact`` stores the state of the active cycle; the next ``postToolUse`` or
``sessionStart`` returns it once as ``additionalContext`` and marks it consumed.
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

from limet2 import cycle, hookio
from limet2 import home as home_mod
from limet2.fsutil import atomic_write_text
from limet2.hooks import changelog

SNAPSHOT_NAME = "snapshot.json"
MAX_BYTES = 10 * 1024
RECENT_FILES = 10


def snapshot_files(home: Path, slug: str) -> list[Path]:
    """Primary location, then the plugin data folder (HK-07.1)."""
    files = [home_mod.paths(home).cache_hooks / slug / SNAPSHOT_NAME]
    data = os.environ.get(changelog.PLUGIN_DATA_VAR, "").strip()
    if data:
        files.append(Path(data) / f"snapshot-{slug}.json")
    return files


def _recent_files(text: str) -> list[str]:
    seen: list[str] = []
    for cells in cycle.registry_rows(text):
        if len(cells) < 2:
            continue
        path = cycle._clean(cells[1]).replace("\\", "/")
        if path and path != "—":
            if path in seen:
                seen.remove(path)
            seen.append(path)
    return seen[-RECENT_FILES:]


def build(home: Path, root: Path) -> dict | None:
    task_list = cycle.find_active_task_list(root)
    text = cycle.read_text(task_list) if task_list else None
    if text is None:
        return None
    tasks = cycle.parse_tasks(text)
    current = cycle.in_progress_task(tasks)
    return {
        "slug": changelog.project_slug(home, root),
        "cycle": task_list.parent.name,
        "in_progress": {"id": current.id, "title": current.title} if current else None,
        "open": [{"id": t.id, "title": t.title, "status": t.status} for t in cycle.open_tasks(tasks)],
        "files": _recent_files(text),
        "date": datetime.now().isoformat(timespec="seconds"),
        "pending": True,
    }


def on_pre_compact(inp: hookio.HookInput, home: Path) -> dict | None:
    root = changelog.project_root(inp.cwd)
    if root is None:
        return None
    data = build(home, root)
    if data is None:
        return None
    payload = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    for target in snapshot_files(home, data["slug"]):
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            atomic_write_text(target, payload)
            return None
        except OSError:
            continue
    return None


def _render(data: dict) -> str:
    lines = [f"LIMET: contesto salvato prima della compattazione — ciclo attivo `{data.get('cycle', '?')}`."]
    current = data.get("in_progress")
    if isinstance(current, dict):
        lines.append(f"Task in corso: {current.get('id', '?')} — {current.get('title', '')}".rstrip(" —"))
    open_ = [t for t in data.get("open") or [] if isinstance(t, dict)]
    if open_:
        lines.append("Task aperti: " + "; ".join(f"{t.get('id', '?')} ({t.get('status', '?')})" for t in open_) + ".")
    files = [f for f in data.get("files") or [] if isinstance(f, str)]
    if files:
        lines.append("File toccati di recente: " + ", ".join(files) + ".")
    text = "\n".join(lines)
    raw = text.encode("utf-8")
    return text if len(raw) <= MAX_BYTES else raw[:MAX_BYTES].decode("utf-8", errors="ignore")


def take(home: Path, cwd: str) -> str | None:
    """The pending snapshot of the project of ``cwd`` as text, marked consumed (HK-07.2, HK-07.3)."""
    root = changelog.project_root(cwd)
    if root is None:
        return None
    for target in snapshot_files(home, changelog.project_slug(home, root)):
        try:
            data = json.loads(target.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict) or data.get("pending") is not True:
            continue
        data["pending"] = False
        try:
            atomic_write_text(target, json.dumps(data, ensure_ascii=False, indent=2) + "\n")
        except OSError:
            pass
        return _render(data)
    return None


def inject(inp: hookio.HookInput, home: Path) -> dict | None:
    text = take(home, inp.cwd or os.environ.get(changelog.PROJECT_DIR_VAR, ""))
    return {"additionalContext": text} if text else None
