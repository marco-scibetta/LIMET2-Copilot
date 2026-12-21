# Changelog

Versions follow SemVer `X.Y.Z`. The tag `vX.Y.Z` matches the version in `plugin.json`, the marketplace catalog and `pyproject.toml` (TECN §9.25).

## [Unreleased]

## [1.0.0] - 2026-12-21 (stable release)

First stable release. The documented LIMET cycle, configuration layout and supported
Windows/Ubuntu workflow are now considered stable.

### Added

- The doctor warns (read-only) when LIMET2 (previous version) is also active in the project: enabled plugin, MCP servers with the same names, or its instruction block.
- Playground safety primitives now validate its manifest, isolated paths, external lock/recovery marker, process ownership and fixed ports before any lifecycle action.
- The playground package now includes complete PG Shop/PG Lib documentation, linked sample projects, a versioned PG exercise catalog and an acceptance-report schema below the 1 MiB packaging budget.
- Playground lifecycle now supports isolated init/reset/remove, sanitized incarnation-bound Copilot launchers, stable process leases, explicit Ollama model-download consent and serialized service/contact gates across jobs and Qdrant reads. Manifest-owned Qdrant and dashboard settings cannot be redirected to the main installation, and the CLI keeps `remove` available without the playground venv.
- Dashboard shutdown on Linux no longer treats an exited zombie PID as a live process; the state is cleared only after the stable lease reports termination and the port is released.

### Changed

