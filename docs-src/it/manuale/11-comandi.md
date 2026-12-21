# Riferimento rapido dei comandi

## Entry point {#cap-11-entry}

```text
uv run --no-project --quiet --python 3.12 "<plugin>/scripts/limet.py" <comando>
```

La forma evita percorsi relativi alla cwd e usa la root del plugin installato.

## CLI LIMET {#cap-11-limet}

| Comando | Uso |
| --- | --- |
| `run-tests <command>` | esegue il comando con log compatto; FAIL conserva l'output |
| `status` | mostra ciclo, task, prossimo passo |
| `pr` | prepara PR_DESCRIPTION senza rete |
| `instructions --project <slug> --target copilot|agents` | rigenera il blocco istruzioni |
| `doctor` | controlli read-only |
| `init` | registra progetto |
| `reindex --project <slug> --mode incremental|force|clean` | indicizza |
| `graphify --project <slug>` | aggiorna il grafo |
| `ollama-pull` | richiede download del modello |
| `dashboard` / `dashboard --stop` | avvia o ferma la dashboard |
| `vcs <operazione>` / `vcs apply --yes <id>` | preview/apply VCS |
| `playground init|reset|remove` | lifecycle del Playground |

## CEREBRO CLI {#cap-11-cerebro}

```text
uv run --no-project --quiet --python 3.12 "<plugin>/scripts/cerebro.py" search pg_shop "ritorno" --limit 5
uv run --no-project --quiet --python 3.12 "<plugin>/scripts/cerebro.py" count pg_shop --json
uv run --no-project --quiet --python 3.12 "<plugin>/scripts/cerebro.py" sources pg_shop --json
```

## Skill e agenti {#cap-11-skill}

Le skill principali sono:

- `limet-new`, `limet-task`, `limet-test`, `limet-bug`;
- `limet-archive`, `limet-analyze`, `limet-cerebro`;
- `limet-doctor`, `limet-status`, `limet-pr`;
- `limet-setup`, `limet-dashboard`.

Gli agenti writer, gate e analyzer sono invocati dalle skill o da una richiesta
esplicita; il gate è read-only.

## Comandi Playground {#cap-11-playground}

```powershell
uv run --no-project --quiet --python 3.12 "$HOME\.copilot\installed-plugins\limet2-marketplace\limet2-copilot\scripts\limet.py" playground init
& "$HOME\.limet2-copilot-playground\start-playground.ps1"
```

```bash
uv run --no-project --quiet --python 3.12 "$HOME/.copilot/installed-plugins/limet2-marketplace/limet2-copilot/scripts/limet.py" playground init
"$HOME/.limet2-copilot-playground/start-playground.sh"
```

La [guida Riferimento comandi](../riferimento-comandi.md#cli) resta il riferimento
esteso; questo capitolo è il richiamo operativo.
