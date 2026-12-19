---
name: limet-archive
description: Archive a finished LIMET cycle after checking that every task is done and its tests are recorded. Use when the work of the active cycle is complete.
---

Close a cycle. Documents are written in the language configured for the project (R9).

The template is bundled in `<plugin>/skills/limet-archive/templates/<language>/ARCHIVE_ENTRY_TEMPLATE.md` (`it` or `en`, the project language). Keep its headings and fields.

Run commands only in the form `uv run --no-project --quiet --python 3.12 "<plugin>/scripts/limet.py" <command>`, where `<plugin>` is the plugin root given in the session context. Never use a path relative to the current folder, and never change directory: the command runs in the user's project folder.

1. Run `status` and check the active cycle: every task of `TASK_LIST.md` is `done` with its date and time, and the last `Test outcome` in `TEST_EXECUTION.md` is `OK`.
2. If any task is not `done` or no passing test outcome is recorded, stop. List what is missing and do not move anything.
3. Write `ARCHIVE_ENTRY.md` from `ARCHIVE_ENTRY_TEMPLATE.md`: summary, linked documents, key decisions, final verification outcome, known residual problems.
4. Propose to the user the exact command that moves `limet/changes/<cycle>/` to `limet/archive/<cycle>/` (same folder name) and run it only after the user approves it. Never commit, push or delete anything else.
5. Remind the user that the re-index is theirs, never the agent's: Dashboard → Operazioni → Re-index. The archived cycle becomes searchable after it.

Optional remote step, only when `vcs.enabled` is on for the project (otherwise run no `vcs` command at all): after archiving, you may offer `vcs issue-comment <n>` to post the closing summary on the linked issue. It only saves a preview; run `vcs apply --yes <id>` only after the user approves. Never close the issue (R8).
