"""Automatic change log and its queue (HK-04, HK-05; BUG-01, BUG-21).

``postToolUse`` adds one row per touched file to the change-log table of the active
TASK_LIST. When the write fails (sandbox, lock, read-only file) the row is queued and
``sessionStart`` applies the queue.
"""

from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

from limet2 import cycle, hookio
from limet2 import home as home_mod
from limet2 import registry
from limet2.fsutil import atomic_write_text
from limet2.mcp import project as project_mod

WRITE_TOOLS = ("edit", "create", "apply_patch", "write")
CREATE_TOOLS = ("create", "write")
PATH_KEYS = ("path", "file_path", "filePath")
EXCLUDED_DIRS = ("node_modules", "__pycache__", "dist", "build", "graphify-out")
EXCLUDED_PREFIXES = (("limet", "changes"), ("limet", "archive"))
NO_TASK = "—"
QUEUE_NAME = "changelog-queue.jsonl"
PLUGIN_DATA_VAR = "COPILOT_PLUGIN_DATA"
PROJECT_DIR_VAR = "COPILOT_PROJECT_DIR"

_PATCH_RE = re.compile(r"^\*\*\* (Add|Update) File:[ \t]*(.+?)[ \t]*$", re.MULTILINE)


def extract(tool: str, args: object) -> list[tuple[str, str]]:
    """(path, kind) pairs named by a write tool call; kind is ``created`` or ``modified`` (HK-04.2, HK-04.5)."""
    found: list[tuple[str, str]] = []
    if isinstance(args, dict):
        kind = "created" if tool.lower() in CREATE_TOOLS else "modified"
        for key in PATH_KEYS:
            value = args.get(key)
            if isinstance(value, str) and value.strip():
                found.append((value.strip(), kind))
                break
    elif isinstance(args, str) and tool.lower() == "apply_patch":
        for action, path in _PATCH_RE.findall(args):
            found.append((path.strip(), "created" if action == "Add" else "modified"))
    unique: dict[str, tuple[str, str]] = {}
    for path, kind in found:
        unique.setdefault(path, (path, kind))
    return list(unique.values())


def relative_path(raw: str, root: Path | str) -> str | None:
    """``raw`` relative to ``root`` in ``/`` form; None when outside the root or out of scope (HK-04.7)."""
    root = os.path.normpath(os.fspath(root))
    candidate = raw if os.path.isabs(raw) else os.path.join(root, raw)
    try:
        rel = os.path.relpath(os.path.normpath(candidate), root)
    except ValueError:
        return None
    rel = rel.replace("\\", "/")
    if rel in (".", "..") or rel.startswith("../"):
        return None
    parts = rel.split("/")
    if any(tuple(parts[: len(prefix)]) == prefix for prefix in EXCLUDED_PREFIXES):
        return None
    for folder in parts[:-1]:
        if folder.startswith(".") or folder in EXCLUDED_DIRS:
            return None
    return rel


def project_root(cwd: str) -> Path | None:
    """The folder holding ``limet/``: ``cwd`` or its closest ancestor that has it, else ``cwd``."""
    start = cwd or os.environ.get(PROJECT_DIR_VAR, "")
    if not start:
        return None
    base = Path(start)
    for folder in (base, *base.parents):
        if (folder / "limet" / "changes").is_dir() or (folder / "limet" / "TASK_LIST.md").is_file():
            return folder
    return base


def project_slug(home: Path, root: Path) -> str:
    """Registered slug of ``root``, else the slug of its folder name."""
    try:
        return project_mod.resolve(registry.load(home), None, {}, root)
    except Exception:  # noqa: BLE001 - unregistered or unreadable registry
        pass
    try:
        return registry.slugify(root.name)
    except Exception:  # noqa: BLE001
        return "project"


def _same(a: str, b: str) -> bool:
    return os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))


def make_row(rel: str, kind: str, task: str) -> str:
    return f"| {task} | `{rel}` | {kind} | (auto) | (to complete) | (to verify) |"


