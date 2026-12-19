# Command reference

## Skills {#skill}

They are run in Copilot CLI as `/limet2-copilot:<skill>`.

| Skill | When to use it |
| --- | --- |
| `limet-new` | Open a new change (proposal, specification, plan). |
| `limet-task` | Run a task of the plan, one at a time. |
| `limet-test` | Prepare the tests of a task or of a change. |
| `limet-bug` | Open a cycle to fix a defect. |
| `limet-archive` | Close and archive a change. |
| `limet-analyze` | Document a project you do not know. |
| `limet-cerebro` | Search the indexed documents. |
| `limet-doctor` | Diagnose the environment. |
| `limet-status` | Know where the active cycle stands. |
| `limet-pr` | Prepare a pull request. |
| `limet-setup` | Register a project or review the configuration. |
| `limet-dashboard` | Open the dashboard. |

## Agents {#agenti}

| Agent | Role |
| --- | --- |
| `limet-writer` | Writes the cycle documents. |
| `limet-gate` | Checks the work read-only: it cannot modify files. |
| `limet-analyzer` | Analyses and documents an existing project. |

## Rules R1…R9 {#regole}

| Rule | In short |
| --- | --- |
| R1 | Approval before changing files. |
| R2 | Never run builds, tests or destructive commands: the agent hands them to you. |
| R3 | You start the Re-index. |
| R4 | Document search uses `cerebro_search` with `project=<slug>`. |
| R5 | The intent of the message is routed to the right skill. |
| R6 | A task is `done` only after `limet-gate`. |
| R7 | After a compaction restart from `limet-status`. |
| R8 | Writes to the remote repository go through preview and explicit confirmation; never push, merge or close. |
| R9 | Documents are in the project's language. |

## Hooks {#hook}

| Event | What it does |
| --- | --- |
| `sessionStart` | Brings the active project and the rules into the session. |
| `userPromptSubmitted` | Routes the intent of the message. |
| `preToolUse` | Blocks commands that violate the rules. |
| `postToolUse` | Notes file changes. |
| `preCompact` | Saves the context before compaction. |

They can be switched off one by one (see [Settings](impostazioni.md#hook)).

## `limet.py` CLI {#cli}

It is run with uv:

```text
uv run --no-project --quiet --python 3.12 "<plugin folder>/scripts/limet.py" <command>
```

| Command | What it does |
| --- | --- |
| `run-tests` | Runs the project tests. |
| `status` | State of the cycle. |
| `pr` | Prepares a pull request description. |
| `instructions` | Regenerates the instruction block: `--project <slug> --target copilot\|agents`. |
| `doctor` | Environment diagnostics. |
| `init` | Registers a project. |
| `reindex` | Re-index: `--mode incremental\|force\|clean`. |
| `graphify` | Builds the code graph. |
| `ollama-pull` | Downloads the embedding model. |
| `dashboard` | Starts the dashboard. |
| `vcs` | Integration with the remote repository. See [Remote repositories](repository-remoti.md#comandi). |

`cerebro.py` has the subcommands `projects add|list|remove`, `ingest`, `search`, `count`, `sources`.
