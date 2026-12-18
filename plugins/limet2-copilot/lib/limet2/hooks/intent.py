"""``userPromptSubmitted``: intent hint and verification reminder (HK-08; RF-09, RF-12). At most 2 KB."""

from __future__ import annotations

import os
import re
from pathlib import Path

from limet2 import cycle, hookio
from limet2.hooks import changelog

MAX_BYTES = 2 * 1024
SKILL_PREFIX = "/limet2-copilot:"

_I = re.IGNORECASE
_SKILL_NAME = re.compile(r"limet[-:_]?(bug|new|analy\w*)", _I)
_ANALYZE = re.compile(
    r"\bonboarding\b|\b(analizza|analizzare|documenta|documentare|mappa|analy[sz]e|document)\b.{0,30}"
    r"\b(progetto|codebase|repo|repository|architettura|project|architecture)\b",
    _I,
)
_BUG = re.compile(
    r"\b(bug|non funziona|non va|errore|crash|difetto|correggi|correggere|fixa|sistemare|fix|broken|"
    r"doesn'?t work|not working|error)\b",
    _I,
)
_FEATURE = re.compile(
    r"\b(aggiung\w*|nuova (feature|funzionalit\w*|pagina|sezione)|implementa\w*|sviluppa\w*|"
    r"crea (una|un)|feature|add|implement)\b",
    _I,
)


def detect(prompt: str, feature_allowed: bool = True) -> str | None:
    """``feature``, ``analyze``, ``bug`` or None. A bug is judged before a feature (OPT-20)."""
    cleaned = _SKILL_NAME.sub(" ", prompt)
    if _ANALYZE.search(cleaned):
        return "analyze"
    if _BUG.search(cleaned):
        return "bug"
    if feature_allowed and _FEATURE.search(cleaned):
        return "feature"
    return None


HINTS = {
    "feature": ("intento di nuova feature rilevato. Avvia il flusso spec-driven", "limet-new"),
    "analyze": ("intento di analisi del progetto rilevato. Esegui", "limet-analyze"),
    "bug": ("intento di bug rilevato. Avvia il flusso spec-driven", "limet-bug"),
}


def on_user_prompt(inp: hookio.HookInput, home: Path) -> dict | None:
    prompt = inp.data.get("prompt")
    prompt = prompt if isinstance(prompt, str) else ""
    root = changelog.project_root(inp.cwd or os.environ.get(changelog.PROJECT_DIR_VAR, ""))
    tasks: list[cycle.Task] = []
    if root is not None:
        task_list = cycle.find_active_task_list(root)
        text = cycle.read_text(task_list) if task_list else None
        tasks = cycle.parse_tasks(text) if text else []
    parts: list[str] = []
    if prompt and hookio.flag(home, "hooks.intent"):
        # A feature hint adds nothing while a cycle still has open tasks.
        intent = detect(prompt, feature_allowed=not cycle.open_tasks(tasks))
        if intent:
            message, skill = HINTS[intent]
            parts.append(f"{message}: {SKILL_PREFIX}{skill}")
    current = cycle.in_progress_task(tasks)
    if current and hookio.flag(home, "hooks.reminder"):
        parts.append(
            f"il task {current.id} è in corso: non marcarlo `done` senza verifica (test eseguiti con esito riportato)"
        )
    if not parts:
        return None
    text = "LIMET: " + " | ".join(parts)
    raw = text.encode("utf-8")
    if len(raw) > MAX_BYTES:
        text = raw[:MAX_BYTES].decode("utf-8", errors="ignore")
    return {"additionalContext": text}
