# Graph Report - LIMET2-Copilot  (2026-12-18)

## Corpus Check
- cluster-only mode — file stats not available

## Summary
- 3592 nodes · 6546 edges · 233 communities (208 shown, 25 thin omitted)
- Extraction: 98% EXTRACTED · 2% INFERRED · 0% AMBIGUOUS · INFERRED: 111 edges (avg confidence: 0.9)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `e09823f1`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- test_setup_ollama_config.py
- test_ingest.py
- test_convert.py
- test_doctor.py
- test_setup_qdrant.py
- test_setup_base.py
- FakeQdrant
- test_hooks_changelog.py
- properties
- doctor.py
- ingest.py
- qdrant_ctl.py
- cerebro_cli.py
- resolve
- launcher.py
- test_launcher.py
- test_mcp_cerebro.py
- test_setup_modalita.py
- test_setup_venv.py
- test_config.py
- test_hooks_snapshot.py
- test_secrets.py
- config.py
- secrets.py
- setup.py
- Client
- test_hook_runtime.py
- test_hooks_context.py
- test_qdrant_ctl.py
- test_qdrant.py
- mcp/cerebro.py
- Ctx
- test_mcp_rpc.py
- hooks/__init__.py
- test_packaging.py
- test_cycle.py
- test_hooks_qdrant_start.py
- test_mcp_db.py
- test_qdrant_start.py
- ._installa
- qdrant.py
- test_embed.py
- changelog.py
- test_instructions.py
- test_status.py
- guardrail.py
- test_amb02_protezione.py
- chiama
- test_runtests.py
- Amb
- db.py
- test_guardrail.py
- test_registry.py
- cycle.py
- EmbedError
- test_rules.py
- QdrantError
- Passo
- test_home.py
- registry.py
- status.py
- rpc.py
- test_skills_cycle.py
- config_schema.py
- graph.py
- qdrant_start.py
- test_hooks_json.py
- test_skills_support.py
- cli.py
- context.py
- atomic_write_text
- test_bug_03_limit_fuori_intervallo
- Esito
- test_db_postgres.py
- test_pr.py
- pr.py
- Log
- AmbienteQdrant
- Ambiente
- write
- Plan — [Feature / bug fix name]
- Task sheet — [Task title]
- Piano — [Nome feature / bug fix]
- Scheda task singolo — [Titolo task]
- test_bench_cerebro.py
- test_probe_mcp.py
- test_cli.py
- test_graph.py
- embed.py
- amb02.py
- test_cerebro_cli.py
- test_fake_ollama.py
- test_templates.py
- home.py
- ._config
- QdrantTestClient
- test_agents.py
- test_marcatori.py
- Installazione
- limet2-copilot/plugin.json
- rimuovi
- Bug report — [Short title of the defect]
- Bug report — [Titolo breve del difetto]
- Change proposal — [Capability/change name]
- Proposta di modifica — [Nome capability/change]
- Test plan — [Feature / bug fix / task name]
- Piano di test — [Nome feature / bug fix / task]
- properties
- Registro
- Installation
- prefixes
- limet2/__init__.py
- runtests.py
- Code conventions — [Project name]
- Convenzioni di codice — [Nome progetto]
- FakeOllama
- test_ingest_stabilita.py
- test_mcp_stdio.py
- chiama
- README.md
- Technical design — [Capability/change name]
- Disegno tecnico — [Nome capability/change]
- test_bench_hooks.py
- $defs
- test_ci_workflow.py
- corpo
- ErroreDb
- [0.2.0] - 2026-12-18 (pre-release: workflow)
- Architecture overview — [Project name]
- Panoramica dell'architettura — [Nome progetto]
- Spec — Capability: [capability-name]
- Specifica — Capability: [nome-capability]
- ProtectedCollectionError
- mcp.schema.json
- env
- ambiente_qdrant.py
- url
- test_dipendenze.py
- Ambiente
- FintaConnessione
- parametrize
- test_update_qdrant_lock.py
- chunk_ids
- mcp/__init__.py
- Codebase analysis — advanced agent playbook
- Analisi della codebase — playbook avanzato per l'agente
- Archive entry — [Feature / bug fix name]
- Voce di archivio — [Nome feature / bug fix]
- Manual e2e verification — [Feature / bug fix name]
- Verifica e2e manuale — [Nome feature / bug fix]
- test_launcher_windows.py
- Ambiente
- test_probe_hooks.py
- update_qdrant_lock.py
- Contribuire
- Module/project map — [Workspace name]
- Non-technical summary — [Feature / bug fix name]
- Mappa dei moduli/progetti — [Nome workspace]
- Sintesi non tecnica — [Nome feature / bug fix]
- Test execution — [Feature / bug fix / task name]
- Esecuzione test — [Nome feature / bug fix / task]
- sseServer
- leggi_collezioni
- properties
- test_mcp_json.py
- test_probe_ciclo.py
- impronta
- _opener
- S1Prerequisiti
- Task list — [Feature / bug fix name]
- Elenco task — [Nome feature / bug fix]
- probe-ciclo-plugin/plugin.json
- probe_hook.py
- probe-plugin/plugin.json
- FakeQdrant
- test_setup_completo.py
- paragrafo
- Terminale
- limet_hook.py
- Glossary — [Project / domain]
- Glossario — [Progetto / dominio]
- stdioServer
- vettore
- test_cerebro_qdrant.py
- collega
- copilot-instructions.md
- uv
- test_linked_modello_diverso
- dati_utente
- fixture
- amb
- test_rate_salvato_solo_con_32_embedding
- limet-rules.md
- schemas/README.md
- test_projects_add
- test_projects_add_errori_exit_2
- test_remove_non_cancella_collection
- test_ingest_riepilogo
- test_slug_sconosciuto_exit_2
- test_ollama_spento_exit_3
- test_force_sotto_soglia_non_chiede
- test_force_rate_sconosciuta_soglia_sui_chunk
- test_progress_misura_il_ritmo
- test_force_esattamente_alla_soglia_non_chiede
- test_nessuna_scrittura_fuori_dal_previsto
- test_chunking
- test_docs_vuoto_errore
- test_search_limit
- test_linked_mancante_in_errors
- test_initialize_senza_connessioni
- test_gia_attivo_non_avviare
- test_tools_list_tre
- limet2-copilot

## God Nodes (most connected - your core abstractions)
1. `Ctx` - 62 edges
2. `passo()` - 46 edges
3. `Esito` - 40 edges
4. `corpo()` - 37 edges
5. `cerca()` - 35 edges
6. `esegui()` - 35 edges
7. `make_ctx()` - 31 edges
8. `post()` - 31 edges
9. `Client` - 30 edges
10. `resolve()` - 30 edges

## Surprising Connections (you probably didn't know these)
- `test_from_config()` --uses--> `Embedder`  [INFERRED]
  tests/unit/test_embed.py → plugins/limet2-copilot/lib/limet2/embed.py
- `test_host_remoto_avvisa_host_locale_no()` --uses--> `Embedder`  [INFERRED]
  tests/unit/test_embed.py → plugins/limet2-copilot/lib/limet2/embed.py
- `test_modello_con_tag_presente()` --uses--> `Embedder`  [INFERRED]
  tests/unit/test_embed.py → plugins/limet2-copilot/lib/limet2/embed.py
- `test_400_senza_lunghezza_non_dimezza()` --uses--> `EmbedError`  [INFERRED]
  tests/unit/test_embed.py → plugins/limet2-copilot/lib/limet2/embed.py
- `test_errore_4xx_senza_retry()` --uses--> `EmbedError`  [INFERRED]
  tests/unit/test_embed.py → plugins/limet2-copilot/lib/limet2/embed.py

## Import Cycles
- None detected.

## Communities (233 total, 25 thin omitted)

### Community 0 - "test_setup_ollama_config.py"
Cohesion: 0.05
Nodes (72): Amb, ambiente_pulito(), home(), ollama(), passi_finti(), passo(), _problema(), fixture (+64 more)

