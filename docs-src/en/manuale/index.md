# User Manual

This manual describes the LIMET2-Copilot plugin in the version built from the
repository. For visual details in the guides, use the internal links instead of
duplicating procedures and tables.

## How to use the manual {#indice-uso}

1. Start with [Concepts](01-concetti.md#cap-01-glossario) if you have never used the LIMET cycle.
2. Follow [Installation](02-installazione.md#cap-02-installazione) and verify it with `limet-doctor`.
3. Consult [Dashboard](03-dashboard.md#cap-03-home) for configuration and jobs.
4. Use [LIMET cycle](04-ciclo-limet.md#cap-04-flusso) and [CEREBRO/Graphify](05-cerebro-graphify.md#cap-05-cerebro) during your work.
5. Open [Scenarios](scenari.md#scenari-matrice) for normal, error, recovery, and cross-cutting cases.
6. Use the [Playground](playground.md#cap-pg-introduzione) to practice without touching the main environment.

## Quick path for a change {#indice-workflow}

1. Open [`limet-new`](04-ciclo-limet.md#cap-04-flusso) and approve the plan.
2. Run one task at a time with [`limet-task`](04-ciclo-limet.md#cap-04-flusso).
3. Ask [`limet-test`](04-ciclo-limet.md#cap-04-test) for the verification command; run it yourself and return the output.
4. Request the gate; a task is `done` only with `VERDICT: pass`.
5. Close with [`limet-archive`](04-ciclo-limet.md#cap-04-flusso) and perform Re-index and Graphify yourself.

The [Workflow guide](../workflow.md#ciclo) shows the complete picture; this Manual adds the steps, documents, stop points, and outcomes to record.

## Chapters {#indice-capitoli}

- [Concepts and glossary](01-concetti.md)
- [Installation and setup](02-installazione.md)
- [Dashboard](03-dashboard.md)
- [LIMET cycle](04-ciclo-limet.md)
- [CEREBRO and Graphify](05-cerebro-graphify.md)
- [MCP database](06-db-mcp.md)
- [Hooks and guardrails](07-hook-guardrail.md)
- [Remote repositories](08-repository-remoti.md)
- [Using Visual Studio Code](09-vscode.md)
- [Troubleshooting](10-risoluzione-problemi.md)
- [Command quick reference](11-comandi.md)
- [Scenario catalog](scenari.md)
- [Playground](playground.md)

## Rules to remember {#indice-regole}

- Re-index is a user operation.
- Persistent commands require the approval defined by the skills.
- The Playground does not use the collections, Qdrant, or main data folder.
- Commands shown by the dashboard must be copied or run in the correct context.
- GitHub/GitLab features are opt-in and disabled by default.

::: warning
This manual does not replace the contextual guides. When a page contains a
“Guide” link, that destination is the detailed reference for
settings, installation, or diagnostics.
:::
