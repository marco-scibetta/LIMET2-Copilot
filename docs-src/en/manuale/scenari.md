# Scenarios and coverage

## Method {#scenari-metodo}

Every scenario has a type:

- **N** normal;
- **E** error or rejected input/permission;
- **R** recovery of a service, job, or state;
- **T** cross-cutting: installation, update, multi-project, or integration.

The matrix comes from approved sources, tests, and VCS operations. A row
can group multiple requirements when it describes a single observable procedure.

## Coverage matrix {#scenari-matrice}

| SCN | type | UC | RF | TST | PG | status |
| --- | --- | --- | --- | --- | --- | --- |
| SCN-001 | N | UC-22 | RF-52 | TST-27, TST-28 | PG-01 | implemented in the Playground |
| SCN-002 | N | UC-10, UC-22 | RF-50, RF-52 | TST-21, TST-27 | PG-02 | implemented in the Playground |
| SCN-003 | T | UC-10, UC-11, UC-22 | RF-27, RF-50, RF-52 | TST-02, TST-21 | PG-03 | implemented in the Playground |
| SCN-004 | R | UC-22 | RF-52 | TST-27, TST-28 | PG-04 | repeatable reset |
| SCN-005 | E | UC-09, UC-22 | RF-47, RF-52 | TST-27 | PG-05 | redirect rejected |
| SCN-006 | R | UC-22 | RF-52 | TST-28 | PG-06 | remove/tombstone |
| SCN-007 | N | UC-13, UC-20 | RF-01, RF-30, RF-33, RF-34, RF-36, RF-47, RF-48 | TST-12, TST-13, TST-18 | — | installation verified |
| SCN-008 | E | UC-13, UC-20 | RF-02, RF-30, RF-36, RF-37, RF-48 | TST-11, TST-12 | — | prerequisite/configuration rejected |
| SCN-009 | R | UC-13, UC-20 | RF-02, RF-16, RF-34, RF-36, RF-48 | TST-12, TST-18 | — | sync/repair/uninstall |
| SCN-010 | N | UC-02, UC-03, UC-04, UC-06, UC-17, UC-18 | RF-03, RF-04, RF-13, RF-14, RF-17, RF-19, RF-21, RF-23, RF-28, RF-44, RF-45 | TST-17, TST-19 | — | normal cycle |
| SCN-011 | E | UC-02, UC-03, UC-05 | RF-05, RF-06, RF-07, RF-12, RF-25, RF-28 | TST-03, TST-17 | — | guardrail/approval |
| SCN-012 | R | UC-04, UC-05, UC-06, UC-07, UC-17, UC-18 | RF-08, RF-09, RF-10, RF-11, RF-12, RF-23, RF-44, RF-45 | TST-17, TST-19 | — | recovery after an error or pause |
| SCN-013 | N | UC-08, UC-09, UC-12, UC-15, UC-16 | RF-18, RF-19, RF-20, RF-39, RF-40, RF-41, RF-42, RF-43 | TST-09, TST-17 | — | UI-01…UI-20; CFG-01…CFG-08 |
| SCN-014 | E | UC-08, UC-09, UC-12, UC-15, UC-16 | RF-18, RF-20, RF-39, RF-40, RF-42, RF-43 | TST-09, TST-17 | — | invalid input/token/path |
| SCN-015 | R | UC-08, UC-15 | RF-16, RF-18, RF-39, RF-41, RF-42 | TST-09, TST-17 | — | interrupted job, recovered state |
| SCN-016 | N | UC-10, UC-11, UC-12, UC-15 | RF-15, RF-22, RF-27, RF-31, RF-32, RF-50, RF-51 | TST-02, TST-08, TST-21 | — | ingest, search, linked |
| SCN-017 | E | UC-10, UC-11, UC-12, UC-15 | RF-15, RF-27, RF-47, RF-50 | TST-02, TST-08 | — | wrong collection/service/model |
| SCN-018 | R | UC-10, UC-15 | RF-16, RF-31, RF-32, RF-36, RF-50, RF-51 | TST-08, TST-21 | — | Re-index and stale manifest |
| SCN-019 | N | UC-16 | RF-15, RF-20, RF-40 | TST-06, TST-17 | — | read-only DB connection |
| SCN-020 | E | UC-16 | RF-20, RF-27, RF-40, RF-42 | TST-06, TST-17 | — | SQL/secret/timeout rejected |
| SCN-021 | R | UC-16 | RF-16, RF-20, RF-36, RF-40 | TST-06 | — | password or database restored |
| SCN-022 | N | UC-19 | RF-38 | TST-24 | — | VCS-01, VCS-02, VCS-07 |
| SCN-023 | E | UC-19 | RF-38 | TST-24 | — | VCS off/token/permissions/plan |
| SCN-024 | R | UC-19 | RF-38 | TST-24 | — | VCS-03…VCS-06, VCS-08 preview |
| SCN-025 | N | UC-14 | RF-37, RF-50, RF-51 | TST-17, TST-21 | — | doctor: uv/data-dir/venv/config/qdrant/ollama/graphify/plugin/project/db/vcs/search/instructions |
| SCN-026 | R | UC-14 | RF-37, RF-50, RF-51 | TST-17, TST-21 | — | doctor: coexistence/foreign-graphify/foreign-qdrant/foreign-dotenv/foreign-env-qdrant_url/foreign-env-ollama_url/foreign-env-embedding_model/foreign-env-project/home |
| SCN-027 | N | UC-12 | RF-05, RF-06, RF-07, RF-08, RF-09, RF-10, RF-11, RF-12, RF-24, RF-25, RF-29 | TST-03, TST-17 | — | correct hooks and guardrails |
| SCN-028 | E | UC-12 | RF-05, RF-06, RF-07, RF-24, RF-25 | TST-03 | — | malformed input/duplicate edit |
| SCN-029 | R | UC-12 | RF-08, RF-11, RF-12, RF-25, RF-29 | TST-03, TST-17 | — | change-log queue/compaction |
| SCN-030 | N | UC-13 | RF-05, RF-15, RF-35, RF-44 | TST-23 | — | UI-19, UI-20; VS Code agent mode |
| SCN-031 | E | UC-13 | RF-05, RF-24, RF-35 | TST-23 | — | missing hook or MCP in VS Code |
| SCN-032 | T | UC-09, UC-10, UC-11, UC-13, UC-15 | RF-26, RF-27, RF-30, RF-31, RF-32, RF-35 | TST-19, TST-23 | — | multi-project/workspace/target |
| SCN-033 | T | UC-13, UC-20 | RF-16, RF-20, RF-33, RF-34, RF-36, RF-47 | TST-13, TST-18 | — | update, home, integrated components |
| SCN-034 | T | UC-08, UC-15 | RF-18, RF-39, RF-40, RF-41, RF-42, RF-43 | TST-09, TST-15 | — | documents/jobs/UI and security |
| SCN-035 | N | UC-14 | RF-37, RF-44, RF-45 | TST-17 | — | offline status/doctor/PR |
| SCN-036 | T | UC-10, UC-15 | RF-50, RF-51 | TST-02, TST-21 | — | performance and Re-index estimate |
| SCN-037 | T | UC-19 | RF-38 | TST-24 | — | GHES/self-managed GitLab: not reproducible locally, remains documented |
| SCN-038 | T | UC-13, UC-20 | RF-01, RF-02, RF-30, RF-48 | TST-12, TST-18 | — | actual installation/clean machine: run in CI |