- Guides: install check procedure, pinned version (#vX.Y.Z, verified with a real install), coexistence with LIMET2 (previous version), and the VS Code outcomes for skills, agents, hooks, `COPILOT_PLUGIN_ROOT` and MCP server names (IT and EN).
- The Diagnostics help link of the new check opens its troubleshooting section.
- Documentation build now supports scoped `guide` and `manuale` books, safe SPA fragments, nested manual assets and book-specific write/check ownership without touching the other catalog.
- The user manual now ships in Italian and English with the same page/anchor inventory, operational cycle details, scenario matrix and localized Playground guidance rendered from one canonical PG catalog.
- The dashboard language switch now updates every open Guide, Manual or Playground copy in place, while Manual is exposed in the primary sidebar and Documentation; all PG-01…PG-06 controls are visible, PG Shop/PG Lib selection filters them, and documents keep SPA search/navigation, CSP and recoverable lifecycle jobs.
- Native Qdrant process records now use the operating system start time, so Playground init/reset stop only the exact process even when a runner pauses after `Popen`; skill frontmatter is validated as YAML before package release.

### Tests

- The change log keeps a single row when two hooks report the same edit.
- VS Code agent mode: authenticated session verified plugin discovery, skill command `/limet2-copilot:limet-new`, `limet-new` cycle creation, and hook events. The doctor emits the coexistence warning in a real project.

## [0.3.0] - 2026-12-19 (pre-release: dashboard, VCS and guides)

### Added

- Guides (change 0007, T116): Analysis documents describe the guides as built and formalize the per-project analyze flag.
- Guides (change 0007, T115): Guides and dashboard no longer request a missing favicon, found while testing the guides in the browser.
- Guides (change 0007, T114): CI checks that the HTML guides match their Markdown sources. A .gitattributes rule keeps the generated files identical on Windows and Linux.
- Guides (change 0007, T113): Dashboard links to the HTML guides. A Documentation view lists the pages, and "?" links open the matching section from the top bar, every setting and every Diagnostica check.
- Guides (change 0007, T112): English guide content with the same anchors as the Italian one, and regenerated HTML for both languages.
- Guides (change 0007, T111): Italian guide content: 13 pages with settings and diagnostics anchors, plus structure tests (links, keys, doctor checks, forbidden word).
- Guides (change 0007, T110): Dashboard serves the HTML guides at /guide/<lang>/<page>.html (closed list of pages, no path escape). Without a built guide the route answers 404.
- Guides (change 0007, T108): HTML guide generator (tools/build_docs.py, with navigation, search and --check). Development tool only.
- VCS (change 0006, T105): Analysis document aligned with the real VCS commands.
- VCS (change 0006, T104): End-to-end check of the VCS integration against the local fake server.
- VCS (change 0006, T103): Skills: optional VCS steps in limet-new, limet-bug, limet-archive, limet-pr and limet-task.
- VCS (change 0006, T102): Dashboard: detect button and login-token warning in repository settings.
- VCS (change 0006, T101): Add the remote repository check to the doctor and the dashboard: Settings > Remote repositories can test the connection (read-only call, only when VCS is on) and suggest provider and repository from the local git origin without saving anything.
- VCS (change 0006, T100): Guardrail: closing issues and pull requests with gh or glab is now blocked like merging, and `limet.py vcs apply` asks the user before running (a reinforcement; the real barrier is the preview id).
- VCS (change 0006, T99): Add the `limet.py vcs` command. Reads (test, detect, issue-get, pr-review) run at once; writes (issue, comment and pull request create/update, task-list sync) only make a preview and run with `vcs apply --yes <id>`. Mode read refuses writes, remote text is returned as untrusted data, GitLab quick-action lines are refused.
- VCS (change 0006, T98): Write previews of the VCS integration. Each remote write is saved first with a SHA-256 fingerprint and applied only by id: fresh (10 minutes), single use, same project, fingerprint recomputed.
- VCS (change 0006, T97): GitLab backend (gitlab.com and self-managed, REST v4). Same interface as the GitHub one, merge request drafts through the `Draft: ` title prefix and diffs through `/diffs`.
- VCS (change 0006, T96): GitHub backend (github.com and GitHub Enterprise Server). Identity, repository, issues, comments, branch check, draft pull requests, update and diff, with normalized answers and a clear stop when drafts are unavailable on a private free-plan repository.
- VCS (change 0006, T95): HTTP client of the VCS integration. Standard library only, TLS always verified, the token is sent only to the origin of `api_url` (a redirect to another host is refused), reads retry on 429/5xx, writes never retry, errors carry cause and remedy and never the token.
- VCS (change 0006, T94): Settings and token rules for the opt-in VCS integration. `limet2.vcs.settings` reads `vcs.*`, requires https (http only toward loopback), takes the token from a dedicated variable or `secrets.yaml` and refuses `GH_TOKEN`, `GITHUB_TOKEN` and `COPILOT_GITHUB_TOKEN` as `token_env`.
- VCS (change 0006, T93): test tools for the opt-in GitHub/GitLab integration: a fake GitHub REST / GitLab v4 server on 127.0.0.1 and a network guard that refuses any non-loopback connection. Development and tests never contact a real remote.
- Dashboard (T89): the command prepared for Copilot CLI names the skill in words (`copilot -C <root> -i "Use the limet-new skill with this input: …"`), because `copilot -i` rejects slash commands at startup ("Unknown command"). The VS Code chat command is unchanged.
- Dashboard (T87): the Home "active cycle" tile no longer says "unknown" (it shows "in progress"/"none"), and the Diagnostica texts follow the interface language (`/api/doctor?lang=it`); on Windows the dashboard starts without a console window. The Home Qdrant/Ollama tiles show "checking" until the diagnostics answer, and resizing the command text area no longer stretches the selector and button.
- Tests (T92): the PowerShell no-uv hook test retries once and prints stderr on failure, to stop false alarms on Windows.
- Dashboard (T91): the Altro / More page is renamed Operazioni / Operations; re-index reminders in skills and generated rules now say Dashboard → Operazioni → Re-index.
- Dashboard (T90): the read-only Markdown viewer renders real documents properly: nested bold/code, nested lists with continuation lines, task checkboxes, tables without a header row, HTML comments, bare links and indented code fences.
- Dashboard (T86): the Home command box is now a resizable text area (Enter prepares, Shift+Enter adds a line) and settings rejected by the server show the reason next to the field.
- Dashboard (T85): fixes from a browser review: the Integrations page shows a loading state instead of "unavailable", job logs hide progress markers, the new-project wizard links to the right job and refreshes the project list when init ends, settings changes to name/language apply at once, and the "what shall we do now" greeting was removed.
- Dashboard (T84): tests now guard AA text contrast, IT/EN dictionary parity and the absence of fixed page widths; the danger colour was lightened to meet AA on the sidebar.
- Dashboard (T83): Settings has a section list on the left, fields grouped by area in two columns, and a sticky save bar showing the number of unsaved changes with a discard button.
- Dashboard (T82): Integrations cards are sorted by severity (problems first); Other uses segmented tabs, shows the latest jobs beside the Re-index and Analyze forms, and the job log fills the viewport height.
- Dashboard (T81): Search and Artifacts show the list and a preview side by side under a single-row toolbar; Artifacts can be filtered by text and by state.
- Dashboard (T80): the Home is now a project panel: status tiles (chunks, last re-index, Qdrant, Ollama, jobs, cycle) that degrade one by one, a one-row command suggester, the LIMET cycle with its next document, recent jobs and Copilot sessions, and a three-step guide when no project is registered.
- Dashboard (T79): new shell with an icon sidebar that collapses, a top bar with the project selector and status chips (Qdrant, Ollama, running jobs), floating notifications and a Ctrl+K command palette. Ctrl+K no longer opens Search.
- Backend della dashboard locale (`limet2.dashboard`): token, controllo `Host`, nessun CORS, percorsi confinati, errori `{errore, causa, rimedio}`, `GET /api/health` e file statici (0005 T64).
- API impostazioni della dashboard (T65): lettura con origine, modifica validata con anteprima e backup, segreti in sola scrittura, test dei servizi, esportazione/importazione e ripristino dei backup.
- API progetti della dashboard (T66): elenco con chunk e grafo, registrazione, collegamenti, rimozione senza toccare la collection, valori effettivi per progetto, scelta cartelle e apertura delle radici registrate.
- API job della dashboard (T67): Init, stima, Re-index (un job per progetto, conferma sopra soglia), Graphify e download del modello come job, con elenco, log a offset e annullamento.
- API di sistema della dashboard (T68): doctor sulla configurazione effettiva, stato di Copilot in sola lettura, controllo del Qdrant del plugin, stato del setup e informazioni.
- API dei contenuti della dashboard (T69): ricerca nella knowledge base e negli artefatti, albero e lettura dei documenti LIMET (confinata), stato del ciclo e sessioni di Copilot CLI del progetto.
- Comando `dashboard` (T70): avvia la dashboard locale come processo staccato, la riusa se è già attiva e la ferma con `--stop`; la skill `limet-dashboard` lo lancia e mostra l'URL.
- Guscio del frontend della dashboard (T71): React + Vite + TypeScript, token di sessione, routing a hash, IT/EN, tema grafite e smeraldo, senza risorse esterne; build committata in `dashboard/dist/`.
- Viste Home, Nuovo e Cerca della dashboard (T72): casella di comando che prepara il comando Copilot da copiare (PowerShell e bash, Copilot CLI e VS Code), procedura guidata per un nuovo progetto, ricerca nella knowledge base e negli artefatti.
- Comandi `init`, `reindex --mode incremental|force|clean`, `graphify` e `ollama-pull` di `limet.py`, con fase e avanzamento n/N; pronti per essere eseguiti come job dalla dashboard (0005 T63).
- Background job store (`limet2.jobs`): state file, incremental log, one active job per project, tree cancellation, recovery after a restart, retention of the last 20 jobs (T62).
- Project flag `analyze` (bool, default false) in the project schema (CFG-03); `cerebro.py projects list` shows it and the `limet-analyze` skill reads it from there (T61).
- Change 0005 (dashboard): probe fixtures and tests (T60) pinning the `copilot sessions list --json` format, the detached start on Windows and the frontend build facts.

- Dashboard, Artifacts view (T73): cycle tree with progress and missing documents, safe Markdown viewer, sidebar panel with active changes, recent Copilot sessions (hidden when unavailable) and a closable status box.
- Dashboard, Integrations and Other views (T74): service cards (Qdrant start/stop/restart, Ollama model pull, Graphify, database, environment, repositories, Copilot CLI) and maintenance tabs (Re-index with confirmation above the time threshold, Analyze, Diagnostics, Setup, Jobs with live log, cancel and 20-job history, About).
- Fixed (T77): the dashboard started by `limet.py dashboard` served the page but no `/api` route, because the production app factory did not register the routers.
- CI (T76): Node step (pinned setup-node, npm ci, tsc, vitest) on both OSes and a check on Ubuntu that the rebuilt dashboard dist matches the committed one; packaging tests for dist, lockfile and the CI step.
- Dashboard, Settings view (T75): every section generated from the server schema with a diff preview, restart and "Re-index force" warnings, write-only secrets, connection tests, and export, import and backup restore of the configuration.
## [0.2.0] - 2026-12-18 (pre-release: workflow)

The LIMET workflow: command line (`status`, `run-tests`, `pr`, `doctor`), instruction block with rules R1…R9, agents and skills. The dashboard is not included yet (planned for 0.3.0).

### Added

- Backend della dashboard locale (`limet2.dashboard`): token, controllo `Host`, nessun CORS, percorsi confinati, errori `{errore, causa, rimedio}`, `GET /api/health` e file statici (0005 T64).
- Comandi `init`, `reindex --mode incremental|force|clean`, `graphify` e `ollama-pull` di `limet.py`, con fase e avanzamento n/N; pronti per essere eseguiti come job dalla dashboard (0005 T63).
- Background job store (`limet2.jobs`): state file, incremental log, one active job per project, tree cancellation, recovery after a restart, retention of the last 20 jobs (T62).
- Project flag `analyze` (bool, default false) in the project schema (CFG-03); `cerebro.py projects list` shows it and the `limet-analyze` skill reads it from there (T61).
- **Command line** (`scripts/limet.py`, `limet2/cli.py`), change 0004-ciclo-limet: one entry point for `status`, `run-tests`, `pr` (standard library only, no environment needed) and `doctor` (runs in the plugin venv; a missing environment is exit 2 with the setup command).
- **Agent instructions** (`limet2/instructions.py`, `limet.py instructions --project <slug> --target copilot|agents`): writes one marked block in `.github/copilot-instructions.md` or `AGENTS.md` with the MCP tools to use and the rules R1…R9; the rest of the file is untouched and a second run updates the block instead of duplicating it. The block holds no absolute paths and no old commands.
- **Always-on rules** (`rules/limet-rules.md`): R1…R9, same text as the instruction block; `doctor` now warns when a project has no up-to-date instruction block, with the command to run.
- **Agents** (`com.github.copilot/agents/`): `limet-writer`, `limet-gate` (read-only, returns a pass/fail verdict) and `limet-analyzer`; none has `execute` and none pins a model.
- **Cycle skills** (`skills/`): `limet-new`, `limet-task`, `limet-test`, `limet-bug`, `limet-archive`, invoked as `/limet2-copilot:<skill>`. A task becomes done only after a `limet-gate` pass, tests are run by the user, and archiving stops when a task or a test outcome is missing.
- **Support skills** (`skills/`): `limet-analyze`, `limet-cerebro`, `limet-doctor`, `limet-status`, `limet-pr`, `limet-setup`, `limet-dashboard`. The last three are manual-only; the dashboard skill answers `disponibile dalla 0005` until the command exists.
- **Bundled templates** (`skills/<skill>/templates/<it|en>/`): the LIMET document templates, including `CODEBASE_ANALYSIS`, shipped inside the skill that uses them with the same headings as LIMET2.
- **Setup summary runs the doctor** (`setup.py`, step S8): the full doctor runs with the plugin venv and its summary, errors, remedies and commands are shown; a doctor in error is reported but does not undo a setup that succeeded.

### Fixed

- **Atomic writes on Windows**: the final rename is retried briefly when a scanner holds the file for a moment.
- **EPUB conversion**: the text extracted from an EPUB no longer starts with the `xml version=…` residue of the XML declaration.
- **Skills in a real Copilot CLI run**: the skills tell the model to keep the current folder when running plugin commands, and `limet-new` creates the cycle folder.

### Known limitations

- `/limet2-copilot:limet-dashboard` answers `disponibile dalla 0005` until the dashboard exists.
- Only the cycle of this repository was tried; projects created with older templates and older archives were not.
- Coexistence with LIMET2 for Claude (no duplicated hooks) is planned for a later release.

## [0.1.0] - 2026-12-18 (pre-release: foundation)

First pre-release. It contains the foundation only: setup, hooks and guardrails, and the CEREBRO, Graphify and DB MCP servers. The LIMET workflow (skills, agents, dashboard) is not included yet.

### Added

- Backend della dashboard locale (`limet2.dashboard`): token, controllo `Host`, nessun CORS, percorsi confinati, errori `{errore, causa, rimedio}`, `GET /api/health` e file statici (0005 T64).
- Comandi `init`, `reindex --mode incremental|force|clean`, `graphify` e `ollama-pull` di `limet.py`, con fase e avanzamento n/N; pronti per essere eseguiti come job dalla dashboard (0005 T63).
- Background job store (`limet2.jobs`): state file, incremental log, one active job per project, tree cancellation, recovery after a restart, retention of the last 20 jobs (T62).
- Project flag `analyze` (bool, default false) in the project schema (CFG-03); `cerebro.py projects list` shows it and the `limet-analyze` skill reads it from there (T61).
- **Setup** (`plugins/limet2-copilot/scripts/setup.py`), change 0001-fondamenta:
  - prerequisites check, data folder with lock and log, Python 3.12 venv built from `uv.lock`, Graphify 0.9.32;
  - native Qdrant 1.20.4 downloaded from the official release and checked against the SHA-256 in `qdrant.lock` (bound to 127.0.0.1, no telemetry);
  - Ollama check and `embeddinggemma` model download (Ollama is installed only after an interactive confirmation; `--yes` is not enough);
  - `config.yaml` and `projects.json` written only when missing; per-step summary with cause and remedy;
  - modes `--check` (writes nothing), `--sync`, `--repair`, `--uninstall` and `--purge` (double confirmation, never with `--yes`).
- **Configuration and secrets**: single key schema with precedence defaults < `config.yaml` < `LIMET2_*` variables; atomic validated saves with the last 10 backups; `secrets.yaml` readable by the user only; secret values are never shown or logged.
- **Qdrant control**: `status`, `start` and `stop` for the plugin's own Qdrant; it never stops or reuses a process it did not start.
- **Hooks** (bash and PowerShell, `com.github.copilot/hooks/hooks.json`), change 0003-hook-guardrail: guardrail for risky commands, automatic change log, session context, snapshot before compaction, intent recognition and Qdrant start; lazy module loading and a latency benchmark.
- **MCP servers** `cerebro`, `db` and `graphify`, change 0002-cerebro-mcp:
  - `cerebro`: `cerebro_search`, `cerebro_count` and `cerebro_list` on the current project and its linked ones; PDF, EPUB, Office and HTML converted to Markdown; incremental ingest (only changed chunks are re-embedded);
  - `db`: read-only `db_query` on PostgreSQL, password never shown, read-only role recommended;
  - `graphify`: minimal server on the project graph, with version check;
  - `scripts/cerebro.py`: index, search and manage projects from the terminal until the dashboard exists.
- **Tests and CI**: shared fixtures that only touch `CRB_l2c_test_<run>_*` collections, a fake Ollama, packaging and secrets tests, and a GitHub Actions workflow on Windows and Ubuntu (actions pinned by SHA). Latency and performance benchmarks are marked `slow` and run on the reference machine only.
- **Documentation**: English README and installation guide (`INSTALL-EN.md`), Italian guide (`INSTALL.md`), animated slides on GitHub Pages.

### Known limitations

- Not included yet: the LIMET workflow skills (`/limet2-copilot:*`), agents, rules, the dashboard and the `status` and `run-tests` commands. They are planned for 0.2.0 and later.
- Some hook messages mention workflow skills (for example the bug reminder) that do not exist in this release; follow the reminder by hand.
- Supported platforms: Windows x86_64 and Linux x86_64/aarch64. macOS is not supported (setup stops with the remedy `infra.qdrant.managed: no`).
- Copilot CLI does not load plugin `rules/` files (probed on 1.0.128); the rules will ship through the instructions block in 0.2.0.
- The marketplace installs from the `main` branch by default, so an install made later may get a newer snapshot than the tag.
