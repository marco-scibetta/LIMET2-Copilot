# LIMET cycle

## Complete flow {#cap-04-flusso}

The cycle uses one active change in `limet/changes/`; the last one moves to `limet/archive/`. Every phase has an artifact and an explicit stop point.

1. **Propose — `limet-new`**: open a change by describing the problem. You get `CHANGE_PROPOSAL.md`, `SPEC.md`, `DESIGN.md`, `TEST_PLAN.md`, and `TASK_LIST.md`. The agent stops and requests approval.
2. **Implement — `limet-task <id>`**: the agent presents the brief with the requirement, files, and evidence, waits for the OK, and works on one task only. After each file, it updates the change registry.
3. **Prepare verification — `limet-test`**: you receive the plan, expected values, command, and stopping criterion. The agent does not run the test; you run the command and return the output.
4. **Pass the gate — `limet-gate`**: a separate, read-only agent compares the brief, SPEC, TEST_PLAN, changed files, and evidence. Only `VERDICT: pass` allows the task to become `done`.
5. **Archive — `limet-archive`**: after the final verification, it records the outcome and `ARCHIVE_ENTRY.md`, then moves the folder. You perform the Re-index and, if required, the Git commands.

### Operational example {#cap-04-esempio}

For task T138 of this change:

- the requirement is `RF-52` with `DOC-08`/`DOC-10`/`DOC-11`;
- the brief names Dashboard, Manual, Workflow, and Playground;
- tests U987/U988 catch the absence of the two entry points and the exercise list;
- the E2E outcome requires a real click on Manual and selection of `PG-01…PG-06`;
- only after the gate and verification may the task receive the `done` date and time.

This example shows the contract: a generic description is not enough; the task, files, assertions, and manual verification must point to the same result.

## Operating rules {#cap-04-regole}

Rules R1…R9 take precedence over the desire to “finish quickly”:

- R1: specification and approval before implementation;
- R2: every touched file enters the registry;
- R3: no `done` task without a test or E2E procedure;
- R4: document language follows the configuration;
- R5: correct intents and skills, without shortcuts;
- R6: Re-index and Graphify updates remain with the user;
- R7: commit/push/persistent effects only with authorization;
- R8: VCS writes require preview and OK;
- R9: no success-shaped response on an error or guard.

### Commands that stop the cycle {#cap-04-stop}

| Situation | Correct action |
| --- | --- |
| ambiguous requirement | question in the document, task `blocked`, no invented implementation |
| failing test | fix it or document the new blocker; do not declare `done` |
| gate `fail` | address the findings and repeat the gate |
| persistent command | show the command and wait for authorization |
| Re-index/Graphify | provide the reminder to the user |

## State and resume {#cap-04-stato}

`limet-status` shows the cycle, tasks, dependencies, and next step. After a pause, check:

1. active documents and `in_progress` tasks;
2. the TEST_EXECUTION registry and latest outcome;
3. changed files not yet verified;
4. leftover processes, installed plugins, Qdrant, and dashboards;
5. unanswered contextual questions.

`limet-analyze` is used when the codebase is not yet documented; `limet-doctor` verifies the environment without fixing data. Neither replaces the change gate.

## Tests and gate {#cap-04-test}

Every task has focused unit tests or an E2E guide with verifiable steps. The expected value must be independent of the code under test.

The final gate considers:

- changed files consistent with the plan;
- complete registry;
- tests with outcomes and reasons for skips;
- no hidden errors or silent fallbacks;
- updated documentation and package;
- CI for the involved commits.

::: note
A single plausible code alteration must not go unnoticed. If a reasonable sabotage exists that makes no test fail, the verification is incomplete.
:::

## Bugs and recovery {#cap-04-bug}

For a bug, `limet-bug` first classifies the problem, then reproduces the defect and identifies its cause. The minimal fix includes:

- a RED test for the original behavior;
- the smallest correction;
- the GREEN test;
- a manual check with rollback and cleanup;
- the registry and final reviewer.

Do not close a defect merely because “it works here”: the report must show what changed and which regression is now caught.

::: warning
If an essential answer or guard is missing and signals a risk, stop. `blocked` is a valid and honest state; it is not a synonym for project failure.
:::

## Pull requests and communication {#cap-04-pr}

`limet-pr` builds the description from the proposal, tasks, and evidence. It must report:

- purpose, requirement, and decisions;
- main files, what changed, and why;
- test and manual-verification outcomes;
- remaining limitations, without hiding them;
- Git commands that the user decides whether to run;
- Re-index reminder and GitHub Actions check.

The skill prepares the preview: it does not commit, push, or open a PR for the user without authorization. After a push, check the CI result; a failed pipeline reopens the work.
