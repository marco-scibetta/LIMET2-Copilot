# Dashboard

## Startup and session {#cap-03-avvio}

Start the dashboard from the skill:

```text
/limet2-copilot:limet-dashboard
```

The dashboard listens only on loopback and uses a session token. The command prints
the full URL; do not start a second, different server.

The [Dashboard guide](../dashboard.md#navigazione) contains every view and
contextual screenshot.

## Home, New, Search, and Artifacts {#cap-03-home}

- **Home** shows the active project, services, and next step.
- **New** registers a root and docs folders, then prepares the Init job.
- **Search** queries the knowledge base and shows the result, project, and source.
- **Artifacts** browses the LIMET cycle, documents, and sessions without leaving the project.

## Integrations and operations {#cap-03-integrazioni}

Integrations controls Qdrant, Ollama, Graphify, the database, Copilot, MCP, and remote
repositories. State-changing operations use observable jobs and logs; an active job
is not cancelled because of a hidden error.

For Re-index and Analyze, the dashboard requires confirmation when the estimated cost
exceeds the configured threshold.

## Settings {#cap-03-impostazioni}

The page exposes CFG-01…CFG-08 with source, validation, diff preview,
and backup. Secrets remain write-only: the dashboard returns only the
“set” status.

In the Playground, the Qdrant and dashboard keys in the manifest are read-only to
prevent redirection to the main instance.

## Diagnostics {#cap-03-doctor}

The doctor verifies at least:

- `uv`, the data folder, venv, and config;
- Qdrant and Ollama;
- Graphify and the Copilot plugin;
- project, DB, and VCS when enabled;
- CEREBRO search and target instructions;
- coexistence, ignored external installations, and `.env` files.

Each check reports its status, cause, remedy, and sometimes a copyable command. See the
[Troubleshooting guide](../risoluzione-problemi.md#diagnostica).

## Security {#cap-03-sicurezza}

A request without a token receives 401; a `Host` other than loopback receives 400.
File paths are confined, and the dashboard does not use permissive CORS.

::: tip
If the SPA remains visible but shows “Dashboard unreachable”, first check
the loopback process: the browser can retain the page even after
the backend stops.
:::
