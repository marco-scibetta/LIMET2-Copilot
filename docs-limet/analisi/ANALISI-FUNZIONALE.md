# LIMET2-Copilot — Analisi funzionale

> Documento di input per il LIMET precedente (`C:\Progetti\VSC\LIMET`), che lo userà per generare i
> documenti LIMET del progetto **LIMET2-Copilot**: un plugin per **GitHub Copilot CLI** (usabile anche
> in VS Code agent mode) con le stesse funzionalità di LIMET2, **installabile da un repository git**
> e **senza alcuna dipendenza da Claude Code** (RF-01, RF-33).
> LIMET2 oggi funziona solo con Claude Code: le parti che descrivono LIMET2 "com'è" (§3, §4, §5.1)
> citano quindi comandi Claude. Sono **stato attuale da sostituire**, non istruzioni per LIMET2-Copilot.
> Documenti gemelli: [`ANALISI-TECNICA.md`](ANALISI-TECNICA.md) e
> [`PROPOSTE-EVOLUTIVE.md`](PROPOSTE-EVOLUTIVE.md) (ottimizzazioni, nuove funzionalità, studio
> GitHub/GitLab). Per decisione del SUPERVISORE, l'integrazione GitHub/GitLab è nella **prima release**,
> attivabile su richiesta e spenta di default (RF-38). Indice di navigazione: [`README.md`](README.md).

## Indice