### Community 1 - "test_ingest.py"
Cohesion: 0.05
Nodes (61): corpo(), paragrafo(), parola(), Incremental ingest against fake Qdrant and fake Ollama (T24: U130, U131,…, U131: the ``source`` index is there after an ingest, also when the collection…, U154: a missing, broken or incomplete manifest counts as absent and the ingest…, U156 (RF-50 d): a second run without changes converts nothing and embeds…, The collection is the source of truth: a manifest that says "done" is not… (+53 more)

### Community 2 - "test_convert.py"
Cohesion: 0.07
Nodes (61): candidates(), _convert(), ConvertError, ConvertResult, _epub(), extract_image_names(), _figure_name(), is_excluded() (+53 more)

### Community 3 - "test_doctor.py"
Cohesion: 0.07
Nodes (47): BaseHTTPRequestHandler, add_project(), by_id(), _Client, _Conn, _ctx_factory(), _Embedder, env() (+39 more)

### Community 4 - "test_setup_qdrant.py"
Cohesion: 0.07
Nodes (49): amb(), Ambiente, home(), installato(), passo(), fixture, parametrize, Path (+41 more)

### Community 5 - "test_setup_base.py"
Cohesion: 0.06
Nodes (39): finto_run(), home(), lancia(), fixture, parametrize, Path, skipif, Setup base tests: options, isolation, S1, S2, --check (ST-03, ST-04, ST-05;… (+31 more)

### Community 6 - "FakeQdrant"
Cohesion: 0.06
Nodes (24): albero_plugin_invariato(), _disponibile(), fake_ollama(), fake_qdrant(), _in_ci(), limet2_home_tmp(), no_real_qdrant_spawn(), fixture (+16 more)

### Community 7 - "test_hooks_changelog.py"
Cohesion: 0.12
Nodes (47): _break_writes(), _cache_queue(), home(), paths_in_log(), post(), project(), fixture, parametrize (+39 more)

### Community 8 - "properties"
Cohesion: 0.04
Nodes (46): name, additionalProperties, type, additionalProperties, properties, type, description, type (+38 more)

### Community 9 - "doctor.py"
Cohesion: 0.13
Nodes (42): Check, check_config(), check_data_dir(), check_db(), check_graphify(), check_instructions(), check_ollama(), check_plugin() (+34 more)

### Community 10 - "ingest.py"
Cohesion: 0.12
Nodes (44): _cfg(), _check_collection(), _check_header(), chunk(), _client(), _emit(), Estimate, _header() (+36 more)

### Community 11 - "qdrant_ctl.py"
Cohesion: 0.11
Nodes (42): build_command(), _child_env(), _http_get(), _is_ours(), _log_tail(), _opener(), _pid_path(), port_free() (+34 more)

### Community 12 - "cerebro_cli.py"
Cohesion: 0.17
Nodes (35): Namespace, build_parser(), _check_ollama(), CliError, _config(), _confirm(), _count(), _ensure_qdrant() (+27 more)

### Community 13 - "resolve"
Cohesion: 0.12
Nodes (34): candidates(), _parts(), ProjectError, Any, Exception, Path, PathLike, Resolve which registered project an MCP server refers to (ML-06). Standard… (+26 more)

### Community 14 - "launcher.py"
Cohesion: 0.12
Nodes (32): Run ``python -m limet2.cli <command>`` with the plugin venv; a missing…, run_in_venv(), HomePaths, Every path of the LIMET2_HOME layout (TECN section 9.7)., build_command(), build_env(), check_env(), graph_file() (+24 more)

### Community 15 - "test_launcher.py"
Cohesion: 0.08
Nodes (28): amb(), avvia(), _fallisce(), _lancia(), lancia_script(), fixture, Launcher tests (ML-02…ML-05, GF-01 command; BUG-12, BUG-34, BUG-36)., A fake plugin and a fake installed home; no real process is started by default. (+20 more)

### Community 16 - "test_mcp_cerebro.py"
Cohesion: 0.09
Nodes (33): cerca(), Tests of the MCP server ``cerebro`` (SPEC-cerebro-server CS-01…CS-07)., U64: the result has only the documented fields: no vector and no paths on disk., U66: the answer has ``project``, ``results`` and ``errors``; the project comes…, BUG-03/33: a folder that matches no project is an error, never the first…, U71: the results of the linked project are there too, each one with its…, U72: ``include_linked: false`` searches only the project., U74: the links of a linked project are not followed. (+25 more)

### Community 18 - "test_setup_venv.py"
Cohesion: 0.12
Nodes (29): Finto, home(), lancia(), marcatore(), fixture, Path, U28: setup S3 (uv sync) and S4 (Graphify check, environment marker), ST-06. A…, Fake uv and venv: ``uv sync`` creates the venv files, venv python answers the… (+21 more)

### Community 19 - "test_config.py"
Cohesion: 0.07
Nodes (14): ambiente_pulito(), home(), metti_config(), fixture, parametrize, Path, Configuration tests (CD-03, CD-04; RF-40; BUG-24, BUG-25, BUG-36)., test_bug_25_yaml_malformato_con_riga() (+6 more)

### Community 20 - "test_hooks_snapshot.py"
Cohesion: 0.11
Nodes (33): compact(), _env(), free(), home(), inp_of(), make_project(), project(), fixture (+25 more)

### Community 21 - "test_secrets.py"
Cohesion: 0.10
Nodes (24): file_segreti(), home(), fixture, parametrize, Path, skipif, Secrets tests (CD-05; DEC-24; OPT-41; TST-25; DC-04; DC-08)., residui() (+16 more)

### Community 22 - "config.py"
Cohesion: 0.10
Nodes (41): Node, Change, _coerce_env(), ConfigError, defaults(), diff(), _leaf_lines(), list_backups() (+33 more)

### Community 23 - "secrets.py"
Cohesion: 0.13
Nodes (34): env_name(), ``infra.qdrant.url`` -> ``LIMET2_INFRA__QDRANT__URL`` (DC-04)., _acl_entries(), _acl_principals(), _check_key(), _check_value(), _load(), _path() (+26 more)

### Community 24 - "setup.py"
Cohesion: 0.08
Nodes (31): analizza(), _da_file(), _da_variabile(), _fine_valida(), leggi_infra(), _nome_completo(), nome_variabile(), _opener() (+23 more)

### Community 25 - "Client"
Cohesion: 0.12
Nodes (16): Client, Any, Minimal Qdrant REST client. One instance per URL; no state besides the settings., Send a request and return the ``result`` field. Retries network errors and 5xx., Dimension of the unnamed vector of an existing collection, or ``None``., Create the collection (cosine distance) and its ``source`` index. True if…, Idempotent: Qdrant accepts the same index twice., Only for tests: no server or command line calls it (RF-53). (+8 more)

### Community 26 - "test_hook_runtime.py"
Cohesion: 0.11
Nodes (21): home(), _load_trampoline(), _pre(), fixture, parametrize, T34: hook runtime — trampoline, payload parser, log and venv-side dispatch…, _run(), test_eventi_inoltrati_senza_venv_restano_muti() (+13 more)

### Community 27 - "test_hooks_context.py"
Cohesion: 0.15
Nodes (29): _env(), home(), mark_env_ok(), project(), fixture, T36: session context from sessionStart (U283…U294)., register(), start() (+21 more)

### Community 28 - "test_qdrant_ctl.py"
Cohesion: 0.12
Nodes (29): ambiente(), attendi(), avvia(), estraneo(), libera_porta(), fixture, parametrize, Path (+21 more)

### Community 29 - "test_qdrant.py"
Cohesion: 0.14
Nodes (20): cl(), col(), punto(), fixture, Qdrant REST client against the fake server (T21: U40…U46, U59 and friends)., OPT-57: reduced payload, no vector, no ``image_paths``., BUG-40: 600 points go out as 256, 256, 88., test_503_persistente_dopo_i_tentativi() (+12 more)

### Community 30 - "mcp/cerebro.py"
Cohesion: 0.13
Nodes (17): Config, Effective values and where each one comes from (``default``, ``file`` or…, _limit(), _no_index(), Any, Client, Embedder, _qdrant_message() (+9 more)

### Community 31 - "Ctx"
Cohesion: 0.15
Nodes (27): _cancella_home(), _conferme(), _controlla_purge(), Ctx, disinstalla(), _e_collegamento(), esegui_passi(), _ferma_qdrant() (+19 more)

### Community 32 - "test_mcp_rpc.py"
Cohesion: 0.11
Nodes (20): _atteso(), chiedi(), _eco(), log(), fixture, JSON-RPC server tests (CS-01; U31…U36)., _rotto(), server() (+12 more)

### Community 33 - "hooks/__init__.py"
Cohesion: 0.10
Nodes (24): Handler, HookInput, log(), parse(), Path, Hook input/output plumbing shared by the trampoline and the venv side (HK-01,…, A hook payload in one shape, whatever the CLI (camelCase) or the other hook set…, Normalize a payload; None for empty, malformed or non-object input. (+16 more)

### Community 34 - "test_packaging.py"
Cohesion: 0.12
Nodes (23): _check_ignore(), _claude_md_in_radice(), _errore_tag(), _json(), _problemi_contributing(), Path, skipif, Repository packaging tests (TST-13): tree, catalog, manifest, versions, no… (+15 more)

### Community 35 - "test_cycle.py"
Cohesion: 0.16
Nodes (27): append_registry_row(), find_active_task_list(), Path, Append ``row`` at the end of the change-log section, atomically and under a…, Most recently modified ``limet/changes/*/TASK_LIST.md``, else…, registry_lock(), _ciclo(), Path (+19 more)

### Community 36 - "test_hooks_qdrant_start.py"
Cohesion: 0.11
Nodes (14): clean_memory(), env(), FakeCtl, hook_input(), fixture, parametrize, Qdrant start from sessionStart (T38: U306…U315, HK-09, Q-H1 = b)., spawned() (+6 more)

### Community 37 - "test_mcp_db.py"
Cohesion: 0.13
Nodes (20): esegui(), Server ``db`` (T26): DB-01…DB-05 con una connessione finta. PostgreSQL vero in…, test_chiusura_che_fallisce_non_cambia_il_risultato(), test_colonne_duplicate(), test_commento_finale(), test_eccezione_inattesa_messaggio_generico(), test_limit_esatto_non_tronca(), test_limit_tronca() (+12 more)

### Community 38 - "test_qdrant_start.py"
Cohesion: 0.15
Nodes (22): ambiente(), esegui(), FakeCtl, fixture, Lazy start of the managed Qdrant (T21: U76…U81, CS-05, DC-07). A fake…, The loser's start fails, but the winner's process answers /readyz: no error., With the real ``qdrant_ctl`` a foreign process on the port is neither reused…, Stands in for ``qdrant_ctl``: records the calls and decides what they return. (+14 more)

### Community 39 - "._installa"
Cohesion: 0.11
Nodes (17): asset_qdrant(), AssetQdrant, chiave_piattaforma(), _controlla_nome(), _estrai(), Infra, _Piano, Download, verify, extract. Returns an ERRORE ``Esito``, or None on success.… (+9 more)

### Community 40 - "qdrant.py"
Cohesion: 0.20
Nodes (13): _binary(), _check(), _detail(), ensure_running(), forget(), _plugin_lock(), Path, Qdrant REST client and lazy start of the managed instance (PR-01, PR-04,… (+5 more)

### Community 41 - "test_embed.py"
Cohesion: 0.09
Nodes (21): emb(), pause(), porta_chiusa(), fixture, Ollama embedding client against the fake server (T22: U47…U58 and friends)., A 400 about the length halves the batch down to the single text, which then…, Records the retry waits instead of sleeping., BUG-32: only ``/api/embed`` is ever called. (+13 more)

### Community 42 - "changelog.py"
Cohesion: 0.17
Nodes (23): apply_queue(), enqueue(), _entries(), extract(), make_row(), on_post_tool_use(), on_session_start(), project_root() (+15 more)

### Community 43 - "test_instructions.py"
Cohesion: 0.12
Nodes (22): Return the block, markers included, with ``\\n`` line ends and no trailing…, render_block(), limet(), fixture, parametrize, Tests of the instruction blocks (CL-10; T49, U401…U412)., test_u401_il_blocco_e_tra_marcatori_e_nomina_i_tool_mcp(), test_u402_il_blocco_non_contiene_comandi_o_nomi_obsoleti() (+14 more)

### Community 44 - "test_status.py"
Cohesion: 0.14
Nodes (21): _ciclo(), parametrize, Path, _raccomandazione(), T44: read-only cycle status and next-command recommendation (U326…U342)., _tabella(), test_u327_conteggio_fatti_su_totali_esatto(), test_u328_task_in_corso_riportato_e_consigliato() (+13 more)

### Community 45 - "guardrail.py"
Cohesion: 0.16
Nodes (22): _analyze(), command_of(), decide(), evaluate(), exe_name(), _git_args(), _is_build(), _is_destructive() (+14 more)

### Community 46 - "test_amb02_protezione.py"
Cohesion: 0.11
Nodes (9): AMB-02 protection tests (AC-02): the client only touches its own collections,…, tmp/plugins/limet2-copilot/ + tmp/tests/ with a copy of the conftest, as in the…, _sessione_con_plugin(), test_albero_plugin_invariato_passa_se_nulla_cambia(), test_client_http_ignora_il_proxy_dell_ambiente(), test_snapshot_ignora_collection_di_test(), test_snapshot_rileva_modifica(), test_snapshot_tollera_collection_rimossa_tra_le_due_chiamate() (+1 more)

### Community 47 - "chiama"
Cohesion: 0.12
Nodes (16): chiama(), ``(isError, data)`` of a tool call; the raw response if it is a protocol error., U68: an existing empty collection answers 0 points, not an error., U70: over 1000 sources the list is cut and says so., U83: ``cerebro_ingest`` does not exist; the server answers with the protocol…, U85: a broken config.yaml is an error that names the file and the line., The server only reads: the home is the same after the calls., test_avvio_al_primo_uso() (+8 more)

### Community 48 - "test_runtests.py"
Cohesion: 0.22
Nodes (22): _ciclo(), _esegui(), _log_dir(), parametrize, Path, T45: compact test runner that records the outcome in the active cycle…, test_u343_ok_registra_esito_e_cancella_il_log(), test_u344_fail_propaga_il_codice_e_conserva_raw_log() (+14 more)

### Community 49 - "Amb"
Cohesion: 0.13
Nodes (10): Amb, Path, An installed, aligned environment: venv with marker, Qdrant binaries, Qdrant…, A fake plugin, uv, curl, Qdrant process and Qdrant HTTP API, with an injectable…, test_purge_controlli_sulla_cartella(), test_purge_residui_non_cancellabili(), test_purge_ricontrolla_la_cartella_dopo_le_conferme(), test_repair_binario_di_un_altra_versione_e_reinstallato() (+2 more)

### Community 50 - "db.py"
Cohesion: 0.07
Nodes (41): BaseException, _block_comment_end(), build_server(), check_statement(), _escape_string(), first_keyword(), _is_db_error(), _is_ident() (+33 more)

### Community 51 - "test_guardrail.py"
Cohesion: 0.14
Nodes (13): _deny(), parametrize, T33: guardrail rules and command analysis (U210…U252)., test_build_test_bloccati(), test_comando_vuoto_o_non_stringa(), test_distruttivi_bloccati(), test_effetti_persistenti_bloccati(), test_env_e_percorso_eseguibile() (+5 more)

### Community 52 - "test_registry.py"
Cohesion: 0.15
Nodes (18): home(), progetto(), fixture, parametrize, Path, radice(), Project registry tests (CD-06; DEC-14; MAP-24; BUG-24)., test_aggiunta_e_formato_file() (+10 more)

### Community 53 - "cycle.py"
Cohesion: 0.14
Nodes (20): _clean(), find_registry_section(), LockTimeout, _normalize_id(), _normalize_status(), parse_tasks(), Exception, Cycle state: the active TASK_LIST, its tasks and its change-log section (HK-04,… (+12 more)

### Community 54 - "EmbedError"
Cohesion: 0.17
Nodes (13): Embedder, EmbedError, Exception, One vector per text, in order. ``kind`` is ``document`` or ``query`` (it picks…, Load the model with a one-word embedding (used by the command line before the…, Internal: a 400 that says the text exceeds the model's context., An Ollama failure. ``batch`` is the 0-based index of the failing batch, if any., Embeds texts with one Ollama model. Holds only settings. (+5 more)

### Community 55 - "test_rules.py"
Cohesion: 0.13
Nodes (18): The rules as the bullet list used in the block and in ``rules/limet-rules.md``., render_rules(), project(), fixture, parametrize, Path, r1_violations(), Tests of the always-on rules (CL-09; T51, U416…U420) and of the doctor check on… (+10 more)

### Community 56 - "QdrantError"
Cohesion: 0.18
Nodes (11): Exception, QdrantError, A Qdrant failure. ``status`` is the HTTP status, or ``None`` for network errors., porta_chiusa(), Connection refused is not retried: no waits, one attempt., test_400_senza_retry(), test_404_senza_retry(), test_attese_di_ritentativo() (+3 more)

### Community 57 - "Passo"
Cohesion: 0.13
Nodes (11): _coda(), _con_dipendenza(), passi_per_modo(), Passo, R1Ambiente, Run the full doctor with the venv interpreter. Returns the report lines and its…, Fresh step objects for ``--sync`` and ``--repair``; ``--check`` and the default…, S2Cartelle (+3 more)

### Community 58 - "test_home.py"
Cohesion: 0.10
Nodes (10): ambiente_pulito(), _collegamento_a_cartella(), fixture, parametrize, Path, LIMET2_HOME resolution and layout tests (CD-01, CD-02; TST-01, TST-16, TST-22)., Create a directory link; on Windows fall back to a junction, which needs no…, test_resolve_collegamento_verso_il_plugin_rifiutato() (+2 more)

### Community 59 - "registry.py"
Cohesion: 0.21
Nodes (19): unflatten(), add(), _check_project(), load(), Any, Exception, Path, Project registry: ``projects.json`` (CD-06). Standard library only. The… (+11 more)

### Community 60 - "status.py"
Cohesion: 0.15
Nodes (16): cycle_documents(), last_test_outcome(), list_task_lists(), ``ok`` or ``fail`` from the last ``Test outcome … OK|FAIL`` line of…, UTF-8 text of ``path``; None when unreadable, not UTF-8 or larger than…, All ``limet/changes/*/TASK_LIST.md``, most recently modified first (same order…, Names of the Markdown documents present in a cycle folder, sorted., read_text() (+8 more)

### Community 61 - "rpc.py"
Cohesion: 0.10
Nodes (29): build_server(), main(), Path, PathLike, The ``cerebro`` server. ``environ``, ``cwd`` and ``ensure_running`` are…, main(), build_server(), main() (+21 more)

### Community 62 - "test_skills_cycle.py"
Cohesion: 0.22
Nodes (18): command_lines(), frontmatter(), parametrize, Tests of the cycle skills (CL-06; T53, U428…U441)., read(), test_u429_frontmatter_con_nome_uguale_alla_cartella_e_descrizione_con_quando_usarla(), test_u430_nessuna_skill_del_ciclo_limita_gli_strumenti_o_disattiva_il_modello(), test_u431_i_comandi_usano_la_forma_di_cl_01_6() (+10 more)

### Community 63 - "config_schema.py"
Cohesion: 0.15
Nodes (9): check_type(), check_value(), Key, _one_of(), Any, Single source of truth for every configuration key (CFG-01 ... CFG-08, CD-03).…, Return the broken rule, or None if ``value`` has the right type., Return the broken rule for ``value`` (type first, then the key rule). (+1 more)

### Community 64 - "graph.py"
Cohesion: 0.16
Nodes (18): environment_version(), graph_json(), GraphError, is_stale(), marker_path(), Any, Exception, Path (+10 more)

### Community 65 - "qdrant_start.py"
Cohesion: 0.19
Nodes (18): _command(), detach_kwargs(), _is_local(), _lib_dir(), main(), on_session_start(), Any, Path (+10 more)

### Community 66 - "test_hooks_json.py"
Cohesion: 0.16
Nodes (16): entries(), hook_payload(), fixture, skipif, T39: hooks.json, packaging and coexistence (U305, U316…U322; HK-10, HK-11,…, run_powershell(), spec(), test_coesistenza_due_scritture_una_riga() (+8 more)

### Community 67 - "test_skills_support.py"
Cohesion: 0.20
Nodes (16): frontmatter(), parametrize, Tests of the support skills (CL-06.9, CL-06.10; T54, U442…U452)., read(), script_lines(), test_skill_con_comandi_vieta_il_cambio_di_cartella(), test_u443_frontmatter_con_nome_uguale_alla_cartella_e_descrizione_con_quando_usarla(), test_u444_disable_model_invocation_solo_dove_previsto() (+8 more)

### Community 68 - "cli.py"
Cohesion: 0.20
Nodes (17): _doctor(), _instructions(), main(), _pr(), Path, Command line of the LIMET cycle tools (CL-01; RF-31). ``scripts/limet.py`` is a…, Run a command in this process., Entry of ``scripts/limet.py``: standard-library commands here, the rest in the… (+9 more)

### Community 69 - "context.py"
Cohesion: 0.22
Nodes (17): in_progress_task(), open_tasks(), Task, build(), _cycle_lines(), on_session_start(), plugin_root(), _project() (+9 more)

### Community 70 - "atomic_write_text"
Cohesion: 0.20
Nodes (16): atomic_write_text(), Path, Atomic file writes shared by config, registry and secrets (CD-04, CD-06).…, Write ``text`` to ``path`` through a temporary file and a rename. The temporary…, ``os.replace`` retried briefly: on Windows a scanner can hold the file for a…, _replace_with_retry(), build(), inject() (+8 more)

### Community 71 - "test_bug_03_limit_fuori_intervallo"
Cohesion: 0.29
Nodes (7): parametrize, U62: an invalid ``limit`` is an error that names the range; nothing is searched., U63: an empty or non-text query is an error before any connection., U69: a project that was never indexed gets the remedy, not "0 points"., test_bug_03_limit_fuori_intervallo(), test_bug_44_collection_assente(), test_query_vuota()

### Community 72 - "Esito"
Cohesion: 0.24
Nodes (7): Esito, _json_o_nulla(), R2Binario, Names of the installed models; None if nothing answers; an Esito if the answer…, Ollama does not answer. Returns the outcome to stop with, or None if it was…, (asset, binary, status) or an ``Esito`` when there is nothing to verify or it…, S6Ollama

### Community 73 - "test_db_postgres.py"
Cohesion: 0.18
Nodes (17): chiama(), fixture, parametrize, I05: the ``db`` server on a real PostgreSQL (marker ``postgres``). It only…, A table created with a writer connection; dropped at the end., server(), tabella(), test_autenticazione_errata_senza_password() (+9 more)

### Community 74 - "test_pr.py"
Cohesion: 0.23
Nodes (17): output(), fixture, T47: pr, the offline PR description (CL-05; U381-U390)., root(), run(), section(), test_u381_tutte_le_sezioni_con_il_contenuto_dei_documenti(), test_u382_file_toccati_senza_duplicati_e_con_pipe_protette() (+9 more)

### Community 75 - "pr.py"
Cohesion: 0.20
Nodes (16): Pattern, build(), _cell(), _find(), main(), _plain(), Path, Pull request description of a LIMET cycle (CL-05; RF-45, UC-18). Standard… (+8 more)

### Community 76 - "Log"
Cohesion: 0.13
Nodes (8): _Avanzamento, Log, Exception, Another setup holds ``setup.lock``., Turns the events of ``/api/pull`` into a few log lines (one per phase, then…, Writes to stdout and, once attached, to the log file. Lines before that are…, Stop writing to the log file (``--purge`` deletes the folder that holds it)., SetupInCorso

### Community 77 - "AmbienteQdrant"
Cohesion: 0.18
Nodes (5): AmbienteQdrant, Path, ``(isError, data)`` of ``cerebro_search``., Best effort: the session cleanup of ``qdrant_test_client`` removes what is left., ``reale=True``: ``ollama`` only needs ``.url`` and the model, dimension and…

### Community 78 - "Ambiente"
Cohesion: 0.12
Nodes (8): amb(), Ambiente, Client, fixture, Path, U152: the same relative file in two different roots has the same ids., senza_attese(), test_id_senza_percorso_assoluto()

### Community 79 - "write"
Cohesion: 0.19
Nodes (15): apply(), InstructionsError, main(), _newline(), Exception, Path, Instruction blocks for the agent targets (CL-10; RF-26). ``limet.py…, Write the block for ``target`` under ``root``; return the file and whether it… (+7 more)

### Community 80 - "Plan — [Feature / bug fix name]"
Cohesion: 0.12
Nodes (15): 1. Objective, 2. Scope, 3. Current state (preliminary analysis), 4. Open contextual questions, 5. Proposed approach, 6. Todo/activity list, 7. Verification strategy (mandatory), 8. Risks and impacts (+7 more)

### Community 81 - "Task sheet — [Task title]"
Cohesion: 0.12
Nodes (15): 0. Summary, 1. Task description, 2. Context gathered, 3. Contextual question (if any), 4. Proposed/applied solution, 5.1 Unit tests, 5.2 E2e tests, 5. Test strategy (mandatory) (+7 more)

### Community 82 - "Piano — [Nome feature / bug fix]"
Cohesion: 0.12
Nodes (15): 1. Obiettivo, 2. Perimetro (scope), 3. Stato attuale (analisi preliminare), 4. Domande contestuali aperte, 5. Approccio proposto, 6. Todo/elenco attività, 7. Strategia di verifica (obbligatoria), 8. Rischi e impatti (+7 more)

### Community 83 - "Scheda task singolo — [Titolo task]"
Cohesion: 0.12
Nodes (15): 0. Sintesi, 1. Descrizione del task, 2. Contesto raccolto, 3. Domanda contestuale (se presente), 4. Soluzione proposta/applicata, 5.1 Unit test, 5.2 Test e2e, 5. Strategia di test (obbligatoria) (+7 more)

### Community 84 - "test_bench_cerebro.py"
Cohesion: 0.18
Nodes (15): domanda(), _percentile(), B01 (TST-21): performance of the cerebro on the reference machine (SPEC-…, One paragraph changed at the same length in 100 chunks: at most 5 embeddings., ``sources`` (what ``cerebro_list`` uses) on 5,529 points with synthetic vectors., Evict the model from memory (the real Ollama is shared; it reloads on the next…, A realistic question: a few words of a paragraph (embedding time grows with the…, First (cold) search and p95 of the following ones over three collections, with… (+7 more)

### Community 85 - "test_probe_mcp.py"
Cohesion: 0.17
Nodes (11): _espanso(), gestisci(), main(), Probe MCP server (ML-07, T17): tells what Copilot CLI hands to a plugin MCP…, Return the JSON-RPC response for a message, or None for notifications., risposta_probe_env(), _chiama(), probe_mcp: the GAP-09 / GAP-10 probe server (ML-07, U30). (+3 more)

### Community 86 - "test_cli.py"
Cohesion: 0.19
Nodes (12): limet(), fixture, T48: limet.py trampoline and cli (CL-01; U391-U400)., test_u391_il_trampolino_gira_con_la_sola_libreria_standard(), test_u392_venv_mancante_messaggio_con_il_comando_del_setup_ed_exit_2(), test_u393_json_e_un_solo_oggetto(), test_u394_sottocomando_sconosciuto_o_mancante_exit_2_help_exit_0(), test_u395_progetto_da_slug_da_qualunque_cartella_e_slug_sconosciuto() (+4 more)

### Community 87 - "test_graph.py"
Cohesion: 0.18
Nodes (11): ambiente(), home(), fixture, parametrize, GF-02: marcatore della versione Graphify per progetto (U125…U128)., test_ambiente_senza_versione_vale_vecchio(), test_marcatore_aggiornato(), test_marcatore_assente() (+3 more)

### Community 88 - "embed.py"
Cohesion: 0.15
Nodes (14): base_name(), _detail(), ollama_status(), _opener(), _origin(), OpenerDirector, The single client of Ollama: embeddings and processor status (PR-02, PR-03).…, What ``GET /api/ps`` says about the model (RF-51). Never raises. ``processor``:… (+6 more)

### Community 89 - "amb02.py"
Cohesion: 0.18
Nodes (12): impronta_albero(), lancia_pytest_isolato(), _postgres_raggiungibile(), Path, AMB-02 test support: protected Qdrant client, collection snapshot, plugin tree…, Run ``sorgente`` as a test in ``cartella`` with a copy of pytest.ini,…, Relative path -> SHA-256 for every file under ``radice``., Return (available, reason when not). (+4 more)

### Community 91 - "test_fake_ollama.py"
Cohesion: 0.23
Nodes (13): _avvia(), _http(), parametrize, fake_ollama: the stub that stands in for Ollama in tests (AC-01, TECN §10.1)., test_avvio_da_riga_di_comando_con_porta(), test_embed_deterministico_768(), test_embed_testo_singolo_e_vettore(), test_home_tmp_con_spazi_e_non_ascii() (+5 more)

### Community 92 - "test_templates.py"
Cohesion: 0.24
Nodes (12): headings(), normalize(), path_of(), parametrize, Path, Tests of the bundled templates (CL-07; T55, U453…U458)., (level, title) of every heading outside fenced code blocks., test_u453_ogni_template_e_nella_skill_che_lo_usa_in_it_e_en() (+4 more)

### Community 93 - "home.py"
Cohesion: 0.18
Nodes (11): ensure_dirs(), HomeError, _is_inside(), Exception, Path, Resolution and layout of LIMET2_HOME, the folder that holds all user state…, Create LIMET2_HOME and the S2 folders; safe to repeat., LIMET2_HOME is not usable. (+3 more)

### Community 94 - "._config"
Cohesion: 0.20
Nodes (9): ambiente_figli(), esegui_comando(), esegui_installatore(), Run ``limet2.config`` with the venv interpreter: the schema stays in one place…, Environment for child processes: no Python/conda/Qdrant overrides, proxies kept., Run a command with the cleaned environment. A missing program gives returncode…, Run an installer with the terminal of the user (it may ask for a password).…, Risultato (+1 more)

### Community 95 - "QdrantTestClient"
Cohesion: 0.24
Nodes (3): QdrantTestClient, Delete only this session's collections. Return their names., Qdrant REST client that only accepts ``CRB_l2c_test_<run>_<suffix>`` names.

### Community 96 - "test_agents.py"
Cohesion: 0.23
Nodes (11): parse(), parametrize, Path, Tests of the LIMET agents (CL-08; T52, U421…U427)., Split a ``.agent.md`` into its frontmatter (one ``key: value`` per line) and…, test_u422_frontmatter_valido_con_nome_uguale_al_file(), test_u423_strumenti_esatti_come_da_specifica(), test_u424_nessun_agente_ha_execute_ne_model() (+3 more)

### Community 97 - "test_marcatori.py"
Cohesion: 0.16
Nodes (6): _lancia(), CompletedProcess, Path, Marker and --strict-markers tests (AC-03), and the CI rule that a missing…, test_marcatori_registrati(), test_strict_markers()

### Community 98 - "Installazione"
Cohesion: 0.15
Nodes (13): Database collegato: usa un ruolo in sola lettura, Disinstallazione, Hook (automatismi), Indicizzare i documenti dal terminale, Installazione, Opzioni, Percorso A — marketplace git (consigliato), Percorso B — clone locale (+5 more)

### Community 99 - "limet2-copilot/plugin.json"
Cohesion: 0.15
Nodes (12): author, name, description, keywords, name, repository, $schema, version (+4 more)

### Community 100 - "rimuovi"
Cohesion: 0.29
Nodes (6): _PianoSync, Remove a file, a link or a folder tree. A link is removed, never followed.…, One snapshot per collection [DEDOTTO: API snapshot per collection]. Returns…, The new Qdrant did not start: remove it and restart the old one if it was…, rimuovi(), S9Qdrant

### Community 101 - "Bug report — [Short title of the defect]"
Cohesion: 0.15
Nodes (12): Bug report — [Short title of the defect], Environment, Expected behavior, Impact, Linked verification tasks, Metadata, Observed behavior, Outcome (fill in at closure) (+4 more)

### Community 102 - "Bug report — [Titolo breve del difetto]"
Cohesion: 0.15
Nodes (12): Ambiente, Analisi della causa radice, Bug report — [Titolo breve del difetto], Comportamento atteso, Comportamento osservato, Esito (da compilare a chiusura), Fix proposto, Impatto (+4 more)

### Community 103 - "Change proposal — [Capability/change name]"
Cohesion: 0.15
Nodes (12): Capabilities, Change proposal — [Capability/change name], Impact, Metadata, Modified capabilities, New capabilities, Open contextual questions, Outcome (fill in at closure, before archiving) (+4 more)

### Community 104 - "Proposta di modifica — [Nome capability/change]"
Cohesion: 0.15
Nodes (12): Capability, Capability modificate, Capability rimosse/deprecate, Cosa cambia (riepilogo), Domande contestuali aperte, Esito (da compilare a chiusura, prima dell'archiviazione), Impatto, Metadati (+4 more)

### Community 105 - "Test plan — [Feature / bug fix / task name]"
Cohesion: 0.15
Nodes (12): Cases excluded from testing (and why), Planned e2e tests, Planned unit tests, Quality self-review (mandatory — see `FRAMEWORK_MANUAL.md` §5.1), Re-runnable test commands, References, Required test data, Test 1 — [short description] (+4 more)

### Community 106 - "Piano di test — [Nome feature / bug fix / task]"
Cohesion: 0.15
Nodes (12): Ambito della verifica, Autorevisione della qualità (obbligatoria — vedi `FRAMEWORK_MANUAL.md` §5.1), Casi esclusi dal test (e perché), Chi esegue, Comandi di test rieseguibili, Dati di test necessari, Piano di test — [Nome feature / bug fix / task], Riferimenti (+4 more)

### Community 107 - "properties"
Cohesion: 0.15
Nodes (13): items, type, description, minLength, type, description, pattern, type (+5 more)

### Community 108 - "Registro"
Cohesion: 0.15
Nodes (7): amb(), Ambiente, isolato(), fixture, Path, Records the calls of the server and decides what the database answers., Registro

### Community 109 - "Installation"
Cohesion: 0.17
Nodes (12): Check, Hooks (automations), Indexing documents from the terminal, Installation, Linked database: use a read-only role, MCP servers, Option A: from the Git marketplace (recommended), Option B: from a local clone (+4 more)

### Community 110 - "prefixes"
Cohesion: 0.18
Nodes (11): prefixes(), Any, ``(document, query)`` prefixes for the configured model (PR-03). A configured…, The gemma defaults do not leak onto another model., test_gemma_con_tag_mantiene_i_prefissi(), test_modello_senza_tabella_nessun_prefisso(), test_nomic_con_predefiniti_usa_tabella(), test_prefisso_documento_gemma() (+3 more)

### Community 111 - "limet2/__init__.py"
Cohesion: 0.18
Nodes (4): punto(), I04: the REST client on the real Qdrant (marker ``qdrant``). Only…, test_client_su_qdrant_vero(), Atomic write: transient lock on the rename (Windows scanners) is retried.

### Community 112 - "runtests.py"
Cohesion: 0.24
Nodes (13): find_project_root(), The folder holding ``limet/``: ``start`` or its closest ancestor that has it,…, _append(), _execute(), _kill_tree(), main(), Path, Popen (+5 more)

### Community 113 - "Code conventions — [Project name]"
Cohesion: 0.17
Nodes (11): Anti-patterns to avoid, Change history, Code conventions — [Project name], Configuration and secrets, Error handling, Git / branch / commit conventions, Languages, frameworks and versions, Logging and observability (+3 more)

### Community 114 - "Convenzioni di codice — [Nome progetto]"
Cohesion: 0.17
Nodes (11): Anti-pattern da evitare, Configurazione e segreti, Convenzioni di codice — [Nome progetto], Convenzioni di naming, Convenzioni di test, Convenzioni git / branch / commit, Cronologia modifiche, Gestione degli errori (+3 more)

### Community 115 - "FakeOllama"
Cohesion: 0.18
Nodes (5): FakeOllama, main(), Fake Ollama for tests (TECN §10.1 "Stub"), standard library only. Endpoints:…, Answer ``status`` with ``{"error": error}`` to ``times`` ``/api/embed``…, The ``input`` list of every ``/api/embed`` request.

### Community 116 - "test_ingest_stabilita.py"
Cohesion: 0.17
Nodes (11): I07: stability of the incremental ingest on the real Qdrant (marker ``qdrant``,…, A paragraph edited without changing the length of the text, in 100 chunks., DC-14: with fixed windows, an insertion at the start moves the boundaries: the…, A ``--force`` that fails leaves the old header and the old points: the next run…, ``prune_root`` removes only the points of another root; points without ``root``…, With more sources than the facet limit, ``sources`` falls back to the scroll…, test_force_interrotto_lascia_la_vecchia_intestazione(), test_inserimento_all_inizio_ricalcola_i_successivi() (+3 more)

### Community 117 - "test_mcp_stdio.py"
Cohesion: 0.20
Nodes (11): casa_installata(), fixture, parametrize, Path, I01: the three MCP servers start through ``mcp/launch.py`` and speak MCP over…, Home with a real empty venv and the environment marker that matches the…, I01: ``initialize`` and ``tools/list`` of each server, started the way Copilot…, No marker: the server does not start and the launcher says how to install… (+3 more)

### Community 118 - "chiama"
Cohesion: 0.17
Nodes (12): chiama(), ``(isError, data)`` of a tool call; the raw response if it is a protocol error., test_db_non_abilitato(), test_host_irraggiungibile(), test_log_su_file_senza_password_ne_sql(), test_pghost_ignorato(), test_progetto_dalla_cartella_di_lavoro(), test_progetto_sconosciuto() (+4 more)

### Community 119 - "README.md"
Cohesion: 0.24
Nodes (7): Four ideas to remember, Get started, How it works: a hive, More, The LIMET cycle, What it does not do, by design, Your AI assistant is brilliant. Is it reliable?

### Community 120 - "Technical design — [Capability/change name]"
Cohesion: 0.18
Nodes (10): Accepted trade-offs, Alternative A: [name], Alternative B: [name], Alternatives considered, Design decision, Impact on testing and verification, Metadata, Open contextual questions (+2 more)

### Community 121 - "Disegno tecnico — [Nome capability/change]"
Cohesion: 0.18
Nodes (10): Alternativa A: [nome], Alternativa B: [nome], Alternative considerate, Compromessi (trade-off) accettati, Contesto tecnico, Decisione di disegno, Disegno tecnico — [Nome capability/change], Domande contestuali aperte (+2 more)

### Community 122 - "test_bench_hooks.py"
Cohesion: 0.31
Nodes (10): ambiente(), _check(), _measure(), _percentile(), fixture, parametrize, B02 (TST-21): latency of the hook processes on the reference machine (SPEC-hook…, test_latenza_evento_venv() (+2 more)

### Community 123 - "$defs"
Cohesion: 0.18
Nodes (11): $defs, headers, server, streamableHttpServer, title, type, oneOf, title (+3 more)

### Community 124 - "test_ci_workflow.py"
Cohesion: 0.33
Nodes (8): _carica(), _comandi(), CI workflow checks (SPEC-ambienti-ci AC-05): the file is read as YAML, never…, test_job_versione_solo_sui_tag(), test_matrice_due_os(), test_nessun_pull_request_target(), test_passi_obbligatori(), _trigger()

### Community 125 - "corpo"
Cohesion: 0.18
Nodes (10): corpo(), paragrafo(), parola(), U60: results by decreasing score; the exact text comes first., U65: neither the query nor the text of a chunk is written to the log (RF-20)., U67: sources with their chunks, sorted by name., ``n`` paragraphs of unique words: each one is a chunk of its own., test_list_sorgenti() (+2 more)

### Community 126 - "ErroreDb"
Cohesion: 0.18
Nodes (11): ErroreDb, Exception, Like an error of psycopg2: it has ``pgcode`` and ``diag``., test_connessione_non_aperta_non_si_chiude(), test_database_inesistente(), test_errore_di_connessione_non_riporta_il_messaggio_del_driver(), test_errore_redatto(), test_errore_sola_lettura_del_database() (+3 more)

### Community 127 - "[0.2.0] - 2026-12-18 (pre-release: workflow)"
Cohesion: 0.20
Nodes (9): [0.1.0] - 2026-12-18 (pre-release: foundation), [0.2.0] - 2026-12-18 (pre-release: workflow), Added, Added, Changelog, Fixed, Known limitations, Known limitations (+1 more)

### Community 128 - "Architecture overview — [Project name]"
Cohesion: 0.20
Nodes (9): Architectural decisions (ADR-style), Architecture overview — [Project name], Boundaries and invariants, Change history, External dependencies and integrations, High-level picture, Key components and responsibilities, Known debt / risks (+1 more)

### Community 129 - "Panoramica dell'architettura — [Nome progetto]"
Cohesion: 0.20
Nodes (9): Componenti chiave e responsabilità, Confini e invarianti, Cronologia modifiche, Debito noto / rischi, Decisioni architetturali (stile ADR), Dipendenze e integrazioni esterne, Flussi e percorsi dati principali, Panoramica dell'architettura — [Nome progetto] (+1 more)

### Community 130 - "Spec — Capability: [capability-name]"
Cohesion: 0.20
Nodes (9): Capability description, Constraints and edge cases, Metadata, Out of spec (explicitly not covered), Requirement 1: [short title], Requirement 2: [short title], Requirements, Spec — Capability: [capability-name] (+1 more)

### Community 131 - "Specifica — Capability: [nome-capability]"
Cohesion: 0.20
Nodes (9): Descrizione della capability, Fuori specifica (esplicitamente non coperto), Metadati, Requisiti, Requisito 1: [titolo breve], Requisito 2: [titolo breve], Specifica — Capability: [nome-capability], Tracciabilità verso i test (+1 more)

### Community 132 - "ProtectedCollectionError"
Cohesion: 0.24
Nodes (10): qdrant, ProtectedCollectionError, Exception, A test asked to touch a collection that is not one of its own., _chiama(), parametrize, test_albero_plugin_invariato_fallisce_se_cambia(), test_client_rifiuta_nome_protetto() (+2 more)

### Community 133 - "mcp.schema.json"
Cohesion: 0.20
Nodes (9): mcpServers, additionalProperties, description, $id, $schema, required, $schema, title (+1 more)

### Community 134 - "env"
Cohesion: 0.20
Nodes (10): PLUGIN_DATA, PLUGIN_ROOT, type, additionalProperties, propertyNames, type, additionalProperties, enum (+2 more)

### Community 135 - "ambiente_qdrant.py"
Cohesion: 0.24
Nodes (9): amb_qdrant(), amb_reale(), corpo(), paragrafo(), fixture, Shared pieces of the integration tests with the real Qdrant (I02, I03, I07).…, Project factory on the real Qdrant. Deletes its own collections at the end of…, Like ``amb_qdrant`` but with the real, shared Ollama and its default model… (+1 more)

### Community 136 - "url"
Cohesion: 0.24
Nodes (10): $ref, headers, type, url, properties, properties, const, description (+2 more)

### Community 137 - "test_dipendenze.py"
Cohesion: 0.31
Nodes (8): _controlla(), _controlla_lock(), _nome(), Pinned dependency tests (ST-01, ST-02, TST-13)., test_pyproject_vincoli(), test_pyproject_vincoli_rileva_python_dotenv(), test_qdrant_lock_formato(), test_qdrant_lock_formato_rileva_sha256_corto()

### Community 138 - "Ambiente"
Cohesion: 0.22
Nodes (5): amb(), Ambiente, fixture, Path, senza_attese()

### Community 140 - "parametrize"
Cohesion: 0.20
Nodes (10): parametrize, test_campo_mancante(), test_delete_rifiutato(), test_first_keyword(), test_limit_non_valido(), test_multi_istruzione_rifiutata(), test_parole_ammesse(), test_split_statements() (+2 more)

### Community 141 - "test_update_qdrant_lock.py"
Cohesion: 0.42
Nodes (9): _carica(), Tests for tools/update_qdrant_lock.py (U14, TST-13). The real network call is…, Simulated GitHub answer: the three wanted assets plus noise (macOS, gnu build,…, _release(), test_asset_mancante(), test_digest_non_valido(), test_genera_tre_asset(), test_release_diversa_dalla_versione() (+1 more)

### Community 142 - "chunk_ids"
Cohesion: 0.25
Nodes (9): chunk_id(), chunk_ids(), _digest(), 63-bit id from the relative source, the chunk text and the occurrence of…, Ids of the chunks of one file; identical chunks get occurrence 0, 1, 2…, U151: identical chunks of one file get different ids, also through the ingest., U155: positive and below 2**63, and the formula of DC-04., test_id_63_bit() (+1 more)

### Community 143 - "mcp/__init__.py"
Cohesion: 0.25
Nodes (6): MCP server package of LIMET2-Copilot., chiama(), GF-01: server ``graphify`` minimo (U121, U124). Il comando e la scelta del…, The real process: a project without graph gets a server that answers and has no…, test_senza_grafo_server_minimo(), test_stub_tools_vuoti()

### Community 144 - "Codebase analysis — advanced agent playbook"
Cohesion: 0.22
Nodes (8): Codebase analysis — advanced agent playbook, Core principles, Hard rules, Phase 1 — Structural reconnaissance (deterministic discovery), Phase 2 — Architecture (C4 model), Phase 3 — Architectural decisions (ADR), Phase 4 — Conventions and glossary, Phase 5 — Artifacts (doc suite)

### Community 145 - "Analisi della codebase — playbook avanzato per l'agente"
Cohesion: 0.22
Nodes (8): Analisi della codebase — playbook avanzato per l'agente, Fase 1 — Ricognizione strutturale (discovery deterministico), Fase 2 — Architettura (modello C4), Fase 3 — Decisioni architetturali (ADR), Fase 4 — Convenzioni e glossario, Fase 5 — Artefatti (doc suite), Principi fondamentali, Regole ferree

### Community 146 - "Archive entry — [Feature / bug fix name]"
Cohesion: 0.22
Nodes (8): Archive entry — [Feature / bug fix name], Final verification outcome, Key decisions made during the work, Lessons learned (optional), Linked documents (reference, not a copy), Metadata, Re-index context, Summary

### Community 147 - "Voce di archivio — [Nome feature / bug fix]"
Cohesion: 0.22
Nodes (8): Decisioni chiave prese durante il lavoro, Documenti collegati (riferimento, non copia), Esito finale della verifica, Lezioni apprese (opzionale), Metadati, Re-indicizzazione del contesto, Riepilogo, Voce di archivio — [Nome feature / bug fix]

### Community 148 - "Manual e2e verification — [Feature / bug fix name]"
Cohesion: 0.22
Nodes (8): Edge cases to verify, Execution outcome (to be filled in by whoever executes), Manual e2e verification — [Feature / bug fix name], Post-verification state (check AFTER the steps), Pre-verification state (check BEFORE the steps), Preconditions, References, Verification steps

### Community 149 - "Verifica e2e manuale — [Nome feature / bug fix]"
Cohesion: 0.22
Nodes (8): Casi limite da verificare, Esito esecuzione (da compilare da chi esegue), Passi di verifica, Precondizioni, Riferimenti, Stato post-verifica (controllo DOPO i passi), Stato pre-verifica (controllo PRIMA dei passi), Verifica e2e manuale — [Nome feature / bug fix]

### Community 150 - "test_launcher_windows.py"
Cohesion: 0.47
Nodes (8): _attendi(), avvio(), _chiudi(), fixture, Windows only: the launcher leaves no live child process (I06, ML-03)., test_chiusura_normale_di_stdin(), test_terminazione_brusca_del_launcher(), _vivo()

### Community 152 - "test_probe_hooks.py"
Cohesion: 0.33
Nodes (7): _carica(), parametrize, T31: the payloads recorded by the hook probe (fixtures) and the probe results…, test_fixture_camelcase_forme_di_toolargs(), test_fixture_camelcase_valida(), test_fixture_precompact(), test_fixture_snake_case_valida()

### Community 153 - "update_qdrant_lock.py"
Cohesion: 0.36
Nodes (8): build_lock(), fetch_release(), LockError, main(), Exception, Regenerate plugins/limet2-copilot/qdrant.lock from a Qdrant GitHub release…, Build the lock content from a GitHub release answer. Raises LockError on any…, render()

### Community 154 - "Contribuire"
Cohesion: 0.25
Nodes (8): Ambiente di sviluppo (AMB-02), Ambiente di test: variabili e fixture, Comandi, Contribuire, Il percorso del venv deve essere assoluto, Provare il plugin con Copilot CLI, Regole di base, Versioni

### Community 155 - "Module/project map — [Workspace name]"
Cohesion: 0.25
Nodes (7): Change history for this map, Module/project map — [Workspace name], Notes, Project/module list, Recommended build/deploy order (if relevant), Relationships and dependencies between projects/modules, Shared conventions across the workspace's projects

### Community 156 - "Non-technical summary — [Feature / bug fix name]"
Cohesion: 0.25
Nodes (7): Impact on users, Known risks and mitigations, Non-technical summary — [Feature / bug fix name], Point of contact for questions, What changes, What does NOT change, Why it was done

### Community 157 - "Mappa dei moduli/progetti — [Nome workspace]"
Cohesion: 0.25
Nodes (7): Convenzioni condivise tra i progetti del workspace, Elenco progetti/moduli, Mappa dei moduli/progetti — [Nome workspace], Note, Ordine di build/deploy consigliato (se rilevante), Relazioni e dipendenze tra progetti/moduli, Storico modifiche a questa mappa

### Community 158 - "Sintesi non tecnica — [Nome feature / bug fix]"
Cohesion: 0.25
Nodes (7): Cosa cambia, Cosa NON cambia, Impatto per gli utenti, Perché è stato fatto, Persona di riferimento per domande, Rischi noti e mitigazioni, Sintesi non tecnica — [Nome feature / bug fix]

### Community 159 - "Test execution — [Feature / bug fix / task name]"
Cohesion: 0.25
Nodes (7): Anomalies found, Conclusion, E2e test outcome, Execution metadata, References, Test execution — [Feature / bug fix / task name], Unit test outcome

### Community 160 - "Esecuzione test — [Nome feature / bug fix / task]"
Cohesion: 0.25
Nodes (7): Anomalie riscontrate, Conclusione, Esecuzione test — [Nome feature / bug fix / task], Esito test e2e, Esito unit test, Metadati esecuzione, Riferimenti

### Community 161 - "sseServer"
Cohesion: 0.29
Nodes (8): type, url, sseServer, additionalProperties, required, title, type, required

### Community 162 - "leggi_collezioni"
Cohesion: 0.39
Nodes (5): leggi_collezioni(), nuovo_http(), Client, Name -> point count for every collection that is not a test collection., Snapshot

### Community 163 - "properties"
Cohesion: 0.25
Nodes (8): $ref, additionalProperties, type, properties, mcpServers, $schema, const, description

### Community 164 - "test_mcp_json.py"
Cohesion: 0.39
Nodes (7): _json(), _problemi_guardrail(), Path, mcp.json tests (ML-01; BUG-12, BUG-14, BUG-38)., test_guardrail_command_cwd_segreti(), test_schema(), test_tre_server_argomenti()

### Community 165 - "test_probe_ciclo.py"
Cohesion: 0.32
Nodes (5): _frontmatter(), Path, T43: the rules/skills/agents probe plugin and the outcomes table recorded in…, test_u323_manifest_e_skill_validi(), test_u324_agenti_nelle_due_posizioni_con_token_distinti()

### Community 166 - "impronta"
Cohesion: 0.25
Nodes (8): impronta(), parametrize, Name, mtime and size of every entry, except the log folder and the lock a setup…, test_purge_annullato_non_cancella_nulla(), test_purge_porta_occupata_da_un_estraneo_non_cancella(), test_purge_qdrant_che_non_si_ferma(), test_purge_yes_non_basta_senza_terminale(), test_sync_nulla_da_fare()

### Community 167 - "_opener"
Cohesion: 0.40
Nodes (5): _opener(), OpenerDirector, True if ``GET /readyz`` answers 2xx. Never raises., ready(), test_proxy_ignorato()

### Community 168 - "S1Prerequisiti"
Cohesion: 0.43
Nodes (3): True if the port is held by the Qdrant started by the plugin (a re-run is…, S1Prerequisiti, _versione_uv()

### Community 169 - "Task list — [Feature / bug fix name]"
Cohesion: 0.29
Nodes (6): Change log — one row per file touched, Implementation outcome (fill in once work is finished), Status legend, Task list — [Feature / bug fix name], Task table, Test strategy — mandatory for every task (not omissible without explicit justification)

### Community 170 - "Elenco task — [Nome feature / bug fix]"
Cohesion: 0.29
Nodes (6): Elenco task — [Nome feature / bug fix], Esito implementazione (da compilare a lavoro concluso), Legenda stato, Registro modifiche — una riga per file toccato, Strategia di test — obbligatoria per ogni task (non omissibile senza motivazione esplicita), Tabella task

### Community 171 - "probe-ciclo-plugin/plugin.json"
Cohesion: 0.29
Nodes (6): author, name, description, name, $schema, version

### Community 172 - "probe_hook.py"
Cohesion: 0.52
Nodes (6): _child(), main(), Path, Probe hook for TST-19 (0003, T31): records what Copilot CLI passes to plugin…, _spawn_detached(), _try_write()

### Community 173 - "probe-plugin/plugin.json"
Cohesion: 0.29
Nodes (6): author, name, description, name, $schema, version

### Community 174 - "FakeQdrant"
Cohesion: 0.29
Nodes (5): client(), fake_qdrant(), FakeQdrant, fixture, In-memory Qdrant REST subset. ``richieste`` records every call.

### Community 175 - "test_setup_completo.py"
Cohesion: 0.38
Nodes (6): lancia(), _manca(), fixture, Real setup on a temp home (TST-11): uv sync, Qdrant download and start, then…, richiede_slow(), test_setup_reale_e_modalita()

### Community 176 - "paragrafo"
Cohesion: 0.29
Nodes (7): corpo(), paragrafo(), U182: ``results`` and ``errors``, linked projects included, without paths on…, test_count_e_sources(), test_progetto_dalla_cartella_corrente(), test_search_json(), test_search_testo()

### Community 177 - "Terminale"
Cohesion: 0.29
Nodes (6): U172: over the threshold, without a terminal and without --yes: exit 4 and…, A standard input that is a terminal and answers with the given text., _scritture(), Terminale, test_force_con_terminale_risponde(), test_force_senza_tty_exit_4()

### Community 178 - "limet_hook.py"
Cohesion: 0.53
Nodes (5): forward(), handle(), main(), Path, Hook trampoline: the single entry point of every hook (HK-01, DH-01). Standard…

### Community 179 - "Glossary — [Project / domain]"
Cohesion: 0.33
Nodes (5): Acronyms, Change history, Domain terms, Glossary — [Project / domain], Recurring technical concepts

### Community 180 - "Glossario — [Progetto / dominio]"
Cohesion: 0.33
Nodes (5): Acronimi, Concetti tecnici ricorrenti, Glossario — [Progetto / dominio], Storico modifiche, Termini di dominio

### Community 181 - "stdioServer"
Cohesion: 0.33
Nodes (6): command, stdioServer, additionalProperties, required, title, type

### Community 182 - "vettore"
Cohesion: 0.33
Nodes (6): Deterministic vector in [-1, 1) derived from the text., vettore(), BUG-39: 70 texts go out as 32, 32, 6, and the vectors come back in order., test_lotti_da_32(), U153: ``source`` uses ``/`` and is relative to the root; the text has no…, test_payload_relativo_senza_prefisso()

### Community 183 - "test_cerebro_qdrant.py"
Cohesion: 0.33
Nodes (5): I02, I03: ingest and search of the cerebro on the real Qdrant (marker…, I02: ingest, exact search, incremental re-ingest with no new embeddings., I03: two projects linked; when the collection of the second one goes away the…, test_ingest_e_ricerca(), test_linked_e_errori()

### Community 184 - "collega"
Cohesion: 0.33
Nodes (6): collega(), A symlink, or a junction on Windows without the privilege. False if neither can…, test_purge_non_segue_i_collegamenti(), test_purge_rifiuta_una_cartella_che_e_un_collegamento(), test_rimuovi_un_collegamento_non_segue_la_destinazione(), test_uninstall_non_tocca_i_collegamenti_in_qdrant()

### Community 185 - "copilot-instructions.md"
Cohesion: 0.40
Nodes (4): Documentation to maintain · Documentazione da mantenere, LIMET — metodo di lavoro spec-driven per questo progetto, Project context tools (CEREBRO RAG + Graphify) · Strumenti di contesto del progetto, Project overview · Panoramica del progetto

### Community 186 - "uv"
Cohesion: 0.60
Nodes (4): uv, cerebro, db, graphify

### Community 188 - "test_linked_modello_diverso"
Cohesion: 0.40
Nodes (5): _manifest_con_modello(), U75: a collection built with another model is reported in ``errors`` and not…, The same check holds for the project itself: with nothing else to search it is…, test_linked_modello_diverso(), test_modello_diverso_sul_progetto_corrente()

### Community 189 - "dati_utente"
Cohesion: 0.40
Nodes (5): dati_utente(), test_repair_ricrea_il_venv_e_conserva_configurazione_e_dati(), test_sync_aggiorna_qdrant_con_snapshot(), test_sync_qdrant_rollback(), test_uninstall_conserva_dati()

### Community 190 - "fixture"
Cohesion: 0.50
Nodes (4): ambiente_pulito(), home(), fixture, st()

### Community 191 - "amb"
Cohesion: 0.67
Nodes (3): amb(), fixture, senza_attese()

### Community 192 - "test_rate_salvato_solo_con_32_embedding"
Cohesion: 0.67
Nodes (3): parametrize, U170: a sample under 32 embeddings does not update the rate., test_rate_salvato_solo_con_32_embedding()

## Knowledge Gaps
- **404 isolated node(s):** `Environment`, `Expected behavior`, `Impact`, `Linked verification tasks`, `Metadata` (+399 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **25 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Client` connect `Client` to `_opener`, `qdrant.py`, `doctor.py`, `ingest.py`, `cerebro_cli.py`, `QdrantError`, `test_qdrant.py`?**
  _High betweenness centrality (0.030) - this node is a cross-community bridge._
- **Why does `FintaConnessione` connect `FintaConnessione` to `test_mcp_db.py`?**
  _High betweenness centrality (0.017) - this node is a cross-community bridge._
- **Why does `Amb` connect `Amb` to `test_setup_modalita.py`, `fixture`, `test_amb02_protezione.py`?**
  _High betweenness centrality (0.012) - this node is a cross-community bridge._
- **What connects `Environment`, `Expected behavior`, `Impact` to the rest of the system?**
  _404 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `test_setup_ollama_config.py` be split into smaller, more focused modules?**
  _Cohesion score 0.05335628227194492 - nodes in this community are weakly interconnected._
- **Should `test_ingest.py` be split into smaller, more focused modules?**
  _Cohesion score 0.0496031746031746 - nodes in this community are weakly interconnected._
- **Should `test_convert.py` be split into smaller, more focused modules?**
  _Cohesion score 0.07117255504352278 - nodes in this community are weakly interconnected._