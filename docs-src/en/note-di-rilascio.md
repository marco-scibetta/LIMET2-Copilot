# Release notes

## 1.0.0 {#v1-0-0}

- First stable plugin release: the LIMET cycle, dashboard, CEREBRO/Graphify/DB MCP servers, hooks and guardrails.
- Complete Italian and English guides/manual, plus an isolated Playground with six PG exercises.
- Packaging, install/update/uninstall, VS Code integration and Windows/Ubuntu CI verified.
- Cycle document formats and configuration are now stable for the 1.x line; GitHub/GitLab writes remain opt-in and confirmed.

## 0.3.0 {#v0-3-0}

- Local dashboard with Home, New, Search, Artifacts, Integrations, Operations and Settings (see [Dashboard](dashboard.md#navigazione)).
- Background jobs for Init, Re-index, Graphify and model download, with log and cancellation.
- Optional integration with GitHub and GitLab, with a preview of writes (see [Remote repositories](repository-remoti.md#configurazione)).
- These HTML guides, in Italian and English, linked from the dashboard.

## 0.2.0 {#v0-2-0}

The LIMET workflow: command line (`status`, `run-tests`, `pr`, `doctor`), instruction block with rules R1…R9, three agents and twelve skills. See [Workflow](workflow.md#ciclo) and [Command reference](riferimento-comandi.md#skill).

## 0.1.0 {#v0-1-0}

The foundation: installation and setup (private Python, Qdrant, Ollama), the `cerebro`, `db` and `graphify` MCP servers, and hooks. See [Installation](installazione.md#setup).

::: note
0.x versions remain historical pre-releases. From 1.0.0 onward, the cycle, document formats and configuration follow the stable 1.x compatibility line. The full list is in the repository's `CHANGELOG.md` file.
:::
