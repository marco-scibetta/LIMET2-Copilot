---
name: limet-dashboard
description: Open the LIMET dashboard. Use when the user asks for the dashboard.
disable-model-invocation: true
---

Open the dashboard. Documents are written in the language configured for the project (R9).

Run commands only in the form `uv run --no-project --quiet --python 3.12 "<plugin>/scripts/limet.py" <command>`, where `<plugin>` is the plugin root given in the session context. Never use a path relative to the current folder, and never change directory: the command runs in the user's project folder.

1. Run `uv run --no-project --quiet --python 3.12 "<plugin>/scripts/limet.py" dashboard`. If the command does not exist (the tool answers with an unknown command or a usage error), tell the user exactly: "disponibile dalla 0005".
2. Do not look for the dashboard elsewhere and do not start any other server.