| § | Sezione | Contenuto principale |
| --- | --- | --- |
| 0 | [Metadati e convenzioni](#0-metadati-e-convenzioni) | Citazioni, prefissi ID, fonti ufficiali |
| 1 | [Scopo e destinatari](#1-scopo-e-destinatari) | Perché esiste LIMET2-Copilot, chi lo usa |
| 2 | [Glossario](#2-glossario) | GLO-xx |
| 3 | [Catalogo delle funzionalità](#3-catalogo-delle-funzionalità-stato-attuale-limet2) | FUN-xx (AS-IS), novità rispetto a LIMET 1.0 |
| 4 | [Flussi d'uso e casi d'uso](#4-flussi-duso-e-casi-duso) | UC-01…UC-12 (AS-IS adattati), UC-13…UC-22 (TO-BE) |
| 5 | [Dashboard HTML](#5-funzionalità-della-dashboard-html) | DSH-xx (AS-IS), DP/UI/CFG (TO-BE), DOC-xx (guide HTML, manuale d'uso e playground) |
| 6 | [Requisiti funzionali](#6-requisiti-funzionali-per-limet2-copilot) | RF-01…RF-52 |
| 7 | [Fuori ambito](#7-fuori-ambito) | OOS-xx |
| 8 | [Decisioni e domande aperte](#8-decisioni-e-domande-aperte-per-il-supervisore) | Decisioni prese, Q-xx con stato |

---

## 0. Metadati e convenzioni

| Voce | Valore |
| --- | --- |
| Documento | ANALISI-FUNZIONALE |
| Versione | 1.2 (bozza per il SUPERVISORE: decisioni A, B, C, D applicate; manuale d'uso e playground previsti, RF-52) |
| Data | 2026-12-16 |
| Sorgente analizzata | `C:\Progetti\VSC\LIMET2\`, commit `7e66ac5c769bfc74fb0ff848ba13e1253de8b44e`, working tree pulito (`git status --porcelain` vuoto) |
| Riferimento "vecchio LIMET" | `C:\Progetti\VSC\LIMET\` (LIMET 1.0), sola lettura |
| Piattaforma di destinazione | GitHub Copilot CLI (documentazione integrata della build 1.0.126 + docs.github.com consultati il 2026-12-16) |
| Stato | DRAFT: da approvare dal SUPERVISORE |

### 0.1 Convenzioni di citazione

- `percorso:riga` oppure `percorso:riga-riga`: percorso **relativo alla radice di LIMET2**
  (`C:\Progetti\VSC\LIMET2\`). Esempio: `skills/limet-new/SKILL.md:8`.
- `LIMET:percorso:riga`: file del vecchio LIMET (`C:\Progetti\VSC\LIMET\`).
- `[CPR]`, `[HR]`, ecc.: fonti ufficiali GitHub Copilot, elencate in §0.3.
- **[DEDOTTO]**: affermazione ricavata per inferenza, non scritta esplicitamente nelle fonti.
- **[GAP]**: punto che la documentazione ufficiale Copilot non chiarisce e che va verificato in modo empirico.

### 0.2 Prefissi degli identificativi

| Prefisso | Significato | Sezione |
| --- | --- | --- |
| GLO-xx | Voce di glossario | §2 |
| FUN-xx | Funzionalità di LIMET2 (stato attuale) | §3 |
| UC-xx | Caso d'uso / flusso | §4 |
| DSH-xx | Funzionalità della dashboard attuale (AS-IS) | §5.1 |
| DP-xx | Principio di progetto della nuova dashboard | §5.2 |
| UI-xx | Elemento o pagina della nuova dashboard | §5.4 |
| CFG-xx | Sezione delle Impostazioni della nuova dashboard | §5.5 |
| DOC-xx | Requisito della documentazione utente HTML | §5.7 |
| SCN-xx | Scenario d'uso del manuale (catalogo e matrice di copertura) | §5.7, DOC-09 |
| PG-xx | Esercizio del playground | §5.7, DOC-10 |
| RF-xx | Requisito funzionale per LIMET2-Copilot | §6 |
| OOS-xx | Fuori ambito | §7 |
| Q-xx | Domanda per il SUPERVISORE (con stato: decisa / default proposto) | §8 |
| FEV-xx, OPT-xx, VCS-xx | Nuove funzionalità, ottimizzazioni degli script, operazioni GitHub/GitLab | [`PROPOSTE-EVOLUTIVE.md`](PROPOSTE-EVOLUTIVE.md) |
| CMP, DEP, MAP, BUG, GAP, RSK, DEC, TST | Componenti, dipendenze, mappatura, difetti, gap, rischi, decisioni, test | [`ANALISI-TECNICA.md`](ANALISI-TECNICA.md) |

Priorità dei requisiti (MoSCoW):
- **MUST**: necessario per la parità con LIMET2.
- **SHOULD**: atteso, ma ammette un'alternativa degradata.
- **COULD**: utile, ma non bloccante.

### 0.3 Fonti ufficiali GitHub Copilot

| Sigla | Fonte |
| --- | --- |
| [CPR] | https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-plugin-reference |
| [CPC] | https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/plugins-creating |
| [INST] | https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/plugins-finding-installing |
| [HR] | https://docs.github.com/en/copilot/reference/hooks-reference |
| [SK] | https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-skills |
| [CA] | https://docs.github.com/en/copilot/reference/custom-agents-configuration |
| [CI] | https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-custom-instructions |
| [CLI-DOC] | Documentazione integrata di Copilot CLI 1.0.126. Si cita con l'id della voce, per esempio `topic:hooks#what-a-hook-receives-and-returns`, `command:/autopilot`, `topic:input#shell-commands`, `topic:mcp#built-in-github-mcp-server` |
| [MKT] | https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/create-and-share-plugin-marketplaces. Un marketplace può stare "in a GitHub repository, another Git host, or a local directory"; il catalogo va in `.github/plugin/` |
| [PMR] | https://docs.github.com/en/copilot/reference/plugin-and-marketplace-reference (manifest Agent Plugins, struttura, identificativo `PLUGIN@MARKETPLACE`) |
| [VSC-AP] | https://code.visualstudio.com/docs/agent-customization/agent-plugins (plugin in VS Code, rilevamento automatico dei plugin installati da Copilot CLI) |
| [VSC-REF] | https://code.visualstudio.com/docs/agents/reference/agent-plugin-reference (riferimento del formato Agent Plugins in VS Code) |
| [APS] | https://github.com/agentplugins/agent-plugins-spec/blob/main/spec/1.0.0.md (specifica Agent Plugins 1.0) |
| [CLI-LOC] | Verifica eseguita in locale su Copilot CLI 1.0.126, **non** documentata ufficialmente. Esempio: i campi JSON di `copilot sessions list --json` |

Fonti dei servizi esterni, consultate il 2026-12-16:

| Sigla | Fonte |
| --- | --- |
| [OLL] | https://github.com/ollama/ollama/blob/main/docs/api.md. Endpoint: `GET /api/tags`, `POST /api/pull`, `POST /api/embed`, `GET /api/version`. `POST /api/embeddings` è "superseded by `/api/embed`". Schede ufficiali: https://docs.ollama.com/api/embed, https://docs.ollama.com/api/pull |
| [OLL-WIN] | https://docs.ollama.com/windows: installer `OllamaSetup.exe` "does not require Administrator, and installs in your home directory"; API su `http://localhost:11434`; modelli in `%HOMEPATH%\.ollama` |
| [OLL-LNX] | https://docs.ollama.com/linux: `curl -fsSL https://ollama.com/install.sh \| sh`; servizio systemd consigliato |
| [OLL-PS] | https://docs.ollama.com/api/ps: elenco dei modelli caricati, con il campo `size_vram` (0 = il modello gira solo su CPU) |
| [OLL-LIB] | https://ollama.com/library: modelli di embedding multilingue `bge-m3`, `embeddinggemma`, `nomic-embed-text-v2-moe`, `granite-embedding`, `qwen3-embedding` |
| [NOMIC-HF] | https://huggingface.co/nomic-ai/nomic-embed-text-v1.5: prefissi di task `search_document: ` (documenti) e `search_query: ` (query) |
| [OLL-GEM] | https://ollama.com/library/embeddinggemma: "This model requires Ollama v0.11.10 or later"; `embeddinggemma:latest` = `embeddinggemma:300m`, 622 MB, contesto 2K |
| [GEM-MC] | https://ai.google.dev/gemma/docs/embeddinggemma/model_card: 768 dimensioni; prompt di retrieval `task: search result \| query: ` (query) e `title: {title \| "none"} \| text: ` (documenti) |
| [GEM-TOU] | https://ai.google.dev/gemma/terms: Gemma Terms of Use; l'appendice elenca EmbeddingGemma tra i modelli soggetti ai termini |
| [BGE-HF] | https://huggingface.co/BAAI/bge-m3: il modello "no longer requires adding instructions to the queries" |
| [HF-LIC] | API pubblica di Hugging Face `https://huggingface.co/api/models/<id>`, tag `license:`: `nomic-ai/nomic-embed-text-v1.5` = `apache-2.0`; `BAAI/bge-m3` = `mit`; `google/embeddinggemma-300m` = `gemma` |
| [QDR] | https://api.qdrant.tech/api-reference/collections/get-collections (`GET /collections`) |
| [QDR-INST] | https://qdrant.tech/documentation/installation/: per sviluppo e test "you can run the Qdrant container or as a binary executable"; porte 6333 (HTTP), 6334 (gRPC), 6335 (cluster); "Using Docker/WSL on Windows with mounts is known to have file system problems causing data loss" |
| [QDR-CFG] | https://qdrant.tech/documentation/ops-configuration/configuration/: `--config-path`; variabili `QDRANT__…` con priorità massima; default `service.host: 0.0.0.0`, `http_port: 6333`, `grpc_port: 6334` (`null` = gRPC disattivato), `enable_cors: true`; `storage.storage_path`, `storage.snapshots_path`; `telemetry_disabled` |
| [QDR-MON] | https://qdrant.tech/documentation/ops-monitoring/monitoring/ (sezione "Kubernetes Health Endpoints", da v1.5.0): `/healthz`, `/livez`, `/readyz` rispondono 200 quando Qdrant è pronto |
| [QDR-REL] | https://github.com/qdrant/qdrant/releases (API `repos/qdrant/qdrant/releases/latest`, letta il 2026-12-16): v1.20.4 del 2026-12-15; binari `qdrant-x86_64-pc-windows-msvc.zip`, `qdrant-x86_64-unknown-linux-gnu.tar.gz`, `qdrant-x86_64-unknown-linux-musl.tar.gz`, `qdrant-aarch64-unknown-linux-musl.tar.gz`, `qdrant-x86_64-apple-darwin.tar.gz`, `qdrant-aarch64-apple-darwin.tar.gz`; ogni asset ha un `digest` SHA-256 (es. Windows `sha256:ed34c820…3e33d0a0`); nessun binario Windows ARM |
| [QDR-FACET] | https://api.qdrant.tech/api-reference/points/facet: `POST /collections/{c}/facet` per contare i valori di un campo del payload; richiede un indice di payload sul campo; `limit` di default 10; `exact` di default `false` |
| [UV-INST] | https://docs.astral.sh/uv/getting-started/installation/: `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 \| iex"`, `curl -LsSf https://astral.sh/uv/install.sh \| sh`, `winget install --id=astral-sh.uv -e`; versione fissabile nell'URL dell'installer |
| [UV-PY] | https://docs.astral.sh/uv/concepts/python-versions/: "By default, uv will automatically download Python versions if they cannot be found on the system"; Python *managed* contro *system* |
| [UV-ENV] | https://docs.astral.sh/uv/reference/environment/: `UV_PROJECT_ENVIRONMENT` ("path to the directory to use for a project virtual environment"), `UV_FROZEN`, `UV_MANAGED_PYTHON`, `UV_NO_ENV_FILE`, `UV_NO_CONFIG`, `UV_PYTHON_DOWNLOADS` |
| [UV-LOC] | Verifica in locale con uv 0.9.1: `uv run --help` espone `--no-project`, `--no-sync`, `--frozen`, `--python`, `--managed-python`; `uv sync --help` espone `--frozen`, `--locked`, `--no-dev`, `--no-install-project`, `--managed-python` |
| [ENV-DEV] | Rilevazione in sola lettura sulla macchina di sviluppo del SUPERVISORE, 2026-12-16: container Docker `qdrant` (`qdrant/qdrant`) in esecuzione su `0.0.0.0:6333-6334`; `graphify.exe` e `graphify-mcp.exe` 0.9.48 in `~\.local\bin` (installazione `uv tool`); cartella `C:\software\cerebro` presente; `python` = Python 3.13.14 del Microsoft Store; `py` assente; Ollama 0.40.16 nativo; uv 0.9.1 |

---

## 1. Scopo e destinatari

### 1.1 Scopo di LIMET2 (stato attuale)

- LIMET2 è un plugin di *spec-driven engineering*. Il ciclo è proposal → spec → plan → task → test → archive (`.claude-plugin/plugin.json:3`; `README.md:5`).
- L'acronimo sta per **L**ightweight **I**terative **M**ethod for **E**ngineering with **T**raceability (`docs-limet/analisi/README.md:3`).
- È costruito **nativamente per Claude Code** (`README.md:5`, `README.md:13`; `INSTALL.md:3`) e ha perso la compatibilità con Copilot del vecchio LIMET:
  - `docs/OPTIMIZATIONS.md:10-13`
  - `limet/archive/2026-11-21-limet2/DESIGN.md:122`
- Principio guida: "Claude genera i documenti, l'umano non li compila" (`docs-limet/analisi/README.md:5`).
- Le regole vincolanti sono always-on (`CLAUDE.md:5-12`):
  - prima la spec;
  - un'ambiguità diventa una domanda con data;
  - nessun task `done` senza verifica;
  - approvazione umana prima dell'implementazione;
  - mai build/test autonomi;
  - nessun commit/push/migrate/deploy senza autorizzazione.

### 1.2 Scopo di LIMET2-Copilot

Replicare **le stesse funzionalità** di LIMET2 come plugin **installabile in GitHub Copilot CLI**, in una cartella indipendente (`C:\Progetti\VSC\LIMET2-Copilot\`).
- Si installa da un **repository git** (UC-13) e non dipende da Claude Code (RF-33).
- Funziona anche in VS Code agent mode (RF-35).
- Il formato dei documenti di ciclo resta invariato.
- I due plugin devono restare interoperabili sui progetti target (RF-04).
- CEREBRO e Graphify sono **integrati nel plugin**: si usano solo quelli forniti dal plugin, mai
  installazioni già presenti sulla macchina (RF-47, decisione A11).
- Il **setup installa l'ambiente ex novo**, come fa LIMET2 con `dashboard/run.py` (`dashboard/run.py:84-138`),
  ma senza riusare nulla di preesistente (UC-20, RF-48):
  - Python e dipendenze con **uv**;
  - Graphify nella versione fissata;
  - una **istanza Qdrant nativa** dedicata al plugin;
  - modello di embedding su Ollama, che è l'unico servizio condiviso.
- Si distinguono due ambienti (RF-49): il **runtime** del plugin installato e l'**ambiente di sviluppo**
  di LIMET2-Copilot, che si sviluppa con il vecchio LIMET e usa il Qdrant locale in Docker.
- Si aggiungono le funzionalità approvate dal SUPERVISORE (D1, §8.1):
  - diagnostica (`limet-doctor`);
  - stato del ciclo (`limet-status`);
  - descrizione della PR (`limet-pr`);
  - integrazione opt-in con GitHub/GitLab;
  - una nuova dashboard da cui si configura tutto, con la documentazione HTML integrata.
- Si correggono i difetti degli script di LIMET2 (`PROPOSTE-EVOLUTIVE.md` §2, RF-46).

### 1.3 Destinatari

| Destinatario | Interesse |
| --- | --- |
| Sviluppatore che usa Copilot CLI | Usa il ciclo LIMET (skill, hook, agenti, MCP) nel proprio progetto |
| SUPERVISORE | Approva requisiti, decisioni aperte (§8) e priorità |
| LIMET 1.0 (`C:\Progetti\VSC\LIMET`) | Consuma questo documento per generare CHANGE_PROPOSAL, SPEC, PLAN, TASK_LIST, ecc. di LIMET2-Copilot. Struttura del template SPEC: `LIMET:it/templates/SPEC_TEMPLATE.md` |
| Manutentore del plugin | Riferimento di tracciabilità FUN → RF |

---

## 2. Glossario

| ID | Termine | Definizione | Fonte |
| --- | --- | --- | --- |
| GLO-01 | Ciclo (change) | Unità di lavoro LIMET. Vive in `limet/changes/<data-slug>/` e, a lavoro verificato, viene spostata in `limet/archive/<data-slug>/` | `skills/limet-new/SKILL.md:10`; `skills/limet-archive/SKILL.md:9-11` |
| GLO-02 | data-slug | Nome cartella `YYYY-MM-DD-slug`, derivato dall'argomento della skill | `skills/limet-new/SKILL.md:11` |
| GLO-03 | Ciclo attivo | La `TASK_LIST.md` più recente (per mtime) in `limet/changes/*/`, con fallback su `limet/TASK_LIST.md` | `hooks/resume.sh:20-29`; `hooks/changelog.sh:27-35` |
| GLO-04 | Task | Riga della TASK_LIST con stato `pending`, `in_progress`, `blocked` o `done` | `hooks/resume.sh:35-36` |
| GLO-05 | Brief | Riepilogo di 2-3 righe prima di implementare un task: cosa, file toccati, verifica | `skills/limet-task/SKILL.md:15-16`, `skills/limet-task/SKILL.md:29-36` |
| GLO-06 | Registro modifiche / Change log | Sezione della TASK_LIST con una riga per ogni file creato o modificato | `skills/limet-task/SKILL.md:16-17`; `hooks/changelog.sh:51-62` |
| GLO-07 | §1.5 (testing non negoziabile) | Ogni task ha unit + e2e + lint/type (se configurati), anche con "n/a" motivato | `skills/limet-new/SKILL.md:27`; `agents/limet-gate.md:9-15` |
| GLO-08 | Skill | Istruzione invocabile dall'utente o dal modello che produce il lavoro (documenti, task) | `docs/OPTIMIZATIONS.md:7-10`; `skills/*/SKILL.md:1-6` |
| GLO-09 | Subagente / agente custom | Contesto isolato con un ruolo specifico (writer, gate, analyzer) | `docs/SUBAGENTS.md:3-11` |
| GLO-10 | Hook | Script eseguito dall'host su un evento del ciclo di sessione (avvio, prompt, uso di tool, compattazione, stop) | `hooks/hooks.json:1-72` |
| GLO-11 | MCP | Model Context Protocol: server che espongono tool all'agente (cerebro, graphify, db) | `.mcp.json:1-15`; `docs/MCP.md:3` |
| GLO-12 | CEREBRO | RAG documentale su Qdrant + Ollama, integrato in `mcp/cerebro/` | `skills/cerebro/SKILL.md:8-16` |
| GLO-13 | Collection | Collezione Qdrant di un progetto, nome `CRB_<slug>` | `mcp/cerebro/project_config.py:4`, `mcp/cerebro/project_config.py:40-41` |
| GLO-14 | Registry progetti | `mcp/projects.json` (gitignored): slug → docs, root, collections collegate | `skills/cerebro/SKILL.md:13`; `.gitignore:7`; `mcp/cerebro/project_config.py:15-16` |
| GLO-15 | Progetto collegato | Progetto le cui collection vengono interrogate insieme a quelle del progetto corrente (link simmetrico) | `dashboard/backend/server.py:268-286`; `limet/FRAMEWORK_MANUAL.md:83-88` |
| GLO-16 | Workspace | Cartella `X/` con più moduli, indicizzata in un'unica collection, un unico grafo e un unico db | `limet/FRAMEWORK_MANUAL.md:76-81`; `dashboard/backend/server.py:379-466` |
| GLO-17 | Graphify | Knowledge graph del codice (`graphify-out/graph.json`) esposto via MCP `graphify-mcp` | `.mcp.json:7-10`; `dashboard/backend/server.py:445-453` |
| GLO-18 | Flag analyze | `projects.<slug>.analyze: true` in `config.local.yaml`, che autorizza `/limet-analyze` | `config/loader.py:55-58`; `dashboard/backend/server.py:189-195` |
| GLO-19 | Gate | Validazione indipendente §1.5 + fresh-eyes review + drift report, in sola lettura | `agents/limet-gate.md:1-38` |
| GLO-20 | Fresh-eyes review | Revisione di SPEC/PLAN in contesto isolato, senza la conversazione precedente (principio EGM) | `agents/limet-gate.md:22-25`; `docs/SUBAGENTS.md:74-76` |
| GLO-21 | Drift report | Confronto SPEC/PLAN ↔ codice reale, con le divergenze | `agents/limet-gate.md:27-30` |
| GLO-22 | Plugin root | Cartella di installazione del plugin. Claude la espone come `CLAUDE_PLUGIN_ROOT`; Copilot come `COPILOT_PLUGIN_ROOT`, con alias `PLUGIN_ROOT` e `CLAUDE_PLUGIN_ROOT` negli hook | `hooks/hooks.json:8`; [HR] |
| GLO-23 | Plugin data | Cartella persistente e scrivibile del plugin in Copilot (`PLUGIN_DATA` / `COPILOT_PLUGIN_DATA`) | [CPR]; [HR] |
| GLO-24 | Marketplace | Catalogo da cui si installa il plugin (`marketplace.json`) | `.claude-plugin/marketplace.json:1-16`; [CPR] |
| GLO-25 | SUPERVISORE | Utente umano che approva requisiti e decisioni (ruolo indicato dalla richiesta) | richiesta dell'utente |
| GLO-26 | uv | Gestore di Python e dei pacchetti (Astral). In LIMET2-Copilot installa il Python *managed* e crea il venv del plugin da `uv.lock` (TO-BE) | [UV-INST]; [UV-PY]; decisione A12 |
| GLO-27 | `LIMET2_HOME` | Cartella dati dell'utente del plugin installato (default `~/.limet2-copilot`): `config.yaml`, segreti, `projects.json`, `venv/`, `qdrant/`, log (TO-BE) | RF-36; RF-48 |
| GLO-28 | Qdrant del plugin | Istanza Qdrant nativa installata e gestita dal setup, in ascolto solo su `127.0.0.1` (default porta 6433), con dati in `LIMET2_HOME/qdrant/` (TO-BE) | [QDR-INST]; [QDR-CFG]; decisione A12 |
| GLO-29 | Ambiente (AMB-xx) | AMB-01 *runtime*: il plugin installato presso l'utente. AMB-02 *sviluppo*: il repository LIMET2-Copilot sviluppato con il vecchio LIMET, con Qdrant in Docker | RF-49; decisione A17 |
| GLO-30 | Playground | Ambiente di esercitazione isolato fornito dal plugin: cartella dati dedicata (`~/.limet2-copilot-playground`), Qdrant dedicato, due progetti d'esempio, esercizi PG-xx e comando di reset. Non tocca la cartella dati principale né le collection esistenti (TO-BE) | RF-52; UC-22 |

---

## 3. Catalogo delle funzionalità (stato attuale LIMET2)

> **Attenzione**: questo catalogo descrive LIMET2 **com'è oggi in Claude Code** (AS-IS). Il comportamento
> atteso in LIMET2-Copilot (TO-BE) è definito solo dai requisiti in §6 e dalla mappatura
> `ANALISI-TECNICA.md` §8. Nessun comando `claude …` deve comparire nel nuovo progetto (RF-33).

Legenda della colonna "Novità vs LIMET 1.0":
- **NUOVA**: assente in LIMET 1.0.
- **EVOLUTA**: esisteva in altra forma.
- **INVARIATA**: esisteva già allo stesso modo.

I riferimenti a LIMET 1.0 usano `LIMET:` e `docs/MIGRATION.md:7-14`.

| ID | Funzionalità | Descrizione | Attori | Input | Output | Novità vs LIMET 1.0 | Fonte |
| --- | --- | --- | --- | --- | --- | --- | --- |
| FUN-01 | Installazione plugin | **AS-IS (solo Claude Code)**: il repo `marco-scibetta/LIMET2` fa anche da marketplace Claude e si installa con i comandi `claude plugin …`. **Non vale per LIMET2-Copilot**, che si installa da repository git con Copilot CLI e non richiede Claude (RF-01, RF-33, UC-13) | Sviluppatore | repo `marco-scibetta/LIMET2` oppure `./` | plugin `limet@limet-marketplace` installato in Claude Code | **EVOLUTA**: in 1.0 si attivava con gli script `limet.ps1`/`limet.sh` (`LIMET:README.md:33`; `docs/MIGRATION.md:9`) | `INSTALL.md:3`, `INSTALL.md:12-14`; `README.md:18-23` |
| FUN-02 | Regole vincolanti always-on | Policy caricata a ogni sessione (prima la spec, domanda con data, verifica, approvazione, no build/test, no commit/push) | Agente | `CLAUDE.md` del plugin / progetto | Comportamento vincolato | **EVOLUTA**: in 1.0 le policy erano blocchi in CLAUDE.md/AGENTS.md generati dagli script (`docs/OPTIMIZATIONS.md:27-30`) | `CLAUDE.md:5-12` |
| FUN-03 | Nuovo ciclo (`limet-new`) | Genera, in ordine, CHANGE_PROPOSAL, SPEC, PLAN, TASK_LIST, TEST_PLAN, E2E_VERIFICATION e, se serve, DECISIONS, dai template inline | Sviluppatore, Agente | `$ARGUMENTS` (idea/feature) | 6-7 file in `limet/changes/<data-slug>/`; aggiunge `limet/.test-logs/` al `.gitignore` | **EVOLUTA**: in 1.0 erano 18 template compilati a mano (`docs/OPTIMIZATIONS.md:7-8`) | `skills/limet-new/SKILL.md:8-31`; template `:37-266` |
| FUN-04 | Esecuzione task (`limet-task`) | Legge il task, produce il brief, implementa nel perimetro, registra il change log, non chiude senza verifica | Sviluppatore, Agente | `$ARGUMENTS` = id task | Codice modificato + righe nel change log | **EVOLUTA** | `skills/limet-task/SKILL.md:8-27` |
| FUN-05 | Piano ed esito test (`limet-test`) | Genera TEST_PLAN (con autoverifica di qualità) e TEST_EXECUTION (sempre, anche come struttura vuota) | Agente, Sviluppatore | ciclo attivo | `TEST_PLAN.md`, `TEST_EXECUTION.md` | **EVOLUTA** | `skills/limet-test/SKILL.md:8-20` |
| FUN-06 | Runner test compatto (`run-tests.sh`) | Esegue il comando di test (default `python -m pytest`) e scrive un esito compatto in TEST_EXECUTION. Se OK distrugge il log; se FAIL conserva `raw.log` e scrive exit code, puntatore al log e le ultime 60 righe | Sviluppatore (lancia con `!bash ...`) | comando di test | Sezione "Test outcome" in `TEST_EXECUTION.md`; `limet/.test-logs/raw.log` su FAIL | **NUOVA** | `scripts/run-tests.sh:1-57`; `limet/FRAMEWORK_MANUAL.md:37` |
| FUN-07 | Bug report (`limet-bug`) | BUG_REPORT strutturato che separa fatti e ipotesi, con un test di regressione obbligatorio | Sviluppatore, Agente | `$ARGUMENTS` (descrizione) | `BUG_REPORT.md` nel ciclo attivo, oppure in un nuovo ciclo | **EVOLUTA**: in 1.0 era il template BUG_REPORT manuale (`LIMET:it/templates/`) | `skills/limet-bug/SKILL.md:8-20` |
| FUN-08 | Archiviazione (`limet-archive`) | Verifica il completamento, sposta il ciclo in `limet/archive/`, genera ARCHIVE_ENTRY e ricorda il re-index | Sviluppatore, Agente | ciclo attivo | cartella archiviata + `ARCHIVE_ENTRY.md` | **EVOLUTA** | `skills/limet-archive/SKILL.md:9-19` |
| FUN-09 | Analisi progetto (`limet-analyze`) | Su un progetto non documentato controlla il flag analyze (o chiede conferma) e avvia il subagente `limet-analyzer`, che genera 7 documenti in `docs/` | Sviluppatore, Agente, subagente | cwd del progetto + flag | `docs/architecture.md`, `module-map.md`, `dependencies.md`, `conventions.md`, `decisions.md`, `glossary.md`, `NON_TECHNICAL_SUMMARY.md` | **NUOVA** come automazione; in 1.0 c'era solo il template CODEBASE_ANALYSIS manuale (`LIMET:scripts/limet-index.ps1:443`) | `skills/limet-analyze/SKILL.md:12-25`; `agents/limet-analyzer.md:9-34` |
| FUN-10 | Scrittura documenti isolata (`limet-writer`) | Subagente che scrive i 7 documenti del ciclo in un contesto isolato | Agente | idea/feature/bug | documenti del ciclo | **NUOVA**. Nessuna skill lo invoca in modo esplicito [DEDOTTO] (vedi Q-09) | `agents/limet-writer.md:9-27`; `docs/SUBAGENTS.md:9` |
| FUN-11 | Validazione gate (`limet-gate`) | Per ogni task `done` controlla unit, e2e, change log, valore atteso indipendente e lint/type. Fa fresh-eyes review e drift report. Sola lettura | Agente | TASK_LIST + TEST_EXECUTION + codice | Report OK/FAIL per task, blind spot, drift | **NUOVA**. Nessuna skill lo invoca in modo esplicito [DEDOTTO] (vedi Q-09) | `agents/limet-gate.md:9-38`; `docs/SUBAGENTS.md:10` |
| FUN-12 | Obiettivo verificabile `/goal` | Uso consigliato a fine task della funzione nativa Claude `/goal` (fast evaluator) come gate oggettivo | Sviluppatore | condizione di completamento | Valutazione automatica a ogni stop | **NUOVA** | `docs/SUBAGENTS.md:58-72`; `limet/archive/2026-11-21-limet2/SPEC.md:161` |
| FUN-13 | Ripresa ciclo (hook `resume`) | All'avvio della sessione inietta nel contesto il ciclo attivo e i task aperti | Host (hook) | cwd | `additionalContext` | **NUOVA** | `hooks/hooks.json:3-13`; `hooks/resume.sh:18-48` |
| FUN-14 | Rilevamento intento (hook `intent`, parte 1) | A ogni prompt riconosce l'intento (feature, analisi, bug) con regex IT e suggerisce la skill | Host (hook) | testo del prompt | `additionalContext` "LIMET: ... /limet-new" | **NUOVA**. In 1.0 si faceva a voce tramite policy (`docs/SKILLS.md:3`) | `hooks/hooks.json:14-24`; `hooks/intent.sh:23-33` |
| FUN-15 | Promemoria progetti collegati (hook `intent`, parte 2) | Se il progetto corrente (slug del cwd) ha collection collegate, ricorda di usare `cerebro_search` con `project=<slug>` | Host (hook) | `mcp/projects.json` | `additionalContext` | **EVOLUTA**: in 1.0 era un blocco LIMET-RELATED scritto nei file di istruzioni (`LIMET:scripts/limet_related.py:2-7`) | `hooks/intent.sh:35-53`; `limet/FRAMEWORK_MANUAL.md:88` |
| FUN-16 | Guardrail comandi (hook `guardrail`) | Blocca i comandi shell di build/test autonomi, a effetti persistenti (commit, push, rebase, merge, migrate, deploy, kubectl/terraform apply) e distruttivi (reset --hard, clean, checkout --, branch -D, stash drop, rm -r/-f) | Host (hook) | comando Bash proposto | blocco (exit 2) + messaggio | **NUOVA**: in 1.0 le regole erano solo scritte (`docs/OPTIMIZATIONS.md:27-30`) | `hooks/hooks.json:25-36`; `hooks/guardrail.sh:22-40` |
| FUN-17 | Change log automatico (hook `changelog`) | Dopo ogni Edit/Write su un file di progetto aggiunge o fonde una riga nel "Registro modifiche" della TASK_LIST attiva | Host (hook) | `tool_name`, `tool_input.file_path` | riga nel change log | **NUOVA** | `hooks/hooks.json:37-48`; `hooks/changelog.sh:18-71` |
| FUN-18 | Stato pre-compattazione (hook `precompact`) | Prima della compattazione emette ciclo attivo, task aperti e ultimi 10 file modificati | Host (hook) | ciclo attivo | `additionalContext` | **NUOVA** | `hooks/hooks.json:49-59`; `hooks/precompact.sh:20-55` |
| FUN-19 | Promemoria fine turno (hook `reminder`) | A fine turno ricorda i task aperti e suggerisce `!bash ".../scripts/run-tests.sh"` | Host (hook) | ciclo attivo | `additionalContext` | **NUOVA** | `hooks/hooks.json:60-70`; `hooks/reminder.sh:12-44` |
| FUN-20 | Gestione CEREBRO guidata (skill `cerebro`) | Setup, prerequisiti, query, registrazione, re-index, tabella di diagnosi; doppia conferma prima delle DELETE | Sviluppatore | richiesta in linguaggio naturale o `/cerebro` | comandi/risultati | **EVOLUTA**: in 1.0 CEREBRO era un repo esterno (`docs/MIGRATION.md:14`) | `skills/cerebro/SKILL.md:1-85` |
| FUN-21 | Registrazione progetto | `register_project.py add/remove/list/instructions` sul registry | Sviluppatore, dashboard | nome, docs, root | `mcp/projects.json` aggiornato | **EVOLUTA** | `mcp/cerebro/register_project.py:198-225` |
| FUN-22 | Indicizzazione documenti | Conversione (md, txt, pdf, epub, docx, xlsx, pptx, html) in chunk da 100 parole (overlap 20) con embedding batch Ollama, upsert Qdrant, cache incrementale e prune | Sviluppatore (dashboard/CLI); agente via `cerebro_ingest` | docs registrati | punti nella collection `CRB_<slug>`; asset in `mcp/assets/` | **EVOLUTA**: embedding batch e pypdfium2 (`docs/OPTIMIZATIONS.md:42-53`) | `mcp/cerebro/ingest_docs.py:51-70`, `mcp/cerebro/ingest_docs.py:211-216` |
| FUN-23 | Ricerca semantica | Tool `cerebro_search`/`count`/`list` e CLI `query_qdrant.py`; interroga anche le collection collegate | Agente, Sviluppatore | query, progetto (default: slug del cwd) | risultati ordinati per score | **EVOLUTA**: in 1.0 c'era il tool `limet_search` (`LIMET:scripts/limet_related.py:6`) | `mcp/cerebro/server.py:56-108`; `mcp/cerebro/query_qdrant.py:151-168` |
| FUN-24 | Server immagini | Serve `assets/` (immagini estratte dai documenti) su `http://localhost:8777` | Sviluppatore | — | URL immagini nei chunk | **INVARIATA** [DEDOTTO] | `mcp/cerebro/serve_images.py:4`, `mcp/cerebro/serve_images.py:19` |
| FUN-25 | Knowledge graph del codice | MCP `graphify` (`graphify-mcp`); grafo generato da Init/Re-index della dashboard | Agente | `graphify-out/graph.json` | tool MCP Graphify | **EVOLUTA**: in 1.0 era un blocco GRAPHIFY in CLAUDE.md (`docs/MIGRATION.md:14`) | `.mcp.json:7-10`; `dashboard/backend/server.py:343-371`, `dashboard/backend/server.py:445-453` |
| FUN-26 | Query DB in sola lettura | MCP `db` con il tool `db_query`: solo SELECT, rifiuta DDL/DML e statement multipli, massimo 100 righe | Agente | SQL, progetto | righe (troncate a 100) | **NUOVA** [DEDOTTO: 1.0 era tool-agnostic, `LIMET:README.md:7-9`] | `mcp/db/server.py:26-30`, `mcp/db/server.py:61`, `mcp/db/server.py:115` |
| FUN-27 | Configurazione per progetto e segreti | `config.yaml` (committato) + `config.local.yaml` (gitignored, segreti), con deep-merge e default | Sviluppatore, dashboard | YAML | configurazione effettiva | **NUOVA** | `config/loader.py:10-58`; `config/config.yaml:1-12`; `.gitignore:2` |
| FUN-28 | Lingua IT/EN | `language` in config. Skill e agenti scrivono i documenti nella lingua configurata; la dashboard ha un toggle | Sviluppatore | `it`/`en` | documenti e UI nella lingua scelta | **EVOLUTA**: in 1.0 c'erano due alberi documentali (`LIMET:README.md:13-24`) | `config/config.yaml:5`; `skills/limet-new/SKILL.md:12`; `dashboard/backend/server.py:176-182` |
| FUN-29 | Dashboard web | UI React su `http://127.0.0.1:8787` per le operazioni (Status, Init, Projects, Re-index, Setup, Analyze) e le guide. Dettaglio in §5 | Sviluppatore | browser | operazioni di setup | **EVOLUTA**: sostituisce il Launcher 1.0 (`LIMET:scripts/launcher.html:94`, `LIMET:scripts/limet-launcher.py:434-510`) | `dashboard/run.py:1-158`; `docs/DASHBOARD.md:3-64` |
| FUN-30 | Progetti collegati | Link/unlink simmetrico tra due progetti indipendenti: ognuno riceve la collection dell'altro | Sviluppatore (dashboard) | progetti A e B | `collections` nel registry | **INVARIATA** nel concetto; in 1.0 c'era `limet_related.py` (`LIMET:scripts/limet_related.py:2-7`) | `dashboard/backend/server.py:268-306` |
| FUN-31 | Workspace multi-modulo | Init con "Workspace": scopre i moduli con `docs/`, una collection e un grafo; ogni modulo ha il proprio `limet/` | Sviluppatore (dashboard) | root X | registry + collection + grafo | **EVOLUTA**: in 1.0 c'era `-Workspace` negli script (`LIMET:README.md:34`) | `dashboard/backend/server.py:379-466`; `limet/FRAMEWORK_MANUAL.md:76-81` |
| FUN-32 | Blocchi istruzioni nei progetti target | `register_project.py instructions --tool claude\|copilot\|both [--graphify]` genera o aggiorna i blocchi in `CLAUDE.md` e/o `.github/copilot-instructions.md` del progetto | Sviluppatore | nome progetto, root | blocchi marcati nei file di istruzioni | **INVARIATA**: già multi-tool, unica parte di LIMET2 che produce file per Copilot | `mcp/cerebro/register_project.py:8`, `mcp/cerebro/register_project.py:69-80`, `mcp/cerebro/register_project.py:186-188`, `mcp/cerebro/register_project.py:219-225` |
| FUN-33 | Guide HTML IT/EN | 3 guide SPA (setup, project init, workflow) servite dalla dashboard | Sviluppatore | browser | pagine HTML | **EVOLUTA**: in 1.0 c'erano `install.html` e `workflow.html` (`LIMET:it/guides/`) | `guides/{it,en}/*.html`; `dashboard/backend/server.py:506-521` |
| FUN-34 | Manuale e indice del framework | `limet/FRAMEWORK_MANUAL.md`, `MASTER_INDEX.md`, `ONBOARDING_CHECKLIST.md` | Sviluppatore | — | documentazione | **EVOLUTA** | `limet/MASTER_INDEX.md:1-62`; `limet/FRAMEWORK_MANUAL.md:1-103` |

### 3.1 Funzionalità di LIMET 1.0 non presenti in LIMET2

Servono a chiarire il perimetro. Non sono requisiti di porting: vedi OOS-04.

| Elemento 1.0 | Stato in LIMET2 | Fonte |
| --- | --- | --- |
| Compatibilità tool-agnostic (Copilot + Claude) | Rimossa ("Claude-only") | `docs/OPTIMIZATIONS.md:10-13`; `LIMET:README.md:4-7` |
| Doppio albero documentale `it/` + `en/` | Rimosso: un solo albero + `language` | `docs/OPTIMIZATIONS.md:12-13`; `LIMET:README.md:13-24` |
| Template CODEBASE_ANALYSIS, CROSS_PROJECT_CHANGE, MODULE_MAP, GLOSSARY, NON_TECHNICAL_SUMMARY come file separati | Assenti come file. Restano solo i template inline nelle skill e i 7 documenti dell'analyzer. `CLAUDE.md` cita ancora `limet/templates/CODEBASE_ANALYSIS_TEMPLATE.md`, che non esiste [DEDOTTO: incoerenza] | `limet/MASTER_INDEX.md:60-62`; `CLAUDE.md:60-85` |
| Script di attivazione `limet.ps1`/`limet.sh` e indicizzazione `limet-index.*` | Sostituiti da plugin + dashboard | `docs/MIGRATION.md:7-14` |

---

## 4. Flussi d'uso e casi d'uso

Ogni flusso è descritto come si presenta oggi in Claude Code. Quando il comportamento in Copilot cambia, la nota "Copilot" rimanda al requisito RF corrispondente.

### UC-01 — Installare LIMET2 (AS-IS, solo Claude Code: non applicabile a LIMET2-Copilot)

1. Prerequisiti: Python ≥3.10, dipendenze (`pip install -e .`), Qdrant, Ollama e Postgres facoltativi (`pyproject.toml:9-24`; `docs/SETUP.md:26`).
2. `claude plugin marketplace add marco-scibetta/LIMET2` (`INSTALL.md:13`).
3. `claude plugin install limet@limet-marketplace` (`INSTALL.md:14`).
4. Riavviare la CLI e verificare che `limet` sia `enabled` (`docs/SETUP.md:64-65`).
5. Verifica funzionale: chiedere in linguaggio naturale "voglio aggiungere una feature di login" (`INSTALL.md:21`).
- **Copilot**: sostituito da UC-13. Requisiti RF-01, RF-02, RF-30, RF-33, RF-34.

### UC-13 — Installare LIMET2-Copilot da repository git (TO-BE)

Nessun passo richiede Claude Code (RF-33). Il repository git di LIMET2-Copilot fa anche da
marketplace: contiene il catalogo `.github/plugin/marketplace.json` [CPR]. I nomi
`limet2-copilot` (plugin) e `limet2-marketplace` (marketplace) seguono la decisione Q-01. Il nome
del marketplace è un **default proposto, non confermato** (Q-21).

**Percorso A, consigliato: repository git remoto come marketplace.**
1. Prerequisiti: Copilot CLI installata e autenticata; Git; **uv** [UV-INST]. Python **non** è un prerequisito: lo scarica uv come Python *managed* [UV-PY]. Qdrant lo installa il setup e Ollama lo installa il setup se manca (UC-20). Postgres resta facoltativo e serve solo per il tool `db`, come in LIMET2 (`docs/SETUP.md:101-103`).
2. Registrare il marketplace con **una** delle sorgenti ammesse da `copilot plugin marketplace add` [CLI-DOC `cli:copilot plugin marketplace add`]:
   - GitHub: `copilot plugin marketplace add marco-scibetta/LIMET2-Copilot`. Con `#<tag>` si fissa una versione, per esempio `…/LIMET2-Copilot#v1.0.0` [CPR].
   - Qualsiasi host git, GitLab aziendale compreso: `copilot plugin marketplace add https://<host>/<percorso>/LIMET2-Copilot.git` oppure `ssh://git@<host>/<percorso>/LIMET2-Copilot.git`.
3. Installare: `copilot plugin install limet2-copilot@limet2-marketplace`. È l'unica forma che resterà supportata: l'installazione diretta da URL o cartella è deprecata [CLI-DOC `cli:copilot plugin install`].
4. Verificare: `copilot plugin list` mostra `limet2-copilot` abilitato. In sessione, `/skills list`, `/agent` e `/mcp` mostrano skill, agenti e server (RF-30).
5. Setup ex novo dell'ambiente (UC-20). Al primo avvio la dashboard lo propone da sola (RF-48).
6. Primo avvio: `/limet2-copilot:limet-doctor`, poi la dashboard per la configurazione (RF-37, RF-40).

**Percorso B: clone locale** (rete aziendale, nessun accesso diretto all'host dalla CLI, uso offline).
1. `git clone <url> <cartella>`.
2. `copilot plugin marketplace add <cartella>` (percorso locale ammesso [CLI-DOC]).
3. `copilot plugin install limet2-copilot@limet2-marketplace`.
4. Aggiornamento: `git pull` nella cartella, poi `/restart`. I plugin di un marketplace locale si caricano dalla loro cartella reale, senza `copilot plugin update` [CPR].

**Percorso C: sviluppo del plugin.** `copilot --plugin-dir <cartella>/plugins/limet2-copilot` carica il plugin senza installarlo [CLI-DOC `flag:--plugin-dir`].

**Accesso a repository privati**:
- GitHub via HTTPS: se l'autenticazione fallisce, la CLI riprova una volta con il token GitHub dell'utente collegato; se fallisce ancora serve `/login` [CPR].
- Altri host: credenziali git dell'utente (credential helper o chiave SSH) [DEDOTTO: la CLI usa Git, vedi la nota "Copilot CLI can fetch a public marketplace with Git" in [MKT]]. Da verificare con un test su GitLab aziendale (GAP-14 in ANALISI-TECNICA).

**Aggiornamento**:
- `copilot plugin marketplace update limet2-marketplace`, poi `copilot plugin update limet2-copilot@limet2-marketplace`.
- In alternativa `"autoUpdate": true` sulla voce del marketplace in `extraKnownMarketplaces` delle impostazioni utente [CPR].
- Se la nuova versione cambia `uv.lock` o la versione fissata di Qdrant, il primo avvio della dashboard o di un server MCP lo segnala. Si allinea con `setup --sync` (UC-20, passo 9); niente si installa senza conferma.

**VS Code**: i plugin installati da Copilot CLI vengono rilevati automaticamente; in alternativa il marketplace si aggiunge da VS Code [VSC-AP].

- **Requisiti**: RF-01, RF-02, RF-30, RF-33, RF-34, RF-35.

### UC-02 — Nuova feature (ciclo completo)

1. L'utente descrive la feature in linguaggio naturale. L'hook `intent` aggiunge al contesto il suggerimento `/limet-new` (`hooks/intent.sh:27-28`).
2. L'agente avvia `limet-new`. Crea `limet/changes/<data-slug>/` e scrive in ordine i 6-7 documenti dai template, nella lingua configurata (`skills/limet-new/SKILL.md:8-22`).
3. Le ambiguità diventano domande con data (`skills/limet-new/SKILL.md:26`).
4. L'agente aggiunge `limet/.test-logs/` al `.gitignore` del progetto (`skills/limet-new/SKILL.md:29`).
5. Per ogni task l'utente (o l'agente) avvia `limet-task N`:
   - brief di 2-3 righe e poi implementazione "senza attendere conferma" (`skills/limet-task/SKILL.md:13-15`);
   - l'hook `changelog` registra i file toccati (`hooks/changelog.sh:51-62`);
   - l'hook `guardrail` blocca build/test e commit (`hooks/guardrail.sh:22-34`).
6. `limet-test` genera TEST_PLAN e TEST_EXECUTION (`skills/limet-test/SKILL.md:8-14`). L'utente esegue `!bash scripts/run-tests.sh <comando>` (`skills/limet-test/SKILL.md:19`).
7. Facoltativo: `/goal "..."` a fine task (`docs/SUBAGENTS.md:62-65`) e/o validazione `limet-gate`.
8. `limet-archive` verifica, sposta il ciclo in archive e scrive ARCHIVE_ENTRY. Ricorda il re-index, che spetta all'utente (`skills/limet-archive/SKILL.md:9-14`).
- **Copilot**: RF-03…RF-09, RF-17, RF-23.
- **Contraddizione aperta**: `CLAUDE.md:10` chiede l'approvazione umana prima di implementare, mentre `skills/limet-new/SKILL.md:30` e `skills/limet-task/SKILL.md:15-16` dicono di procedere senza attendere conferma (Q-05).

### UC-03 — Esecuzione di un singolo task

- Precondizione: esiste una TASK_LIST attiva.
- Passi:
  1. L'utente scrive `limet-task 3`.
  2. L'agente legge il task e produce il brief nel formato di `skills/limet-task/SKILL.md:31-36`.
  3. Implementa nel perimetro dichiarato; ogni deviazione va segnalata (`skills/limet-task/SKILL.md:27`).
  4. Fornisce i comandi di verifica e resta in attesa dell'esito (`skills/limet-task/SKILL.md:18-19`).
- Postcondizione: change log aggiornato; il task non è `done` finché non c'è l'esito.

### UC-04 — Esecuzione test e registrazione dell'esito

1. L'utente lancia `!bash scripts/run-tests.sh python -m pytest tests/` dalla radice del progetto (`limet/FRAMEWORK_MANUAL.md:37`). Il `!` di Claude esegue Bash.
2. Lo script individua il ciclo attivo (`scripts/run-tests.sh:18-23`) ed esegue il comando (`scripts/run-tests.sh:30-31`).
3. Su OK aggiunge "Test outcome … OK" e cancella il log (`scripts/run-tests.sh:33-41`).
4. Su FAIL conserva `raw.log` e scrive la coda di 60 righe (`scripts/run-tests.sh:42-55`).
- **Copilot**: in Copilot CLI su Windows `!` esegue PowerShell ([CLI-DOC] `topic:input#shell-commands`). Inoltre il percorso `scripts/run-tests.sh` è relativo al progetto, non al plugin [DEDOTTO]. Vedi RF-17.

### UC-05 — Segnalazione e correzione di un bug

1. L'utente descrive il difetto. L'hook `intent` suggerisce `/limet-bug` (`hooks/intent.sh:33-34`); le occorrenze del nome comando `limet-bug` sono escluse come falsi positivi (`hooks/intent.sh:31-32`).
2. `limet-bug` scrive BUG_REPORT nel ciclo attivo o in un nuovo ciclo (`skills/limet-bug/SKILL.md:10-14`). Separa fatti e ipotesi e include il test di regressione obbligatorio (`skills/limet-bug/SKILL.md:16-20`).
3. La fix segue UC-03 e UC-04.

### UC-06 — Archiviazione

1. `limet-archive` verifica che i task siano `done` e i test registrati. Se manca qualcosa si ferma (`skills/limet-archive/SKILL.md:9-10`).
2. Sposta `limet/changes/<data-slug>/` in `limet/archive/<data-slug>/` (`skills/limet-archive/SKILL.md:11`).
3. Genera ARCHIVE_ENTRY (template da `skills/limet-archive/SKILL.md:26`).
4. Ricorda il re-index: "Launcher → Re-index", un'etichetta del 1.0 [DEDOTTO: in LIMET2 l'operazione si chiama dashboard → Re-index] (`skills/limet-archive/SKILL.md:58-59`).

### UC-07 — Analisi di un progetto non documentato

1. Nella dashboard, pagina Analyze: selezionare il progetto e "Richiedi analisi", che imposta `projects.<slug>.analyze: true` (`dashboard/backend/server.py:189-195`).
2. Nella CLI, sul progetto: `/limet-analyze` (`dashboard/frontend/src/i18n.ts:84-87`).
3. La skill controlla il flag; se è falso chiede conferma (`skills/limet-analyze/SKILL.md:15-17`). Poi avvia `limet:limet-analyzer` (`skills/limet-analyze/SKILL.md:18`).
4. L'analyzer rileva stack, struttura ed entry point e genera i 7 documenti in `docs/` senza cancellare quelli esistenti (`agents/limet-analyzer.md:13-34`).
5. Il re-index dei documenti generati spetta all'utente (`skills/limet-analyze/SKILL.md:24`).
- **Copilot**: RF-14, RF-19.

### UC-08 — Primo setup di un progetto (dashboard Init)

1. `python dashboard/run.py`. Lo script installa le dipendenze se mancano, avvia Qdrant via docker e controlla Ollama. Se il frontend non è ancora compilato lo compila con npm, poi apre il browser su :8787 (`dashboard/run.py:34-42`, `dashboard/run.py:88-138`).
2. Nella pagina Init si inseriscono nome progetto, percorso docs e, se serve, il flag "Workspace" (`dashboard/frontend/src/pages/InitPage.tsx:39`).
3. Il backend esegue in sequenza (`dashboard/backend/server.py:403-466`):
   - `register_project.py add`
   - `graphify extract --code-only` + `cluster-only`
   - `ingest_docs.py`
4. Nella pagina Setup si configurano Qdrant, Ollama e DB del progetto; il pulsante "Test" prova la connessione DB (`dashboard/frontend/src/pages/SetupPage.tsx:54-65`).

### UC-09 — Collegare due progetti

1. Pagina Projects: selezionare A e B, poi "Collega" (`dashboard/frontend/src/pages/ProjectsPage.tsx:35`).
2. Il registry aggiunge `CRB_b` ad A e `CRB_a` a B (`dashboard/backend/server.py:276-286`).
3. Da quel momento `cerebro_search` su A interroga anche B (`mcp/cerebro/server.py:73-74`). A ogni prompt l'hook ricorda il collegamento (`hooks/intent.sh:35-53`).

### UC-10 — Re-index della documentazione

1. Pagina Re-index: progetto + modalità `incremental`, `force` o `clean` (`dashboard/frontend/src/pages/ReindexPage.tsx:38`).
2. Il backend esegue `ingest_docs.py --project <p>` più `--force` o `--prune`, poi aggiorna il grafo Graphify se la root è nota (`dashboard/backend/server.py:315-373`).
- **Difetto**: l'etichetta "Progetto (vuoto = tutti)" (`dashboard/frontend/src/i18n.ts:56`) promette di reindicizzare tutto, ma senza progetto né path il backend lancia `ingest_docs.py` senza argomenti (`dashboard/backend/server.py:326-332`) [DEDOTTO: non indicizza tutti i progetti].

### UC-11 — Interrogare il contesto durante il lavoro

- L'agente chiama `cerebro_search` (RAG documentale), i tool Graphify (codice) e `db_query` (dati in sola lettura) (`CLAUDE.md:16`; `docs/MCP.md:3`).
- Senza `project`, il progetto di default è lo slug della cartella corrente (`mcp/cerebro/server.py:56-66`).

### UC-12 — Riprendere il lavoro in una nuova sessione o dopo una compattazione

- All'avvio, `resume` inietta "ciclo attivo X, task aperti …" (`hooks/resume.sh:35-48`).
- Prima della compattazione, `precompact` emette lo stato (`hooks/precompact.sh:50-55`).
- **Copilot**: l'output di preCompact viene ignorato ([HR]). Vedi RF-11.

### UC-14 — Primo avvio e diagnostica (TO-BE, FEV-01)

- **Attore**: utente, subito dopo UC-13 o quando qualcosa non funziona.
- Passi:
  1. In Copilot CLI: `/limet2-copilot:limet-doctor`. In alternativa, nella dashboard: Operazioni → Diagnostica (UI-14).
  2. Il controllo verifica, in sola lettura:
     - **uv** presente e alla versione minima (RF-48); senza uv gli hook non partono e il guardrail è inattivo (Errore);
     - **ambiente del plugin**: venv in `LIMET2_HOME/venv` presente, Python 3.12 *managed* da uv, venv allineato a `uv.lock` della versione installata del plugin (altrimenti "esegui setup --sync");
     - cartella dati scrivibile; configurazione valida (YAML leggibile, campi obbligatori);
     - **Qdrant del plugin**: binario alla versione fissata, processo attivo, `GET /readyz` = 200 [QDR-MON] sull'indirizzo configurato (default `127.0.0.1:6433`);
     - Ollama raggiungibile con il modello presente e dimensione dell'embedding = 768;
     - Graphify dell'ambiente del plugin presente e alla versione fissata (`graphifyy[mcp]==0.9.32`, `pyproject.toml:11`);
     - DB raggiungibile, se configurato;
     - plugin installato e abilitato;
     - repository remoto, se abilitato.
  3. **Installazioni estranee**: le segnala come Informazione e non le usa mai (RF-47). Esempi:
     - un altro `graphify` o `graphify-mcp` nel PATH;
     - un Qdrant diverso, per esempio un container Docker sulla porta 6333;
     - un CEREBRO esterno;
     - variabili generiche `QDRANT_URL`, `OLLAMA_URL`, `EMBEDDING_MODEL`, `PROJECT` o un file `.env`, che LIMET2 leggeva (`mcp/cerebro/ingest_docs.py:48-52`, `mcp/cerebro/project_config.py:27-30,59`) e LIMET2-Copilot ignora.
  4. Per ogni controllo mostra esito (OK / Avviso / Errore / Informazione), causa, rimedio e il comando da copiare (es. `setup --sync`, "Avvia Qdrant", `ollama pull embeddinggemma`).
  5. Con un progetto selezionato esegue una **query di controllo** su Qdrant e mostra il primo risultato. Così si capisce se l'indice è vuoto.
- **Postcondizione**: nessuna modifica. Il doctor non installa e non avvia nulla da solo: i rimedi li lancia l'utente (comando o pulsante della dashboard).
- **Requisiti**: RF-37.

### UC-15 — Configurare tutto dalla dashboard (TO-BE, FEV-05)

1. In Copilot CLI: `/limet2-copilot:limet-dashboard`, che avvia la dashboard e apre il browser con il token di sessione (UI-18) [DEDOTTO: nome della skill da confermare in ANALISI-TECNICA].
2. Menu utente → **Impostazioni** (UI-16). Per ciascuna sezione CFG-01…CFG-08 (§5.5):
   1. si modifica il campo;
   2. "Test", dove previsto;
   3. "Salva", con anteprima delle differenze.
3. Il backend valida, fa il backup della versione precedente e scrive in modo atomico in `LIMET2_HOME`. I segreti vanno in `secrets.yaml` e non tornano mai in chiaro.
4. Skill, hook e server MCP leggono la nuova configurazione alla chiamata successiva. Cambia la porta? Allora serve riavviare la dashboard, e la pagina lo segnala.
- **Requisiti**: RF-36, RF-40, RF-42.

### UC-16 — Avviare un lavoro dalla dashboard (TO-BE, FEV-05)

1. Home: l'utente scrive "aggiungere export CSV agli ordini" e sceglie progetto, azione (Nuova feature) e destinazione (Copilot CLI).
2. "Prepara" mostra `copilot -C "C:\repo\my-app" -i "/limet2-copilot:limet-new aggiungere export CSV agli ordini"`; poi "Copia".
3. L'utente incolla il comando nel terminale. Copilot CLI parte nella cartella del progetto ed esegue la skill [CLI-DOC `flag:-C`, `flag:--interactive`].
4. Il ciclo procede come in UC-02, con approvazione esplicita prima di implementare (Q-05).
- **Variante "Cerca nella knowledge base"**: nessun comando; i risultati compaiono subito nella dashboard (UI-11).
- **Requisiti**: RF-39.

### UC-17 — Stato del ciclo e ripresa (TO-BE, FEV-02)

1. In Copilot CLI: `/limet2-copilot:limet-status`. Mostra, in sola lettura:
   - change attive;
   - documenti presenti;
   - task fatti/totali e task `in_progress`;
   - ultimo esito dei test;
   - comando consigliato (es. `limet-task 4`, `limet-test`, `limet-archive`).
2. Nella dashboard la stessa informazione compare nella sidebar (UI-04 a) e in Artefatti (UI-12).
3. Per riprendere una sessione Copilot: sidebar → Sessioni Copilot → "Riprendi" copia `copilot -C "<root>" --resume <resumeId>` [CLI-DOC `flag:--resume`].
- **Sostituisce** il promemoria di fine turno di LIMET2 (`hooks/reminder.sh:27-44`), che forza la continuazione del turno (OPT-17).
- **Requisiti**: RF-12, RF-44.

### UC-18 — Descrizione della PR senza integrazione remota (TO-BE, FEV-03)

1. A ciclo completo (o quasi), in Copilot CLI: `/limet2-copilot:limet-pr`.
2. La skill legge CHANGE_PROPOSAL, SPEC, TASK_LIST (task e change log), TEST_EXECUTION e DECISIONS del ciclo attivo. Poi scrive `limet/changes/<data-slug>/PR_DESCRIPTION.md` dal template, con:
   - titolo e sintesi;
   - motivazione;
   - modifiche per task;
   - file toccati;
   - test eseguiti con esito;
   - decisioni e punti aperti;
   - eventuale issue collegata.
3. L'utente copia il testo nella PR del proprio host git. In alternativa, se l'integrazione remota è attiva, lo usa UC-19 (VCS-06).
- **Postcondizione**: un solo file creato, nessuna chiamata di rete.
- **Requisiti**: RF-45.

### UC-19 — Lavorare con issue e PR/MR di GitHub o GitLab (TO-BE, FEV-04, opt-in)

- **Precondizione**: CFG-05 abilitato per il progetto e test di connessione superato. Senza abilitazione nessuna skill chiama la rete (RF-38).
- Passi tipici:
  1. "Inizia dalla issue 123": `limet-new` legge titolo, testo ed etichette della issue (VCS-01, VCS-02) e li usa per CHANGE_PROPOSAL.
  2. Bug: `limet-bug` → BUG_REPORT; su richiesta, "apri issue" (VCS-03).
  3. A fine ciclo l'utente fa push del branch con i propri comandi (LIMET non fa mai push). Su richiesta, "apri PR in bozza" (VCS-05) con il testo di UC-18 (VCS-06).
  4. Revisione di una PR rispetto a SPEC e TASK_LIST: produce un report in locale; pubblicarlo come commento è un passo separato (VCS-07).
  5. `limet-archive`: su richiesta, commento di chiusura sulla issue (VCS-04).
- **Regola per ogni scrittura**: anteprima completa (destinazione, titolo, testo) → OK esplicito dell'utente → esecuzione. Se la modalità è "sola lettura" la scrittura viene rifiutata.
- **Dettaglio**: [`PROPOSTE-EVOLUTIVE.md`](PROPOSTE-EVOLUTIVE.md) §4.
- **Requisiti**: RF-38.

### UC-20 — Setup ex novo dell'ambiente (TO-BE)

Il setup prepara da zero tutto ciò che serve al plugin. È il corrispettivo di `dashboard/run.py` di LIMET2, che oggi:
- installa le dipendenze con `pip install -e .` nell'interprete di sistema, e solo se mancano 5 moduli (`dashboard/run.py:84-104`);
- avvia **qualunque** container Docker che si chiami `qdrant`, oppure ne crea uno (`dashboard/run.py:107-123`);
- scarica il modello di Ollama (`dashboard/run.py:126-138`).

LIMET2-Copilot invece non riusa nulla di già installato (RF-47, RF-48).

- **Attore**: utente, subito dopo UC-13; di nuovo dopo un aggiornamento del plugin (modalità `--sync`) o quando il doctor lo indica.
- **Precondizioni**: plugin installato; **uv** nel PATH [UV-INST]; accesso a internet per i download (astral.sh/PyPI per Python e dipendenze, github.com per Qdrant, ollama.com per il modello).
- **Avvio**, uno a scelta:
  - in Copilot CLI: `/limet2-copilot:limet-setup`. L'agente propone il comando e l'utente lo approva;
  - prima apertura della dashboard (`/limet2-copilot:limet-dashboard`): se l'ambiente manca, il launcher mostra nel terminale cosa installerà e chiede conferma prima di procedere, come LIMET2 (`dashboard/run.py:141-158`);
  - da terminale: `uv run --no-project --no-config --managed-python --python 3.12 "<cartella plugin>/scripts/setup.py"`. La cartella del plugin installato è `~/.copilot/installed-plugins/limet2-marketplace/limet2-copilot` [CPR].
- **Passi** (ognuno viene saltato se è già a posto, quindi il setup è ripetibile):
  1. **Prerequisiti**: uv alla versione minima, Git, sistema operativo e architettura supportati, porte libere (Qdrant 6433, dashboard 8787). Con `--check` il setup si ferma qui e mostra cosa farebbe, senza modificare nulla.
  2. **Cartella dati** `LIMET2_HOME` (RF-36) con le sottocartelle `venv/`, `qdrant/`, `logs/`, `assets/`, `jobs/`, `backups/`.
  3. **Python e dipendenze con uv**:
     - uv scarica Python 3.12 *managed* [UV-PY]; Python di sistema, Microsoft Store e `py` non si usano mai;
     - uv crea il venv in `LIMET2_HOME/venv` dal file `uv.lock` del plugin, con versioni e hash fissati [UV-ENV];
     - non scrive nel Python di sistema, in `pip --user` né in `uv tool`.
  4. **Graphify integrato**: verifica che `graphify` del venv risponda con la versione fissata (`pyproject.toml:11`).
  5. **Qdrant nativo dedicato**:
     - scarica il binario ufficiale della versione fissata dal plugin [QDR-REL] e ne verifica lo SHA-256: se non coincide si ferma;
     - lo estrae in `LIMET2_HOME/qdrant/<versione>/`;
     - scrive la configurazione: ascolto su `127.0.0.1`, porta HTTP 6433, gRPC disattivato, CORS disattivato, telemetria disattivata, dati e snapshot in `LIMET2_HOME/qdrant/` [QDR-CFG];
     - lo avvia e attende `GET /readyz` = 200 [QDR-MON].
  6. **Ollama (condiviso)**:
     - se risponde su `http://127.0.0.1:11434`, lo usa;
     - se manca, mostra il comando ufficiale di installazione e lo esegue **solo su conferma**: `OllamaSetup.exe` su Windows [OLL-WIN], `curl -fsSL https://ollama.com/install.sh | sh` su Linux [OLL-LNX];
     - scarica il modello con `POST /api/pull`, mostrando l'avanzamento [OLL];
     - verifica che l'embedding di prova abbia 768 dimensioni.
  7. **Configurazione**: crea `config.yaml` con i default **solo se manca**; un file esistente non viene mai sovrascritto. Un registry esistente resta com'è; se manca, viene creato vuoto.
  8. **Verifica finale**: esegue gli stessi controlli del doctor (UC-14) e mostra il riepilogo con il passo successivo, "Nuovo progetto" nella dashboard (UC-08).
  9. **Allineamento dopo un aggiornamento** (`--sync`): riallinea il venv al nuovo `uv.lock`. Se è cambiata la versione fissata, installa il nuovo Qdrant accanto al vecchio e lo avvia sugli stessi dati; elimina il vecchio solo se l'avvio riesce.
- **Altre modalità**:
  - `--repair` ricrea il venv e riverifica il binario di Qdrant.
  - `--uninstall` ferma Qdrant e rimuove venv e binari. Configurazione, registry e dati Qdrant restano.
  - `--uninstall --purge` cancella tutto `LIMET2_HOME`, dopo una doppia conferma.
  - Il setup va disinstallato **prima** di `copilot plugin uninstall`, perché lo script fa parte del plugin.
- **Postcondizione**: fuori da `LIMET2_HOME` cambia solo ciò che l'utente ha confermato:
  - Ollama, se è stato installato;
  - il modello, nella cartella modelli di Ollama;
  - l'interprete Python *managed* nella cartella di uv [UV-PY].
- **Requisiti**: RF-47, RF-48.

### UC-21 — Sviluppare LIMET2-Copilot con il vecchio LIMET (ambiente di sviluppo)

- **Attore**: sviluppatore di LIMET2-Copilot, che usa il vecchio LIMET (`C:\Progetti\VSC\LIMET`) per generare i documenti di ciclo e implementare il plugin.
- **Ambiente** (AMB-02): Qdrant locale in **Docker**, il container `qdrant` già presente su `localhost:6333` [ENV-DEV]. Il setup nativo di UC-20 **non** si esegue sulla macchina di sviluppo per lavorare.
- Passi:
  1. Il repository di LIMET2-Copilot si usa con `copilot --plugin-dir <repo>/plugins/limet2-copilot` (UC-13, percorso C).
  2. La cartella dati di sviluppo è `<repo>/.dev-home`, esclusa da git, impostata con `LIMET2_HOME`. Il suo `config.yaml` punta Qdrant a `http://localhost:6333` (Docker).
  3. Le dipendenze del repository si installano con uv (`uv sync`) e i test girano con `uv run pytest`.
  4. I test di integrazione su Qdrant creano solo collection con prefisso di test e le cancellano alla fine, così le collection di altri progetti nel container non vengono toccate.
  5. Il setup nativo si verifica in due modi:
     - in locale solo con `--check`, oppure con un `LIMET2_HOME` temporaneo sulla porta 6433, che non va in conflitto con il Docker su 6333;
     - per intero su macchine pulite Windows, Linux e macOS (RF-49).
  6. I documenti di ciclo si producono con il vecchio LIMET a partire da queste analisi, spostate in `docs-limet/analisi/` perché il vecchio LIMET indicizza solo `docs-limet/` (`LIMET:it/FRAMEWORK_MANUAL.md:746-760`; decisione A19). Le modifiche si pianificano prima come roadmap e poi una alla volta, ciascuna approvata (A20). `limet/`, `AGENTS.md` e `CLAUDE.md` restano esclusi da git in locale, come fa `limet.ps1 init` (`LIMET:scripts/limet.ps1:466-470`; A21).
- **Requisiti**: RF-49.

### UC-22 — Esercitarsi nel playground (TO-BE)

Il playground è un ambiente isolato per imparare il plugin senza toccare i dati reali (GLO-30, DOC-10).

- **Attore**: utente nuovo o formatore; sviluppatore, per il collaudo del manuale (DOC-11).
- **Precondizioni**: plugin installato e setup completato (UC-20). Nei comandi, `<limet>` sta per `uv run --no-project --no-config --managed-python --python 3.12 "<cartella plugin>/scripts/limet.py"`.
- **Passi**:
  1. **Creazione**, da terminale: `<limet> playground init`. Crea:
     - la cartella dati dedicata `~/.limet2-copilot-playground`, con il manifest `playground.json`;
     - un Qdrant dedicato su `127.0.0.1:6434`, con i dati dentro quella cartella (Q-34);
     - la configurazione del playground: dashboard sulla porta 8788, `general.playground: true`;
     - i progetti d'esempio `pg-shop` e `pg-lib` in `<home>/workspace/`, registrati con slug `pg_*`.
     Se il modello di embedding manca in Ollama, il download chiede una conferma separata.
  2. **Sessione Copilot del playground**: in un **nuovo** terminale si imposta la cartella dati e si avvia un nuovo processo Copilot:
     - PowerShell: `$env:LIMET2_HOME="$HOME\.limet2-copilot-playground"; copilot -C "$HOME\.limet2-copilot-playground\workspace\pg-shop"`;
     - bash: `LIMET2_HOME="$HOME/.limet2-copilot-playground" copilot -C "$HOME/.limet2-copilot-playground/workspace/pg-shop"`.
     Hook e server MCP ricevono la variabile perché Copilot passa l'ambiente ai processi che avvia ([CLI-DOC] `setting:env`) [DEDOTTO: l'ereditarietà si verifica con TST-28].
  3. **Dashboard del playground**: si apre con `/limet2-copilot:limet-dashboard` dalla sessione del passo 2. La topbar mostra il badge PLAYGROUND (UI-07).
  4. **Esercizi**: l'utente segue gli esercizi PG-xx del manuale (DOC-10), in ordine o singolarmente.
  5. **Reset**, solo da terminale: `<limet> playground reset`. Riporta progetti, registry, collection e configurazione del playground allo stato di fine init.
  6. **Rimozione**: `<limet> playground remove` cancella la cartella del playground, dopo conferma.
- **Regole di isolamento**:
  - init, reset e remove agiscono solo su una cartella che contiene il manifest `playground.json`;
  - rifiutano la cartella dati principale (`~/.limet2-copilot`) e qualunque suo alias (collegamento simbolico, giunzione, percorso equivalente);
  - le root dei progetti registrati devono stare dentro `<home>/workspace/`;
  - il playground usa solo il proprio Qdrant (`infra.qdrant.managed: yes`) e ha l'integrazione VCS spenta (`vcs.enabled: no`). L'utente può attivarla solo su un repository di test (DOC-10).
- **Postcondizione**: dopo il reset il playground è uguale a dopo l'init. Il reset non annulla:
  - gli effetti remoti delle operazioni VCS (issue, commenti, PR sui repository di test);
  - i modelli scaricati in Ollama;
  - le modifiche a database esterni fatte con il tool `db`.
- **Requisiti**: RF-52, RF-36, RF-47.

---

## 5. Funzionalità della dashboard HTML

### 5.1 Dashboard attuale di LIMET2 (AS-IS)

La dashboard si avvia con `python dashboard/run.py` (`CLAUDE.md:3`; `dashboard/run.py:154-158`) ed è servita su `http://127.0.0.1:8787` (`dashboard/backend/server.py:545`). Il frontend è in React 18 + Vite 5 (`dashboard/frontend/package.json:10-20`).

Il ruolo della dashboard è dichiarato in `docs/DASHBOARD.md:3`: copre le "operazioni" (ops), mentre il lavoro lo svolge l'agente. In particolare non genera spec e non implementa codice (`docs/DASHBOARD.md:58-60`).

| ID | Pagina / elemento | Funzione | API | Fonte |
| --- | --- | --- | --- | --- |
| DSH-01 | Status | Raggiungibilità di Qdrant e Ollama + elenco dei progetti registrati. Usa URL di default fissi, non la configurazione per progetto [DEDOTTO: difetto] | `GET /api/status` | `dashboard/frontend/src/pages/StatusPage.tsx:17`; `dashboard/backend/server.py:231-248` |
| DSH-02 | Init | Registra il progetto, estrae il grafo Graphify e indicizza i documenti; con "Workspace" include i `docs/` dei moduli | `POST /api/init` | `dashboard/frontend/src/pages/InitPage.tsx:39`; `dashboard/backend/server.py:403-466` |
| DSH-03 | Projects | Elenco dei progetti (slug, docs, root, collection) e link/unlink | `GET /api/projects`, `POST /api/link`, `POST /api/unlink` | `dashboard/frontend/src/pages/ProjectsPage.tsx:20-51`; `dashboard/backend/server.py:251-306` |
| DSH-04 | Re-index | Re-index incrementale, force o clean + aggiornamento Graphify | `POST /api/reindex` | `dashboard/frontend/src/pages/ReindexPage.tsx:38`; `dashboard/backend/server.py:315-373` |
| DSH-05 | Setup | Configurazione Qdrant, Ollama e DB per progetto, salvata in `config.local.yaml`; test della connessione DB; password mascherata in lettura | `GET/POST /api/config`, `POST /api/config/test` | `dashboard/frontend/src/pages/SetupPage.tsx:38-65`; `dashboard/backend/server.py:78-88`, `dashboard/backend/server.py:139-169` |
| DSH-06 | Analyze | Imposta e legge il flag `analyze`; spiega di eseguire `/limet-analyze` "in Claude Code" | `GET/POST /api/analyze` | `dashboard/frontend/src/pages/AnalyzePage.tsx:29-38`; `dashboard/frontend/src/i18n.ts:84-87` |
| DSH-07 | Toggle lingua 🇮🇹/🇬🇧 | Cambia la lingua della UI e scrive `language` in `config.local.yaml` | `POST /api/language` | `dashboard/frontend/src/App.tsx:44`; `dashboard/backend/server.py:176-182` |
| DSH-08 | Guide | Link alle guide setup, project-init e workflow nella lingua corrente | `GET /docs/{setup,project-init,workflow}?lang=` | `dashboard/frontend/src/App.tsx:72-80`; `dashboard/backend/server.py:506-521` |
| DSH-09 | Selettore cartelle | Componente PathInput che elenca le sottocartelle di un percorso | `GET /api/browse` | `dashboard/frontend/src/components/PathInput.tsx:31`; `dashboard/backend/server.py:469-485` |
| DSH-10 | Info | Informazioni di base del backend | `GET /api/info` | `dashboard/backend/server.py:127-129` |
| DSH-11 | Avvio automatico | Installa le dipendenze pip se mancano, avvia Qdrant (docker), verifica Ollama, libera la porta 8787, compila il frontend se manca `dist` | — | `dashboard/run.py:30-158` |

Limiti dichiarati: la dashboard non può avviare agenti; per questo l'analisi parte dalla CLI (`limet/changes/2026-11-24-project-analysis/CHANGE_PROPOSAL.md:24-25`).

Altri limiti dell'AS-IS che il TO-BE corregge:
- **Operazioni sincrone**: Init e Re-index aspettano fino a 600 s per ogni passo (registrazione dell'Init: 120 s) nella stessa richiesta HTTP, senza avanzamento né annullamento (`dashboard/backend/server.py:338`, `:366`, `:443`, `:448`, `:450`, `:457-458`).
- **Status con default**: usa URL fissi invece della configurazione (`dashboard/backend/server.py:235-236`).
- **CORS aperto**: `allow_origins=["*"]` (`dashboard/backend/server.py:21-26`).
- **Font esterni**: Google Fonts (`dashboard/frontend/src/theme.css:1`).
- **Configurazione non completa**: non si configurano Graphify, i moduli, gli hook, la lingua delle skill per progetto né i repository remoti. Alcuni valori restano modificabili solo a mano nei file YAML (`config/config.yaml:1-12`; `config/config.local.example.yaml:1-17`).

### 5.2 Dashboard di LIMET2-Copilot (TO-BE): principi

Decisioni del SUPERVISORE: C1–C8 in §8.1.

| ID | Principio |
| --- | --- |
| DP-01 | È una **web app locale** servita dal backend Python su `127.0.0.1` e aperta nel browser. Non è un'app desktop. LIMET2-Copilot si usa da **Copilot CLI** |
| DP-02 | **Pilotaggio completo**: ogni parametro usato da skill, hook, server MCP e script si legge e si modifica dalla dashboard. L'utente non deve mai aprire un file di configurazione (RF-40) |
| DP-03 | Il lavoro dell'agente resta in Copilot CLI. La dashboard non contiene chat e non esegue skill. **Prepara il comando** da copiare (C3) e mostra risultati, stato e artefatti. Il principio è lo stesso di LIMET2 (`docs/DASHBOARD.md:3`, `docs/DASHBOARD.md:58-60`) |
| DP-04 | Layout ispirato all'app desktop di Claude: sidebar con navigazione, selettore del progetto, lista contestuale, riquadro di stato, piè utente; area centrale con saluto e casella di comando. La **palette** è diversa: grafite + smeraldo LIMET (C1) |
| DP-05 | Tutte le funzioni DSH-01…DSH-11 restano, ricollocate e corrette (§5.6) |
| DP-06 | La dashboard **non modifica** la configurazione di Copilot (`~/.copilot/…`) né i documenti di ciclo LIMET. Di Copilot legge solo lo stato; i documenti li scrive l'agente |
| DP-07 | Nessuna risorsa esterna a runtime (font, script, CDN): funziona anche offline |

### 5.3 Layout (wireframe)

```text
┌─ sidebar (280 px, collassabile) ─┬─ topbar ──────────────────────────────────────────────────────┐
│ ☰  ◧  ‹  ›                       │ Home · my-app                          [>_] [IT] [📁] [?]      │ UI-07
│ ┌──────────────────────────────┐ ├───────────────────────────────────────────────────────────────┤
│ │ + Nuovo                      │ │ ⚠ Ollama non raggiungibile su :11434 → `ollama serve`    ✕   │ UI-08
│ │ ⌕ Cerca                      │ │                                                               │
│ │ ▤ Artefatti                  │ │                 Cosa facciamo ora, Marco?                     │ UI-09
│ │ ⧉ Integrazioni               │ │   ┌───────────────────────────────────────────────────────┐   │
│ │ 📖 Documentazione            │ │   │ Descrivi cosa vuoi fare…                              │   │
│ │ ⋯ Altro                      │ │   │ [+]                                       [Prepara ▶] │   │
│ └──────────────────────────────┘ │   └───────────────────────────────────────────────────────┘   │
│  my-app ⌄                  UI-03 │     ⬡ my-app ⌄    ✦ Nuova feature ⌄           Copilot CLI ⌄  │
│  CHANGE IN CORSO           UI-04 │     [Nuova feature] [Bug] [Task] [Test] [Archivia]           │
│   • 2026-12-01-login   ▓▓▓░ 60%  │     [Analizza] [Cerca nella knowledge base]                   │
│  SESSIONI COPILOT                │                                                               │
│   • Refactor login       ↻       │                                                               │
│ ┌──────────────────────────────┐ │                                                               │
│ │ ● Qdrant ● Ollama ○ DB       │ │                                                               │ UI-05
│ │ 1 problema · Diagnostica →   │ │                                                               │
│ └──────────────────────────────┘ │                                                               │
│ (M) Marco · v1.0.0          ⌄    │                                                               │ UI-06
└──────────────────────────────────┴───────────────────────────────────────────────────────────────┘
```

### 5.4 Catalogo degli elementi della dashboard (UI-xx)

Colonna "Origine": la funzione AS-IS da cui deriva (DSH-xx) oppure **NUOVA**.

| ID | Elemento | Comportamento | Dati / sorgente | Priorità | Origine |
| --- | --- | --- | --- | --- | --- |
| UI-01 | Struttura | Sidebar fissa (collassabile con ◧; sotto i 900 px diventa un pannello a scomparsa), topbar, area avvisi, contenuto. Routing con hash: ogni pagina ha un **link diretto** (es. `#/impostazioni/repository?progetto=my-app`). ‹ › usano la cronologia del browser. Scorciatoie: `Ctrl+K` Cerca, `Ctrl+N` Nuovo, `Ctrl+,` Impostazioni | — | MUST | NUOVA |
| UI-02 | Navigazione principale | Voci: Nuovo, Cerca, Artefatti, Integrazioni, **Documentazione**, Operazioni (ex «Altro»). La voce attiva è evidenziata | — | MUST | DSH-08 (Documentazione) + NUOVA |
| UI-03 | Selettore progetto | Elenco dei progetti registrati + "Aggiungi progetto" (→ UI-10). Il progetto scelto fa da contesto a tutte le pagine ed è ricordato nel browser | registry `projects.json` | MUST | DSH-03 |
| UI-04 | Lista contestuale | (a) **Change in corso**: cartelle `limet/changes/*` del progetto, con avanzamento di TASK_LIST (voci `[x]` / voci totali); un clic apre Artefatti. (b) **Sessioni Copilot recenti** del progetto (`name`, `modifiedAt`, `branch`); "Riprendi" copia `copilot -C "<root>" --resume <resumeId>`. Se il comando fallisce o il formato cambia, la sottosezione si nasconde e Diagnostica lo segnala | (a) file system; (b) `copilot sessions list --json --cwd <root> --limit 10` [CLI-DOC `cli:copilot sessions list`], campi verificati solo in locale [CLI-LOC] | MUST (a), SHOULD (b) | NUOVA |
| UI-05 | Riquadro stato sistema | Indicatori: ambiente del plugin (venv allineato a `uv.lock`), Qdrant del plugin, Ollama, DB, Graphify; numero di problemi → Diagnostica. Si può chiudere per la sessione | Diagnostica (UI-14) | MUST | DSH-01 (corretto) |
| UI-06 | Piè utente | Iniziale, nome visualizzato, versione. Menu: Impostazioni, Documentazione, Lingua, Informazioni | CFG-01 | MUST | NUOVA |
| UI-07 | Topbar | Titolo e progetto. Azioni: **[>_]** copia il comando del contesto (es. in Artefatti `limet-task 3`); **[IT/EN]** lingua; **[📁]** apre la cartella del progetto nel file manager (in caso di errore copia il percorso); **[?]** guida della pagina. Badge **PLAYGROUND** quando `general.playground` è vero (UC-22) | — | MUST | DSH-07 + NUOVA |
| UI-08 | Area avvisi | Messaggi di Diagnostica, fine dei job, esito dei salvataggi. Si chiudono; nessuna notifica di sistema operativo | — | SHOULD | NUOVA |
| UI-09 | Home e casella di comando | Saluto "Cosa facciamo ora, {nome}?". Testo libero più tre selettori: **progetto**, **azione** (Nuova feature → `limet-new`, Bug → `limet-bug`, Task → `limet-task <n>`, Test → `limet-test`, Archivia → `limet-archive`, Analizza → `limet-analyze`, **Cerca nella knowledge base**), **destinazione** (Copilot CLI / VS Code). "Prepara" mostra l'anteprima del comando con "Copia": CLI `copilot -C "<root>" -i "/limet2-copilot:limet-new <testo>"`; VS Code `/limet2-copilot:limet-new <testo>` da incollare nella chat [DEDOTTO: GAP-15 sul nome del comando in VS Code]. Le virgolette sono gestite secondo la shell scelta in CFG-01. Con "Cerca" mostra subito i primi 5 risultati (UI-11). Pulsanti rapidi sotto la casella | `-C`, `-i` [CLI-DOC `flag:-C`, `flag:--interactive`] | MUST | NUOVA (C2, C3) |
| UI-10 | Nuovo | Due schede. **Nuovo progetto**: procedura guidata in 5 passi. (1) Nome, con anteprima dello slug. (2) Root (selettore cartelle). (3) Cartelle docs (default `<root>\docs`, aggiungi o rimuovi). (4) Opzioni: workspace multi-modulo con i moduli rilevati selezionabili, Graphify, collegamenti, repository remoto (facoltativo, saltato di default). (5) Riepilogo, poi Init come job (UI-15). **Nuova change**: apre la casella di comando con l'azione già scelta | `POST /api/init` evoluto | MUST | DSH-02, DSH-09 |
| UI-11 | Cerca | Query con filtri: progetto, includi progetti collegati, limite 1–20, ambito (knowledge base / artefatti LIMET per nome e testo). Ogni risultato mostra punteggio, fonte, collection ed estratto evidenziato; azioni: copia percorso, apri artefatto. Stessa logica di `cerebro_search` (`mcp/cerebro/server.py:69-93`) | Qdrant + Ollama | MUST | NUOVA |
| UI-12 | Artefatti | Albero di `limet/changes` e `limet/archive`. Per ogni change: documenti presenti e mancanti rispetto al set atteso (CHANGE_PROPOSAL, SPEC, PLAN, TASK_LIST, TEST_PLAN, E2E_VERIFICATION, TEST_EXECUTION, DECISIONS, ARCHIVE_ENTRY), avanzamento di TASK_LIST, ultima modifica. Visualizzatore Markdown in **sola lettura**; azioni: copia comando (`limet-task N`, `limet-test`, `limet-archive`), apri cartella | file system (solo dentro `<root>/limet`) | MUST | NUOVA |
| UI-13 | Integrazioni | Una scheda per ciascuna voce, con "Configura" (→ CFG) e "Test": **Qdrant** (quello del plugin: versione, porta, processo attivo, **Avvia / Ferma / Riavvia**, log; collection e chunk del progetto. Se in CFG-02 è configurato un Qdrant esterno, mostra solo URL e raggiungibilità); **Ollama** (URL, presenza del modello, "Scarica modello" come job); **Graphify** (quello integrato nell'ambiente del plugin, versione, grafo presente e data; RF-47); **Database** (configurato, raggiungibile); **Ambiente del plugin** (versione di uv, Python *managed*, venv allineato a `uv.lock`; se non è allineato, comando `setup --sync` da copiare, da eseguire a dashboard chiusa [DEDOTTO: su Windows un venv in uso non si può sostituire]); **Server MCP** (`cerebro`, `db`, `graphify` avviabili dall'ambiente del plugin); **Repository remoti** (provider, esito dell'ultimo test, modalità); **Copilot CLI** (versione, plugin installato e abilitato) | `copilot plugin list --json` → `{ name, marketplace?, version?, enabled, source, installedFrom? }` [CPR]; Ollama `GET /api/tags`, `POST /api/pull` [OLL]; Qdrant `GET /readyz` [QDR-MON] | MUST | DSH-01 + NUOVA |
| UI-14 | Operazioni (ex «Altro») | **Re-index**: incrementale, force, clean, più aggiornamento Graphify, come job. **Analizza**: flag più comando `/limet2-copilot:limet-analyze`. **Diagnostica**: elenco dei controlli con esito, causa, rimedio e comando da copiare; stessi controlli di `limet-doctor` (RF-37). **Setup**: stato di ogni passo di UC-20 ed esito dell'ultimo setup; comandi `--check`, `--sync`, `--repair`, `--uninstall` da copiare. **Job** (UI-15). **Informazioni**: versione, cartella dati, percorsi, licenza. **Playground**: stato letto da `~/.limet2-copilot-playground/playground.json` (assente, creato, data dell'ultimo reset) e comandi `playground init`, `reset` e `remove` da copiare; nessun job (UC-22) | `LIMET2_HOME/logs/setup-*.log` | MUST | DSH-04, DSH-06, DSH-10 + NUOVA |
| UI-15 | Job in background | Init, Re-index, Ingest, Graphify, Scarica modello. Mostra stato (in coda, in corso, ok, errore, annullato), fase e avanzamento (file n/N quando disponibile), log in tempo reale, Annulla, durata. Conserva la cronologia degli ultimi 20 job. **Un solo job pesante per progetto** alla volta | `LIMET2_HOME/jobs/` | MUST | NUOVA (corregge il limite sincrono di §5.1) |
| UI-16 | Impostazioni | Pagina con sotto-menu CFG-01…CFG-08 (§5.5). Ogni campo ha etichetta, descrizione breve, default, validazione immediata e "?" verso la guida (DOC-07). Salvataggio per sezione con **anteprima delle differenze**; "Test" dove applicabile. I **segreti sono in sola scrittura**: si vede "•••• impostato il <data>", con "Sostituisci" e "Rimuovi" | `GET/PUT /api/settings/*` | MUST | DSH-05 + NUOVA |
| UI-17 | Documentazione | Voce in sidebar, nel menu utente e "?" contestuali. Apre le **guide HTML** (§5.7) servite dalla dashboard, alla pagina e all'ancora giuste e nella lingua corrente. Voce **Manuale d'uso** (DOC-08), con l'etichetta "(italiano)" quando la UI è in inglese (Q-33) | `/guide/<lingua>/<pagina>.html#<ancora>` | MUST | DSH-08 (evoluta) |
| UI-18 | Sicurezza | Ascolta solo su `127.0.0.1`. `run.py` genera all'avvio un **token di sessione** casuale e lo passa nell'URL che apre (frammento `#t=`); il browser lo tiene in `sessionStorage` e lo manda nell'header `X-Limet-Token`; senza token la risposta è 401. Header `Host` ammesso solo per `127.0.0.1`/`localhost` (protezione dal DNS rebinding). CORS disattivato (stessa origine). I segreti non escono mai dal backend né finiscono nei log | — | MUST | NUOVA (corregge CORS `*`) |
| UI-19 | Stile e accessibilità | Palette in §5.4.1, font di sistema, nessuna risorsa esterna. Contrasto WCAG AA, focus visibile, uso completo da tastiera, `aria-label` sulle icone. Layout ottimale da 1024 px, pannello a scomparsa sotto i 900 px | — | MUST | NUOVA |
| UI-20 | Lingua | IT/EN per tutte le stringhe. La lingua è condivisa con le skill (`general.language`) | `dashboard/frontend/src/i18n.ts` | MUST | DSH-07 |

#### 5.4.1 Palette "grafite + smeraldo" (decisione C1)

L'accento verde è lo stesso di LIMET2 (`dashboard/frontend/src/theme.css:13-15`). Gli sfondi grafite neutri sostituiscono l'ardesia blu (`dashboard/frontend/src/theme.css:4-7`). L'arancio-terracotta dell'app Claude non si usa.

| Token | Valore | Uso |
| --- | --- | --- |
| `--bg` | `#141618` | Area principale |
| `--bg-sidebar` | `#1a1d20` | Sidebar |
| `--surface` | `#202428` | Card, casella di comando, menu |
| `--surface-2` | `#282d32` | Hover, campi |
| `--border` | `#32383e` | Bordi |
| `--text` | `#e6e8ea` | Testo |
| `--text-muted` | `#9aa1a9` | Testo secondario |
| `--accent` | `#22c55e` | Pulsante primario, voce attiva, link |
| `--accent-hover` | `#4ade80` | Hover dell'accento |
| `--accent-dim` | `rgba(34,197,94,.14)` | Sfondo della voce attiva, focus ring |
| `--warning` / `--danger` / `--info` | `#f59e0b` / `#ef4444` / `#38bdf8` | Avvisi, errori, informazioni |
| Font testo | `system-ui, "Segoe UI", Roboto, sans-serif` | — |
| Font del saluto | `Georgia, "Times New Roman", serif` | Titolo della Home |
| Font codice | `ui-monospace, "Cascadia Code", Consolas, monospace` | Comandi e log |

### 5.5 Impostazioni (CFG-xx): pilotaggio completo senza file

Tutti i valori stanno in `LIMET2_HOME` (default `~/.limet2-copilot/`; RF-36):
- `config.yaml`: valori non segreti.
- `secrets.yaml`: password e token. Permessi ristretti all'utente; i valori non vengono mai restituiti dal backend (C4).
- `projects.json`: registry, compatibile con CEREBRO.

Una variabile d'ambiente, se presente, **prevale** sul file (C4). La dashboard mostra sempre l'**origine** del valore effettivo: default, file o variabile d'ambiente.

| ID | Sezione | Campi (chiave) | Validazione / test | Segreti | Origine |
| --- | --- | --- | --- | --- | --- |
| CFG-01 | Generale | Nome visualizzato (`general.display_name`, default il nome utente del sistema operativo); lingua `it`/`en` (`general.language`); destinazione comandi Copilot CLI / VS Code (`general.command_target`); shell per i comandi copiati auto / PowerShell / bash (`general.shell`); porta (`general.dashboard.port`, default 8787, richiede riavvio); apertura del browser all'avvio (`general.dashboard.open_browser`); cartella dati (sola lettura, con origine); modalità playground (`general.playground`, sola lettura, scritta da `playground init`: UC-22) | Porta 1024–65535 libera | — | DSH-07 + NUOVA |
| CFG-02 | Infrastruttura | **Qdrant gestito dal plugin** (`infra.qdrant.managed`, default sì): porta HTTP (`infra.qdrant.port`, default **6433**, richiede riavvio di Qdrant); avvio automatico all'accesso al sistema (`infra.qdrant.autostart`, default no); versione installata (sola lettura). Con `managed: no` si indica un **URL esterno** (`infra.qdrant.url`), usato per esempio nell'ambiente di sviluppo (UC-21) e segnalato come Avviso dal doctor. URL Ollama (`infra.ollama.url`, default `http://127.0.0.1:11434`); modello di embedding (`infra.ollama.model`, default `embeddinggemma`, decisione A18; alternativa `nomic-embed-text`); prompt di task del modello (`cerebro.embedding.document_prefix` e `query_prefix`, precompilati per il modello scelto: OPT-56); dimensione (`infra.ollama.dim`, default 768, rilevata con un embedding di prova); permanenza del modello in memoria (`cerebro.ollama.keep_alive`, default `30m`: OPT-51); soglia di conferma del re-index completo in minuti (`cerebro.reindex.confirm_minutes`, default 10: RF-51). Il campo "container Docker" di LIMET2 non esiste più (A12) | Test Qdrant `GET /readyz` [QDR-MON] e `GET /collections` [QDR]; porta 1024–65535 libera; test Ollama `GET /api/tags` più presenza del modello e, per `embeddinggemma`, versione di Ollama ≥ 0.11.10 [OLL-GEM]; "Scarica modello" `POST /api/pull` [OLL]. Se cambiano modello, prompt o dimensione compare l'avviso "serve Re-index force" | — | DSH-05 + NUOVA (corregge BUG-24: oggi vale il primo progetto, `config/loader.py:46-52`) |
| CFG-03 | Progetti | Per progetto: nome; slug (sola lettura); root (deve esistere); cartelle docs (lista, esistenza verificata); includi `limet/changes` e `limet/archive` (default sì, `dashboard/backend/server.py:436-441`); moduli workspace (rilevati, selezionabili; `dashboard/backend/server.py:388-400`); progetti collegati, link/unlink (il collegamento riguarda solo Qdrant, `guides/it/limet-project-init.html:262`); Graphify attivo; flag analisi (`projects.<slug>.analyze`, booleano, default `false`, nello schema di configurazione dalla 0005 e documentato nella guida `impostazioni` come `projects-analyze`; autorizza `/limet-analyze` su quel progetto); override dell'infrastruttura (avanzato). **Rimuovi progetto** con doppia conferma: la collection Qdrant **non** viene cancellata. "Elimina collection" è un'azione separata e chiede di digitare lo slug | Percorsi esistenti; slug unico | — | DSH-02, DSH-03, DSH-06 + NUOVA |
| CFG-04 | Database (per progetto) | Abilitato; motore PostgreSQL; host; porta; database; utente; **password**; `sslmode`; limite righe (default 100, `mcp/db/server.py:61`); timeout della query | Test: connessione più `SELECT 1` in sessione read-only | password | DSH-05 + NUOVA |
| CFG-05 | **Repository remoti** (per progetto, opt-in) | **Abilita** (`vcs.enabled`, default **no**). Provider GitHub.com / GitHub Enterprise Server / GitLab.com / GitLab self-managed. URL API automatico (`https://api.github.com`, `https://gitlab.com/api/v4`), modificabile per GHES (`https://HOST/api/v3`) e self-managed (`https://HOST/api/v4`). Repository `owner/nome` (GitHub) oppure percorso o ID del progetto (GitLab). Pulsante "Rileva" che legge `git remote get-url origin` nella root. Branch predefinito (letto via API). **Token** come segreto, oppure "usa variabile d'ambiente" (default `LIMET2_GITHUB_TOKEN` / `LIMET2_GITLAB_TOKEN`, Q-30: si evitano `COPILOT_GITHUB_TOKEN`, `GH_TOKEN` e `GITHUB_TOKEN`, che Copilot CLI usa per autenticarsi con precedenza sulle credenziali salvate [CLI-DOC] `topic:environment#environment-variables-4`; coerente con RF-47). Modalità **sola lettura** (default: VCS-01, VCS-02 e il report locale di VCS-07) / lettura e scrittura. **Anteprima obbligatoria** prima di ogni scrittura (sempre attiva, mostrata bloccata). Etichette per le issue create da BUG_REPORT (default `bug`). Sync TASK_LIST → issue (default no, una sola direzione). CA aziendale (file PEM, facoltativa; la verifica TLS non si disattiva). Timeout (default 20 s) | **Test connessione**: identità (`GET /user`, `GET /api/v4/user`), accesso al repository, permessi effettivi, limite di chiamate residuo, versione GitLab (`GET /api/v4/version`). Sotto il campo token sono indicati i permessi minimi: GitHub fine-grained Issues e Pull requests RW, Contents R (serve a VCS-05 e VCS-07), Metadata R; GitLab `read_api` per la lettura, `api` per la scrittura (`PROPOSTE-EVOLUTIVE.md` §4.6, VRK-10) | token | NUOVA (RF-38; `PROPOSTE-EVOLUTIVE.md` §4) |
| CFG-06 | Hook | Promemoria a fine turno (`hooks.reminder`); suggerimento del comando dall'intento (`hooks.intent`); change log automatico (`hooks.changelog`); tutti di default sì. Guardrail **sempre attivo**, in sola lettura con l'elenco dei comandi bloccati (`hooks/guardrail.sh`). Snapshot prima della compattazione e ripresa sempre attivi | Effetto dal prossimo evento hook [DEDOTTO: gli script leggono la configurazione a ogni esecuzione] | — | NUOVA |
| CFG-07 | Copilot | Sola lettura: versione della CLI, stato del plugin, marketplace registrato, comandi da copiare per aggiornamento, verifica e disinstallazione. La dashboard non scrive in `~/.copilot` (DP-06) | `copilot --version`, `copilot plugin list --json` [CPR] | — | NUOVA |
| CFG-08 | Avanzate | Configurazione effettiva in YAML (sola lettura, segreti mascherati, origine di ogni valore). **Esporta** senza segreti. **Importa** con validazione, anteprima delle differenze e conferma. **Backup** automatico a ogni salvataggio (ultimi 10) e ripristino. Nessuna migrazione automatica da LIMET2: installazione e configurazione partono da zero (Q-15, OOS-10). Percorsi dei file (sola lettura) | Schema di validazione; scrittura atomica | — | NUOVA |

### 5.6 Riconduzione delle funzioni attuali (DSH → UI/CFG)

| DSH | Dove si trova nel TO-BE | Delta |
| --- | --- | --- |
| DSH-01 Status | UI-05, UI-13 | Usa la configurazione reale (non i default); aggiunge DB, Graphify, dipendenze e Copilot |
| DSH-02 Init | UI-10 | Procedura guidata, moduli selezionabili, job con avanzamento e annullamento |
| DSH-03 Projects, link/unlink | UI-03, CFG-03 | Modifica completa del progetto; rimozione con doppia conferma |
| DSH-04 Re-index | UI-14 | Job in background; un solo job per progetto |
| DSH-05 Setup | CFG-02, CFG-04 | Infrastruttura globale più override per progetto; segreti in sola scrittura; `sslmode`, limite righe, timeout |
| DSH-06 Analyze | UI-14, UI-09 | Comando Copilot pronto da copiare |
| DSH-07 Lingua | UI-07, CFG-01 | Invariata |
| DSH-08 Guide | UI-02, UI-17 | Guide HTML navigabili, "?" contestuali |
| DSH-09 Selettore cartelle | UI-10, CFG-03 | Invariato (protetto dal token) |
| DSH-10 Info | UI-14 Informazioni | Aggiunge cartella dati e percorsi |
| DSH-11 Avvio automatico | `run.py` | Frontend precompilato (niente npm, Q-10), token di sessione, avvio di Qdrant facoltativo |

### 5.7 Documentazione utente in HTML (DOC-xx)

Requisito del SUPERVISORE: documentazione **dettagliata, arricchita, facilmente navigabile**, in **HTML ben formattato** e raggiungibile dalla dashboard. Il modello di qualità sono le guide di LIMET2 (`guides/it/workflow.html`, `guides/it/limet-setup.html`, `guides/it/limet-project-init.html`).

| ID | Requisito | Priorità |
| --- | --- | --- |
| DOC-01 | **Formato**: pagine HTML statiche e autonome, generate da sorgenti Markdown con un unico modello (DEC in ANALISI-TECNICA). La dashboard le serve su `/guide/<lingua>/<pagina>.html`; si possono aprire anche dal disco (link relativi). Le guide del catalogo DOC-04 esistono in IT ed EN; il manuale d'uso (DOC-08) solo in italiano nella prima release (Q-33) | MUST |
| DOC-02 | **Navigazione**: indice di tutte le guide nella barra laterale; indice della pagina (h2/h3) fisso, con la sezione corrente evidenziata; breadcrumb; pulsanti precedente/successivo; **ricerca** full-text su tutte le guide, eseguita nel browser su un indice JSON generato in build; ancora permanente su ogni titolo; selettore IT/EN che mantiene pagina e sezione (guide DOC-04); link "Torna alla dashboard" | MUST |
| DOC-03 | **Formattazione**: stesso stile della dashboard (grafite + smeraldo) e dei componenti delle guide LIMET2 (passi numerati, card, pill, note; `guides/it/workflow.html:54-154`). Riquadri Nota / Suggerimento / Attenzione / Pericolo. Blocchi di codice con evidenziazione e pulsante **Copia**. Schede Windows / macOS / Linux per i comandi. Tabelle. Diagrammi Mermaid già convertiti in SVG (nessun JS esterno). Screenshot della dashboard. Stampa pulita. Nessuna risorsa esterna | MUST |
| DOC-04 | **Catalogo** (IT ed EN, stessa struttura): (1) Panoramica; (2) Installazione: percorsi A/B/C di UC-13, prerequisiti, verifica, aggiornamento, disinstallazione; (3) Primo avvio e setup: setup ex novo con uv (UC-20: passi S1–S9, modalità `--check`/`--sync`/`--repair`/`--uninstall`, cosa viene installato e dove), doctor, dashboard, Qdrant nativo del plugin, Ollama condiviso, Postgres facoltativo; evolve `guides/it/limet-setup.html`; (4) Dashboard: giro di ogni pagina UI-xx con screenshot; (5) Impostazioni: riferimento di ogni campo CFG-xx con significato, default ed esempi; è la destinazione dei "?"; (6) Project init e re-index; evolve `guides/it/limet-project-init.html`; (7) Workflow: i 4 flussi più le regole; evolve `guides/it/workflow.html`; (8) Riferimento comandi: skill `/limet2-copilot:*`, agenti, argomenti, esempi; (9) Repository remoti GitHub/GitLab: opt-in, token e permessi, operazioni, sicurezza; (10) VS Code; (11) Risoluzione problemi: sintomo → causa → rimedio; evolve `docs/SETUP.md:170-179`; (12) FAQ; (13) Note di rilascio | MUST |
| DOC-05 | **Coerenza verificata da test**: le guide DOC-04 in IT ed EN hanno la stessa struttura e le stesse ancore; nessun link interno rotto; nessuna citazione di "Claude" (RF-33); ogni campo CFG ha la sua ancora nella guida Impostazioni | MUST |
| DOC-06 | **Documenti del repository** in Markdown, brevi, che rimandano alle guide HTML: `README.md` (presentazione e installazione rapida), `INSTALL.md`, `CHANGELOG.md`, `CONTRIBUTING.md` (sviluppo del plugin con il vecchio LIMET nell'ambiente AMB-02 di UC-21: Qdrant Docker, `.dev-home`, `uv sync`, `uv run pytest`, `--plugin-dir`, collaudo del setup su macchina pulita) | MUST |
| DOC-07 | **Link dalla dashboard**: voce "Documentazione" (UI-02); "?" accanto a ogni campo CFG e a ogni titolo di pagina, verso l'ancora precisa; ogni controllo di Diagnostica rimanda al paragrafo di Risoluzione problemi | MUST |
| DOC-08 | **Manuale d'uso** in italiano, scritto a fine sviluppo sul plugin realmente implementato (TB-34 in ANALISI-TECNICA). Pagine HTML con lo stesso modello delle guide (DOC-01…DOC-03): indice, ricerca, ancore stabili, link dalla dashboard (UI-17). Capitoli, ognuno con ancora fissa: (1) Concetti e glossario; (2) Installazione da repo git, setup ex novo (uv, Qdrant, Ollama e modello), aggiornamento e disinstallazione; (3) Dashboard: ogni pagina e ogni impostazione, senza mai modificare file a mano; (4) Ciclo LIMET: new, task, test, archive, bug, analyze, status, doctor, pr; (5) Knowledge base CEREBRO, Graphify e progetti collegati; (6) DB MCP; (7) Hook e guardrail: cosa bloccano e perché; (8) Integrazione GitHub/GitLab opt-in: attivazione, token, sola lettura e scrittura, anteprima e conferma; (9) Uso da VS Code; (10) Risoluzione dei problemi; (11) Riferimento rapido dei comandi. Più due pagine: Scenari (DOC-09) e Playground (DOC-10). L'intestazione riporta la versione del plugin e la versione di Copilot CLI del collaudo. Il manuale rimanda alle ancore delle guide DOC-04 invece di copiarne le tabelle. Documenta solo funzioni implementate | MUST |
| DOC-09 | **Catalogo degli scenari SCN-xx e matrice di copertura.** Gli scenari si derivano in modo sistematico, senza inventarli, da UC, FUN (come fonte), RF, CFG, UI, controlli del doctor (UC-14) e operazioni VCS-01…VCS-08. Tipi: **N** normale; **E** errore (input errato, permesso negato, guardrail che blocca, sola lettura che rifiuta una scrittura); **R** ripristino (servizio fermo, modello mancante, token non valido, sandbox attiva, job interrotto); **T** trasversale (primo utilizzo, più progetti e workspace, aggiornamento del plugin con lo stato conservato, cambio del modello di embedding con il re-index). Per ogni funzione c'è almeno uno scenario N, uno E e uno R, dove applicabili. La matrice ha le colonne `SCN \| tipo \| UC \| RF \| TST \| PG \| stato`. Copertura obbligatoria: ogni UC salvo UC-01 (AS-IS, non applicabile) e UC-21 (sviluppo), e ogni RF visibile all'utente, cioè tutti salvo RF-46 e RF-49 | MUST |
| DOC-10 | **Playground** (UC-22, GLO-30). Ambiente: cartella dati dedicata `~/.limet2-copilot-playground` con il manifest `playground.json`; Qdrant dedicato su `127.0.0.1:6434` (Q-34); dashboard sulla porta 8788; progetti d'esempio `pg-shop` e `pg-lib`, inclusi nel plugin; slug `pg_*`; VCS spento. Comandi `playground init`, `reset` e `remove` (UC-22). Ogni esercizio PG-xx riporta: (1) scenari SCN e UC collegati; (2) prerequisiti; (3) passi numerati, con il comando CLI esatto e il percorso nella dashboard; (4) risultato atteso, con un esempio di output; (5) come verificarlo; (6) come tornare allo stato iniziale; (7) errori comuni e rimedi; (8) tempo stimato. GitHub/GitLab solo su repository di test e solo se l'utente li attiva. Gli scenari non riproducibili restano documentati, con il motivo: GHES e GitLab self-managed; setup su macchina pulita; installazione di Ollama; installazione, aggiornamento e disinstallazione del plugin, salvo con un `COPILOT_HOME` usa e getta ([CLI-DOC] `topic:config#files-and-directories`; può richiedere un nuovo login [DEDOTTO]); VS Code [DEDOTTO: non riceve in modo affidabile il `LIMET2_HOME` del playground]; tool `db` senza un Postgres usa e getta; VCS senza un repository di test | MUST |
| DOC-11 | **Accettazione del manuale.** (a) Ogni esercizio PG-xx è eseguito sulla build candidata al rilascio, con esito, data, versione del plugin e versione di Copilot CLI registrati. (b) Dopo `playground reset` lo stato coincide con quello dopo `playground init`, anche dopo due reset consecutivi. (c) Le collection Qdrant esterne al playground hanno nomi e numero di punti invariati. (d) Il link checker non trova link né ancore rotti. (e) La dashboard apre il manuale dalla voce Documentazione | MUST |

---

## 6. Requisiti funzionali per LIMET2-Copilot

Ogni requisito indica:
- **Tracciabilità**: la funzionalità FUN di origine.
- **Verifica**: un criterio osservabile.
- **Base Copilot**: la fonte che ne dimostra la fattibilità.

| ID | Requisito | Priorità | Tracciabilità | Criterio di verifica | Base Copilot |
| --- | --- | --- | --- | --- | --- |
| RF-01 | Il plugin si installa **da un repository git** che fa anche da marketplace (`.github/plugin/marketplace.json`). Il marketplace si registra con `copilot plugin marketplace add` usando GitHub `owner/repo[#ref]`, un URL git `https://…`/`ssh://…` di qualsiasi host (GitLab compreso) oppure la cartella di un clone locale. Si installa poi con `copilot plugin install limet2-copilot@limet2-marketplace`. L'installazione diretta da URL o cartella non si usa, perché è deprecata (UC-13) | MUST | FUN-01 | Per ciascuna delle tre sorgenti, `copilot plugin list` mostra `limet2-copilot` abilitato | [CLI-DOC] `cli:copilot plugin marketplace add`, `cli:copilot plugin install`; [CPR]; [MKT] |
| RF-02 | Il plugin si aggiorna, disabilita e disinstalla con `copilot plugin update\|disable\|enable\|uninstall` senza perdere lo stato utente, perché lo stato sta in `LIMET2_HOME` (RF-36), fuori dalla copia installata | MUST | FUN-01, FUN-27 | Dopo `update` e dopo `uninstall` + `install`, `~/.limet2-copilot/config.yaml`, `secrets.yaml` e `projects.json` sono invariati | [CPR] (il plugin installato è una copia in cache) |
| RF-03 | Le 7 skill di LIMET2 (`limet-new`, `limet-task`, `limet-test`, `limet-bug`, `limet-archive`, `limet-analyze`, `cerebro`, rinominata **`limet-cerebro`** per non sovrapporsi a un `/cerebro` già presente nelle istruzioni personali dell'utente: decisione A16) più quelle nuove (RF-37, RF-44, RF-45; avvio dashboard RF-39; setup RF-48) sono disponibili sia come slash command (`/<plugin>:<skill>`) sia per invocazione automatica del modello, con supporto `$ARGUMENTS` | MUST | FUN-03…FUN-09, FUN-20 | `/skills list` le elenca; `/<plugin>:limet-new "x"` crea il ciclo | [SK]; [CLI-DOC] `topic:skills` |
| RF-04 | I documenti di ciclo (nomi, cartelle `limet/changes\|archive/<data-slug>/`, struttura dei template) sono identici a LIMET2, così un progetto è lavorabile da entrambi i plugin | MUST | FUN-03…FUN-08 | Diff strutturale dei template = 0; un ciclo creato con LIMET2 viene ripreso da LIMET2-Copilot | `docs/MIGRATION.md:24-27` (compatibilità 100% del formato) |
| RF-05 | Le regole vincolanti di `CLAUDE.md:5-12` sono attive in ogni sessione Copilot sul progetto target, senza intervento manuale dopo l'installazione | MUST | FUN-02 | `/env` mostra le istruzioni o le regole caricate; prova con una richiesta di build: l'agente rifiuta | [CPC] (`com.github.copilot/rules/` in Agent Plugins); [CI] |
| RF-06 | Il guardrail blocca build/test autonomi, comandi a effetti persistenti e comandi distruttivi sia sul tool `bash` sia sul tool `powershell`, con un messaggio esplicativo per il modello. Si estende alle forme PowerShell equivalenti (`Remove-Item -Recurse -Force`, ecc.) | MUST | FUN-16 | Test con payload `bash` e `powershell`: commit/pytest/`rm -rf`/`Remove-Item -Recurse` → deny; `git status` → allow | [HR] (preToolUse `permissionDecision: deny`; exit 2 = deny) |
| RF-07 | Ogni file creato o modificato dall'agente (tool edit, create, apply_patch e alias Claude Edit/Write) produce una riga nel change log della TASK_LIST attiva, riconoscendo sia l'intestazione "Registro modifiche" sia "Change log" | MUST | FUN-17 | Dopo un'edit c'è una riga con path, tipo (created/modified) e task | [HR] (postToolUse) [GAP: nomi dei campi `tool_input` non documentati] |
| RF-08 | All'avvio della sessione l'agente riceve ciclo attivo e task aperti | MUST | FUN-13 | Una nuova sessione su un progetto con ciclo attivo mostra il contesto "LIMET: ciclo attivo …" | [HR] (sessionStart `additionalContext`) |
| RF-09 | Il riconoscimento dell'intento (feature/analisi/bug) avvia o suggerisce la skill corretta senza che l'utente digiti comandi | SHOULD | FUN-14 | "voglio aggiungere X" → l'agente propone o avvia limet-new | [GAP]: [HR] dice che l'output di userPromptSubmitted viene scartato, [CLI-DOC] `topic:hooks#what-a-hook-receives-and-returns` dice che può aggiungere `additionalContext`. Alternativa: description delle skill + regola sempre attiva |
| RF-10 | Con progetti collegati, l'agente sa di dover interrogare `cerebro_search` con `project=<slug>` | SHOULD | FUN-15 | La sessione sul progetto A collegato a B riceve il promemoria | come RF-09; alternativa: sessionStart |
| RF-11 | Lo stato LIMET (ciclo, task aperti, ultimi file) sopravvive alla compattazione del contesto | SHOULD | FUN-18 | Dopo `/compact` l'agente sa ancora su quale task sta lavorando | [HR]: l'output di preCompact viene ignorato, quindi serve un'alternativa (snapshot su file + reiniezione) |
| RF-12 | Il promemoria di verifica/test **non forza mai** la continuazione del turno. Con task `in_progress` compare all'inizio del turno successivo (contesto aggiunto dal hook di prompt) ed è sempre consultabile con `limet-status` (RF-44). Sostituisce l'hook Stop di LIMET2, che a ogni fine turno rilancia il modello (OPT-17) | SHOULD | FUN-19 | Con un task `in_progress`: nessun turno extra dopo la risposta; il prompt successivo riceve il promemoria | [HR] (userPromptSubmitted); [GAP] su `additionalContext` (RF-09) |
| RF-13 | I subagenti `limet-writer`, `limet-gate` (sola lettura) e `limet-analyzer` sono agenti custom del plugin con gli stessi strumenti e prompt | MUST | FUN-09…FUN-11 | `/agent` li elenca; `limet-gate` non ha tool di scrittura | [CA]; [CPR] |
| RF-14 | `limet-analyze` invoca l'agente analyzer con il nome qualificato del plugin Copilot | MUST | FUN-09 | `/…:limet-analyze` genera i 7 documenti nella cartella di Q-32 (default `docs-limet/`; corregge BUG-41) | [CPR] (agenti plugin `<plugin>:<agent>`) |
| RF-15 | I server MCP `cerebro`, `db` e `graphify` sono disponibili subito dopo l'installazione, con percorsi risolti rispetto alla radice del plugin e non alla cwd | MUST | FUN-22…FUN-26 | `/mcp` mostra i 3 server connessi, avviando la sessione in qualsiasi progetto | [CPR] (`${PLUGIN_ROOT}` in `mcp.json` Agent Plugins) |
| RF-16 | Lo stato persistente (configurazione, segreti, registry `projects.json`, manifest dell'ingest, `assets/`, job, backup) sta in `LIMET2_HOME` (RF-36), fuori dalla copia installata del plugin. Nessun file di stato viene scritto nella cartella del plugin | MUST | FUN-21, FUN-22, FUN-27 | Dopo `copilot plugin update` lo stato è ancora intatto; la cartella del plugin non cambia dopo un Init | [CPR]; [DEDOTTO] la posizione di `PLUGIN_DATA` non è documentata dalla CLI, da cui RF-36 |
| RF-17 | L'esecuzione test con esito compatto (OK → log distrutto; FAIL → `raw.log` + 60 righe) funziona su Windows senza Git Bash, si invoca con un percorso indipendente dalla cwd e non serve copiarla nel progetto | MUST | FUN-06 | Da PowerShell, `!` + il comando documentato registra l'esito in TEST_EXECUTION | [CLI-DOC] `topic:input#shell-commands` |
| RF-18 | La nuova dashboard (§5.2–§5.6) conserva **tutte** le funzioni DSH-01…DSH-11, ricollocate secondo la tabella §5.6. Testi e istruzioni fanno riferimento solo a Copilot CLI e VS Code | MUST | FUN-29, DSH-01…DSH-11 | Ogni riga di §5.6 ha un test di accettazione superato; nessuna stringa "Claude" in UI e guide | [DEDOTTO] |
| RF-19 | Ogni comando mostrato o copiato dalla dashboard usa il nome qualificato del plugin (`/limet2-copilot:<skill>`), compreso Analizza (UI-14) | MUST | FUN-09, DSH-06 | Testi i18n IT ed EN; il comando copiato, incollato in Copilot CLI, avvia la skill | [SK]; [CPR] |
| RF-20 | I segreti (password DB, token VCS) stanno solo in `secrets.yaml` o in variabili d'ambiente. Non entrano mai nel contesto del modello, nelle risposte dei tool MCP, nei log o nelle risposte HTTP, nemmeno mascherati e rimandati indietro. Nella dashboard sono **in sola scrittura** (UI-16). Un salvataggio che non tocca il segreto lo lascia invariato (corregge OPT-41) | MUST | FUN-27 | Le risposte API contengono solo `{impostato: true, aggiornato_il}`; salvare CFG-02 non altera la password DB; grep dei log = 0 occorrenze | `dashboard/backend/server.py:78-88`; `dashboard/frontend/src/pages/SetupPage.tsx:38-41` |
| RF-21 | I documenti prodotti da skill e agenti sono nella lingua `language` configurata (`it`/`en`) | MUST | FUN-28 | Con `language: en` i documenti sono in inglese | — |
| RF-22 | Le guide HTML IT/EN coprono il catalogo DOC-04 e rispettano DOC-01…DOC-07 (§5.7) | MUST | FUN-33 | Test DOC-05 superati | — |
| RF-23 | Esiste un meccanismo di verifica oggettiva a fine task equivalente all'uso di `/goal`, oppure una sostituzione documentata | SHOULD | FUN-12 | Procedura documentata e provata su un task | [CLI-DOC] `command:/autopilot`: in Copilot `/goal` è un alias di `/autopilot`, con semantica diversa |
| RF-24 | Tutti gli hook funzionano su Windows (PowerShell) e su bash, senza dipendere da Git Bash | MUST | FUN-13…FUN-19 | Test su Windows senza Git Bash nel PATH | [HR] (campi `bash` e `powershell`) |
| RF-25 | Fail-safe: un errore interno di un hook non blocca mai la sessione. Il guardrail rifiuta (deny) solo per regola, mai per crash | MUST | FUN-13…FUN-19 | Input JSON malformato → nessun blocco | [HR]: preToolUse è *fail-closed* su exit non-zero diverso da 2, quindi il guardrail deve intercettare tutte le eccezioni |
| RF-26 | La generazione dei blocchi istruzioni nei progetti target resta disponibile, con destinazione `--target copilot\|agents` (`.github/copilot-instructions.md` oppure `AGENTS.md`). I blocchi CEREBRO e GRAPHIFY nominano i **tool MCP** del plugin (`cerebro_search`, tool Graphify) e **non** contengono percorsi assoluti di script né il comando `graphify` del PATH, come fa oggi LIMET2 (`mcp/cerebro/register_project.py:43-46`, `mcp/cerebro/register_project.py:53-64`; BUG-37) | SHOULD | FUN-32 | Il file del target contiene il blocco; nessun percorso del plugin né `graphify` da riga di comando nel testo; il blocco resta valido dopo `copilot plugin update` | [CI] |
| RF-27 | Progetti collegati e workspace multi-modulo funzionano come in LIMET2 | MUST | FUN-30, FUN-31 | Ricerca su A collegato a B restituisce risultati da `CRB_b` | — |
| RF-28 | Approvazione prima di implementare: regola **unica** in regole, skill e guide. `limet-task` presenta il brief e **attende l'OK esplicito** dell'utente prima di modificare file (decisione Q-05) | MUST | FUN-02, FUN-04 | Prova: `limet-task 1` si ferma dopo il brief; nessun file modificato senza OK | Q-05 (decisa) |
| RF-29 | Coesistenza: se sulla stessa macchina sono installati sia LIMET2 (Claude) sia LIMET2-Copilot, gli hook non vengono eseguiti due volte nella stessa sessione Copilot | SHOULD | FUN-13…FUN-19 | Sessione Copilot con entrambi: una sola riga di change log per edit | [CLI-DOC] `topic:config#claude-code-plugins-skills-hooks-and-settings` (Copilot legge anche le configurazioni Claude) |
| RF-30 | Esiste una procedura di verifica dell'installazione: plugin elencato, skill, agenti, hook e MCP caricati | MUST | FUN-01 | `copilot plugin list`, `/env`, `/skills list`, `/agent`, `/mcp` con l'esito atteso documentato | [CPR]; [CLI-DOC] `command:/env` |
| RF-31 | Le procedure operative interne (re-index, link, init) si invocano con percorsi del plugin installato e non con percorsi relativi alla cwd (`config/config.yaml`, `scripts/run-tests.sh`) | MUST | FUN-05, FUN-06, FUN-09, FUN-20 | Le skill funzionano da un progetto diverso dal repo del plugin | [DEDOTTO] da `skills/limet-new/SKILL.md:12`, `skills/limet-test/SKILL.md:19` |
| RF-32 | Il re-index resta un'operazione dell'utente. L'esposizione all'agente del tool `cerebro_ingest` è decisa in modo esplicito | SHOULD | FUN-20, FUN-22 | Regola documentata e coerente con i tool esposti | `skills/cerebro/SKILL.md:56`, `skills/cerebro/SKILL.md:82`; `mcp/cerebro/server.py:165` (Q-17) |
| RF-33 | **Nessuna dipendenza da Claude Code.** Installazione, uso, aggiornamento e test non richiedono il comando `claude`, la cartella `.claude-plugin/` né variabili `CLAUDE_*`. Codice, guide e UI non nominano Claude | MUST | FUN-01 | `grep -ri claude` sul pacchetto del plugin = 0 occorrenze, salvo le eccezioni tecniche elencate e motivate in ANALISI-TECNICA (es. RF-29); installazione su una macchina senza Claude Code (UC-13) superata | [CPR]; [PMR] |
| RF-34 | **Versioni e aggiornamenti via git.** Ogni release ha un tag `vX.Y.Z` coerente con `version` di `plugin.json` e del catalogo. L'utente può fissare una versione (`owner/repo#vX.Y.Z`) e aggiornare con `copilot plugin marketplace update` + `copilot plugin update`, oppure, nel percorso B, con `git pull` + `/restart` | MUST | FUN-01 | Installazione da `#v1.0.0`, poi aggiornamento a `v1.0.1`: `copilot plugin list` mostra la nuova versione e lo stato utente è intatto | [CLI-DOC] `cli:copilot plugin marketplace add`, `cli:copilot plugin update`; [CPR] |
| RF-35 | **VS Code agent mode.** Skill, agenti e server MCP funzionano anche in VS Code. Le differenze, per esempio negli hook supportati, sono documentate nella guida VS Code (DOC-04) | SHOULD | FUN-03…FUN-11 | In VS Code, con un plugin installato da CLI e rilevato in automatico, `limet-new` crea il ciclo | [VSC-AP]; [VSC-REF] |
| RF-36 | **Cartella dati `LIMET2_HOME`**, default `~/.limet2-copilot/`, ridefinibile con la variabile d'ambiente omonima. Contiene `config.yaml`, `secrets.yaml` (permessi del solo utente), `projects.json`, `venv/` (ambiente Python del plugin, RF-48), `qdrant/` (binario, configurazione e dati del Qdrant del plugin), `cache/`, `assets/`, `jobs/`, `backups/`, `logs/`. La crea il setup (UC-20). Tutti i componenti (skill, hook, MCP, script, dashboard) usano la **stessa** funzione di risoluzione | MUST | FUN-21, FUN-27 | Con `LIMET2_HOME` impostata, tutti i componenti leggono e scrivono lì; senza, in `~/.limet2-copilot` | [DEDOTTO] (corregge OPT-08) |
| RF-37 | **`limet-doctor`** (FEV-01): skill e script in sola lettura. Esegue i controlli di UC-14 e restituisce esito, causa, rimedio e comando. È esposto anche in JSON per la dashboard (UI-05, UI-14) | MUST | — (nuova) | Con Ollama spento: esito Errore e rimedio `ollama serve`; con tutto attivo: tutti OK; nessun file modificato | [SK] |
| RF-38 | **Integrazione GitHub/GitLab opt-in** (FEV-04): operazioni VCS-01…VCS-08 su github.com, GHES, gitlab.com e GitLab self-managed, **disattivata di default** per progetto. Ogni scrittura richiede anteprima e OK esplicito; nessun push; token mai nel contesto del modello. Specifica in `PROPOSTE-EVOLUTIVE.md` §4 | MUST | — (nuova) | Con `vcs.enabled: false` nessuna chiamata di rete; con l'integrazione attiva ogni scrittura mostra l'anteprima e si ferma in attesa | `PROPOSTE-EVOLUTIVE.md` §4 |
| RF-39 | **Dashboard TO-BE** (FEV-05): elementi UI-01…UI-20 (§5.4) con i principi DP-01…DP-07 (§5.2). Si avvia da Copilot CLI con una skill dedicata o da terminale con un comando documentato | MUST | FUN-29 | Ogni UI-xx ha un test di accettazione; il mockup `docs-limet/analisi/mockup/dashboard.html` è il riferimento visivo | [DEDOTTO] |
| RF-40 | **Configurazione completa senza file**: ogni parametro di CFG-01…CFG-08 (§5.5) si legge e si modifica dalla dashboard, con validazione, test, anteprima delle differenze, backup e scrittura atomica | MUST | FUN-27 | Elenco dei parametri letti dal codice = elenco dei campi CFG (test automatico); un salvataggio non valido non scrive nulla | [DEDOTTO] |
| RF-41 | **Job in background** (UI-15) per Init, Re-index, Ingest, Graphify e download del modello: avanzamento, log in tempo reale, annullamento, cronologia. Al massimo un job pesante per progetto | MUST | FUN-20, DSH-02, DSH-04 | Re-index di 10 minuti: la UI resta usabile, il log avanza, "Annulla" ferma il processo | [DEDOTTO] (corregge OPT-43) |
| RF-42 | **Sicurezza della dashboard** (UI-18): bind `127.0.0.1`, token di sessione, verifica dell'header `Host`, nessun CORS, percorsi confinati alle cartelle registrate per Artefatti e Cerca | MUST | FUN-29 | Richiesta senza token → 401; `Host: evil.example` → 400; `GET /api/artifacts?file=../../x` → 400 | [DEDOTTO] (corregge OPT-07) |
| RF-43 | **Documentazione HTML IT/EN** raggiungibile dalla dashboard: requisiti DOC-01…DOC-07 (§5.7) | MUST | FUN-33 | Test DOC-05; dalla dashboard ogni "?" apre la sezione corretta | — |
| RF-44 | **`limet-status`** (FEV-02): skill e script in sola lettura che mostrano lo stato del ciclo e il comando consigliato (UC-17). La stessa logica serve la dashboard (UI-04, UI-12) e il promemoria (RF-12) | MUST | FUN-13, FUN-19 | Su un ciclo con 3 task su 5 fatti mostra `3/5` e suggerisce `limet-task 4` | [SK] |
| RF-45 | **`limet-pr`** (FEV-03): genera `PR_DESCRIPTION.md` dal ciclo attivo con un template nella lingua configurata, senza rete (UC-18) | SHOULD | FUN-03…FUN-08 | Su un ciclo completo il file contiene task, file toccati ed esito dei test coerenti con TASK_LIST e TEST_EXECUTION | [SK] |
| RF-46 | **Ottimizzazioni degli script**: tutte le OPT a priorità ALTA di `PROPOSTE-EVOLUTIVE.md` §2 e §3 sono risolte nella prima release; le MEDIA e BASSE sono risolte o motivate. Ogni OPT ha un caso di test | MUST | — | Tabella OPT con stato "risolta" e test associato | `PROPOSTE-EVOLUTIVE.md` §2, §3 |
| RF-47 | **Componenti integrati, mai installazioni preesistenti** (vale per il plugin installato, ambiente AMB-01). CEREBRO (server MCP, ingest, registry, ricerca) è codice del plugin. Graphify è la versione fissata (`graphifyy[mcp]==0.9.32`) installata nel venv del plugin. Qdrant è l'istanza nativa installata dal setup (RF-48). Skill, istruzioni, hook, MCP, dashboard e script **non** usano: CEREBRO esterni (`C:\software\cerebro`, `C:\Progetti\CEREBRO` o altri); Graphify trovato nel PATH; installazioni globali (`uv tool`, `pipx`, `pip --user`); il Python di sistema; un Qdrant o un container Docker trovati sulla macchina; le variabili generiche `QDRANT_URL`, `OLLAMA_URL`, `EMBEDDING_MODEL`, `EMBEDDING_DIM`, `PROJECT` e i file `.env`, che LIMET2 legge e lascia prevalere sulla configurazione (`mcp/cerebro/ingest_docs.py:48-52`, `mcp/cerebro/server.py:34-36`, `mcp/cerebro/query_qdrant.py:29-31`, `mcp/cerebro/project_config.py:27-30`, `mcp/cerebro/project_config.py:59`). Si leggono solo `config.yaml` e le variabili `LIMET2_*`. Un Qdrant esterno si usa solo se l'utente lo configura in modo esplicito (CFG-02, `managed: no`). Se manca un componente integrato, il comando si ferma con errore e rimedio ("esegui il setup") e non ripiega su quello locale. Estende la regola che LIMET2 applica a CEREBRO (`skills/cerebro/SKILL.md:11`, `skills/cerebro/SKILL.md:82`) e corregge i punti in cui LIMET2 la viola (BUG-30, BUG-34…BUG-38) | MUST | FUN-20…FUN-25 | Su una macchina con `graphify` 0.9.48 nel PATH, un container `qdrant` su 6333, `QDRANT_URL` impostata e un CEREBRO esterno: Init, Re-index, MCP e ricerca usano solo i componenti del plugin (log con percorso e versione); `grep` sul pacchetto per `software\cerebro`, `Progetti\CEREBRO`, `which("graphify")`, `docker` e `os.getenv("QDRANT_URL"` = 0 | `skills/cerebro/SKILL.md:11`; `docs/MIGRATION.md:37`; `docs/ARCHITECTURE.md:80`; [ENV-DEV]; decisione A11 |
| RF-48 | **Setup ex novo con uv** (UC-20). Script `scripts/setup.py` eseguibile con `uv run --no-project` (solo libreria standard), avviabile dalla skill `limet-setup`, dal primo avvio della dashboard o da terminale. Passi: prerequisiti; `LIMET2_HOME`; Python 3.12 *managed* da uv; venv in `LIMET2_HOME/venv` creato da `uv.lock` con `uv sync --frozen --no-dev` [UV-ENV] [UV-LOC]; verifica di Graphify; Qdrant nativo della versione fissata con verifica SHA-256 [QDR-REL]; Ollama condiviso (versione ≥ 0.11.10 [OLL-GEM]) e modello `embeddinggemma` (622 MB, `POST /api/pull` [OLL]); configurazione; verifica finale. Modalità `--check` (nessuna modifica), `--sync`, `--repair`, `--uninstall` (`--purge` con doppia conferma), `--yes`. **Ripetibile**: un secondo avvio non cambia nulla. Ogni installazione fuori da `LIMET2_HOME` (Ollama) avviene solo su conferma. Un `config.yaml` esistente non si sovrascrive mai; se è malformato il setup si ferma (OPT-42). Il setup scrive nel venv un marcatore con l'impronta di `uv.lock` e la versione del plugin: hook, MCP e dashboard lo confrontano e, se non coincide, chiedono `setup --sync` invece di installare da soli | MUST | FUN-29 (evolve `dashboard/run.py:84-138`) | Su una macchina pulita Windows, Linux e macOS con solo Copilot CLI, Git e uv: il setup termina con tutti i controlli OK; il secondo avvio riporta "nulla da fare"; con l'hash di Qdrant alterato il setup si ferma senza estrarre; `--check` non crea file; `--uninstall` lascia `config.yaml`, `projects.json` e i dati Qdrant | [UV-INST]; [UV-PY]; [UV-ENV]; [QDR-REL]; [QDR-CFG]; [OLL-WIN]; [OLL-LNX]; [OLL-GEM]; decisioni A12 e A18 |
| RF-49 | **Due ambienti distinti.** AMB-01 *runtime*: il plugin installato usa solo i componenti di RF-47 e il Qdrant nativo (default `127.0.0.1:6433`). AMB-02 *sviluppo*: LIMET2-Copilot si sviluppa con il vecchio LIMET e usa il **Qdrant locale in Docker** già presente (`localhost:6333`) [ENV-DEV], con `LIMET2_HOME=<repo>/.dev-home` e Qdrant esterno configurato (CFG-02). I test di integrazione creano solo collection con prefisso di test e le cancellano alla fine. Il setup nativo si collauda per intero su macchine pulite (CI o VM), mentre sulla macchina di sviluppo si esegue solo con `--check` o con un `LIMET2_HOME` temporaneo (UC-21) | MUST | — (nuova) | Dopo la suite di test il container Docker ha le stesse collection di prima; il collaudo su macchina pulita passa sui tre sistemi operativi | decisione A17 |
| RF-50 | **Prestazioni e robustezza di CEREBRO**, con obiettivi misurati (`PROPOSTE-EVOLUTIVE.md` §3). (a) Ollama e Qdrant locali si contattano su `127.0.0.1` anche quando l'utente scrive `localhost` (OPT-50). (b) Un solo client di embedding su `/api/embed`, con `keep_alive` configurabile e con i prefissi di task del modello (OPT-51, OPT-56). (c) L'ingest calcola gli embedding a batch, con timeout e retry per batch, e scrive su Qdrant a lotti di al massimo 256 punti. Nessun file si perde per durata o dimensione (OPT-52, OPT-53; corregge BUG-39 e BUG-40). (d) Il re-index ricalcola solo i chunk nuovi o cambiati e riusa i vettori già salvati in Qdrant (OPT-54). (e) Indice `keyword` su `source` ed elenco dei source con facet (OPT-55). (f) Gli errori di una collection collegata compaiono a parte nel risultato della ricerca (OPT-37) | MUST | FUN-20…FUN-23 (evolve `mcp/cerebro/server.py:51-93` e `mcp/cerebro/ingest_docs.py:210-310`) | Sulla macchina di riferimento (`PROPOSTE-EVOLUTIVE.md` §3.1), con gli script di `tests/bench/`: ricerca su 3 collection a modello caricato con p95 < 400 ms (LIMET2 oggi: 2.195 ms); prima ricerca a modello scaricato < 3 s con `embeddinggemma` (< 1,5 s con `nomic-embed-text`); un file da 2.000 chunk indicizzato senza errori; re-index a contenuto invariato con 0 embedding; un paragrafo modificato in un file da 100 chunk con al massimo 5 embedding; elenco dei source di 5.529 punti < 50 ms; con una collection collegata inesistente l'errore compare nel risultato | `PROPOSTE-EVOLUTIVE.md` §3.2 (MIS-01…MIS-14); [OLL]; [QDR-FACET]; [GEM-MC]; [NOMIC-HF] |
| RF-51 | **Stima del costo di indicizzazione.** Il doctor e la pagina Integrazioni della dashboard (UI-13) mostrano se Ollama gira su CPU o GPU (`size_vram` di `/api/ps`) e i chunk/s misurati nell'ultimo ingest. Prima di un re-index completo (`--force`) mostrano il tempo stimato (punti della collection diviso chunk/s) e, sopra una soglia configurabile (default 10 minuti), chiedono conferma. Motivo: su CPU un re-index completo delle collection attuali richiede circa 2 ore (MIS-13) e in LIMET2 l'utente lo scopre solo durante l'esecuzione | SHOULD | FUN-22 (nuova funzione: LIMET2 non usa `/api/ps`) | Con Ollama su CPU la dashboard riporta "CPU"; con una stima sopra la soglia il re-index parte solo dopo la conferma; con una stima sotto la soglia parte subito | [OLL-PS]; `PROPOSTE-EVOLUTIVE.md` §3.4 |
| RF-52 | **Manuale d'uso e playground.** A fine sviluppo, come ultimo task prima del rilascio, si produce il manuale d'uso HTML in italiano (DOC-08), con il catalogo degli scenari e la matrice di copertura (DOC-09) e il playground guidato (DOC-10, UC-22). Il manuale documenta solo funzioni implementate e riporta la versione del plugin e quella di Copilot CLI | MUST | — (nuova); DOC-08…DOC-11; UC-22 | Tutti i criteri di DOC-11 soddisfatti; la matrice copre ogni UC e ogni RF visibile all'utente (DOC-09); `playground reset` rifiuta la cartella dati principale | [CLI-DOC] `setting:env`; [CLI-DOC] `topic:config#files-and-directories` |

---

## 7. Fuori ambito

| ID | Elemento | Motivazione |
| --- | --- | --- |
| OOS-01 | Implementazione del plugin in questa fase | Vincolo della richiesta: si producono solo i documenti di analisi |
| OOS-02 | Qualsiasi modifica a `C:\Progetti\VSC\LIMET2\` | Vincolo della richiesta (sola lettura) |
| OOS-03 | Copilot coding agent su GitHub.com e superfici diverse da Copilot CLI e VS Code agent mode | Per decisione Q-13 le superfici sono la CLI (principale) e VS Code agent mode (RF-35) |
| OOS-04 | Ripristino del doppio albero IT/EN e dei template 1.0 come file separati | Rimossi in LIMET2 per scelta (`docs/OPTIMIZATIONS.md:12-13`; `limet/MASTER_INDEX.md:60-62`). Il porting replica LIMET2, non LIMET 1.0 |
| OOS-05 | `mcp/cerebro/limet_rag.py` | Residuo di LIMET 1.0, non referenziato da `.mcp.json` né da `hooks/hooks.json` e non funzionante (importa `limet_mcp`, inesistente: `mcp/cerebro/limet_rag.py:17`) [DEDOTTO]; vedi Q-16 |
| OOS-06 | Storico di sviluppo di LIMET2 (`limet/archive/2026-11-21-limet2/`, `limet/changes/2026-11-24-project-analysis/`) e artefatti generati (`docs-limet/architecture/GRAPH_REPORT.md`) | Servono come fonte di requisiti e decisioni, non sono funzionalità da replicare |
| OOS-07 | Funzionalità valutate e scartate (sync bidirezionale, re-index automatico, dashboard dentro VS Code, chat o client ACP nella dashboard, esecuzione di skill dalla dashboard, orchestrazione multi-agente, notifiche, ricerca ibrida, telemetria) | Motivazioni in `PROPOSTE-EVOLUTIVE.md` §5. Le funzionalità **accettate** (FEV-01…FEV-05) sono in ambito: RF-37…RF-45 |
| OOS-08 | Provisioning di **Postgres** e installazione **silenziosa** di Ollama | Postgres resta un servizio esterno e facoltativo, usato solo dal tool `db`, come in LIMET2 (`docs/SETUP.md:101-103`). Ollama è condiviso con la macchina (A13): il setup lo installa solo se manca e solo su conferma esplicita (RF-48). Qdrant **non** è fuori ambito: lo installa il setup in forma nativa (RF-48, A12), al posto del `docker run` di LIMET2 (`dashboard/run.py:107-125`) |
| OOS-09 | `dashboard/frontend/bash.exe.stackdump` | File spurio di crash di Git Bash. È tracciato nel repository (`git ls-files`) nonostante la regola `*.stackdump` di `.gitignore:38` [DEDOTTO: aggiunto prima della regola o forzato] |
| OOS-10 | Migrazione automatica di configurazione e registry da LIMET2 (`config/config.local.yaml`, `mcp/projects.json`) | Decisione del SUPERVISORE (FEV-06 esclusa, Q-15): installazione e configurazione partono da zero. Restano compatibili i **documenti di ciclo** dei progetti (RF-04) |
| OOS-11 | Applicazione desktop | LIMET2-Copilot si usa da Copilot CLI; la dashboard è una web app locale (DP-01) |
| OOS-12 | Avvio di Copilot, skill o agenti dalla dashboard (terminale integrato, `copilot -p`) | Aggirerebbe l'approvazione esplicita (Q-05); la dashboard prepara solo il comando da copiare (C3, DP-03) |
| OOS-13 | Push, merge e chiusura automatica di PR/MR o issue | Restano operazioni dell'utente; il guardrail le blocca anche se chieste all'agente (PROPOSTE-EVOLUTIVE §4) |
| OOS-14 | Importazione di registry, collection o grafi già presenti sulla macchina: CEREBRO esterno (`C:\software\cerebro\projects.json`) [ENV-DEV], registry di LIMET2 (`mcp/projects.json`, `mcp/cerebro/project_config.py:15-16`), collection `CRB_*` del Qdrant Docker, `graphify-out/` generati da altre versioni | Decisioni A14 e A15: registry vuoto al primo avvio, collection create dal re-index nel Qdrant del plugin, grafi rigenerati con la versione fissata. Estende OOS-10 |
| OOS-15 | Docker come dipendenza a runtime del plugin installato | Il Qdrant del plugin è nativo (A12). Docker si usa solo nell'ambiente di sviluppo AMB-02 (A17, RF-49) o se l'utente configura un Qdrant esterno (CFG-02, `managed: no`) |
| OOS-16 | Manuale d'uso in inglese nella prima release | Proposta di Q-33: il manuale (DOC-08) è in italiano, le guide DOC-04 restano IT ed EN. La versione inglese è prevista in una release successiva |

---

## 8. Decisioni e domande aperte per il SUPERVISORE

### 8.1 Decisioni prese

Raccolte dal SUPERVISORE il 2026-12-16, in più giri di domande e con le osservazioni sui documenti.

| ID | Decisione | Effetto |
| --- | --- | --- |
| A1 | Nome del plugin `limet2-copilot`; comandi `/limet2-copilot:<skill>` (Q-01) | RF-03, RF-19 |
| A2 | Formato Agent Plugins 1.0 (Q-02) | ANALISI-TECNICA, architettura proposta |
| A3 | Distribuzione da repository git privato `marco-scibetta/LIMET2-Copilot`, che fa anche da marketplace (Q-03) | RF-01, RF-34, UC-13 |
| A4 | Approvazione: brief, poi attesa dell'OK esplicito prima di modificare file (Q-05) | RF-28 |
| A5 | `limet-writer` e `limet-gate` invocati in modo esplicito dalle skill (Q-09) | RF-13 |
| A6 | Piattaforme: Windows, Linux, macOS; hook in Python (Q-11) | RF-24 |
| A7 | I difetti di LIMET2 si correggono nel porting, ognuno tracciato (Q-18) | RF-46 |
| A8 | Dashboard distribuita già compilata (Q-10) | DSH-11, RF-39 |
| A9 | Superfici: Copilot CLI (principale) e VS Code agent mode (Q-13) | RF-35, OOS-03 |
| A10 | Nessuna dipendenza da Claude Code; installazione da repository git (osservazione su FUN-01) | RF-01, RF-33, UC-13 |
| A11 | CEREBRO e Graphify sono integrati nel plugin: non si usano mai quelli installati in locale (osservazione del SUPERVISORE durante l'analisi). Se un componente integrato manca, errore con rimedio, mai ripiego su quello locale | RF-47, UC-14, UI-13 |
| A12 | **Setup ex novo come in LIMET2**, con **uv** per Python: Python 3.12 *managed*, venv in `LIMET2_HOME/venv` da `uv.lock`, Graphify fissato nel venv, **Qdrant nativo** installato dal setup (versione fissata, SHA-256 verificato, solo `127.0.0.1`) | RF-48, UC-13, UC-20, CFG-02, OOS-08 |
| A13 | **Ollama condiviso** con la macchina: si riusa quello presente; se manca il setup lo installa solo su conferma; il modello si scarica con `/api/pull` | RF-48, UC-20 |
| A14 | **Registry nuovo**: nessuna importazione da CEREBRO esterni o da LIMET2 | OOS-10, OOS-14 |
| A15 | **Grafi rigenerati**: la prima estrazione è sempre completa, con la versione di Graphify registrata in un marcatore | OOS-14, RF-47 |
| A16 | La skill `cerebro` si chiama **`limet-cerebro`** (`/limet2-copilot:limet-cerebro`), per non collidere con il comando globale `/cerebro` delle istruzioni personali | RF-03 |
| A17 | **Due ambienti**: il plugin installato usa il proprio Qdrant nativo (AMB-01); lo sviluppo di LIMET2-Copilot con il vecchio LIMET usa il **Qdrant locale in Docker** (AMB-02) | RF-49, UC-21, OOS-15 |
| A18 | **Modello di embedding `embeddinggemma`** di default (Q-28, misura MIS-14), con i prompt ufficiali; `nomic-embed-text` resta selezionabile. Il SUPERVISORE accetta la licenza Gemma Terms of Use [GEM-TOU]. `bge-m3` è stato scartato e rimosso dall'Ollama condiviso | CFG-02, RF-48, RF-50, Q-22, Q-28 |
| A19 | Le analisi si spostano in `docs-limet/analisi/` del repository LIMET2-Copilot, perché il vecchio LIMET indicizza solo `docs-limet/` (`LIMET:it/FRAMEWORK_MANUAL.md:746-760`) | UC-21; ANALISI-TECNICA §9.4 |
| A20 | I documenti LIMET si producono con il vecchio LIMET: prima la roadmap delle modifiche `NNNN-slug`, poi una modifica alla volta, ciascuna approvata | UC-21 |
| A21 | `limet/`, `AGENTS.md` e `CLAUDE.md` del repository non si versionano: resta l'esclusione locale di `limet.ps1 init` (`LIMET:scripts/limet.ps1:466-470`) | UC-21; ANALISI-TECNICA §9.4 |
| A22 | Il SUPERVISORE conferma tutti i default proposti di §8.2 (Q-04, Q-06…Q-08, Q-12, Q-14, Q-16, Q-17, Q-19, Q-21…Q-27, Q-29…Q-34) il 2026-12-16 | §8.2; ANALISI-TECNICA §11.4 |
| B1 | L'integrazione GitHub/GitLab entra nella **prima release**, opt-in e spenta di default (Q-20) | RF-38 |
| B2 | Provider: github.com, GitHub Enterprise Server, gitlab.com, GitLab self-managed. La versione del GitLab aziendale non è nota, quindi la base è l'API REST v4 | CFG-05, VCS-xx |
| B3 | Operazioni: tutte e otto (VCS-01…VCS-08); sincronizzazione TASK_LIST → issue in una sola direzione | RF-38 |
| C1 | Palette grafite + smeraldo, con l'accento verde di LIMET2 | UI-19, §5.4.1 |
| C2 | Casella di comando centrale che prepara il comando Copilot, più la modalità "Cerca nella knowledge base" | UI-09 |
| C3 | Passaggio a Copilot CLI solo con "Copia comando" (la dashboard non apre terminali) | DP-03, OOS-12 |
| C4 | Segreti in un file in `LIMET2_HOME` con permessi ristretti, mai restituiti in chiaro; una variabile d'ambiente prevale sul file | RF-20, CFG-xx |
| C5 | Sessioni Copilot recenti nella sidebar | UI-04 |
| C6 | Mockup HTML statico in `docs-limet/analisi/mockup/` | RF-39 |
| C7 | La dashboard permette di pilotare tutto senza aprire file di configurazione; non è un'app desktop | DP-01, DP-02, RF-40 |
| C8 | Documentazione utente in HTML ben formattato, raggiungibile dalla dashboard | RF-43, §5.7 |
| D1 | Nuove funzionalità accettate: FEV-01 `limet-doctor`, FEV-02 `limet-status`, FEV-03 `limet-pr`, FEV-04 integrazione VCS, FEV-05 nuova dashboard | RF-37…RF-45 |
| D2 | **Esclusa** FEV-06, la migrazione della configurazione da LIMET2 (Q-15) | OOS-10 |

### 8.2 Domande

Valori della colonna "Stato":
- **DECISA**: c'è una riga corrispondente in §8.1.
- **DEFAULT PROPOSTO**: la proposta non è ancora confermata. Finché il SUPERVISORE non si esprime, i documenti la applicano.
- **DECISA (A22)**: default confermato dal SUPERVISORE il 2026-12-16.

| ID | Domanda | Contesto | Proposta | Stato |
| --- | --- | --- | --- | --- |
| Q-01 | Nome tecnico del plugin | Collisione con il plugin Claude `limet` (`.claude-plugin/plugin.json:2`) | `limet2-copilot` | DECISA (A1) |
| Q-02 | Formato del plugin: Agent Plugins 1.0 o legacy | [CPC], [PMR] | Agent Plugins 1.0 | DECISA (A2) |
| Q-03 | Distribuzione | [CLI-DOC] `cli:copilot plugin install`: l'installazione diretta è deprecata | Repository git come marketplace | DECISA (A3) |
| Q-04 | LIMET2 e LIMET2-Copilot: fonte unica dei template o due copie che divergono? | RF-04 | Una sola fonte dei template in LIMET2-Copilot, più un test di parità strutturale con LIMET2 | DECISA (A22) |
| Q-05 | Approvazione prima di implementare | Contraddizione tra `CLAUDE.md:10` e `skills/limet-task/SKILL.md:15-16` | Brief + OK esplicito | DECISA (A4) |
| Q-06 | Se l'hook di prompt non aggiunge contesto, il riconoscimento dell'intento si affida a description delle skill + regola sempre attiva? | [GAP] userPromptSubmitted | Sì, con verifica empirica | DECISA (A22) |
| Q-07 | Promemoria di fine turno | L'hook Stop di LIMET2 forza la continuazione del turno (OPT-17) | Eliminare l'hook di fine turno; promemoria nel hook di prompt + `limet-status` (RF-12, RF-44) | DECISA (A22) |
| Q-08 | Sostituto di `/goal`, che in Copilot è `/autopilot` | [CLI-DOC] `command:/autopilot` | `limet-gate` obbligatorio prima di `done`; `/autopilot` facoltativo e documentato | DECISA (A22) |
| Q-09 | Invocazione esplicita di writer e gate | `docs/SUBAGENTS.md:9-10` | Sì | DECISA (A5) |
| Q-10 | Dashboard già compilata o compilata al primo avvio | `dashboard/run.py:34-36` | Già compilata | DECISA (A8) |
| Q-11 | Piattaforme | `hooks/*.sh` | Tutte, hook Python | DECISA (A6) |
| Q-12 | `run-tests.sh` riscritto in Python cross-platform? | RF-17; OPT-13 | Sì, un solo script Python; nessun wrapper `.sh` | DECISA (A22) |
| Q-13 | Superfici | OOS-03 | CLI + VS Code agent mode | DECISA (A9) |
| Q-14 | Prompt di skill e agenti in inglese, documenti prodotti nella lingua configurata? | `skills/*/SKILL.md` | Sì | DECISA (A22) |
| Q-15 | Migrazione dello stato da LIMET2 | RF-16 | No | DECISA (D2) |
| Q-16 | `limet_rag.py`: eliminare, correggere o ignorare? | OOS-05; OPT-02 | Non portarlo | DECISA (A22) |
| Q-17 | Tool MCP `cerebro_ingest` | `skills/cerebro/SKILL.md:56` contro `mcp/cerebro/server.py:165`; OPT-37 | Toglierlo dall'MCP: il re-index si fa dalla dashboard (job) o dal comando documentato | DECISA (A22) |
| Q-18 | Difetti di LIMET2 | BUG-xx, OPT-xx | Correggerli | DECISA (A7) |
| Q-19 | Graphify fissato a `graphifyy[mcp]==0.9.32` | `pyproject.toml:11` | Sì, finché non c'è un test di compatibilità | DECISA (A22) |
| Q-20 | Tempi delle evolutive | OOS-07 | VCS nella prima release, opt-in | DECISA (B1) |
| Q-21 | Nome del marketplace (campo `name` del catalogo, usato in `limet2-copilot@<marketplace>`) | [CPR]: il nome viene dal catalogo, non dal repository | `limet2-marketplace` | DECISA (A22) |
| Q-22 | Senza migrazione ogni progetto si reindicizza da zero. Conviene cogliere l'occasione per adottare i prompt di task del modello (per `embeddinggemma` `task: search result \| query: ` e `title: none \| text: ` [GEM-MC]; per `nomic-embed-text` `search_query:` e `search_document:` [NOMIC-HF]), `/api/embed` ovunque e id dei chunk indipendenti dal percorso assoluto? | OPT-09, OPT-27, OPT-28. Misura MIS-07 (`PROPOSTE-EVOLUTIVE.md` §3.2): con i prefissi di nomic recall@1 passa da 0,321 a 0,411 e MRR da 0,501 a 0,558; MIS-14 usa i prompt ufficiali di ogni modello | Sì, nella prima release, con i prompt del modello configurato (OPT-56) | DECISA (A22) |
| Q-23 | Con permessi "consenti tutto" (`--allow-all`, `/yolo`), la conferma `ask` dell'hook potrebbe non fermare la scrittura VCS. Basta come barriera l'anteprima obbligatoria dello script (`--yes` accettato solo con l'id di un'anteprima appena generata) più la regola nelle istruzioni? | [GAP] su `ask` sotto allow-all; `PROPOSTE-EVOLUTIVE.md` §4 | Sì, con il rischio documentato nella guida VCS | DECISA (A22) |
| Q-24 | Porta del Qdrant nativo del plugin | 6333 è occupata dal Qdrant Docker di sviluppo [ENV-DEV]; [QDR-CFG] | `6433` (gRPC disattivato), modificabile da CFG-02 e da `setup --qdrant-port` | DECISA (A22) |
| Q-25 | Dove si collauda il setup completo su macchina pulita (RF-48, RF-49) | Sulla macchina di sviluppo si esegue solo `--check` o un `LIMET2_HOME` temporaneo (UC-21) | GitHub Actions con runner Windows, Ubuntu e macOS; in alternativa una VM Windows pulita | DECISA (A22) |
| Q-26 | API key sul Qdrant nativo | Qdrant ascolta solo su `127.0.0.1` (A12); [QDR-CFG] supporta `api_key` | Nessuna API key in v1: il loopback basta su una postazione singola. Campo facoltativo in CFG-02 | DECISA (A22) |
| Q-27 | Versione minima di uv | Opzioni usate da setup, MCP e hook verificate su uv 0.9.1 [UV-LOC] | uv ≥ 0.9; il doctor segnala le versioni precedenti | DECISA (A22) |
| Q-28 | Modello di embedding. [DEDOTTO] `nomic-embed-text` è orientato all'inglese, mentre i documenti sono soprattutto in italiano. Si valuta un modello multilingue? | Misura MIS-14 (`PROPOSTE-EVOLUTIVE.md` §3.8) su `nomic-embed-text`, `embeddinggemma` e `bge-m3`. Domande in italiano su documenti in inglese, hit@5: 0,12 / 0,60 / 0,80. Documenti in italiano: pari entro 1–2 query. Ingest: 1,50 / 1,45 / 0,55 chunk/s. Query a caldo: 144 / 127 / 501 ms. RAM: 389 MB / 693 MB / 1,24 GB. `bge-m3` è escluso dalla regola "non rallentare l'ingest più di due volte" | Default `embeddinggemma` con i prompt di [GEM-MC]; `nomic-embed-text` selezionabile in CFG-02; Ollama ≥ 0.11.10 [OLL-GEM]; licenza Gemma Terms of Use [GEM-TOU] | DECISA (A18) |
| Q-29 | Quale versione ha il GitLab self-managed aziendale? | I PAT fine-grained di GitLab esistono solo dalla 19.2 e il server MCP di GitLab solo dalla 19.5 (`PROPOSTE-EVOLUTIVE.md` §4, VRK-03). Le funzioni VCS usano solo la REST v4 | Nessuna funzione dipende dalla versione: si usa la REST v4 con PAT classico o fine-grained; il Test connessione di CFG-05 e il doctor mostrano la versione (`GET /api/v4/version`). Il SUPERVISORE comunica la versione appena nota | DECISA (A22) |
| Q-30 | Quale variabile d'ambiente si propone di default per il token VCS? | `COPILOT_GITHUB_TOKEN`, `GH_TOKEN` e `GITHUB_TOKEN` sono i token con cui Copilot CLI si autentica e prevalgono sulle credenziali salvate [CLI-DOC] `topic:environment#environment-variables-4`. Un PAT limitato a un repository messo in `GH_TOKEN` diventerebbe l'identità della CLI [DEDOTTO] (`PROPOSTE-EVOLUTIVE.md` §4, VSR-09, VRK-05) | `LIMET2_GITHUB_TOKEN` per GitHub e `LIMET2_GITLAB_TOKEN` per GitLab (CFG-05), coerente con RF-47; il nome resta modificabile | DECISA (A22) |
| Q-31 | Nei repository privati con piano GitHub Free o Pro le PR in bozza non esistono. Che cosa fa VCS-05? | `PROPOSTE-EVOLUTIVE.md` §4, VRK-07 e VSR-07 | Si ferma e spiega il motivo. Una PR normale si apre solo con una nuova anteprima e un nuovo OK esplicito | DECISA (A22) |
| Q-32 | In quale cartella `limet-analyze` scrive i 7 documenti di analisi del progetto target? | LIMET2 è incoerente: `agents/limet-analyzer.md:9` e `skills/limet-analyze/SKILL.md:10`, `:19` dicono `docs/`, `CLAUDE.md:33` dice `docs-limet/` (BUG-41). Il vecchio LIMET usa solo `docs-limet/` per non toccare la `docs/` del progetto (`LIMET:it/FRAMEWORK_MANUAL.md:746-760`) | `docs-limet/`, usata da analyzer, regole, blocco istruzioni, Init e re-index (DEC-64) | DECISA (A22) |
| Q-33 | Il manuale d'uso esiste anche in inglese nella prima release? | Le guide DOC-04 sono IT ed EN (DOC-01); il manuale (DOC-08) è lungo e va collaudato esercizio per esercizio (DOC-11) | Solo italiano nella prima release; con la UI in inglese la voce è "Manuale d'uso (italiano)" (UI-17); inglese in una release successiva (OOS-16; DEC-65) | DECISA (A22) |
| Q-34 | Il playground usa un Qdrant dedicato oppure il Qdrant del plugin con un prefisso di collection? | Con un prefisso, un errore del reset potrebbe toccare le collection reali; con un'istanza dedicata il reset cancella solo la propria cartella dati | Qdrant dedicato su `127.0.0.1:6434`, con i dati in `~/.limet2-copilot-playground/qdrant/`, più slug `pg_*` (DEC-66) | DECISA (A22) |
