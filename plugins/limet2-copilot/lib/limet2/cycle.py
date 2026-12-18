"""Cycle state: the active TASK_LIST, its tasks and its change-log section (HK-04, DH-02, DH-03, DH-04).

This is the single reader/writer of a TASK_LIST, shared by the hooks and by the
status and task commands. Standard library only.
"""

from __future__ import annotations

import os
import re
import time
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterator

from limet2.fsutil import atomic_write_text

MAX_BYTES = 5 * 1024 * 1024
LOCK_NAME = ".limet-changelog.lock"
LOCK_TIMEOUT = 2.0
LOCK_STALE = 10.0

OPEN_STATUSES = ("pending", "in_progress", "blocked")

_ID_HEADERS = ("#", "id", "task", "n", "num")
_TITLE_HEADERS = ("titolo", "title", "nome", "name")
_STATUS_HEADERS = ("stato", "status")
_STATUS_RE = re.compile(r"^(pending|in[_ -]progress|blocked|done)\b", re.IGNORECASE)
_SECTION_RE = re.compile(r"^##\s+(registro modifiche|change\s*log)\s*$", re.IGNORECASE)
_SEPARATOR_RE = re.compile(r"^\s*:?-{1,}:?\s*$")
TEST_OUTCOME_RE = re.compile(r"^\W*Test outcome\b[^\n]*?\b(OK|FAIL)\b", re.IGNORECASE | re.MULTILINE)


class LockTimeout(Exception):
    """The change-log lock could not be taken in time."""


@dataclass(frozen=True)
class Task:
    id: str
    title: str
    status: str


def find_project_root(start: Path | str) -> Path:
    """The folder holding ``limet/``: ``start`` or its closest ancestor that has it, else ``start``."""
    base = Path(start)
    for folder in (base, *base.parents):
        if (folder / "limet" / "changes").is_dir() or (folder / "limet" / "TASK_LIST.md").is_file():
            return folder
    return base


def find_active_task_list(root: Path) -> Path | None:
    """Most recently modified ``limet/changes/*/TASK_LIST.md``, else ``limet/TASK_LIST.md``."""
    root = Path(root)
    best: tuple[float, str, Path] | None = None
    try:
        candidates = list((root / "limet" / "changes").glob("*/TASK_LIST.md"))
    except OSError:
        candidates = []
    for path in candidates:
        try:
            key = (path.stat().st_mtime, path.parent.name, path)
        except OSError:
            continue
        if best is None or key[:2] > best[:2]:
            best = key
    if best is not None:
        return best[2]
    fallback = root / "limet" / "TASK_LIST.md"
    return fallback if fallback.is_file() else None


def list_task_lists(root: Path) -> list[Path]:
    """All ``limet/changes/*/TASK_LIST.md``, most recently modified first (same order as ``find_active_task_list``)."""
    keyed: list[tuple[float, str, Path]] = []
    try:
        candidates = list((Path(root) / "limet" / "changes").glob("*/TASK_LIST.md"))
    except OSError:
        candidates = []
    for path in candidates:
        try:
            keyed.append((path.stat().st_mtime, path.parent.name, path))
        except OSError:
            continue
    keyed.sort(key=lambda k: k[:2], reverse=True)
    return [k[2] for k in keyed]


def cycle_documents(folder: Path) -> list[str]:
    """Names of the Markdown documents present in a cycle folder, sorted."""
    try:
        return sorted(p.name for p in Path(folder).glob("*.md") if p.is_file())
    except OSError:
        return []


def last_test_outcome(folder: Path) -> str | None:
    """``ok`` or ``fail`` from the last ``Test outcome … OK|FAIL`` line of TEST_EXECUTION.md, else None."""
    text = read_text(Path(folder) / "TEST_EXECUTION.md")
    if text is None:
        return None
    found = TEST_OUTCOME_RE.findall(text)
    return found[-1].lower() if found else None


def read_text(path: Path) -> str | None:
    """UTF-8 text of ``path``; None when unreadable, not UTF-8 or larger than MAX_BYTES."""
    try:
        if Path(path).stat().st_size > MAX_BYTES:
            return None
        return Path(path).read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def _split_row(line: str) -> list[str]:
    body = line.strip()
    if body.startswith("|"):
        body = body[1:]
    if body.endswith("|") and not body.endswith("\\|"):
        body = body[:-1]
    return [cell.strip() for cell in re.split(r"(?<!\\)\|", body)]


def _clean(cell: str) -> str:
    return cell.replace("`", "").replace("*", "").strip()


def _normalize_status(cell: str) -> str:
    match = _STATUS_RE.match(_clean(cell))
    if not match:
        return "unknown"
    return re.sub(r"[ -]", "_", match.group(1).lower())