## Observable details {#scenari-dettagli}

### SCN-001 — Isolated Playground {#scn-001}
N. Prerequisite: ports and setup ready. Check: manifest ready, 6434/8788, two projects.

### SCN-002 — PG Shop indexing {#scn-002}
N. Prerequisite: PG-01. Check: three sources and three chunks in the baseline.

### SCN-003 — Linked search {#scn-003}
T. Prerequisite: `pg_shop` and `pg_lib` indexed. Check: at least one result per project.

### SCN-004 — Reset after a change {#scn-004}
R. Prerequisite: PG file changed. Check: tree, registry, and launcher return to the baseline.

### SCN-005 — Protected config {#scn-005}
E. Prerequisite: Playground dashboard. Check: `infra.qdrant.url` remains 6434 and the field is read-only.

### SCN-006 — Remove {#scn-006}
R. Prerequisite: services stopped. Check: target, lock, and marker removed without changing the main home.

### SCN-007 — Installation {#scn-007}
N. Prerequisite: Copilot, Git, and uv. Check: plugin listed, setup completed, doctor consistent.

### SCN-008 — Invalid prerequisite {#scn-008}
E. Prerequisite: invalid tool/port/config. Check: cause, remedy, and no write.

### SCN-009 — Update/repair {#scn-009}
R. Prerequisite: unaligned environment marker. Check: sync/repair restores the component and preserves data.

### SCN-010 — Normal cycle {#scn-010}
N. Prerequisite: approved change. Check: task, diff, evidence, and registry consistent.

### SCN-011 — Guardrail {#scn-011}
E. Prerequisite: persistent/destructive command. Check: explicit deny or stop with no side effect.

### SCN-012 — Cycle recovery {#scn-012}
R. Prerequisite: task in progress or compaction. Check: state, decisions, and next step reconstructed.

### SCN-013 — Dashboard {#scn-013}
N. Prerequisite: valid home. Check: UI-01…UI-20 and CFG-01…CFG-08 accessible and consistent.

