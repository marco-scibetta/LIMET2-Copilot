---
name: limet-task
description: Implement the next task of the active LIMET cycle, from the brief to the gate. Use when the user wants to work on a task of the active cycle.
---

Work on one task at a time. Documents are written in the language configured for the project (R9).

Run commands only in the form `uv run --no-project --quiet --python 3.12 "<plugin>/scripts/limet.py" <command>`, where `<plugin>` is the plugin root given in the session context. Never use a path relative to the current folder, and never change directory: the command runs in the user's project folder.

1. Read the active cycle with `status` and take the next open task of `TASK_LIST.md` (or the one the user names). If you do not know which task you are on, run `status`, never guess.
2. Present the brief: the task, the requirement it serves, the files you expect to touch and the planned verification.
3. Rule R1, verbatim: Approval: before changing any file, present the brief and wait for an explicit OK.
   Stop after the brief. Do not touch a file until the user answers.
4. Implement only what the brief says. Right after each file you create or change, add its row to the "Registro modifiche" of `TASK_LIST.md` (task, path, type, what changed, why, linked verification), not at the end.
5. Never run builds, tests or persistent commands yourself (R2): give the user the command and wait for the outcome. For tests, use `/limet2-copilot:limet-test`.
6. When the work and its verification are complete, call the agent `limet2-copilot:limet-gate` through the `task` tool with the task id. This replaces `/goal`: a task never becomes `done` without the gate.
7. Only if the gate replies `VERDICT: pass`, set the task to `done` and note the real date and time as `YYYY-MM-DD HH:MM` in the notes. On `VERDICT: fail`, fix the reasons and call the gate again.
8. Report to the user the list of changes: file, what changed, why. Remind them that the re-index is theirs: Dashboard → Operazioni → Re-index.

Optional remote step, only when `vcs.enabled` and `vcs.sync_tasks` are on for the project (otherwise run no `vcs` command at all): after a task is `done`, offer `vcs tasks-sync` to mirror the task list into the linked issue. It only saves a preview; run `vcs apply --yes <id>` only after the user approves.