def _normalize_id(cell: str) -> str:
    text = _clean(cell)
    match = re.fullmatch(r"[Tt]?(\d+)", text)
    return f"T{match.group(1)}" if match else text


def parse_tasks(text: str) -> list[Task]:
    """Tasks of the first table that has a status column; columns are found by header name."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if not line.lstrip().startswith("|"):
            continue
        headers = [_clean(c).lower() for c in _split_row(line)]
        status_col = next((n for n, h in enumerate(headers) if h in _STATUS_HEADERS), None)
        id_col = next((n for n, h in enumerate(headers) if h in _ID_HEADERS), None)
        if status_col is None or id_col is None:
            continue
        title_col = next((n for n, h in enumerate(headers) if h in _TITLE_HEADERS), None)
        tasks: list[Task] = []
        for row in lines[i + 1 :]:
            if not row.lstrip().startswith("|"):
                break
            cells = _split_row(row)
            if all(_SEPARATOR_RE.match(c) for c in cells):
                continue
            if len(cells) <= max(status_col, id_col):
                continue
            task_id = _normalize_id(cells[id_col])
            if not task_id:
                continue
            title = _clean(cells[title_col]) if title_col is not None and title_col < len(cells) else ""
            tasks.append(Task(task_id, title, _normalize_status(cells[status_col])))
        return tasks
    return []


def open_tasks(tasks: list[Task]) -> list[Task]:
    return [t for t in tasks if t.status in OPEN_STATUSES]


def in_progress_task(tasks: list[Task]) -> Task | None:
    return next((t for t in tasks if t.status == "in_progress"), None)


def find_registry_section(lines: list[str]) -> tuple[int, int] | None:
    """(first line after the heading, line of the next heading or len) of the change-log section."""
    start = next((i for i, ln in enumerate(lines) if _SECTION_RE.match(ln.strip())), None)
    if start is None:
        return None
    end = len(lines)
    for i in range(start + 1, len(lines)):
        if re.match(r"^#{1,2}\s", lines[i]):
            end = i
            break
    return start + 1, end


def registry_rows(text: str) -> list[list[str]]:
    """Cells of the data rows of the change-log table (header and separator excluded)."""
    lines = text.splitlines()
    section = find_registry_section(lines)
    if section is None:
        return []
    rows = [_split_row(ln) for ln in lines[section[0] : section[1]] if ln.lstrip().startswith("|")]
    return [r for r in rows[1:] if not all(_SEPARATOR_RE.match(c) for c in r)]


@contextmanager
def registry_lock(folder: Path, timeout: float = LOCK_TIMEOUT, stale: float = LOCK_STALE) -> Iterator[None]:
    lock = Path(folder) / LOCK_NAME
    deadline = time.monotonic() + timeout
    while True:
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            try:
                if time.time() - lock.stat().st_mtime > stale:
                    lock.unlink(missing_ok=True)
                    continue
            except OSError:
                pass
            if time.monotonic() >= deadline:
                raise LockTimeout(str(lock)) from None
            time.sleep(0.02)
    try:
        os.write(fd, str(os.getpid()).encode("ascii"))
        os.close(fd)
        yield
    finally:
        lock.unlink(missing_ok=True)


def append_registry_row(
    task_list: Path,
    row: str,
    skip_if: Callable[[list[list[str]]], bool] | None = None,
) -> str:
    """Append ``row`` at the end of the change-log section, atomically and under a lock.

    Returns ``written``, ``skipped`` (``skip_if`` said so), ``no_section``,
    ``unreadable`` (missing, not UTF-8 or too large). Raises ``LockTimeout`` or
    ``OSError`` when the write itself fails: the caller decides what to do (queue).
    """
    task_list = Path(task_list)
    with registry_lock(task_list.parent):
        text = read_text(task_list)
        if text is None:
            return "unreadable"
        eol = "\r\n" if "\r\n" in text else "\n"
        lines = text.splitlines()
        section = find_registry_section(lines)
        if section is None:
            return "no_section"
        if skip_if is not None and skip_if(registry_rows(text)):
            return "skipped"
        begin, end = section
        table_lines = [n for n in range(begin, end) if lines[n].lstrip().startswith("|")]
        if table_lines:
            at = table_lines[-1] + 1
        else:
            at = begin
            for n in range(begin, end):
                if lines[n].strip():
                    at = n + 1
        lines.insert(at, row)
        trailing = eol if text.endswith(("\n", "\r\n")) else ""
        atomic_write_text(task_list, eol.join(lines) + trailing)
        return "written"
