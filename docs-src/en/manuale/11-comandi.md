# Command quick reference

## Entry point {#cap-11-entry}

```text
uv run --no-project --quiet --python 3.12 "<plugin>/scripts/limet.py" <comando>
```

This form avoids paths relative to the cwd and uses the installed plugin root.

## LIMET CLI {#cap-11-limet}

| Command | Use |
| --- | --- |
| `run-tests <command>` | runs the command with compact logs; FAIL retains the output |
| `status` | shows the cycle, tasks, and next step |
| `pr` | prepares PR_DESCRIPTION without a network |
| `instructions --project <slug> --target copilot|agents` | regenerates the instruction block |
| `doctor` | read-only checks |
| `init` | registers a project |
| `reindex --project <slug> --mode incremental|force|clean` | indexes |
| `graphify --project <slug>` | updates the graph |
| `ollama-pull` | requests the model download |
| `dashboard` / `dashboard --stop` | starts or stops the dashboard |
| `vcs <operazione>` / `vcs apply --yes <id>` | VCS preview/apply |
| `playground init|reset|remove` | Playground lifecycle |

## CEREBRO CLI {#cap-11-cerebro}

```text
uv run --no-project --quiet --python 3.12 "<plugin>/scripts/cerebro.py" search pg_shop "ritorno" --limit 5
uv run --no-project --quiet --python 3.12 "<plugin>/scripts/cerebro.py" count pg_shop --json
uv run --no-project --quiet --python 3.12 "<plugin>/scripts/cerebro.py" sources pg_shop --json
```

## Skills and agents {#cap-11-skill}

The main skills are:

- `limet-new`, `limet-task`, `limet-test`, `limet-bug`;
- `limet-archive`, `limet-analyze`, `limet-cerebro`;
- `limet-doctor`, `limet-status`, `limet-pr`;
- `limet-setup`, `limet-dashboard`.

Writer, gate, and analyzer agents are invoked by skills or by an explicit
request; the gate is read-only.

## Playground commands {#cap-11-playground}

```powershell
uv run --no-project --quiet --python 3.12 "$HOME\.copilot\installed-plugins\limet2-marketplace\limet2-copilot\scripts\limet.py" playground init
& "$HOME\.limet2-copilot-playground\start-playground.ps1"
```

```bash
uv run --no-project --quiet --python 3.12 "$HOME/.copilot/installed-plugins/limet2-marketplace/limet2-copilot/scripts/limet.py" playground init
"$HOME/.limet2-copilot-playground/start-playground.sh"
```

The [Command reference guide](../riferimento-comandi.md#cli) remains the
extended reference; this chapter is the operational summary.
