# Installation

## Prerequisites {#prerequisiti}

- [GitHub Copilot CLI](https://github.com/github/copilot-cli), with a GitHub Copilot subscription.
- Git.
- [uv](https://docs.astral.sh/uv/). uv manages Python 3.12: you do not need a system Python.
- Windows (x86_64) or Linux (x86_64 or aarch64). macOS is not supported.
- On Linux only, and only if Ollama is not installed yet: `zstd` (Ubuntu/Debian: `sudo apt-get install zstd`). The Ollama installer also asks for the sudo password.

## Path A: git marketplace (recommended) {#percorso-a}

```text
copilot plugin marketplace add marco-scibetta/LIMET2-Copilot
copilot plugin install limet2-copilot@limet2-marketplace
```

## Path B: local clone {#percorso-b}

```text
git clone https://github.com/marco-scibetta/LIMET2-Copilot.git LIMET2-Copilot
copilot plugin marketplace add <clone folder>
copilot plugin install limet2-copilot@limet2-marketplace
```

To update: `git pull`, then `/restart` in Copilot CLI.

## Checking the installation {#verifica}

Open Copilot CLI in the project and check, in order:

| Command | Expected result |
| --- | --- |
| `copilot plugin list` (from a terminal) | `limet2-copilot` is listed, enabled, with the version you installed |
| `/env` | the plugin is among the loaded ones |
| `/skills list` | the `limet2-copilot:...` skills (for example `limet-new`) |
| `/agent` | the plugin's agents |
| `/mcp` | the `cerebro` and `db` servers (and `graphify` if you installed it) |

If something is missing, run `/restart` and try again; then look at the [Diagnostics](risoluzione-problemi.md#diagnostica).

## Setup {#setup}

After installing the plugin, prepare the environment once. uv downloads Python 3.12 if it is missing and uses it to run the setup, which:

1. checks uv, git and that the needed ports are free;
2. creates the data folder `~/.limet2-copilot` with its log;
3. creates a private Python environment with the plugin libraries, Graphify included, in the exact versions of the lock file;
4. downloads Qdrant from the official release, verifies its SHA-256 and starts it only on `127.0.0.1` (port 6433 by default), without telemetry;
5. checks Ollama (0.11.10 or later), downloads the `embeddinggemma` model if missing (about 600 MB) and tries an embedding. If Ollama is not installed it installs it only after your confirmation;
6. writes `config.yaml` and `projects.json` if they do not exist;
7. ends with a summary: the outcome of each step and, if needed, cause and remedy, plus the full environment check (doctor).

::: tabs
=== Windows
```powershell
uv run --no-project --no-config --managed-python --python 3.12 "$HOME\.copilot\installed-plugins\limet2-marketplace\limet2-copilot\scripts\setup.py"
```
=== Linux
```bash
uv run --no-project --no-config --managed-python --python 3.12 ~/.copilot/installed-plugins/limet2-marketplace/limet2-copilot/scripts/setup.py
```
=== macOS
macOS is not supported.
:::

If you installed from a local clone (path B), the script is in `<clone folder>/plugins/limet2-copilot/scripts/setup.py`.

::: note
The first run takes a few minutes and about 1.3 GB of disk (Python, libraries, Qdrant, model). If the setup also installs Ollama, add its size: on Linux about 2.6 GB.
:::

## Setup options {#opzioni-setup}

Add them at the end of the command.

| Option | What it does |
| --- | --- |
| `--check` | Shows what it would do, without changing anything. |
| `--sync` | Realigns the environment after a plugin update. Qdrant is updated with a snapshot and rolls back if the update fails. |
| `--repair` | Recreates the Python environment and reinstalls a damaged Qdrant binary. |
| `--uninstall` | Stops Qdrant and removes the Python environment and the Qdrant binaries. Data and configuration stay. |
| `--uninstall --purge` | Also deletes the data folder, after a double confirmation. |
| `--yes` | Asks no confirmations. It never applies to the Ollama installation or to `--purge`. |
| `--qdrant-port N` | Uses port `N` for Qdrant. |

Exit codes: `0` all steps OK; `1` at least one step failed; `2` invalid options or environment; `3` another setup is already running.

## MCP servers {#server-mcp}

The plugin declares three MCP servers, which Copilot CLI starts by itself with the environment created by the setup. Inside Copilot CLI, `/mcp` shows their state.

| Server | What it does |
| --- | --- |
| `cerebro` | Searches the indexed documents of the project and of linked projects. It starts the plugin's Qdrant if it is stopped. |
| `db` | Runs a `SELECT` on the project's PostgreSQL, read-only, only if `db.enabled` is on. |
| `graphify` | Exposes the project's knowledge graph, if one exists. |

::: warning
For every connected database use a role that can only read. The plugin checks stop `INSERT`, `UPDATE` and `DELETE`, but PostgreSQL has functions with side effects (for example `dblink`) that they do not cover. Do not give the role `SUPERUSER`, nor `pg_write_server_files` or `pg_execute_server_program`. The password is a secret: it never appears in answers or logs.
:::

## Update {#aggiornamento}

1. `git pull` (path B) or update the marketplace (path A), then `/restart` in Copilot CLI.
2. Run the setup with `--sync`.

## Pinned version {#versione-fissata}

To stay on a specific version, add the marketplace with the tag (`#vX.Y.Z`):

```text
copilot plugin marketplace add marco-scibetta/LIMET2-Copilot#v0.3.0
copilot plugin install limet2-copilot@limet2-marketplace
```

With a pinned version `copilot plugin update` does not change it. To move to another version remove the marketplace and add it again with the new tag:

```text
copilot plugin uninstall limet2-copilot@limet2-marketplace
copilot plugin marketplace remove limet2-marketplace
copilot plugin marketplace add marco-scibetta/LIMET2-Copilot#v0.3.1
copilot plugin install limet2-copilot@limet2-marketplace
```

Then `/restart` and run the setup with `--sync`. The configuration, the secrets and the project registry in the data folder are not touched.
## Coexistence with LIMET2 (previous version) {#coesistenza}

Copilot also reads the project files of the previous version of LIMET2 (settings, `.mcp.json`, instruction files). If both plugins are active in the same project:

- instructions and hooks may be applied twice; the change log does not duplicate rows though: the same file with the same task stays a single row;
- MCP servers with the same name (`cerebro`, `db`, `graphify`) overlap: the plugin's one wins;
- Qdrant uses different ports (6433 for this plugin, 6333 for the previous version).

The [Diagnostics](risoluzione-problemi.md#check-coexistence) warn when they find the previous version in the project. If you work with Copilot, disable it in that project: the check changes nothing.

## Uninstall {#disinstallazione}

1. Run the setup with `--uninstall` (add `--purge` to also delete the data).
2. `copilot plugin uninstall limet2-copilot@limet2-marketplace`.

The setup only removes what lives in its own data folder. These stay, because other programs may need them:

| What | How to remove it |
| --- | --- |
| The `embeddinggemma` model (about 600 MB) | `ollama rm embeddinggemma` |
| Ollama | Like any other program. On Linux follow the [official guide](https://docs.ollama.com/linux#uninstall). |
| The Python 3.12 downloaded by uv (about 100 MB) | `uv python uninstall 3.12` |
| The uv cache (about 500 MB) | `uv cache clean` (applies to all projects) |
