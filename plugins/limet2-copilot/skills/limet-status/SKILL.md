---
name: limet-status
description: "Show the state of the active LIMET cycle: tasks, last test outcome and next step. Use when the user asks where the work stands."
---

Report the cycle state. Documents are written in the language configured for the project (R9).

Run commands only in the form `uv run --no-project --quiet --python 3.12 "<plugin>/scripts/limet.py" <command>`, where `<plugin>` is the plugin root given in the session context. Never use a path relative to the current folder, and never change directory: the command runs in the user's project folder.

1. Run `status` (add `--json` when you need to process the result).
2. Report the active cycle, tasks by state, the last `Test outcome` and the next pending task. If no cycle is active, say so and point to `/limet2-copilot:limet-new`.
3. Read-only: change no file.
