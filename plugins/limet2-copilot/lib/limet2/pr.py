"""Pull request description of a LIMET cycle (CL-05; RF-45, UC-18).

Standard library only. Offline: it reads the cycle documents and writes one file,
``PR_DESCRIPTION.md``, inside the cycle folder. Missing source documents become
"not present" sections, never errors.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

from limet2 import cycle
from limet2.fsutil import atomic_write_text

OUTPUT_NAME = "PR_DESCRIPTION.md"
DEFAULT_LANGUAGE = "it"
MAX_SECTION_LINES = 40
EXIT_FAILED = 1
EXIT_USAGE = 2

LABELS = {
    "it": {
        "absent": "non presente",
        "summary": "Sintesi",
        "motivation": "Motivazione",
        "changes": "Modifiche per task",
        "files": "File toccati",
        "tests": "Test",
        "decisions": "Decisioni e punti aperti",
        "issue": "Issue collegata",
        "tasks_done": "task completati",
        "outcome": "Esito dei test",
        "open_task": "Task non concluso",
        "cols": ("Task", "Percorso", "Tipo", "Cosa è cambiato"),
    },
    "en": {
        "absent": "not present",
        "summary": "Summary",
        "motivation": "Motivation",
        "changes": "Changes per task",
        "files": "Files touched",
        "tests": "Tests",
        "decisions": "Decisions and open points",
        "issue": "Linked issue",
        "tasks_done": "tasks done",
        "outcome": "Test outcome",
        "open_task": "Task not finished",
        "cols": ("Task", "Path", "Type", "What changed"),
    },
}

_HEADING_RE = re.compile(r"^(#{2,3})\s+(.*?)\s*$")
_NUMBER_PREFIX_RE = re.compile(r"^\d+[.)]?\s*")
_TITLE_PREFIX_RE = re.compile(r"^(piano|elenco task|plan|task list|proposta|change proposal)\s*[—–:-]\s*", re.IGNORECASE)
_MOTIVATION_RE = re.compile(r"^(obiettivo|motivazione|problema|objective|motivation|problem|why)\b", re.IGNORECASE)
_DECISIONS_RE = re.compile(r"^(decisioni|decisions)\b", re.IGNORECASE)
_OPEN_RE = re.compile(r"^(domande|punti aperti|open questions|open points)\b", re.IGNORECASE)
_CONCLUSION_RE = re.compile(r"^(conclusione|conclusion)\b", re.IGNORECASE)
_ISSUE_RE = re.compile(r"^\W*(?:issue|ticket)\b[^:\n]*:\s*(\S.*?)\s*$", re.IGNORECASE | re.MULTILINE)
_PLACEHOLDER_RE = re.compile(r"^\W*(\[.*\]|n/?a|-|—)?\W*$", re.IGNORECASE)

SOURCES = ("CHANGE_PROPOSAL.md", "PLAN.md", "SPEC.md", "TASK_LIST.md", "TEST_EXECUTION.md")


def _sections(text: str) -> list[tuple[str, list[str]]]:
    result: list[tuple[str, list[str]]] = []
    for line in text.splitlines():
        match = _HEADING_RE.match(line)
        if match:
            result.append((_NUMBER_PREFIX_RE.sub("", match.group(2)).strip(), []))
        elif result:
            result[-1][1].append(line)
    return result


def _find(texts: list[str], pattern: re.Pattern[str]) -> list[str]:
    """Trimmed bodies of every section whose heading matches, across the documents."""
    found = []
    for text in texts:
        for heading, body in _sections(text):
            if not pattern.match(heading):
                continue
            lines = [ln.rstrip() for ln in body]
            while lines and not lines[0].strip():
                lines.pop(0)
            while lines and not lines[-1].strip():
                lines.pop()
            lines = [ln for ln in lines if not _PLACEHOLDER_RE.match(ln.strip())] if len(lines) == 1 else lines
            if lines:
                found.append("\n".join(lines[:MAX_SECTION_LINES]))
    return found


def _title(texts: dict[str, str], folder: Path) -> str:
    for name in ("CHANGE_PROPOSAL.md", "PLAN.md", "TASK_LIST.md"):
        for line in texts.get(name, "").splitlines():
            if line.startswith("# "):
                title = _TITLE_PREFIX_RE.sub("", line[2:].strip()).strip()
                if title and not title.startswith("["):
                    return title
    return folder.name


def _read_language() -> str:
    """``general.language`` when the configuration can be loaded, else the default."""
    try:
        from limet2 import config, home

        value = config.load(home.resolve()).values.get("general.language")
    except Exception:  # noqa: BLE001 - the description must not depend on the configuration
        return DEFAULT_LANGUAGE
    return value if value in LABELS else DEFAULT_LANGUAGE


def _cell(text: str) -> str:
    return _plain(text).replace("\\|", "|").replace("|", "\\|")


def _plain(text: str) -> str:
    return " ".join(text.replace("\n", " ").split())


def build(folder: Path, language: str) -> str:
    """Markdown of the description for the cycle in ``folder``."""
    labels = LABELS[language]
    absent = f"_{labels['absent']}_"
    texts = {name: t for name in SOURCES if (t := cycle.read_text(folder / name)) is not None}
    task_text = texts.get("TASK_LIST.md", "")
    tasks = cycle.parse_tasks(task_text)
    rows = [r for r in cycle.registry_rows(task_text) if len(r) >= 4 and any(c.strip() for c in r)]
    out = [f"# {_title(texts, folder)}", ""]

    done = sum(1 for t in tasks if t.status == "done")
    out += [f"## {labels['summary']}", ""]
    out.append(f"{folder.name}: {done}/{len(tasks)} {labels['tasks_done']}." if tasks else absent)

    out += ["", f"## {labels['motivation']}", ""]
    motivation = _find([texts[n] for n in ("CHANGE_PROPOSAL.md", "PLAN.md", "SPEC.md") if n in texts], _MOTIVATION_RE)
    out.append("\n\n".join(motivation) if motivation else absent)

    out += ["", f"## {labels['changes']}", ""]
    if tasks:
        for task in tasks:
            title = f" {task.title}" if task.title else ""
            out.append(f"- {task.id}{title} ({task.status})")
    else:
        out.append(absent)

    out += ["", f"## {labels['files']}", ""]
    if rows:
        cols = labels["cols"]
        out += [f"| {' | '.join(cols)} |", f"| {' | '.join('---' for _ in cols)} |"]
        seen = set()
        for r in rows:
            key = (r[0], r[1])
            if key in seen:
                continue
            seen.add(key)
            out.append("| " + " | ".join(_cell(c) for c in r[:4]) + " |")
    else:
        out.append(absent)

    out += ["", f"## {labels['tests']}", ""]
    outcome = cycle.last_test_outcome(folder)
    if outcome is None:
        out.append(absent)
    else:
        out.append(f"{labels['outcome']}: {outcome.upper()}")
        conclusion = _find([texts["TEST_EXECUTION.md"]], _CONCLUSION_RE)
        if conclusion:
            out += ["", conclusion[-1]]

    out += ["", f"## {labels['decisions']}", ""]
    points = _find(list(texts.values()), _DECISIONS_RE) + _find(list(texts.values()), _OPEN_RE)
    points_text = "\n\n".join(points)
    unfinished = [f"- {labels['open_task']}: {t.id} {t.title}".rstrip() + f" ({t.status})" for t in cycle.open_tasks(tasks)]
    body = "\n".join(x for x in (points_text, "\n".join(unfinished)) if x)
    out.append(body if body else absent)

    out += ["", f"## {labels['issue']}", ""]
    issues = [m.group(1) for text in texts.values() for m in _ISSUE_RE.finditer(text) if not m.group(1).startswith("[")]
    out.append(issues[0] if issues else absent)
    return "\n".join(out) + "\n"


def write(root: Path, cycle_id: str | None, language: str | None, force: bool) -> tuple[int, str]:
    """Create ``PR_DESCRIPTION.md``; returns (exit code, message)."""
    lists = cycle.list_task_lists(root)
    if cycle_id is not None:
        lists = [p for p in lists if p.parent.name == cycle_id]
    if not lists:
        what = f"cycle {cycle_id} not found" if cycle_id else "no active cycle"
        return EXIT_FAILED, f"{what} in {root / 'limet' / 'changes'}"
    folder = lists[0].parent
    target = folder / OUTPUT_NAME
    if target.exists() and not force:
        return EXIT_FAILED, f"{target} already exists: use --force to overwrite it"
    atomic_write_text(target, build(folder, language or _read_language()))
    return 0, f"Written {target}"


def main(argv: list[str], cwd: Path | None = None) -> int:
    parser = argparse.ArgumentParser(prog="limet.py pr", description="Write PR_DESCRIPTION.md for a cycle (offline).")
    parser.add_argument("--cycle", help="cycle folder name (default: the most recently modified)")
    parser.add_argument("--lang", choices=sorted(LABELS), help="language (default: general.language)")
    parser.add_argument("--force", action="store_true", help="overwrite an existing PR_DESCRIPTION.md")
    try:
        args = parser.parse_args(argv)
    except SystemExit as e:
        return EXIT_USAGE if e.code else 0
    root = cycle.find_project_root(Path(cwd or os.getcwd()))
    code, message = write(root, args.cycle, args.lang, args.force)
    print(message, file=sys.stderr if code else sys.stdout)
    return code
