---
name: limet-dashboard
description: Open the LIMET dashboard. Use when the user asks for the dashboard.
disable-model-invocation: true
---

Open the dashboard. Documents are written in the language configured for the project (R9).

Run commands only in the form `uv run --no-project --quiet --python 3.12 "<plugin>/scripts/limet.py" <command>`, where `<plugin>` is the plugin root given in the session context. Never use a path relative to the current folder, and never change directory: the command runs in the user's project folder.

1. Run `uv run --no-project --quiet --python 3.12 "<plugin>/scripts/limet.py" dashboard`. It starts the dashboard (or reuses the running one), opens the browser when the setting `general.dashboard.open_browser` is on, and prints the URL.
2. Show the printed URL to the user as it is. If the command exits with 2, the plugin environment is missing: show its message, which holds the setup command, and do not install anything. If it exits with 1, show the error, the cause and the remedy it printed.
3. Do not look for the dashboard elsewhere and do not start any other server. To stop it, the user runs the same command with `--stop`.
