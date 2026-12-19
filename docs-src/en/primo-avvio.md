# First run

## Verify the installation {#verifica}

```text
copilot plugin list
```

The `limet2-copilot` plugin must appear as enabled. Then, in a Copilot CLI session, run `/limet2-copilot:limet-doctor`: it checks the environment and for each problem gives cause, remedy and command. The most frequent causes are in [Troubleshooting](risoluzione-problemi.md#diagnostica).

## Open the dashboard {#dashboard}

In a Copilot CLI session run `/limet2-copilot:limet-dashboard`. The browser opens on the local page (port 8787 by default, `general.dashboard.port`). The dashboard only answers on `127.0.0.1` and `localhost`. To stop it use the power icon in the top bar; to reopen it, run the same command again.

## Register a project {#registrare-progetto}

From the dashboard: **New** › **New project**. Five steps: name, root folder, document folders, options, summary. The details are in [Project init](project-init.md#da-dashboard).

## First Re-index {#primo-reindex}

The knowledge base is filled by the Re-index: **Operations** › **Re-index** › **Incremental**. It is a job: you can follow its log and cancel it. If the operation is long, the dashboard asks for confirmation and shows an estimate.

::: tip
On a CPU without a GPU, indexing runs at about 0.8 chunks per second. A file of 2,000 chunks takes about 44 minutes. The Incremental mode only re-reads new or changed documents.
:::

## First commands {#primi-comandi}

From Home, write what you want to do, choose action and destination and press **Prepare**: the command to paste into Copilot CLI appears. Example for a new change:

```text
/limet2-copilot:limet-new add CSV export
```

From here continue with the [Workflow](workflow.md#ciclo).