def _already_there(rows: list[list[str]], rel: str, task: str) -> bool:
    wanted_task = cycle._normalize_id(task)
    for cells in rows:
        if len(cells) < 2:
            continue
        path = cycle._clean(cells[1]).replace("\\", "/").removeprefix("./")
        if path == rel and cycle._normalize_id(cells[0]) == wanted_task:
            return True
    return False


def write_row(task_list: Path, rel: str, kind: str, task: str) -> str:
    """Append one row unless the same path and task are already there. Raises on write failure."""
    return cycle.append_registry_row(
        task_list, make_row(rel, kind, task), skip_if=lambda rows: _already_there(rows, rel, task)
    )


def queue_files(home: Path, root: Path) -> list[Path]:
    files = [home_mod.paths(home).cache_hooks / project_slug(home, root) / QUEUE_NAME]
    data = os.environ.get(PLUGIN_DATA_VAR, "").strip()
    if data:
        files.append(Path(data) / QUEUE_NAME)
    return files


def enqueue(home: Path, root: Path, rel: str, kind: str, task: str) -> bool:
    """Queue a row that could not be written: home cache first, then the plugin data folder (HK-05.1)."""
    line = json.dumps({"root": os.fspath(root), "path": rel, "kind": kind, "task": task}, ensure_ascii=False)
    for target in queue_files(home, root):
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            with open(target, "a", encoding="utf-8") as f:
                f.write(line + "\n")
            return True
        except OSError:
            continue
    return False


def _entries(path: Path) -> list[dict]:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    entries = []
    for line in text.splitlines():
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if isinstance(item, dict) and all(isinstance(item.get(k), str) for k in ("root", "path", "kind", "task")):
            entries.append(item)
    return entries


def apply_queue(home: Path, root: Path) -> int:
    """Write the queued rows of ``root``; entries that fail again stay queued (HK-05.2, HK-05.3)."""
    task_list = cycle.find_active_task_list(root)
    if task_list is None:
        return 0
    applied = 0
    for queue in queue_files(home, root):
        if not queue.is_file():
            continue
        keep: list[str] = []
        for item in _entries(queue):
            if not _same(item["root"], os.fspath(root)):
                keep.append(json.dumps(item, ensure_ascii=False))
                continue
            try:
                write_row(task_list, item["path"], item["kind"], item["task"])
                applied += 1
            except (cycle.LockTimeout, OSError):
                keep.append(json.dumps(item, ensure_ascii=False))
        try:
            if keep:
                atomic_write_text(queue, "\n".join(keep) + "\n")
            else:
                queue.unlink(missing_ok=True)
        except OSError:
            pass
    return applied


def on_post_tool_use(inp: hookio.HookInput, home: Path) -> dict | None:
    started = time.monotonic()
    if inp.tool.lower() not in WRITE_TOOLS or inp.result_type.lower() != "success":
        return None
    if not hookio.flag(home, "hooks.changelog"):
        return None
    candidates = extract(inp.tool, inp.args)
    if not candidates:
        hookio.log("postToolUse-changelog", "nopath", started, home)
        return None
    root = project_root(inp.cwd)
    if root is None:
        return None
    task_list = cycle.find_active_task_list(root)
    if task_list is None:
        return None
    text = cycle.read_text(task_list)
    current = cycle.in_progress_task(cycle.parse_tasks(text)) if text else None
    task = current.id if current else NO_TASK
    for raw, kind in candidates:
        rel = relative_path(raw, root)
        if rel is None:
            continue
        try:
            outcome = write_row(task_list, rel, kind, task)
        except (cycle.LockTimeout, OSError):
            outcome = "queued" if enqueue(home, root, rel, kind, task) else "lost"
        hookio.log("postToolUse-changelog", outcome, started, home)
    return None


def on_session_start(inp: hookio.HookInput, home: Path) -> dict | None:
    root = project_root(inp.cwd)
    if root is None or not hookio.flag(home, "hooks.changelog"):
        return None
    apply_queue(home, root)
    return None
