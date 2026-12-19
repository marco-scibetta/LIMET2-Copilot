# Settings

All configuration is edited from the **Settings** view of the dashboard (with a diff preview, automatic backup and restore) or by hand in `config.yaml` in the data folder. Environment variables take precedence over the file and the dashboard reports them. Next to each field there is a "?" that leads to the entry below.

::: note
Secrets (`db.password`, `vcs.token`) are written but never read back: they never appear in answers, logs or exports.
:::

## General {#generale}

### `general.display_name` {#general-display-name}
Name shown in the dashboard. Default: the operating system user.

### `general.language` {#general-language}
Language of the interface and of the guides: `it` or `en`.

### `general.command_target` {#general-command-target}
Default destination of the prepared commands: `copilot-cli` or `vscode`.

### `general.shell` {#general-shell}
Shell for copied commands: `auto`, `powershell` or `bash`.

### `general.dashboard.port` {#general-dashboard-port}
Port of the local dashboard. Default 8787, values from 1024 to 65535.

### `general.dashboard.open_browser` {#general-dashboard-open-browser}
If `true` (default) the browser opens when the dashboard starts.

### `general.playground` {#general-playground}
Trial mode. Default `false`.

## Infrastructure {#infrastruttura}

### `infra.qdrant.managed` {#infra-qdrant-managed}
If `true` the plugin manages its own Qdrant; if `false` you use your own and the dashboard does not control it.

### `infra.qdrant.port` {#infra-qdrant-port}
Port of the managed Qdrant. Default 6433.

### `infra.qdrant.autostart` {#infra-qdrant-autostart}
Start the managed Qdrant when needed.

### `infra.qdrant.url` {#infra-qdrant-url}
Address of an external Qdrant, used when `managed` is `false`.

### `infra.ollama.url` {#infra-ollama-url}
Address of Ollama.

### `infra.ollama.model` {#infra-ollama-model}
Embedding model. Default `embeddinggemma`.

::: warning
Changing the model or the prefixes changes the vectors: a **Force** Re-index is required.
:::

### `infra.ollama.dim` {#infra-ollama-dim}
Vector size. Default 768, it must match the model.

### `cerebro.embedding.document_prefix` {#cerebro-embedding-document-prefix}
Prefix added to documents before embedding. If you change it a forced Re-index is required.

### `cerebro.embedding.query_prefix` {#cerebro-embedding-query-prefix}
Prefix added to search questions. If you change it a forced Re-index is required.

### `cerebro.ollama.keep_alive` {#cerebro-ollama-keep-alive}
How long Ollama keeps the model in memory. Default `30m`.

### `cerebro.reindex.confirm_minutes` {#cerebro-reindex-confirm-minutes}
Threshold in minutes above which the Re-index asks for confirmation. Default 10.

## Hooks {#hook}

### `hooks.reminder` {#hooks-reminder}
Switch for the rules reminder at session start and after compaction.

### `hooks.intent` {#hooks-intent}
Switch for the intent routing on every message.

### `hooks.changelog` {#hooks-changelog}
Switch for noting file changes.

Hooks write to `logs/hooks.log` in the data folder.

## Project {#progetto}

### `projects.<slug>.name` {#projects-name}
Project name.

### `projects.<slug>.root` {#projects-root}
Root folder of the project.

### `projects.<slug>.docs` {#projects-docs}
Document folders to index.

### `projects.<slug>.include_changes` {#projects-include-changes}
Also index `limet/changes`.

### `projects.<slug>.include_archive` {#projects-include-archive}
Also index `limet/archive`.

### `projects.<slug>.modules` {#projects-modules}
Subprojects or modules of the project.

### `projects.<slug>.linked` {#projects-linked}
Linked projects, included in the search on request.

### `projects.<slug>.graphify` {#projects-graphify}
Enable the code graph for the project.

### `projects.<slug>.analyze` {#projects-analyze}
If `true`, `limet-analyze` can work without asking for confirmation on every document. Default `false`, boolean value.

### `projects.<slug>.infra.qdrant.managed` {#projects-infra-qdrant-managed}
Overrides `infra.qdrant.managed` for this project only.

### `projects.<slug>.infra.qdrant.port` {#projects-infra-qdrant-port}
Overrides `infra.qdrant.port` for this project only.

### `projects.<slug>.infra.qdrant.autostart` {#projects-infra-qdrant-autostart}
Overrides `infra.qdrant.autostart` for this project only.

### `projects.<slug>.infra.qdrant.url` {#projects-infra-qdrant-url}
Overrides `infra.qdrant.url` for this project only.

### `projects.<slug>.infra.ollama.url` {#projects-infra-ollama-url}
Overrides `infra.ollama.url` for this project only.

### `projects.<slug>.infra.ollama.model` {#projects-infra-ollama-model}
Overrides `infra.ollama.model` for this project only.

### `projects.<slug>.infra.ollama.dim` {#projects-infra-ollama-dim}
Overrides `infra.ollama.dim` for this project only.

## Database {#database}

Read-only connection to a PostgreSQL. Use a role that can only read (see [Installation](installazione.md#server-mcp)).

### `db.enabled` {#db-enabled}
Enable the `db` server for the project.

### `db.engine` {#db-engine}
Engine. Only `postgres` today.

### `db.host` {#db-host}
Database host.

### `db.port` {#db-port}
Database port.

### `db.database` {#db-database}
Database name.

### `db.user` {#db-user}
User, preferably with read-only permissions.

### `db.password` {#db-password}
Password. Secret: write-only.

### `db.sslmode` {#db-sslmode}
SSL mode of the connection.

### `db.row_limit` {#db-row-limit}
Maximum number of rows returned. Default 100.

### `db.timeout_seconds` {#db-timeout-seconds}
Maximum time for a query. Default 30.

## Repository {#repository}

Optional, off by default. See [Remote repositories](repository-remoti.md#configurazione).

### `vcs.enabled` {#vcs-enabled}
Enable the integration with the remote repository.

### `vcs.provider` {#vcs-provider}
`github`, `github-enterprise`, `gitlab` or `gitlab-self-managed`.

### `vcs.api_url` {#vcs-api-url}
API address, needed for enterprise or self-managed installations.

### `vcs.repo` {#vcs-repo}
The repository, as `owner/name` or the GitLab project path.

### `vcs.default_branch` {#vcs-default-branch}
Default branch for pull requests.

### `vcs.token` {#vcs-token}
Access token. Secret: write-only.

### `vcs.token_env` {#vcs-token-env}
Name of the environment variable that holds the token. Default `LIMET2_GITHUB_TOKEN`. Do not use the variable you log in to Copilot CLI or `gh` with.

### `vcs.mode` {#vcs-mode}
`read` (reads only) or `write` (also writes, always with a preview).

### `vcs.labels` {#vcs-labels}
Labels applied to created items.

### `vcs.sync_tasks` {#vcs-sync-tasks}
Align the cycle tasks with the repository issues.

### `vcs.ca_file` {#vcs-ca-file}
Certificate file for servers with a corporate CA.

### `vcs.timeout_seconds` {#vcs-timeout-seconds}
Maximum time of a repository call.

## Export, import, backup {#configurazione}

The **Export, import, backup** tab shows the configuration without secrets, imports a file after confirmation and restores one of the backups created at each save.
