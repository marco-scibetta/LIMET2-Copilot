# Workflow

## The cycle {#ciclo}

Every change lives in one active folder, `limet/changes/NNNN-name/`. The cycle does not advance by intuition: every phase produces a readable artifact, an approval point and an observable criterion for moving on. When finished, the folder moves to `limet/archive/`.

| Phase | Command | Who decides | Artifact | Stop point |
| --- | --- | --- | --- | --- |
| Propose | `limet-new` | SUPERVISOR | proposal, SPEC, DESIGN, TEST_PLAN, TASK_LIST | no code before approval |
| Build | `limet-task <id>` | SUPERVISOR approves the brief; agent implements | changed files and updated registry | one task at a time |
| Test | `limet-test` | agent prepares; user runs | command, output, result and test review | no `done` task without evidence |
| Verify | `limet-gate` | independent read-only agent | `VERDICT: pass` or failure reasons | failure requires a fix |
| Archive | `limet-archive` | SUPERVISOR confirms closure | outcome, archive entry, moved folder | never archive open tasks |

::: note
`limet-gate` runs **after** testing: a logic review does not replace execution of the verification. Conversely, green tests do not allow `done` without the gate.
:::

### Before you start {#ciclo-preparazione}

1. Use `limet-status` to identify the active folder and the next `pending` or `in_progress` task.
2. Read `TASK_LIST.md`: dependencies, requirement, required evidence and expected files.
3. Search CEREBRO for missing information; for code, use Graphify and confirm in the source file.
4. If a choice has multiple valid interpretations, record the question with answer, author and date. Do not assume.

**Expected output:** you know exactly which task to perform, which requirement it serves, which files it may touch and which evidence proves the result.

### 1 — Propose {#ciclo-proporre}

Open `limet-new` by describing the problem, not a preselected implementation. The plan must state:

- the `CHANGE_PROPOSAL.md`, `SPEC.md`, `DESIGN.md`, `TEST_PLAN.md` and `TASK_LIST.md` documents;
- why the change is needed and what is out of scope;
- affected capabilities, modules, contracts and dependencies;
- contextual questions and decisions;
- tasks, dependencies and verification strategy;
- risk, rollback or required cleanup.

The stop is intentional: the agent presents the plan and waits for an **explicit OK**. A roadmap row does not authorize code changes.

### 2 — Build {#ciclo-costruire}

`limet-task <id>` starts from the brief, not from a generic request to "finish the feature". Before implementation it checks:

1. task and dependencies;
2. expected files and existing conventions;
3. a test that would fail without the change;
4. persistent or remote effects that remain with the user.

Every file immediately enters the **Change registry** in `TASK_LIST.md`: task, path, type, change, reason and linked verification. A deviation from the plan is recorded before work continues.

### 3 — Test {#ciclo-testare}

`limet-test` defines the command, expected values and why each assertion fails on a plausible regression. The agent does not run builds or tests: it provides the command and waits for your output.

Record at least:

- date, environment and exact command;
- counts and duration;
- skips and their reason;
- RED/GREEN or sabotage observation;
- residual issues, without hiding them behind warnings.

### 4 — Verify {#ciclo-gate}

The gate compares the actual diff with the brief, SPEC, TEST_PLAN and registry. It checks:

- unexpected or missing files;
- swallowed errors, success-shaped fallbacks or bypassed guards;
- tests that genuinely exercise the contract;
- documentation and packaging;
- cleanup of processes, plugins, resources or temporary data.

Only `VERDICT: pass` allows `done YYYY-MM-DD HH:MM`. A failure returns concrete corrections to the task; it is not optional advice.

### 5 — Archive {#ciclo-archiviare}

`limet-archive` is the final task. It fills the proposal outcome, creates `ARCHIVE_ENTRY.md`, preserves links to the detailed documents and moves the folder from `changes/` to `archive/`. Afterward:

1. perform the incremental re-index: **Dashboard → Operations → Re-index**;
2. update Graphify using your procedure;
3. run add/commit/push yourself;
4. check GitHub Actions yourself; failed CI means the change is not ready.

## Fix a defect {#bug}

`limet-bug` uses the same cycle with tighter evidence.

### Classification and cause {#bug-classifica}

1. Collect the symptom, reproduction, expected behavior and observed behavior.
2. Classify bug, misuse or misunderstanding.
3. For a bug, identify the cause in code or contract before choosing a fix.

### Fix and RED/GREEN proof {#bug-riproduci}

Write a check that fails on the original defect, apply the minimal fix and record the green result. A manual check includes preconditions, steps, expected state, cleanup and rollback.

## After a break {#stato}

`limet-status` rebuilds the active cycle, completed tasks, active task and next step. After conversation compaction, restart from persistent documents, not chat memory.

### Safe resume {#stato-ripresa}

Check in this order:

1. `TASK_LIST.md` and TEST_EXECUTION;
2. processes or dashboard left running;
3. registered files not yet verified;
4. last test/gate output;
5. blocking dependencies or unanswered questions.

If the acceptance criterion changed, update SPEC and the plan before resuming.

## Pull request {#pr}

`limet-pr` prepares the summary from the proposal, tasks and evidence. It publishes nothing without authorization.

### PR content {#pr-passaggi}

- purpose and requirement;
- main files and reason;
- tests run with result;
- limitations or manual evidence;
- Git commands for the user;
- CI and re-index note.

See [Remote repositories](repository-remoti.md#anteprima).

## Rules R1…R9 {#regole-sintesi}

The full list is in [Command reference](riferimento-comandi.md#regole). In short: proposals and briefs require approval, files are registered immediately, builds/tests/re-index/remote effects are not run by the agent unless explicitly allowed, and no error is hidden.

### Stop rule {#regole-gate}

If an answer, required verification or guard is missing, the correct state is `blocked` or `pending`, not `done`. Time pressure does not replace acceptance criteria.
