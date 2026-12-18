---
name: limet-cerebro
description: Search, count, ingest and list the project documents indexed in the vector store. Use when the user asks about indexed documents, the index state or a documentation search.
---

Work with the project index. Documents are written in the language configured for the project (R9).

Run commands only in the form `uv run --no-project --quiet --python 3.12 "<plugin>/scripts/cerebro.py" <command>`, where `<plugin>` is the plugin root given in the session context. Never use a path relative to the current folder, and never change directory: the command runs in the user's project folder.

1. To answer a question about the project, use `cerebro_search` with `project=<slug>` (R4) and ground the answer in the results; if it finds nothing, read the document locally from `docs-limet/` or `limet/`.
2. `count` and `sources` show how many chunks and which sources are indexed; `projects list` shows the registered projects.
3. `ingest` re-indexes the documents. It changes the index, so run it only after the user asks for it; `--prune` removes chunks of deleted files and needs `--yes` only after explicit approval.
4. Never touch a collection that is not the one of the current project.
