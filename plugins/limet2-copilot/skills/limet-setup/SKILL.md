---
name: limet-setup
description: Check, repair or remove the LIMET installation. Use when the user asks to set up, repair or uninstall the plugin environment.
disable-model-invocation: true
---

Manage the installation. Documents are written in the language configured for the project (R9).

Run commands only in the form `uv run --no-project --no-config --managed-python --python 3.12 "<plugin>/scripts/setup.py" <option>`, where `<plugin>` is the plugin root given in the session context. Never use a path relative to the current folder, and never change directory: the command runs in the user's project folder.

1. Start with `--check`: it changes nothing. Report what is missing.
2. `--sync` and `--repair` change the installation: show the command and run it only after the user approves it.
3. `--uninstall` removes the installation; `--purge` also deletes user data. Run them only on an explicit request, after the user confirms the exact command.
4. When setup ends, run `/limet2-copilot:limet-doctor` to verify the result.
