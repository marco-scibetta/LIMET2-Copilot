"""Read-only status of the LIMET cycles of a project (CL-03; RF-44, RF-12, UC-17).

Standard library only. Nothing here writes a file: the same data serves the ``status``
command, the hook reminder and, from 0005, the dashboard.
"""

from __future__ import annotations

import os
from pathlib import Path

from limet2 import cycle
from limet2.hooks import changelog

SKILL_PREFIX = "/limet2-copilot:"


def _recommend(tasks: list[cycle.Task], outcome: str | None) -> dict:
    """Next command for one cycle (CL-03.2)."""
    if not tasks or any(t.status == "unknown" for t in tasks):
        return {"action": "fix_task_list", "command": None, "task": None}
    current = cycle.in_progress_task(tasks)
    if current is not None:
        return {"action": "continue", "command": f"limet-task {current.id}", "task": current.id}
    pending = next((t for t in tasks if t.status == "pending"), None)
    if pending is not None:
        return {"action": "start", "command": f"limet-task {pending.id}", "task": pending.id}
    if any(t.status == "blocked" for t in tasks):
        return {"action": "unblock", "command": None, "task": None}
    if outcome == "ok":
        return {"action": "archive", "command": "limet-archive", "task": None}
    return {"action": "test", "command": "limet-test", "task": None}


def _cycle_info(task_list: Path) -> dict:
    folder = task_list.parent
    text = cycle.read_text(task_list)
    tasks = cycle.parse_tasks(text) if text else []
    outcome = cycle.last_test_outcome(folder)
    current = cycle.in_progress_task(tasks)
    return {
        "id": folder.name,
        "task_list": os.fspath(task_list),
        "documents": cycle.cycle_documents(folder),
        "done": sum(1 for t in tasks if t.status == "done"),
        "total": len(tasks),
        "in_progress": {"id": current.id, "title": current.title} if current else None,
        "test_outcome": outcome,
        "recommendation": _recommend(tasks, outcome),
    }


def _queued_rows(home: Path, root: Path) -> int:
    count = 0
    for queue in changelog.queue_files(home, root):
        if queue.is_file():
            count += sum(1 for item in changelog._entries(queue) if changelog._same(item["root"], os.fspath(root)))
    return count


def collect(root: Path, home: Path) -> dict:
    """Status of every active cycle of ``root``; ``latest`` is the most recently modified one."""
    root = Path(root)
    lists = cycle.list_task_lists(root)
    if not lists:
        legacy = cycle.find_active_task_list(root)
        lists = [legacy] if legacy else []
    cycles = [_cycle_info(p) for p in lists]
    return {
        "root": os.fspath(root),
        "cycles": cycles,
        "latest": cycles[0]["id"] if cycles else None,
        "queued_rows": _queued_rows(Path(home), root),
        "recommendation": cycles[0]["recommendation"] if cycles else {"action": "new", "command": "limet-new", "task": None},
    }


def _command_text(rec: dict) -> str:
    if rec["command"]:
        return f"{SKILL_PREFIX}{rec['command']}"
    return {
        "fix_task_list": "fix the TASK_LIST (empty, malformed or with unrecognised statuses)",
        "unblock": "resolve the blocked tasks",
    }.get(rec["action"], "-")


def render(status: dict) -> str:
    """Plain-text report of ``collect``."""
    if not status["cycles"]:
        return f"No active cycle.\nNext: {_command_text(status['recommendation'])}"
    lines: list[str] = []
    for info in status["cycles"]:
        tag = " (latest)" if info["id"] == status["latest"] and len(status["cycles"]) > 1 else ""
        lines.append(f"Cycle {info['id']}{tag}: tasks {info['done']}/{info['total']} done")
        if info["in_progress"]:
            lines.append(f"  In progress: {info['in_progress']['id']} {info['in_progress']['title']}".rstrip())
        lines.append(f"  Documents: {', '.join(info['documents']) or '-'}")
        lines.append(f"  Last test outcome: {info['test_outcome'].upper() if info['test_outcome'] else 'none'}")
        lines.append(f"  Next: {_command_text(info['recommendation'])}")
    if status["queued_rows"]:
        lines.append(f"Change-log rows waiting in the queue: {status['queued_rows']}")
    return "\n".join(lines)
