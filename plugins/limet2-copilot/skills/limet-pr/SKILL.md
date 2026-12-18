---
name: limet-pr
description: Write the pull request description of the active LIMET cycle. Use when the user asks for the PR description.
disable-model-invocation: true
---

Prepare the pull request description. Documents are written in the language configured for the project (R9).

Run commands only in the form `uv run --no-project --quiet --python 3.12 "<plugin>/scripts/limet.py" <command>`, where `<plugin>` is the plugin root given in the session context. Never use a path relative to the current folder, and never change directory: the command runs in the user's project folder.

1. Run `pr`: it writes `PR_DESCRIPTION.md` in the active cycle from the proposal, the plan, `TASK_LIST.md` and `TEST_EXECUTION.md`. It never overwrites an existing file; use `--force` only if the user asks for it.
2. Show the user the sections that are marked "non presente" so they can be completed.
3. Do not commit, push or open the pull request: give the user the commands.