### SCN-014 — Dashboard input {#scn-014}
E. Prerequisite: invalid token/path/field. Check: 400/401/422 with no write.

### SCN-015 — Recoverable job {#scn-015}
R. Prerequisite: interrupted job. Check: reconcile or cancel and an unambiguous state.

### SCN-016 — Linked search {#scn-016}
N. Prerequisite: multiple projects indexed. Check: project and source in every result.

### SCN-017 — Degraded CEREBRO {#scn-017}
E. Prerequisite: wrong collection, Ollama, or Qdrant. Check: separate error and no external fallback.

### SCN-018 — Re-index resumed {#scn-018}
R. Prerequisite: file changed. Check: reuse of unchanged chunks and updated manifest.

### SCN-019 — Read-only DB {#scn-019}
N. Prerequisite: active DB and valid secret. Check: `SELECT 1` and row limit.

### SCN-020 — DB rejected {#scn-020}
E. Prerequisite: DDL/DML or missing secret. Check: rejection before execution.

### SCN-021 — DB recovery {#scn-021}
R. Prerequisite: correct credential or host. Check: test returns OK without changing the schema.

### SCN-022 — Read-only VCS {#scn-022}
N. Prerequisite: VCS active with R token. Check: VCS-01/02/07 return data.

### SCN-023 — VCS rejects permissions {#scn-023}
E. Prerequisite: VCS off, insufficient token, or missing branch. Check: no network/write.

### SCN-024 — VCS preview {#scn-024}
R. Prerequisite: valid preview. Check: single-use, fingerprint, and explicit apply for VCS-03…08.

### SCN-025 — Full doctor {#scn-025}
N. Prerequisite: reachable services. Check: expected checks report a cause or OK.

### SCN-026 — Degraded doctor {#scn-026}
R. Prerequisite: a stopped service. Check: correct remedy and no change.

### SCN-027 — Normal hook {#scn-027}
N. Prerequisite: active project. Check: context, reminder, and one change-log row.

### SCN-028 — Invalid hook payload {#scn-028}
E. Prerequisite: invalid JSON or command. Check: fail-safe on error, deny only by rule.

### SCN-029 — Hook recovery {#scn-029}
R. Prerequisite: queued edit or compact. Check: queue applied and checkpoint readable.

### SCN-030 — VS Code {#scn-030}
N. Prerequisite: detected plugin. Check: skills, agents, MCP, and active root.

### SCN-031 — Degraded VS Code {#scn-031}
E. Prerequisite: unsupported event. Check: declared limit, no false confirmation.

### SCN-032 — Multi-project {#scn-032}
T. Prerequisite: linked projects/workspace. Check: correct slug and root, no ambiguous relative path.

### SCN-033 — Home and update {#scn-033}
T. Prerequisite: updated plugin and `LIMET2_HOME` set. Check: intact state and integrated components.

### SCN-034 — Secure dashboard {#scn-034}
T. Prerequisite: local/hostile request. Check: token, Host, CORS, and path confinement.

### SCN-035 — Offline status and PR {#scn-035}
N. Prerequisite: complete cycle. Check: percentage, next task, and PR_DESCRIPTION without a network.

### SCN-036 — Re-index cost {#scn-036}
T. Prerequisite: known estimate. Check: confirmation above the threshold and no confirmation below it.

### SCN-037 — Non-reproducible provider {#scn-037}
T. Actual GHES and self-managed GitLab require corporate instances/tokens; the case is retained, but verification is not invented.

### SCN-038 — Clean machine {#scn-038}
T. The complete setup is verified on a clean CI machine; actual Ollama or a complete plugin installation remains in the TST-28 report.

## Justified exclusions {#scenari-esclusioni}

- **UC-01**: installation of the previous version, not applicable to LIMET2-Copilot.
- **UC-21**: project development, not a plugin user scenario.
- **RF-46**: internal optimizations do not form a distinct visible requirement; they are covered by technical tests TST-01…TST-26.
- **RF-49**: development environment AMB-02; it is not a user installation flow.

Actual GHES, self-managed GitLab, Ollama download, Copilot login, and
installed-plugin scenarios are recorded in TST-28 when performed; until then, the
status remains “documented”, not “passed”.

## Use cases linked to the Playground {#scenari-casi-uso}

### UC-09 — Link two projects {#uc-09}

The active project can include a linked project and use search results with
an explicit origin.

### UC-10 — Re-index documentation {#uc-10}

The user starts Re-index and checks status, sources, chunks, and manifest
changes.

### UC-22 — Practice in the Playground {#uc-22}

The launcher opens an isolated session; init/reset/remove and PG-xx exercises
operate only in the dedicated folder.
