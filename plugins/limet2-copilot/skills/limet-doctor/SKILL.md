---
name: limet-doctor
description: Diagnose the LIMET installation and the project configuration. Use when something does not work or the user asks for a health check.
---

Run the diagnosis. Documents are written in the language configured for the project (R9).

Run commands only in the form `uv run --no-project --quiet --python 3.12 "<plugin>/scripts/limet.py" <command>`, where `<plugin>` is the plugin root given in the session context. Never use a path relative to the current folder, and never change directory: the command runs in the user's project folder.

1. Run `doctor` and read every check: environment, services, registry, instruction block, rules.
2. Group the result in passed, warnings and errors. For each error give the cause and the exact command that repairs it.
3. Fix nothing on your own: repairs that change the installation (`setup.py --repair`) are proposed to the user and run only after approval.
