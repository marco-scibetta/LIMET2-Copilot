# Dashboard

The dashboard is a local web page that shows the work in progress and the state of the services. It does not start Copilot: it prepares the commands and you paste them.

## Navigation {#navigazione}

The left sidebar (collapsible with the button at the top) leads to the views. In the top bar you find the **active project** selector, the Qdrant, Ollama and running-job indicators, the button that copies the context command, the IT/EN switch, the "?" that opens the guide for the current view and the power icon. **Ctrl+K** opens the quick search for pages, projects and actions.

| View | What it is for |
| --- | --- |
| [Home](#home) | Project state and command box. |
| [New](#nuovo) | Register a project or prepare a new change. |
| [Search](#cerca) | Query the knowledge base. |
| [Artifacts](#artefatti) | Read the documents of the LIMET cycles. |
| [Integrations](#integrazioni) | State and commands of Qdrant, Ollama and Graphify. |
| [Documentation](#documentazione) | These guides. |
| [Operations](#operazioni) | Re-index, analysis, diagnostics, setup, jobs, about. |
| [Settings](impostazioni.md#generale) | All the configuration. |

## Home {#home}

It shows the status tiles: indexed chunks, last Re-index, Qdrant, Ollama, running jobs and active cycle. Each tile degrades on its own: if a service does not answer, the others stay valid. Below is the **Prepare a command** box:

1. write what you want to do (for **Task** write the number, for example `3`);
2. choose the **action** (New feature, Bug, Task, Test, Archive, Analyze, Search) and the **destination** (Copilot CLI or VS Code);
3. press **Prepare** (Enter; Shift+Enter adds a line): the command appears, ready to copy with **Copy**.

::: note
Line breaks in the text are merged into a single command. Without a number, the Task action produces no command.
:::

## New {#nuovo}

- **New project**: five-step procedure (name, root, docs folders, options, summary). See [Project init](project-init.md#da-dashboard).
- **New change**: prepares the `limet-new` command to open a change.

## Search {#cerca}

Write a question or a keyword. The scope can be the **Knowledge base** or the **LIMET artifacts**. You can limit the results (1-20) and include linked projects. On the right is the preview of the chosen result, with its score.

## Artifacts {#artefatti}

It lists the project's cycles with **All / Active / Archived** filters, task progress (for example 24/26) and missing documents. A document opens in a **read-only** viewer; from here you can copy the `limet-task`, `limet-test` and `limet-archive` commands.

## Integrations {#integrazioni}

For Qdrant, Ollama and Graphify it shows the state and the **Start / Stop / Restart** buttons (for the plugin-managed Qdrant), **Download the embedding model** and **Build the code graph**. Long operations start as jobs.

::: tip
If the Qdrant port is taken by another program, the dashboard reports it and does not touch it. An external Qdrant is not controlled.
:::

## Documentation {#documentazione}

Opens these guides, in the interface language. The "?" at the top leads to the guide of the current view, and every Settings field has its own "?". The guides also work when the HTML files are opened from disk.

## Operations {#operazioni}

Six tabs:

| Tab | What it does |
| --- | --- |
| Re-index | **Incremental** mode (only new or changed documents), **Force** (re-reads everything) or **Clean** (empties the collection and rebuilds it). If the operation is long it asks for confirmation. |
| Analyze | Shows whether analysis without confirmation is enabled for the project (`analyze`) and prepares the `limet-analyze` command. The analysis itself is run by Copilot CLI. |
| Diagnostics | List of checks with outcome, cause, remedy and a command to copy, with **Repeat**. See [Troubleshooting](risoluzione-problemi.md#diagnostica). |
| Setup | State of each step of the last setup and the `--check`, `--sync`, `--repair`, `--uninstall` commands to copy. |
| Jobs | Recent jobs with their log; they can be cancelled. |
| About | Version, data folder and plugin folder. |

::: note
You start the Re-index from the dashboard: the agent never does it (rule R3).
:::

## Local dashboard security {#sicurezza-locale}

- It only answers on `127.0.0.1` and `localhost`; other host names get an error.
- Every API call requires a random token generated at each start; there is no CORS.
- Secrets (database password, repository token) are written but never read back.
- The guides under `/guide` are publicly readable but only serve the guide files, never other paths.
