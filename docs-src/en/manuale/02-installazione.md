# Installation and setup

## Supported method {#cap-02-installazione}

The plugin is installed from the repository's Git marketplace. The complete procedure,
including verification and updates, remains in the
[Installation guide](../installazione.md#percorso-a).

For manual installation and setup, use the same root as the installed copy:

```text
uv run --no-project --no-config --managed-python --python 3.12 "<plugin>/scripts/setup.py"
```

The root is supplied by the session or by the installed path; do not derive it from
the project's current directory.

## Prerequisites {#cap-02-prerequisiti}

- Windows or Ubuntu supported for cycle 0009;
- authenticated GitHub Copilot CLI;
- Git and `uv`;
- Ollama only when using embeddings and search;
- access to the configured marketplace.

macOS is outside the supported/tested scope of this cycle.

## Setup and repeatability {#cap-02-setup}

Setup creates the Python 3.12 venv, verifies Graphify, installs native Qdrant, and
writes the initial configuration. It is repeatable: a second run without changes
must finish without installing or rewriting everything.

Modes:

| Mode | Effect |
| --- | --- |
| default | completes the missing steps |
| `--check` | read-only |
| `--sync` | realigns the environment |
| `--repair` | recreates invalid components |
| `--uninstall` | keeps data and removes installed components |
| `--uninstall --purge` | asks for double confirmation, then also removes the home |

Downloading the Ollama model requires separate consent in the Playground.

## Updating and status {#cap-02-aggiornamento}

`copilot plugin update` updates the plugin copy; state remains in
`LIMET2_HOME`. Before updating, save the versioning if required by your
process, then use `/limet2-copilot:limet-doctor` to verify the venv, Qdrant, and
configuration.

Do not copy the old `LIMET2_HOME` into the plugin folder, and do not place state
inside the installed repository.

## Verification {#cap-02-verifica}

1. Run the doctor.
2. Open the dashboard.
3. Check the plugin and Copilot CLI versions.
4. Verify Qdrant, Ollama, and the venv.
5. Register a project with at least one docs folder.

::: danger
The `--purge` command is destructive. Use it only with explicit confirmation and after
verifying `LIMET2_HOME`.
:::
