"""Session context injected by ``sessionStart`` (HK-06; RF-08, RF-10, RF-12).

Local files only: no network, no Ollama. The text is plain context for the model and
never asks the CLI to start a turn.
"""

from __future__ import annotations

import os
from pathlib import Path

from limet2 import cycle, hookio, launcher, registry
from limet2 import home as home_mod
from limet2.hooks import changelog
from limet2.mcp import project as project_mod

MAX_BYTES = 10 * 1024
TITLE_MAX = 120
PLUGIN_ROOT_VAR = "LIMET2_PLUGIN_ROOT"


def plugin_root() -> Path:
    value = os.environ.get(PLUGIN_ROOT_VAR, "").strip()
    return Path(value) if value else home_mod.PLUGIN_DIR


def _project(home: Path, root: Path | None) -> tuple[str, dict] | None:
    if root is None:
        return None
    try:
        projects = registry.load(home)
        slug = project_mod.resolve(projects, None, {}, root)
    except Exception:  # noqa: BLE001 - unregistered, ambiguous or unreadable registry
        return None
    return slug, projects[slug]


def _project_lines(slug: str, entry: dict) -> list[str]:
    lines = [f"LIMET: progetto registrato `{slug}`."]
    linked = [s for s in (entry.get("linked") or []) if isinstance(s, str) and s]
    if linked:
        lines.append(
            f"Progetti collegati: {', '.join(linked)}. Per cercare nella documentazione indicizzata usa "
            f"`cerebro_search` con `project={slug}`: di default cerca anche nei progetti collegati."
        )
    return lines


def _task_text(task: cycle.Task) -> str:
    title = task.title if len(task.title) <= TITLE_MAX else task.title[: TITLE_MAX - 1] + "…"
    mark = " (in corso)" if task.status == "in_progress" else " (bloccato)" if task.status == "blocked" else ""
    return f"{task.id}{mark}: {title}" if title else f"{task.id}{mark}"


def _cycle_lines(root: Path, home: Path, budget: int) -> list[str]:
    task_list = cycle.find_active_task_list(root)
    if task_list is None:
        return []
    text = cycle.read_text(task_list)
    if text is None:
        return []
    tasks = cycle.parse_tasks(text)
    open_ = cycle.open_tasks(tasks)
    current = cycle.in_progress_task(tasks)
    name = task_list.parent.name
    lines: list[str] = []
    if open_:
        shown = list(open_)
        while True:
            hidden = len(open_) - len(shown)
            head = f"LIMET: ciclo attivo `{name}` — task aperti: "
            body = "; ".join(_task_text(t) for t in shown) + (f"; … altri {hidden}" if hidden else "")
            if len(shown) <= 1 or len((head + body).encode("utf-8")) <= budget:
                break
            shown = shown[: max(1, len(shown) * 3 // 4)]
        lines.append(head + body)
    else:
        lines.append(f"LIMET: ciclo attivo `{name}` — nessun task aperto.")
    if current and hookio.flag(home, "hooks.reminder"):
        lines.append(
            f"Promemoria: il task {current.id} è in corso. Non marcarlo `done` senza una strategia di "
            "verifica (test eseguiti con esito riportato) e annota data e ora della chiusura."
        )
    return lines


def _setup_warning(home: Path, plugin: Path) -> str | None:
    try:
        launcher.check_env(home_mod.paths(home), plugin)
    except launcher.LauncherError as e:
        return str(e)
    except Exception:  # noqa: BLE001
        return None
    return None


def build(home: Path, cwd: str) -> str:
    """The context text for a session opened in ``cwd`` (HK-06, order of the points 1, 2, 3, 4, 6)."""
    plugin = plugin_root()
    start = cwd or os.environ.get(changelog.PROJECT_DIR_VAR, "")
    lines = [f"LIMET2-Copilot: radice del plugin `{plugin}`."]
    found = _project(home, Path(start) if start else None)
    if found is not None:
        slug, entry = found
        lines.extend(_project_lines(slug, entry))
        used = len("\n".join(lines).encode("utf-8"))
        entry_root = entry.get("root")
        if isinstance(entry_root, str) and entry_root:
            lines.extend(_cycle_lines(Path(entry_root), home, max(512, MAX_BYTES - used - 1024)))
    warning = _setup_warning(home, plugin)
    if warning:
        lines.append(warning)
    text = "\n".join(lines)
    data = text.encode("utf-8")
    if len(data) > MAX_BYTES:
        text = data[:MAX_BYTES].decode("utf-8", errors="ignore")
    return text


def on_session_start(inp: hookio.HookInput, home: Path) -> dict | None:
    text = build(home, inp.cwd or os.environ.get(changelog.PROJECT_DIR_VAR, ""))
    return {"additionalContext": text} if text else None
