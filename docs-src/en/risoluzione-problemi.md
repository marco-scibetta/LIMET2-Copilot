# Troubleshooting

## Diagnostics {#diagnostica}

**Operations** › **Diagnostics** (or `/limet2-copilot:limet-doctor`) runs the checks below. For each one it gives outcome, cause, remedy and a command to copy; **Repeat** reruns the check.

### Data folder {#check-data-folder}
The data folder `~/.limet2-copilot` is missing or not writable. Run the setup (see [Installation](installazione.md#setup)) and check the folder permissions.

### Python environment {#check-python-environment}
The private Python environment is missing or damaged. Remedy: setup with `--repair`.

### Configuration {#check-configuration}
`config.yaml` has an invalid value. Fix it in [Settings](impostazioni.md#generale); a previous backup can be restored from the Export, import, backup tab.

### Project {#check-project}
No active or registered project. Register one (see [Project init](project-init.md#da-dashboard)).

### Remote repository {#check-remote-repository}
The repository integration does not answer or the token is invalid. See [Remote repositories](repository-remoti.md#configurazione) and use **Test the connection**.

### CEREBRO search {#check-cerebro-search}
The search returns no results: Qdrant or Ollama stopped, or the collection is empty. Check [Integrations](dashboard.md#integrazioni) and run a Re-index.

### Agent instructions {#check-agent-instructions}
The instruction block in the project is missing or old. Regenerate it with the `instructions` command (see [Project init](project-init.md#istruzioni)).

### Foreign Graphify {#check-foreign-graphify}
The project's graph was created by another tool. The plugin does not overwrite it: regenerate it from the Integrations view if you want to use its own.

### Foreign Qdrant {#check-foreign-qdrant}
The Qdrant port is taken by another program. It is not touched: change [`infra.qdrant.port`](impostazioni.md#infra-qdrant-port) or use your own Qdrant with [`infra.qdrant.managed`](impostazioni.md#infra-qdrant-managed) set to `false`.

### Database {#check-database}
The database connection fails. Check [host, port and user](impostazioni.md#database) and that the role is read-only.

### Foreign installations {#check-foreign-installations}
Other installations of the same plugin exist and may confuse the tools. Remove the one you do not use.

### Coexistence {#check-coexistence}
LIMET2 (previous version) is also active in the project: the plugin enabled in the project settings of the previous version, MCP servers with the same names (`cerebro`, `db`, `graphify`) in `.mcp.json`, or its instruction block in the instruction files of the previous version. Copilot reads those files and might apply the rules of both plugins. Disable LIMET2 (previous version) in this project; the check changes nothing.

### File .env {#check-file-env}
A `.env` file contains values that take precedence over the configuration. Check it and remove what is not needed.

## Frequent problems {#frequenti}

### The setup stops {#setup-fermo}
Reread the summary: every failed step reports cause and remedy. After fixing it, run the same command again: steps already done are skipped. With exit code `3` another setup is already running.

### The dashboard does not open {#dashboard-non-si-apre}
Check that the port ([`general.dashboard.port`](impostazioni.md#general-dashboard-port)) is free and run `limet-dashboard` again. With hosts other than `127.0.0.1` and `localhost` the dashboard answers with an error.

### The Re-index is very slow {#reindex-lento}
It is normal on a CPU without a GPU (about 0.8 chunks per second). Use the Incremental mode and let the job work.

### The guides do not open {#guide}
If `/guide/...` answers "Guida non trovata", the guide is not included in the installation: update the plugin and run the setup with `--sync`.
