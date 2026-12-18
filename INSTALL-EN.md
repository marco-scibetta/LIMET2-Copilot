# Installation

> Italiano: [INSTALL.md](INSTALL.md)

This is the essential guide. A complete guide, with fully tested update and removal steps, will come in a later stage.

## Prerequisites

- [GitHub Copilot CLI](https://github.com/github/copilot-cli), with a GitHub Copilot subscription.
- Git.
- [uv](https://docs.astral.sh/uv/). uv also takes care of Python 3.12: you do not need a system Python.
- Windows (x86_64) or Linux (x86_64 or aarch64). macOS is not supported.
- Linux only, and only if Ollama is not installed yet: `zstd`, which Ollama's official installer needs (Ubuntu/Debian: `sudo apt-get install zstd`). The installer also asks for your sudo password.

If you want to work on the plugin itself, not just use it, read [CONTRIBUTING.md](CONTRIBUTING.md) (in Italian): it explains how to prepare the development environment and why `UV_PROJECT_ENVIRONMENT` must be an absolute path.

## Option A: from the Git marketplace (recommended)

```text
copilot plugin marketplace add marco-scibetta/LIMET2-Copilot
copilot plugin install limet2-copilot@limet2-marketplace
```

## Option B: from a local clone

```text
git clone https://github.com/marco-scibetta/LIMET2-Copilot.git LIMET2-Copilot
copilot plugin marketplace add <path to the clone>
copilot plugin install limet2-copilot@limet2-marketplace
```

To update: `git pull`, then `/restart` in Copilot CLI.

## Setup

After installing the plugin, prepare the environment once with the command below. uv downloads Python 3.12 if it is missing and uses it to run the setup, which:

1. checks the prerequisites (uv and git) and that the ports it needs are free;
2. creates the data folder `~/.limet2-copilot`, with its log;
3. creates a private Python environment and installs the plugin's libraries in it, Graphify included, at the exact versions of the lock file; then checks the Graphify version;
4. downloads Qdrant from its official release, verifies its SHA-256 fingerprint and starts it on `127.0.0.1` only (port 6433 by default), without telemetry;
5. checks Ollama (version 0.11.10 or later), downloads the `embeddinggemma` model if it is missing (about 600 MB) and tries an embedding. If Ollama is not installed, it installs it only after you confirm;
6. writes `config.yaml` and `projects.json` if they do not exist yet;
7. ends with a summary: the outcome of every step and, if something went wrong, the cause and the fix.

Windows (PowerShell):

```powershell
uv run --no-project --no-config --managed-python --python 3.12 "$HOME\.copilot\installed-plugins\limet2-marketplace\limet2-copilot\scripts\setup.py"
```

Linux:

```bash
uv run --no-project --no-config --managed-python --python 3.12 ~/.copilot/installed-plugins/limet2-marketplace/limet2-copilot/scripts/setup.py
```

If you installed from a local clone (option B), the script is in `<path to the clone>/plugins/limet2-copilot/scripts/setup.py`.

The first run takes a few minutes and about 1.3 GB of disk: Python, libraries, Qdrant and the `embeddinggemma` model. If the setup also installs Ollama, add its size: about 2.6 GB on Linux. These figures come from a test on Ubuntu 24.04.

The setup messages are in Italian for now.

### Options

Add them at the end of the command.

| Option | What it does |
| --- | --- |
| `--check` | Shows what the setup would do, without changing anything. |
| `--sync` | Realigns the environment after a plugin update. Qdrant is updated with a snapshot and restored if the update fails. |
| `--repair` | Recreates the Python environment and reinstalls a damaged Qdrant binary. |
| `--uninstall` | Stops Qdrant and removes the Python environment and the Qdrant binaries. Data and configuration are kept. |
| `--uninstall --purge` | Also deletes the data folder, after a double confirmation. |
| `--yes` | Does not ask for confirmations. It never applies to installing Ollama or to `--purge`: those always ask. |
| `--qdrant-port N` | Uses port `N` for Qdrant. |

Exit codes: `0` every step OK; `1` at least one step failed; `2` invalid options or environment; `3` another setup is already running.

## MCP servers

The plugin declares three MCP servers, which Copilot CLI starts by itself using the environment created by the setup:

| Server | What it does |
| --- | --- |
| `cerebro` | Searches the indexed documents of the current project and of its linked projects (`cerebro_search`, `cerebro_count`, `cerebro_list`). Starts the plugin's Qdrant if it is stopped. |
| `db` | Runs a `SELECT` on the project's PostgreSQL (`db_query`), read-only. Only works for projects with the database enabled (`db.enabled`). |
| `graphify` | Exposes the project's knowledge graph, if there is one. |

If the setup has not been run, the servers exit with a message that tells you to run it. Inside Copilot CLI, `/mcp` shows the state of the servers.

### Indexing documents from the terminal

Until the dashboard exists, documents are indexed with `scripts/cerebro.py`, launched like the setup (same `uv run … --managed-python --python 3.12`, with `cerebro.py` instead of `setup.py`). Subcommands: `projects add|list|remove`, `ingest`, `search`, `count`, `sources`. The command checks Ollama before indexing or searching, and asks for confirmation before `--force`, which recomputes every embedding.

**Timings on CPU.** The plugin does not need a GPU. On a CPU like the reference machine, indexing runs at about 0.8 chunks per second: a 2,000-chunk file takes about 44 minutes. The first search after Ollama has unloaded the model takes a few seconds (target: under 5 s); later ones take about 0.2–0.5 s (p95 under 600 ms). With `--force`, before recomputing every embedding, `ingest` shows the time estimate and asks for confirmation if it is long. A GPU makes everything faster, but it is not required.

### Linked database: use a read-only role

The `db` server opens a read-only transaction, sets a maximum time for each query and stops `INSERT`, `UPDATE` and `DELETE`. But PostgreSQL has functions with side effects (for example `dblink`) that these checks do not cover. The full defence is to link the project with a user that *can only read*. For every linked database, create a role like this, with an administrator account of yours:

```sql
CREATE ROLE limet2_ro LOGIN PASSWORD '<password>';
GRANT CONNECT ON DATABASE <database> TO limet2_ro;
GRANT USAGE ON SCHEMA <schema> TO limet2_ro;
GRANT SELECT ON ALL TABLES IN SCHEMA <schema> TO limet2_ro;
ALTER DEFAULT PRIVILEGES IN SCHEMA <schema> GRANT SELECT ON TABLES TO limet2_ro;
ALTER ROLE limet2_ro SET default_transaction_read_only = on;
```

Do not give the role `SUPERUSER`, the `pg_write_server_files` or `pg_execute_server_program` roles, or `EXECUTE` on functions such as `dblink`. Then use this role as the project's database user and password, never the database owner. The password is a secret: it never appears in responses, messages or logs.

## Hooks (automations)

The plugin registers five hooks (`sessionStart`, `userPromptSubmitted`, `preToolUse`, `postToolUse`, `preCompact`) with bash and PowerShell variants. They need Python 3.12 and `uv` on the PATH: if `uv` is missing the hooks exit silently and never block the session.

- **Guardrail**: denies `git commit`/`git push` and unauthorised commands with persistent effects.
- **Change log**: every created or modified file is recorded in the active cycle's `TASK_LIST.md`.
- **Session context**: at start the agent receives the cycle, task and linked projects; a snapshot survives compaction.
- **Intent**: tells whether the request is analysis, bug or feature (`hooks.intent`).
- **Qdrant**: opening a session starts Qdrant when the plugin manages it and the URL is local.

The switches are `hooks.reminder`, `hooks.intent` and `hooks.changelog` (`config.yaml`, default `true`). Each run writes a line to `logs/hooks.log` under `LIMET2_HOME`.

Measured latency (`tests/bench/test_bench_hooks.py`, Python process including interpreter start, Windows): p95 under 500 ms for `userPromptSubmitted`, `preCompact`, `postToolUse` and `preToolUse`; under 1500 ms for `sessionStart`, which also spawns the detached Qdrant starter. The Copilot CLI shell start (~1.5–3 s) is excluded.

## Check

```text
copilot plugin list
```

The `limet2-copilot` plugin must be listed as enabled.

## Uninstall

Remove the environment with the setup first, then the plugin:

1. run the setup with `--uninstall` (add `--purge` to delete the data too);
2. `copilot plugin uninstall limet2-copilot@limet2-marketplace`.

The setup only removes what is inside its data folder. These stay, because other programs may need them:

| What | How to remove it |
| --- | --- |
| The `embeddinggemma` model (about 600 MB) | `ollama rm embeddinggemma` |
| Ollama | Like any other program. On Linux, follow the [official guide](https://docs.ollama.com/linux#uninstall). |
| The Python 3.12 downloaded by uv (about 100 MB) | `uv python uninstall 3.12` |
| The uv cache (about 500 MB) | `uv cache clean`. It empties the uv cache for every project. |
