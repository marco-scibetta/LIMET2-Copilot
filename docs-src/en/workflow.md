# Workflow

## The cycle {#ciclo}

Every change lives in a folder `limet/changes/NNNN-name/` with these documents: proposal, specification, design, test plan and task list. When the change is finished the folder moves to `limet/archive/`.

| Step | Command | What happens |
| --- | --- | --- |
| Propose | `limet-new` | The documents are created; the agent asks for your approval before touching anything else. |
| Build | `limet-task <n>` | One task at a time, with the changes recorded. |
| Verify | `limet-gate` | A read-only agent checks the work; without its verdict the task is not `done`. |
| Test | `limet-test` | Prepares the tests; you run them. |
| Archive | `limet-archive` | Closes the cycle and moves it to the archive. |

::: note
A task is `done` only after the `limet-gate` check (R6) and with a test strategy. Ambiguities become questions written in the document, with answer and date.
:::

## Fix a defect {#bug}

`limet-bug` opens a dedicated cycle: cause, fix, a test that failed before and passes after. For a small defect the cycle is shorter, but the approval and verification steps remain.

## After a break {#stato}

`limet-status` rebuilds where you are, even after a conversation compaction (R7): active cycle, finished tasks and next step.

## Pull request {#pr}

`limet-pr` prepares the description from the cycle and the tasks. See [Remote repositories](repository-remoti.md#anteprima).

## Rules R1…R9 {#regole-sintesi}

The full list is in [Command reference](riferimento-comandi.md#regole). In short: the agent proposes and you approve, it does not run tests or builds, it does not do the Re-index, it does not write to the remote without a preview.
