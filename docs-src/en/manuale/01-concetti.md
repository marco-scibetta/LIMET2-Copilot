# Concepts and glossary

## What LIMET2-Copilot is {#cap-01-prodotto}

LIMET2-Copilot brings the LIMET cycle, the CEREBRO knowledge base, Graphify, the
database tool, and the dashboard into GitHub Copilot CLI. The plugin is not a copy of
LIMET: all code, state, and runtime dependencies remain within the scope of the
plugin and the `LIMET2_HOME` folder.

The starting point is a registered project folder. From that root, the plugin
reads documents, builds indexes, and makes MCP tools available to the Copilot
session.

## Essential glossary {#cap-01-glossario}

| Term | Meaning |
| --- | --- |
| `LIMET2_HOME` | The plugin data folder, separate from the installed copy. |
| Project | The name, slug, root, and docs folders registered in `projects.json`. |
| Knowledge base | Chunks and embeddings saved by CEREBRO in Qdrant. |
| Graphify | The graph of code symbols and relationships. |
| Skill | A guided `/limet2-copilot:<name>` command that can be invoked in the session. |
| Agent | A specialized role, such as a writer or gate. |
| Hook | A Copilot event that adds context, guards, and reminders. |
| Job | A dashboard process tracked with status, logs, and progress. |
| Playground | A disposable home with Qdrant, the dashboard, and `pg_*` projects. |

## Request flow {#cap-01-flusso}

1. Copilot loads the plugin's skills, rules, hooks, and MCP servers.
2. The session identifies the project and data folder.
3. The user approves the plan when a skill or rule requires it.
4. The agent changes the files and updates the cycle's TASK_LIST.
5. The user runs the required checks, or authorizes execution where applicable.
6. The gate checks evidence, the diff, and criteria before completing the task.

## Sources of truth {#cap-01-fonti}

- The plugin code defines the actual behavior.
- `config.yaml`, `projects.json`, and `secrets.yaml` define the runtime state.
- The LIMET documents define the plan, tasks, tests, and archiving.
- The `playground/exercises.json` catalog defines the PG exercises.
- The HTML guides explain individual pages; this manual connects them.

::: note
If a document and the behavior differ, the implemented behavior is
verified by tests before the manual is corrected. A feature is not described
as available merely because it is planned.
:::

See the [Overview guide](../panoramica.md#cosa-fa) and the
[Workflow guide](../workflow.md#ciclo) for more detail.
