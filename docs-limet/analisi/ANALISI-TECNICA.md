# LIMET2-Copilot — Analisi tecnica

> Documento di input per il LIMET precedente (`C:\Progetti\VSC\LIMET`), che lo userà per generare i
> documenti LIMET del progetto **LIMET2-Copilot**: un plugin per **GitHub Copilot CLI** (usabile anche
> in VS Code agent mode) con le stesse funzionalità di LIMET2, **installabile da un repository git**
> e **senza alcuna dipendenza da Claude Code** (RF-01, RF-33).
> Questo documento descrive *come* è fatto LIMET2 (componenti, dipendenze, stato, interazioni) e *come*
> si porta su Copilot (capacità verificate, mappatura, architettura, test, rischi). Le parti AS-IS
> (§1–§6) citano Claude Code perché descrivono LIMET2 "com'è": sono **stato attuale da sostituire**,
> non istruzioni per LIMET2-Copilot.
> Documenti gemelli: [`ANALISI-FUNZIONALE.md`](ANALISI-FUNZIONALE.md) (cosa deve fare il plugin: FUN, UC,
> RF, OOS, Q) e [`PROPOSTE-EVOLUTIVE.md`](PROPOSTE-EVOLUTIVE.md) (ottimizzazioni, nuove funzionalità,
> studio GitHub/GitLab). Indice di navigazione: [`README.md`](README.md).

## Indice

| § | Sezione | Contenuto principale |
| --- | --- | --- |
| 0 | [Metadati e convenzioni](#0-metadati-e-convenzioni) | Citazioni, prefissi ID, classificazione, fonti aggiuntive |
| 1 | [Architettura attuale](#1-architettura-attuale) | Diagramma AS-IS, strati ARC-xx, osservazioni |
| 2 | [Inventario dei componenti](#2-inventario-dei-componenti) | CMP-001…CMP-110 con destinazione nel porting, esclusioni |
| 3 | [Dipendenze e prerequisiti](#3-dipendenze-e-prerequisiti) | DEP-xx: Python, Node, servizi e porte, runtime host, prerequisiti TO-BE |
| 4 | [Dettaglio dei componenti](#4-dettaglio-dei-componenti) | Manifest, istruzioni, agenti, skill, hook, MCP, CEREBRO, script, dashboard, documentazione, test |
| 5 | [Stato, file e configurazione](#5-stato-file-e-configurazione) | File persistenti, variabili d'ambiente, precedenza della configurazione |
| 6 | [Installazione attuale e interazioni](#6-installazione-attuale-e-interazioni) | Passi di installazione AS-IS, diagrammi di sequenza |
| 7 | [Capacità di GitHub Copilot verificate](#7-capacità-di-github-copilot-verificate) | CAP-xx con fonte ufficiale |
| 8 | [Mappatura Claude Code → GitHub Copilot](#8-mappatura-claude-code--github-copilot) | MAP-01…43, MAP-F01…F34, conteggi, eccezioni RF-33 |
| 9 | [Architettura proposta per LIMET2-Copilot](#9-architettura-proposta-per-limet2-copilot) | TB-xx, HKC-xx, API-xx |
| 10 | [Strategia di test](#10-strategia-di-test) | TST-xx |
| 11 | [Gap, rischi e decisioni aperte](#11-gap-rischi-e-decisioni-aperte) | BUG-01…40, GAP-01…16, RSK-xx, DEC-xx |

---

## 0. Metadati e convenzioni

| Voce | Valore |
| --- | --- |
| Documento | ANALISI-TECNICA |
| Versione | 1.0 (bozza per il SUPERVISORE) |
| Data | 2026-12-16 |
| Sorgente analizzata | `C:\Progetti\VSC\LIMET2\`, commit `7e66ac5c769bfc74fb0ff848ba13e1253de8b44e`, 110 file tracciati (`git ls-files`), working tree pulito (`git status --porcelain` vuoto) |
| Riferimento "vecchio LIMET" | `C:\Progetti\VSC\LIMET\` (LIMET 1.0), sola lettura |
| Piattaforma di destinazione | GitHub Copilot CLI, build 1.0.126 (documentazione integrata + docs.github.com consultati il 2026-12-16). [CLI-ENV] e [CLI-HELP] ricontrollati il 2026-12-16 sulla build locale 1.0.127: testo invariato |
| Stato | DRAFT: da approvare dal SUPERVISORE |

### 0.1 Convenzioni di citazione

- `percorso:riga` oppure `percorso:riga-riga`: percorso **relativo alla radice di LIMET2**
  (`C:\Progetti\VSC\LIMET2\`). Più intervalli dello stesso file sono separati da virgola
  (`.mcp.json:4, 12`). Esempio: `hooks/resume.sh:21-30`.
- `LIMET:percorso:riga`: file del vecchio LIMET (`C:\Progetti\VSC\LIMET\`).
- `[CPR]`, `[HR]`, ecc.: fonti ufficiali, elencate in `ANALISI-FUNZIONALE.md` §0.3 e in §0.4.
  I numeri di riga di [HR], [CPR] e [CPC] si riferiscono al Markdown restituito da
  `https://docs.github.com/api/article/body?pathname=…` per la pagina della fonte.
- **[DEDOTTO]**: affermazione ricavata per inferenza, non scritta esplicitamente nelle fonti.
- **[GAP]**: punto che la documentazione ufficiale Copilot non chiarisce e che va verificato in modo
  empirico (elenco in §11.2).
- Colonna **Righe** delle tabelle: numero **totale** di righe del file al commit analizzato
  (`binario` per i file non testuali, con la dimensione in byte).
- Colonna **Destinazione nel porting** (§2): percorso relativo alla cartella del plugin
  `plugins/limet2-copilot/`; "radice repo:" indica un file alla radice del repository LIMET2-Copilot,
  che è insieme marketplace e progetto di sviluppo (§9). `LIMET2_HOME` è la cartella dati
  dell'utente, default `~/.limet2-copilot` (RF-36).
- Decisioni del SUPERVISORE: si citano come "decisione A11" ecc. (`ANALISI-FUNZIONALE.md` §8.1).

### 0.2 Prefissi degli identificativi

| Prefisso | Significato | Sezione |
| --- | --- | --- |
| ARC-xx | Strato dell'architettura attuale | §1 |
| CMP-xxx | Componente (file tracciato) di LIMET2 | §2 |
| DEP-xx | Dipendenza o prerequisito (AS-IS e TO-BE) | §3 |
| CAP-xx | Capacità di GitHub Copilot verificata su fonte ufficiale | §7 |
| MAP-xx | Mappatura di un componente Claude Code → Copilot | §8 |
| MAP-Fxx | Mappatura di una funzionalità FUN-xx → Copilot (stesso numero) | §8 |
| TB-xx | Elemento dell'architettura TO-BE | §9 |
| HKC-xx | Contratto di un hook TO-BE (evento, input, output, esito) | §9 |
| API-xx | Endpoint del backend della nuova dashboard | §9 |
| TST-xx | Caso o gruppo di test | §10 |
| BUG-xx | Difetto di LIMET2 da non riportare nel porting | §11.1 |
| GAP-xx | Punto non chiarito dalla documentazione ufficiale Copilot | §11.2 |
| RSK-xx | Rischio | §11.3 |
| DEC-xx | Decisione tecnica (presa o aperta, con rimando a Q-xx) | §11.4 |
| GLO, FUN, UC, DSH, DP, UI, CFG, DOC, RF, OOS, Q, AMB | Glossario, funzionalità, casi d'uso, dashboard, requisiti, fuori ambito, domande, ambienti | [`ANALISI-FUNZIONALE.md`](ANALISI-FUNZIONALE.md) §0.2 |
| FEV, OPT, VCS, MIS, SCA | Nuove funzionalità, ottimizzazioni degli script, operazioni GitHub/GitLab, misure, scalabilità | [`PROPOSTE-EVOLUTIVE.md`](PROPOSTE-EVOLUTIVE.md) |

### 0.3 Legenda della classificazione

Ogni MAP-xx e MAP-Fxx di §8 ha una delle tre classi seguenti. Le colonne "Destinazione nel porting"
(§2) e "Nel porting" (§3) anticipano la stessa classificazione.

| Classe | Significato | Cosa riporta la riga |
| --- | --- | --- |
| 1:1 | Il componente o la funzione si porta senza modifiche di comportamento (al più cambia il percorso o il nome) | Destinazione |
| Adattamento | Copilot offre un corrispettivo, ma serve una modifica | La modifica, descritta e con fonte |
| Non replicabile | Su Copilot manca il corrispettivo, **oppure** non conviene portarlo perché difettoso od obsoleto | Sempre un'alternativa proposta, con fonte o [DEDOTTO] |

### 0.4 Fonti

L'elenco completo delle sigle (fonti ufficiali GitHub Copilot, VS Code, Ollama, Qdrant, uv e ambiente
di sviluppo [ENV-DEV]) è in [`ANALISI-FUNZIONALE.md`](ANALISI-FUNZIONALE.md#03-fonti-ufficiali-github-copilot) §0.3 e vale anche qui.
Questo documento aggiunge le sigle seguenti.

| Sigla | Fonte | Contenuto usato |
| --- | --- | --- |
| [CLI-ENV] | Output di `copilot help environment`, build 1.0.126 (ricontrollato sulla 1.0.127, testo invariato) | `COPILOT_HOME` (default `$HOME/.copilot`); `COPILOT_ALLOW_ALL`; `COPILOT_PROJECT_DIR` (alias `CLAUDE_PROJECT_DIR`); negli hook di plugin `COPILOT_PLUGIN_ROOT` e `COPILOT_PLUGIN_DATA` (alias `PLUGIN_ROOT`, `CLAUDE_PLUGIN_ROOT`, `CLAUDE_PLUGIN_DATA`); `COPILOT_SESSION_CWD`, espandibile come `${COPILOT_SESSION_CWD}` nelle configurazioni LSP e MCP locali |
| [CLI-HELP] | Output di `copilot --help` e `copilot plugin --help`, build 1.0.126 (ricontrollato sulla 1.0.127, testo invariato) | Opzioni `--plugin-dir`, `--additional-mcp-config`, `--agent`; sottocomandi `copilot plugin` install, uninstall, update, list ("List installed and --plugin-dir plugins"), enable, disable, marketplace; marketplace incluso di default `awesome-copilot`; installazione "from plugin marketplaces, GitHub repositories, repository subdirectories, or direct git URLs" |
| [QDR-YAML] | https://raw.githubusercontent.com/qdrant/qdrant/master/config/config.yaml | `indexing_threshold_kb: 10000` (riga 222), `full_scan_threshold_kb: 10000` (riga 264), `max_request_size_mb: 32` (riga 390) |
| [QDR-IDX] | https://qdrant.tech/documentation/manage-data/indexing/ | Indice di payload di tipo `keyword` |
| [OLL-EMBED] | https://docs.ollama.com/api/embed | `POST /api/embed` con `input` (stringa o lista), `keep_alive`, `truncate`, `dimensions` |
| [OLL-FAQ] | https://docs.ollama.com/faq | Per default un modello resta in memoria 5 minuti; si cambia con `keep_alive` nella richiesta o con `OLLAMA_KEEP_ALIVE` |

Le fonti esterne sono state consultate il 2026-12-16.

---

## 1. Architettura attuale

LIMET2 è **un solo repository** che fa da marketplace e da plugin di Claude Code
(`.claude-plugin/marketplace.json:11-12`, `docs/ARCHITECTURE.md:5`). Il plugin non ha un processo
proprio: Claude Code legge istruzioni, skill e agenti, esegue gli hook bash e avvia tre server MCP
stdio. I servizi Qdrant, Ollama e PostgreSQL sono esterni (`docs/ARCHITECTURE.md:37`). La dashboard è
uno script separato avviato a mano (`CLAUDE.md:3`).

```mermaid
flowchart TB
  U["Utente"] --> CC["Claude Code CLI (host)"]
  subgraph PLG["Cartella del plugin LIMET2"]
    INS["Istruzioni: CLAUDE.md, AGENTS.md"]
    SK["7 skill: skills/*/SKILL.md"]
    AG["3 subagenti: agents/*.md"]
    HK["hooks/hooks.json + 6 script bash"]
    CRB["Script CEREBRO: ingest_docs, query_qdrant, register_project, doc_to_markdown"]
    CFG["config/config.yaml, config.local.yaml, loader.py"]
    ST["Stato: mcp/projects.json, mcp/.env, mcp/cache/, mcp/assets/"]
    RT["scripts/run-tests.sh"]
  end
  CC --> INS
  CC --> SK
  CC --> AG
  CC -->|"eventi"| HK
  CC -->|"stdio"| MC["MCP cerebro: py mcp/cerebro/server.py"]
  CC -->|"stdio"| MG["MCP graphify: graphify-mcp dal PATH"]
  CC -->|"stdio"| MD["MCP db: py mcp/db/server.py"]
  SK -->|"!bash"| RT
  MC -->|"subprocess"| CRB
  MC --> CFG
  MD --> CFG
  CRB --> ST
  MC -->|"HTTP :6333"| QD["Qdrant in Docker"]
  CRB -->|"HTTP :6333"| QD
  MC -->|"HTTP :11434"| OL["Ollama, nomic-embed-text"]
  CRB -->|"HTTP :11434"| OL
  CRB -->|"avvio staccato"| IMG["serve_images.py :8777"]
  MD -->|"psycopg2 :5432"| PG["PostgreSQL del progetto"]
  RUN["python dashboard/run.py"] -->|"npm build, pip install, docker start"| DSB["Dashboard FastAPI :8787 + frontend React"]
  BR["Browser"] -->|"HTTP :8787"| DSB
  DSB -->|"subprocess"| CRB
  DSB -->|"subprocess"| GCLI["graphify CLI dal PATH"]
  DSB --> CFG
  HK --> TGT["Progetto target: limet/changes/, TASK_LIST.md, TEST_EXECUTION.md, .test-logs/"]
  SK --> TGT
  RT --> TGT
  GCLI --> GO["Progetto target: graphify-out/"]
  CRB -->|"blocchi CEREBRO e GRAPHIFY"| TI["Progetto target: CLAUDE.md, .github/copilot-instructions.md"]
```

| ARC | Strato | Componenti | Responsabilità | Fonte |
| --- | --- | --- | --- | --- |
| ARC-01 | Host e distribuzione | CMP-001…003, CMP-005 | Il repository è marketplace e plugin; Claude Code installa `limet@limet-marketplace`; le dipendenze Python si installano a parte con `pip install -e .` | `.claude-plugin/marketplace.json:3, 11-12`, `INSTALL.md:13-14`, `pyproject.toml:26-29` |
| ARC-02 | Istruzioni per l'agente | CMP-006…008 | Regole vincolanti del ciclo e blocchi di contesto CEREBRO/Graphify letti dall'host | `CLAUDE.md:5-12, 18-65` |
| ARC-03 | Ciclo LIMET: skill e subagenti | CMP-009…018 | 7 skill del ciclo (new, task, test, bug, archive, analyze, cerebro) e 3 subagenti a contesto isolato | `skills/limet-new/SKILL.md:2-3`, `agents/limet-analyzer.md:2-4`, `docs/SUBAGENTS.md:3` |
| ARC-04 | Hook deterministici | CMP-019…025 | 6 eventi dell'host collegati a 6 script bash con Python incorporato: ripresa, intento, guardrail, change log, compattazione, promemoria | `hooks/hooks.json:3-70`, `docs/HOOKS.md:3` |
| ARC-05 | Server MCP stdio | CMP-004, CMP-033, CMP-034 + `graphify-mcp` esterno | Strumenti per l'agente: ricerca RAG (cerebro), grafo del codice (graphify), SQL in sola lettura (db) | `.mcp.json:3-14`, `docs/MCP.md:3` |
| ARC-06 | Motore CEREBRO | CMP-026…032, CMP-035 | Conversione, chunking, embedding e indicizzazione dei documenti; registry dei progetti; ricerca da terminale; server delle immagini | `mcp/cerebro/ingest_docs.py:3`, `mcp/cerebro/project_config.py:2`, `mcp/cerebro/register_project.py:3` |
| ARC-07 | Configurazione | CMP-037…039 | `config.yaml` condiviso + `config.local.yaml` con i segreti, fusi da un loader | `config/config.yaml:1-5`, `config/config.local.example.yaml:1-2`, `config/loader.py:1` |
| ARC-08 | Esecuzione dei test | CMP-036 | Esegue i test del progetto target con output minimo e registra l'esito | `scripts/run-tests.sh:2-5`, `skills/limet-test/SKILL.md:19` |
| ARC-09 | Dashboard operativa | CMP-040…059 | Backend FastAPI su 127.0.0.1:8787 e frontend React/Vite; `run.py` compila il frontend e prepara i servizi. La build `dashboard/dist/` è versionata e la CI (Ubuntu) la rigenera con `npm ci`, `tsc`, `vitest` e `npm run build`, fallendo se differisce dal committato | `.github/workflows/ci.yml`, `tests/unit/test_dashboard_package.py` | `dashboard/backend/server.py:2-5`, `dashboard/run.py:2-7`, `docs/DASHBOARD.md:3` |
| ARC-09b | Interfaccia riorganizzata (0005, DB-14) | CMP-040…059 | Shell con barra laterale a icone comprimibile, barra superiore con selettore progetto, indicatori di stato e palette comandi (Ctrl+K); Home come pannello del progetto con tessere; Cerca e Artefatti a due pannelli; Integrazioni ordinate per gravità; Operazioni (ex «Altro») con tab segmentati; Impostazioni con elenco sezioni, campi su due colonne e barra di salvataggio fissa. Nessuna larghezza massima fissa, tre punti di rottura, contrasti AA verificati dai test; nessun wrapper della CLI Copilot (il suggeritore di comandi non esegue nulla) | `tests/unit/test_dashboard_package.py` (U687…U744) | `dashboard/frontend/src/App.tsx`, `theme.css`, `views/*.tsx` |
| ARC-10 | Servizi esterni | DEP-21…25, DEP-30 | Qdrant (Docker, :6333), Ollama (:11434, `nomic-embed-text`, 768 dimensioni), PostgreSQL di progetto (:5432), Graphify dal PATH | `config/loader.py:10-14`, `mcp/cerebro/ingest_docs.py:48-51`, `dashboard/run.py:107-138`, `docs/ARCHITECTURE.md:37` |
| ARC-11 | Stato persistente | — | Configurazione, registry, cache e asset nella **cartella del plugin**; ciclo LIMET, log dei test e grafo nel **progetto target** | `config/loader.py:6-8`, `mcp/cerebro/project_config.py:15-18`, `mcp/cerebro/ingest_docs.py:59`, `hooks/changelog.sh:29-36`, `scripts/run-tests.sh:25-27` |
| ARC-12 | Documentazione e test | CMP-061…083, CMP-103…107 | Documentazione Markdown e guide HTML IT/EN; test pytest del plugin | `docs-limet/analisi/README.md:3`, `guides/it/workflow.html:2`, `tests/test_hooks.py:1` |

CMP-060 e lo storico CMP-084…102 non appartengono a nessuno strato: sono esclusi (§2.13).

**Osservazioni sull'architettura attuale.** Ogni punto ha un riscontro nel codice e un collegamento a
difetti (§11.1) o requisiti; il disegno che li risolve è in §9.

| N. | Osservazione | Evidenza | Collegamenti |
| --- | --- | --- | --- |
| 1 | Configurazione, registry, cache e asset stanno **dentro la cartella del plugin**: un aggiornamento o una reinstallazione li espone a perdita | `config/loader.py:6-8`, `mcp/cerebro/project_config.py:15-18`, `mcp/cerebro/ingest_docs.py:59`, `mcp/db/server.py:21, 50`, `dashboard/backend/server.py:28-33` | BUG-16, RF-16, RF-36 |
| 2 | Il caricamento della configurazione è scritto **tre volte**, con regole diverse: il loader condiviso fonde i file interi, il server db solo la sezione `projects`, la dashboard ha un proprio `_deep_merge`. Tutti ingoiano gli errori di YAML. I default della dashboard duplicano quelli del loader | `config/loader.py:17-38`, `mcp/db/server.py:33-58`, `dashboard/backend/server.py:38-65`, `dashboard/backend/server.py:103-107` contro `config/loader.py:10-14` | BUG-25, BUG-24 |
| 3 | La ricerca della TASK_LIST attiva (la più recente per data di modifica in `limet/changes/*/`, altrimenti `limet/TASK_LIST.md`) è ripetuta in **quattro** hook; `run-tests.sh` usa un criterio diverso (la cartella più recente). La regex dei task aperti è ripetuta tre volte | `hooks/resume.sh:21-30`, `hooks/precompact.sh:21-30`, `hooks/changelog.sh:29-36`, `hooks/reminder.sh:13-20`; `scripts/run-tests.sh:19`; `hooks/resume.sh:36`, `hooks/precompact.sh:38`, `hooks/reminder.sh:27` | MAP-14, TB (libreria `lib/limet2/`) |
| 4 | Tre interpreti diversi: `py` per i server MCP e nella skill cerebro, `python` negli hook, `sys.executable` della dashboard per register e ingest; i test degli hook cercano Git Bash in percorsi fissi. `py` è il launcher di Python per Windows [DEDOTTO]; sulla macchina di sviluppo non esiste [ENV-DEV] | `.mcp.json:4, 12`, `skills/cerebro/SKILL.md:14-15`, `hooks/resume.sh:10`, `dashboard/backend/server.py:442, 458`, `tests/test_hooks.py:12-19` | BUG-14, BUG-38, RF-24 |
| 5 | Percorsi relativi alla cartella corrente: gli argomenti dei server MCP e il comando di test nella skill funzionano solo se la sessione parte dalla radice del plugin [DEDOTTO] | `.mcp.json:5, 13`, `skills/limet-test/SKILL.md:19` | BUG-12, RF-15, RF-31 |
| 6 | Il progetto CEREBRO si ricava dal **nome della cartella** corrente, non dalla radice registrata | `mcp/cerebro/server.py:56-62`, `hooks/intent.sh:37-39`, `skills/limet-analyze/SKILL.md:14` | BUG-33, MAP-17 |
| 7 | `CLAUDE_PLUGIN_ROOT` è letto anche fuori dagli hook (server db e dashboard), con un ripiego sulla posizione del file | `mcp/db/server.py:21`, `dashboard/backend/server.py:28`, `hooks/intent.sh:20` | BUG-09, MAP-42 |
| 8 | Graphify si prende dal **PATH** (server MCP, init e re-index della dashboard, istruzioni dei progetti), anche se `pyproject.toml` fissa una versione | `.mcp.json:8`, `dashboard/backend/server.py:344, 446`, `docs/SETUP.md:123`, `mcp/cerebro/register_project.py:52-65`; `pyproject.toml:11` | BUG-34, MAP-19, decisione A11 |
| 9 | Docker serve **a runtime**: `run.py` riavvia o crea un container `qdrant` e la skill cerebro suggerisce `docker start qdrant` | `dashboard/run.py:107-123`, `skills/cerebro/SKILL.md:66, 73` | BUG-35, OOS-15, decisione A12 |
| 10 | Variabili d'ambiente generiche (`QDRANT_URL`, `OLLAMA_URL`, `EMBEDDING_MODEL`) e il file `mcp/.env` prevalgono sulla configurazione; `query_qdrant.py` legge **solo** l'ambiente. La documentazione colloca il `.env` nella radice del repository | `mcp/cerebro/server.py:34-36`, `mcp/cerebro/ingest_docs.py:48-52`, `mcp/cerebro/query_qdrant.py:29-31`, `mcp/cerebro/project_config.py:17, 26-30` contro `docs/SETUP.md:99` | BUG-36, BUG-07 |
| 11 | Due API di embedding diverse: l'ingest usa `/api/embed`, il server MCP e la ricerca da terminale l'API legacy `/api/embeddings` | `mcp/cerebro/ingest_docs.py:216` contro `mcp/cerebro/server.py:52`, `mcp/cerebro/query_qdrant.py:36` | BUG-32, [OLL-EMBED] |
| 12 | Docstring e istruzioni ereditate dal CEREBRO esterno: usi `python scripts/…`, avvio `.venv\Scripts\python`, percorso assoluto `C:\Progetti\CEREBRO\…` scritto nelle istruzioni, `pdfplumber` dichiarato ma `pypdfium2` usato | `mcp/cerebro/ingest_docs.py:5`, `mcp/cerebro/query_qdrant.py:5-8`, `mcp/cerebro/register_project.py:5-8, 43`, `mcp/cerebro/serve_images.py:9`, `CLAUDE.md:25, 48`, `mcp/cerebro/doc_to_markdown.py:10, 76` | BUG-27, BUG-30, BUG-37 |
| 13 | Più processi web locali: il server immagini su :8777 parte staccato dall'ingest; la dashboard su :8787 ha CORS aperto e all'avvio **termina qualunque processo** in ascolto sulla porta | `mcp/cerebro/ingest_docs.py:384-406`, `dashboard/backend/server.py:21-26`, `dashboard/run.py:52-72, 145-147` | BUG-15, RF-42, UI-18 |
| 14 | Il frontend carica un font da Google Fonts: è una risorsa esterna | `dashboard/frontend/src/theme.css:1` | UI-19 |
| 15 | Operazioni lunghe sincrone: init e re-index della dashboard e lo strumento `cerebro_ingest` attendono un sottoprocesso fino a 600 s | `dashboard/backend/server.py:338, 448, 450, 457-458`, `mcp/cerebro/server.py:119-120` | BUG-29, BUG-18 |
| 16 | Un file di crash di Git Bash è tracciato nonostante la regola `*.stackdump` del `.gitignore` [DEDOTTO: aggiunto prima della regola] | `dashboard/frontend/bash.exe.stackdump:1`, `.gitignore:38` | OOS-09 |

---

## 2. Inventario dei componenti

I 110 file tracciati al commit analizzato, con la numerazione CMP fissa. La colonna "Fonte" indica la
riga che dimostra lo scopo; "Destinazione nel porting" segue le convenzioni di §0.1 e rimanda alla
mappatura (§8) e all'architettura TO-BE (§9).

### 2.1 Manifest e configurazione plugin

| CMP | Percorso | Righe | Scopo | Fonte | Destinazione nel porting |
| --- | --- | --- | --- | --- | --- |
| CMP-001 | `.claude-plugin/icon.png` | binario (1.881 byte) | Icona del plugin | `.claude-plugin/plugin.json:5` | Favicon della dashboard e logo delle guide HTML: il manifest Copilot non ha un campo icona (MAP-03, Non replicabile) |
| CMP-002 | `.claude-plugin/marketplace.json` | 16 | Marketplace `limet-marketplace` con il solo plugin `limet` e `source "./"` | `.claude-plugin/marketplace.json:3, 11-12` | Radice repo: `.github/plugin/marketplace.json`, con il plugin in `plugins/limet2-copilot` (MAP-02, RF-01) |
| CMP-003 | `.claude-plugin/plugin.json` | 13 | Manifest: nome `limet`, descrizione, versione 2.0.0, autore, repository, host di rete | `.claude-plugin/plugin.json:2-4, 6-12` | `plugin.json` (MAP-01); `network.hosts` senza corrispettivo (MAP-40) |
| CMP-004 | `.mcp.json` | 16 | Avvio dei tre server MCP stdio: `py mcp/cerebro/server.py`, `graphify-mcp`, `py mcp/db/server.py` | `.mcp.json:3-14` | `mcp.json` con `uv run --no-project --quiet --python 3.12 ${PLUGIN_ROOT}/mcp/launch.py cerebro\|db\|graphify` (MAP-04, MAP-19) |
| CMP-005 | `pyproject.toml` | 29 | Dipendenze Python per `pip install -e .`; nessun pacchetto installabile (`packages = []`) | `pyproject.toml:10-24, 26-29` | `pyproject.toml` + `uv.lock` (e `qdrant.lock` per il binario Qdrant) usati da `uv sync --frozen --no-dev` in `LIMET2_HOME/venv` (MAP-05, RF-48) |

### 2.2 Istruzioni per l'agente

| CMP | Percorso | Righe | Scopo | Fonte | Destinazione nel porting |
| --- | --- | --- | --- | --- | --- |
| CMP-006 | `CLAUDE.md` | 95 | Regole vincolanti del ciclo, blocco LIMET-CONTEXT (CEREBRO e Graphify) e blocco PROJECT | `CLAUDE.md:5-12, 18-65, 67-95` | Regole → `com.github.copilot/rules/limet-rules.md` (MAP-06); blocchi di contesto → radice repo: `AGENTS.md` (MAP-07); percorsi esterni e nomi `mcp__…` corretti (BUG-30, MAP-41) |
| CMP-007 | `AGENTS.md` | 78 | Stesso contesto CEREBRO + Graphify per agenti diversi da Claude | `AGENTS.md:1-2` | Radice repo: `AGENTS.md` del progetto di sviluppo, con percorsi corretti (MAP-07, BUG-30) |
| CMP-008 | `.github/copilot-instructions.md` | 78 | Copia identica di `AGENTS.md` (stesso SHA-256) | `.github/copilot-instructions.md:1-2` | Escluso: duplicato di CMP-007; tenere entrambi i file duplica le istruzioni caricate (MAP-43) |

### 2.3 Agenti

| CMP | Percorso | Righe | Scopo | Fonte | Destinazione nel porting |
| --- | --- | --- | --- | --- | --- |
| CMP-009 | `agents/limet-analyzer.md` | 34 | Subagente che analizza un progetto non documentato e scrive 7 documenti di onboarding in `docs/` | `agents/limet-analyzer.md:3-4, 19-27` | `com.github.copilot/agents/limet-analyzer.agent.md` (MAP-08) |
| CMP-010 | `agents/limet-gate.md` | 39 | Validatore in sola lettura: verifica §1.5, revisione di SPEC/PLAN, deriva doc↔codice | `agents/limet-gate.md:3-4` | `com.github.copilot/agents/limet-gate.agent.md` (MAP-08) |
| CMP-011 | `agents/limet-writer.md` | 27 | Scrive i documenti LIMET (proposta, spec, piano, task list, test plan, e2e) a contesto isolato | `agents/limet-writer.md:3-4` | `com.github.copilot/agents/limet-writer.agent.md` (MAP-08) |

### 2.4 Skill

| CMP | Percorso | Righe | Scopo | Fonte | Destinazione nel porting |
| --- | --- | --- | --- | --- | --- |
| CMP-012 | `skills/cerebro/SKILL.md` | 85 | Setup e manutenzione del CEREBRO integrato: registry, re-index, diagnostica dei servizi | `skills/cerebro/SKILL.md:2-3, 10-16` | `skills/limet-cerebro/SKILL.md` (decisione A16, MAP-17); niente Docker né `py` (BUG-35, BUG-38) |
| CMP-013 | `skills/limet-analyze/SKILL.md` | 25 | Analisi di un progetto non documentato tramite il subagente `limet-analyzer` | `skills/limet-analyze/SKILL.md:2-3, 18` | `skills/limet-analyze/SKILL.md` (MAP-09, MAP-39) |
| CMP-014 | `skills/limet-archive/SKILL.md` | 59 | Archiviazione del lavoro finito e verificato | `skills/limet-archive/SKILL.md:2-3` | `skills/limet-archive/SKILL.md` (MAP-09) |
| CMP-015 | `skills/limet-bug/SKILL.md` | 72 | Bug report strutturato | `skills/limet-bug/SKILL.md:2-3` | `skills/limet-bug/SKILL.md` (MAP-09) |
| CMP-016 | `skills/limet-new/SKILL.md` | 266 | Avvio di un ciclo: proposta, spec, piano, task list, test plan, e2e | `skills/limet-new/SKILL.md:2-3, 10-12` | `skills/limet-new/SKILL.md` (MAP-09) |
| CMP-017 | `skills/limet-task/SKILL.md` | 37 | Esecuzione di un task della TASK_LIST: scheda, implementazione, change log | `skills/limet-task/SKILL.md:2-3` | `skills/limet-task/SKILL.md` (MAP-09; contraddizione sull'approvazione BUG-17) |
| CMP-018 | `skills/limet-test/SKILL.md` | 89 | Generazione del test plan e registrazione dell'esito reale | `skills/limet-test/SKILL.md:2-3, 19` | `skills/limet-test/SKILL.md` con `scripts/run_tests.py` al posto di `!bash scripts/run-tests.sh` (MAP-09, MAP-35) |

### 2.5 Hook

| CMP | Percorso | Righe | Scopo | Fonte | Destinazione nel porting |
| --- | --- | --- | --- | --- | --- |
| CMP-019 | `hooks/hooks.json` | 72 | Collega 6 eventi dell'host (SessionStart, UserPromptSubmit, PreToolUse `Bash`, PostToolUse `Edit\|Write`, PreCompact, Stop) a 6 script bash | `hooks/hooks.json:3-70` | `hooks.json` (MAP-10): eventi camelCase, campi `bash` e `powershell`, `timeoutSec`, comando uv con wrapper fail-safe (RF-24, RF-25) |
| CMP-020 | `hooks/changelog.sh` | 74 | Dopo `Edit`/`Write` aggiunge o accorpa la riga del file nel change log della TASK_LIST attiva | `hooks/changelog.sh:2-3, 54-71` | `hooks/limet_hook.py`, evento postToolUse su `edit\|create` (MAP-14, RF-07; GAP-01, GAP-13) |
| CMP-021 | `hooks/guardrail.sh` | 40 | Prima di `Bash` blocca build/test diretti, effetti persistenti e comandi distruttivi (exit 2) | `hooks/guardrail.sh:2-4, 23-37` | `hooks/limet_hook.py`, evento preToolUse su `bash\|powershell` con decisione `deny` in JSON (MAP-13, RF-06) |
| CMP-022 | `hooks/intent.sh` | 67 | A ogni prompt riconosce l'intento e segnala i progetti correlati del registry | `hooks/intent.sh:2, 27-39` | `hooks/limet_hook.py`, evento userPromptSubmitted (MAP-12, RF-09; GAP-16) |
| CMP-023 | `hooks/precompact.sh` | 61 | Prima della compattazione reinietta lo stato del ciclo | `hooks/precompact.sh:2-3, 53-58` | MAP-15, Non replicabile: preCompact non reinietta contesto (GAP-02); alternativa: istantanea in `limet/.state/` del progetto + reiniezione dall'hook del prompt e skill `limet-status` (RF-11) |
| CMP-024 | `hooks/reminder.sh` | 47 | A fine turno ricorda i task aperti e il comando di test | `hooks/reminder.sh:2, 34-37` | Promemoria nell'hook del prompt + skill `limet-status` (MAP-16, RF-12; BUG-13) |
| CMP-025 | `hooks/resume.sh` | 52 | All'avvio della sessione riassume la TASK_LIST attiva | `hooks/resume.sh:2, 44-49` | `hooks/limet_hook.py`, evento sessionStart (MAP-11, RF-08) |

### 2.6 MCP e CEREBRO

| CMP | Percorso | Righe | Scopo | Fonte | Destinazione nel porting |
| --- | --- | --- | --- | --- | --- |
| CMP-026 | `mcp/cerebro/doc_to_markdown.py` | 187 | Conversione PDF/EPUB → Markdown con estrazione delle immagini | `mcp/cerebro/doc_to_markdown.py:2, 75, 126` | `lib/limet2/convert.py` (MAP-20) |
| CMP-027 | `mcp/cerebro/ingest_docs.py` | 449 | Indicizzazione dei documenti di un progetto in Qdrant: estrazione, chunk, embedding, upsert, manifest | `mcp/cerebro/ingest_docs.py:3, 250-310` | `lib/limet2/ingest.py` + `lib/limet2/embed.py` (MAP-20; BUG-39, BUG-40; `PROPOSTE-EVOLUTIVE.md` §3) |
| CMP-028 | `mcp/cerebro/limet_rag.py` | 54 | Hook UserPromptSubmit che inietta contesto RAG; importa il modulo inesistente `limet_mcp` | `mcp/cerebro/limet_rag.py:2, 17` | Escluso (OOS-05, MAP-21): non collegato e non funzionante (BUG-02); lo strumento `cerebro_search` copre l'uso |
| CMP-029 | `mcp/cerebro/project_config.py` | 106 | Risoluzione progetto → collection Qdrant, registry, `.env`, cartella asset | `mcp/cerebro/project_config.py:2, 5-6, 15-18` | `lib/limet2/registry.py` + `lib/limet2/config.py` con radice `LIMET2_HOME` (MAP-20, MAP-23, RF-36) |
| CMP-030 | `mcp/cerebro/query_qdrant.py` | 195 | Ricerca da terminale: search, scroll, count, sources | `mcp/cerebro/query_qdrant.py:3, 5-8` | Funzioni di ricerca e conteggio in `lib/limet2/`, usate da MCP e dashboard (modulo in §9); nessuna CLI richiamata con percorso assoluto (MAP-20; BUG-30, BUG-37) |
| CMP-031 | `mcp/cerebro/register_project.py` | 233 | Registry `projects.json` (add, remove, list) e scrittura dei blocchi CEREBRO/GRAPHIFY nelle istruzioni dei progetti | `mcp/cerebro/register_project.py:3, 5-8, 186-191` | `lib/limet2/registry.py` + blocchi di istruzioni con `--target copilot\|agents` (MAP-43, RF-26) |
| CMP-032 | `mcp/cerebro/serve_images.py` | 37 | Server statico locale (127.0.0.1:8777) delle immagini estratte | `mcp/cerebro/serve_images.py:2, 19-20` | Nessun processo separato: route `/assets/` della dashboard (MAP-20, §9) |
| CMP-033 | `mcp/cerebro/server.py` | 258 | Server MCP `cerebro`: 5 strumenti (search, count, list, ingest, register) | `mcp/cerebro/server.py:2, 4, 140-180` | Server `cerebro` avviato da `mcp/launch.py cerebro` (modulo `limet2.mcp.cerebro` [DEDOTTO]); risoluzione del progetto per radice registrata (MAP-17) |
| CMP-034 | `mcp/db/server.py` | 191 | Server MCP `db`: SQL in sola lettura sul PostgreSQL del progetto, limite di 100 righe | `mcp/db/server.py:2, 4-5, 61` | Server `db` avviato da `mcp/launch.py db` (MAP-18) |
| CMP-035 | `mcp/projects.example.json` | 2 | Esempio vuoto del registry `mcp/projects.json` | `mcp/projects.example.json:1-2`, `mcp/cerebro/project_config.py:16` | Escluso: il registry nasce vuoto in `LIMET2_HOME/projects.json`, creato dal setup; nessun import di registry esistenti (MAP-24, decisione A14, OOS-14) |

### 2.7 Script e configurazione

| CMP | Percorso | Righe | Scopo | Fonte | Destinazione nel porting |
| --- | --- | --- | --- | --- | --- |
| CMP-036 | `scripts/run-tests.sh` | 57 | Esegue i test del progetto con output minimo; in caso di successo aggiunge l'esito a `TEST_EXECUTION.md`, in caso di errore salva il log | `scripts/run-tests.sh:2-5, 33-55` | `scripts/run_tests.py` in Python, senza Git Bash (MAP-22, RF-17) |
| CMP-037 | `config/config.yaml` | 12 | Configurazione condivisa: sezioni `projects.<slug>` e `language` | `config/config.yaml:1-5` | Modello di `LIMET2_HOME/config.yaml` scritto dal setup, mai sovrascritto (MAP-23, RF-48) |
| CMP-038 | `config/config.local.example.yaml` | 17 | Modello dei segreti locali (file ignorato da git) | `config/config.local.example.yaml:1-2, 17` | Modello di `LIMET2_HOME/secrets.yaml` con permessi del solo utente (RF-20, RF-36) |
| CMP-039 | `config/loader.py` | 58 | Loader condiviso: fusione di config e config.local, default, infrastruttura condivisa | `config/loader.py:1, 17-52` | `lib/limet2/config.py`, unico loader, che segnala gli errori (MAP-23; BUG-24, BUG-25) |

### 2.8 Dashboard

| CMP | Percorso | Righe | Scopo | Fonte | Destinazione nel porting |
| --- | --- | --- | --- | --- | --- |
| CMP-040 | `dashboard/backend/server.py` | 545 | Backend REST FastAPI: info, config, language, analyze, status, progetti, link/unlink, reindex, init, browse, guide, file statici | `dashboard/backend/server.py:2-5, 127-532` | `dashboard/backend/` con le nuove API-xx (§9): token, solo 127.0.0.1, niente CORS, job asincroni (MAP-25, RF-42, UI-18; BUG-06, BUG-15, BUG-29) |
| CMP-041 | `dashboard/run.py` | 162 | Avvio: compila il frontend, installa le dipendenze, avvia Qdrant in Docker e Ollama, libera la porta 8787, avvia uvicorn | `dashboard/run.py:2-7, 141-158` | `dashboard/run.py` riscritto (MAP-27): niente Docker, `pip` né build; controlla o avvia il Qdrant nativo (decisione A12; BUG-35) |
| CMP-042 | `dashboard/frontend/index.html` | 12 | Pagina HTML della SPA, `lang="it"`, titolo "LIMET — Dashboard" | `dashboard/frontend/index.html:2, 6, 10` | `dashboard/frontend/index.html` (MAP-26); `dist/` compilata e committata (Q-10) |
| CMP-043 | `dashboard/frontend/package.json` | 22 | Script `dev`/`build`/`preview` e dipendenze React/Vite | `dashboard/frontend/package.json:6-20` | `dashboard/frontend/package.json`, usato solo in sviluppo (MAP-26, DEP-43) |
| CMP-044 | `dashboard/frontend/package-lock.json` | 1786 | Lock delle dipendenze npm (lockfileVersion 3) | `dashboard/frontend/package-lock.json:2-4` | `dashboard/frontend/package-lock.json`, per una build riproducibile in sviluppo (MAP-26) |
| CMP-045 | `dashboard/frontend/tsconfig.json` | 20 | Opzioni del compilatore TypeScript | `dashboard/frontend/tsconfig.json:2-19` | `dashboard/frontend/tsconfig.json` (MAP-26, 1:1) |
| CMP-046 | `dashboard/frontend/vite.config.ts` | 12 | Server Vite di sviluppo su :5173 con proxy `/api` → 127.0.0.1:8787 | `dashboard/frontend/vite.config.ts:7-10` | `dashboard/frontend/vite.config.ts` (MAP-26, 1:1) |
| CMP-047 | `dashboard/frontend/src/main.tsx` | 10 | Punto di ingresso React | `dashboard/frontend/src/main.tsx:6-10` | `dashboard/frontend/src/main.tsx` (MAP-26, 1:1) |
| CMP-048 | `dashboard/frontend/src/App.tsx` | 115 | Struttura dell'app: menu, lingua, link alle guide, pagine | `dashboard/frontend/src/App.tsx:4-9, 44, 72-80, 105-110` | Nuova struttura secondo UI-xx (DSH-07, DSH-08 → UI-02, UI-07, UI-17) (MAP-26) |
| CMP-049 | `dashboard/frontend/src/api.ts` | 17 | Funzioni `get`/`post` verso il backend | `dashboard/frontend/src/api.ts:1-17` | Client con header del token (UI-18) (MAP-26) |
| CMP-050 | `dashboard/frontend/src/i18n.ts` | 171 | Testi IT/EN dell'interfaccia | `dashboard/frontend/src/i18n.ts:1, 3-4, 90` | Testi IT/EN estesi alle nuove pagine (UI-20) (MAP-26) |
| CMP-051 | `dashboard/frontend/src/theme.css` | 242 | Tema grafico; importa un font da Google Fonts | `dashboard/frontend/src/theme.css:1, 3` | Tema mantenuto, senza risorse esterne (UI-19) (MAP-26) |
| CMP-052 | `dashboard/frontend/src/components/Icon.tsx` | 82 | Icone SVG incorporate | `dashboard/frontend/src/components/Icon.tsx:3` | `dashboard/frontend/src/components/Icon.tsx` (MAP-26, 1:1) |
| CMP-053 | `dashboard/frontend/src/components/PathInput.tsx` | 101 | Campo percorso con esplorazione delle cartelle (`/api/browse`) | `dashboard/frontend/src/components/PathInput.tsx:31` | Selettore di percorso di UI-10 e CFG-03 (DSH-09) (MAP-26) |
| CMP-054 | `dashboard/frontend/src/pages/AnalyzePage.tsx` | 77 | Pagina Analyze: stato e richiesta di analisi | `dashboard/frontend/src/pages/AnalyzePage.tsx:19, 29, 38` | UI-14 e UI-09 (DSH-06) (MAP-26) |
| CMP-055 | `dashboard/frontend/src/pages/InitPage.tsx` | 93 | Pagina Init: registrazione, Graphify, ingest di un progetto | `dashboard/frontend/src/pages/InitPage.tsx:22, 39` | UI-10 (DSH-02) (MAP-26) |
| CMP-056 | `dashboard/frontend/src/pages/ProjectsPage.tsx` | 125 | Pagina Projects: elenco, collegamento e scollegamento | `dashboard/frontend/src/pages/ProjectsPage.tsx:20, 35, 51` | UI-03 e CFG-03 (DSH-03) (MAP-26) |
| CMP-057 | `dashboard/frontend/src/pages/ReindexPage.tsx` | 93 | Pagina Reindex | `dashboard/frontend/src/pages/ReindexPage.tsx:21, 38` | UI-14 (DSH-04) (MAP-26; BUG-05) |
| CMP-058 | `dashboard/frontend/src/pages/SetupPage.tsx` | 152 | Pagina Setup: lettura, salvataggio e prova della configurazione | `dashboard/frontend/src/pages/SetupPage.tsx:26, 38, 54, 65` | CFG-02 e CFG-04 (DSH-05) (MAP-26) |
| CMP-059 | `dashboard/frontend/src/pages/StatusPage.tsx` | 79 | Pagina Status dei servizi | `dashboard/frontend/src/pages/StatusPage.tsx:17` | UI-05 e UI-13 (DSH-01) (MAP-26; BUG-06, BUG-28) |
| CMP-060 | `dashboard/frontend/bash.exe.stackdump` | 29 | File di crash di Git Bash, tracciato per errore | `dashboard/frontend/bash.exe.stackdump:1`, `.gitignore:38` | Escluso (OOS-09) |

### 2.9 Documentazione

| CMP | Percorso | Righe | Scopo | Fonte | Destinazione nel porting |
| --- | --- | --- | --- | --- | --- |
| CMP-061 | `README.md` | 43 | Presentazione di LIMET2 "built natively for Claude Code" | `README.md:5` | Radice repo: `README.md` riscritto senza Claude (DOC-06; BUG-08) |
| CMP-062 | `INSTALL.md` | 43 | Installazione con `claude plugin marketplace add` / `install` e disinstallazione | `INSTALL.md:3, 13-14, 41-42` | Radice repo: `INSTALL.md` con installazione da git tramite `copilot plugin` (DOC-06, RF-01, [CLI-HELP]) |
| CMP-063 | `docs/ARCHITECTURE.md` | 80 | Architettura: un repository, servizi esterni, graphify nativo | `docs/ARCHITECTURE.md:5, 37` | Documentazione di sviluppo nella radice repo `docs/` (MAP-29) |
| CMP-064 | `docs/DASHBOARD.md` | 64 | Dashboard come interfaccia per le operazioni | `docs/DASHBOARD.md:3` | Documentazione di sviluppo (MAP-29) e guida DOC-04 (4) |
| CMP-065 | `docs/HOOKS.md` | 119 | Hook come guardrail deterministici | `docs/HOOKS.md:3` | Documentazione di sviluppo con i contratti HKC-xx (MAP-29, §9) |
| CMP-066 | `docs/MCP.md` | 90 | I tre server MCP come fornitori di contesto | `docs/MCP.md:3, 32-34` | Documentazione di sviluppo (MAP-29) |
| CMP-067 | `docs/MIGRATION.md` | 41 | Migrazione da LIMET 1.0 a 2.0 | `docs/MIGRATION.md:3` | Escluso (OOS-10): nessuna migrazione; la coesistenza con LIMET2 va nella guida di installazione (RF-29) |
| CMP-068 | `docs/OPTIMIZATIONS.md` | 70 | Ottimizzazioni di LIMET 2.0 rispetto a 1.0 | `docs/OPTIMIZATIONS.md:3` | Documentazione di sviluppo (MAP-29); le nuove ottimizzazioni sono in `PROPOSTE-EVOLUTIVE.md` |
| CMP-069 | `docs/PLUGIN.md` | 71 | Struttura del plugin Claude Code distribuibile e sviluppo locale | `docs/PLUGIN.md:3, 66-67` | Radice repo: `CONTRIBUTING.md` (DOC-06, MAP-29; BUG-22) |
| CMP-070 | `docs-limet/analisi/README.md` | 31 | Indice della documentazione | `docs-limet/analisi/README.md:3, 5` | Indice della documentazione di sviluppo (MAP-29) |
| CMP-071 | `docs/SETUP.md` | 179 | Guida di setup del team: requisiti, installazione, prerequisiti MCP, hook su Windows, risoluzione problemi | `docs/SETUP.md:3, 24-35, 170-179` | Guide DOC-04 (2) Installazione, (3) Primo avvio e setup, (11) Risoluzione problemi (MAP-29; BUG-07, BUG-26) |
| CMP-072 | `docs/SKILLS.md` | 67 | Le skill come ciclo di vita | `docs/SKILLS.md:3` | Documentazione di sviluppo e guida DOC-04 (8) (MAP-29) |
| CMP-073 | `docs/SUBAGENTS.md` | 82 | I 3 subagenti a contesto isolato | `docs/SUBAGENTS.md:3` | Documentazione di sviluppo e guida DOC-04 (8) (MAP-29) |
| CMP-074 | `guides/it/limet-project-init.html` | 264 | Guida HTML IT: init di un progetto | `guides/it/limet-project-init.html:2` | Sorgente Markdown + HTML generato, guida DOC-04 (6) (MAP-28, DOC-01) |
| CMP-075 | `guides/it/limet-setup.html` | 190 | Guida HTML IT: setup | `guides/it/limet-setup.html:2` | Sorgente Markdown + HTML generato, guida DOC-04 (3) (MAP-28, DOC-01) |
| CMP-076 | `guides/it/workflow.html` | 155 | Guida HTML IT: flussi di lavoro | `guides/it/workflow.html:2` | Sorgente Markdown + HTML generato, guida DOC-04 (7) (MAP-28, DOC-01) |
| CMP-077 | `guides/en/limet-project-init.html` | 264 | Guida HTML EN: init di un progetto | `guides/en/limet-project-init.html:2` | Come CMP-074, in inglese (MAP-28, DOC-01) |
| CMP-078 | `guides/en/limet-setup.html` | 190 | Guida HTML EN: setup | `guides/en/limet-setup.html:2` | Come CMP-075, in inglese (MAP-28, DOC-01) |
| CMP-079 | `guides/en/workflow.html` | 155 | Guida HTML EN: flussi di lavoro | `guides/en/workflow.html:2` | Come CMP-076, in inglese (MAP-28, DOC-01) |
| CMP-080 | `limet/FRAMEWORK_MANUAL.md` | 103 | Manuale del framework | `limet/FRAMEWORK_MANUAL.md:1, 3` | Contenuto nelle guide DOC-04 (1) Panoramica e (7) Workflow [DEDOTTO] (MAP-30) |
| CMP-081 | `limet/MASTER_INDEX.md` | 62 | Ordine di lettura dei file del plugin e mappa "voglio fare X → vai a Y" | `limet/MASTER_INDEX.md:1, 3` | Contenuto nella guida DOC-04 (8) Riferimento comandi [DEDOTTO] (MAP-30) |
| CMP-082 | `limet/ONBOARDING_CHECKLIST.md` | 64 | Passi per iniziare con LIMET su un progetto | `limet/ONBOARDING_CHECKLIST.md:1, 3` | Contenuto nelle guide DOC-04 (2) e (6) [DEDOTTO] (MAP-30) |
| CMP-083 | `docs-limet/architecture/GRAPH_REPORT.md` | 196 | Report di Graphify generato in modalità cluster-only | `docs-limet/architecture/GRAPH_REPORT.md:1, 4` | Escluso (OOS-06): file generato, si rigenera sul nuovo codice |

### 2.10 Storico LIMET del progetto LIMET2

Documenti del ciclo LIMET con cui è stato sviluppato LIMET2. Sono storia del progetto, non componenti
del plugin: tutti **esclusi** (OOS-06). Restano consultabili nel repository LIMET2.

| CMP | Percorso | Righe | Scopo | Fonte | Destinazione nel porting |
| --- | --- | --- | --- | --- | --- |
| CMP-084 | `limet/archive/.gitkeep` | 0 | Segnaposto della cartella `archive/` | File vuoto | Escluso (OOS-06) |
| CMP-085 | `limet/archive/2026-11-21-limet2/ARCHIVE_ENTRY.md` | 28 | Scheda di archivio del ciclo "limet2" | `limet/archive/2026-11-21-limet2/ARCHIVE_ENTRY.md:1` | Escluso (OOS-06) |
| CMP-086 | `limet/archive/2026-11-21-limet2/CHANGE_PROPOSAL.md` | 98 | Proposta di modifica LIMET 2.0 | `limet/archive/2026-11-21-limet2/CHANGE_PROPOSAL.md:1` | Escluso (OOS-06) |
| CMP-087 | `limet/archive/2026-11-21-limet2/DECISIONS.md` | 13 | Decisioni (ADR-lite) | `limet/archive/2026-11-21-limet2/DECISIONS.md:1` | Escluso (OOS-06) |
| CMP-088 | `limet/archive/2026-11-21-limet2/DESIGN.md` | 141 | Disegno tecnico | `limet/archive/2026-11-21-limet2/DESIGN.md:1` | Escluso (OOS-06) |
| CMP-089 | `limet/archive/2026-11-21-limet2/E2E_VERIFICATION.md` | 47 | Verifica e2e manuale | `limet/archive/2026-11-21-limet2/E2E_VERIFICATION.md:1` | Escluso (OOS-06) |
| CMP-090 | `limet/archive/2026-11-21-limet2/SPEC.md` | 188 | Specifica | `limet/archive/2026-11-21-limet2/SPEC.md:1` | Escluso (OOS-06) |
| CMP-091 | `limet/archive/2026-11-21-limet2/TASK.md` | 93 | Scheda di un task (skill `/limet:new`) | `limet/archive/2026-11-21-limet2/TASK.md:1` | Escluso (OOS-06) |
| CMP-092 | `limet/archive/2026-11-21-limet2/TASK_LIST.md` | 201 | Elenco task del ciclo | `limet/archive/2026-11-21-limet2/TASK_LIST.md:1` | Escluso (OOS-06) |
| CMP-093 | `limet/archive/2026-11-21-limet2/TEST_EXECUTION.md` | 38 | Esecuzione dei test | `limet/archive/2026-11-21-limet2/TEST_EXECUTION.md:1` | Escluso (OOS-06) |
| CMP-094 | `limet/archive/2026-11-21-limet2/TEST_PLAN.md` | 45 | Piano di test | `limet/archive/2026-11-21-limet2/TEST_PLAN.md:1` | Escluso (OOS-06) |
| CMP-095 | `limet/changes/.gitkeep` | 0 | Segnaposto della cartella `changes/` | File vuoto | Escluso (OOS-06) |
| CMP-096 | `limet/changes/2026-11-24-project-analysis/CHANGE_PROPOSAL.md` | 44 | Proposta del ciclo "Analisi progetto / auto-onboarding" | `limet/changes/2026-11-24-project-analysis/CHANGE_PROPOSAL.md:1` | Escluso (OOS-06) |
| CMP-097 | `limet/changes/2026-11-24-project-analysis/E2E_VERIFICATION.md` | 33 | Verifica e2e del ciclo | `limet/changes/2026-11-24-project-analysis/E2E_VERIFICATION.md:1` | Escluso (OOS-06) |
| CMP-098 | `limet/changes/2026-11-24-project-analysis/PLAN.md` | 43 | Piano del ciclo | `limet/changes/2026-11-24-project-analysis/PLAN.md:1` | Escluso (OOS-06) |
| CMP-099 | `limet/changes/2026-11-24-project-analysis/SPEC.md` | 59 | Specifica del ciclo | `limet/changes/2026-11-24-project-analysis/SPEC.md:1` | Escluso (OOS-06) |
| CMP-100 | `limet/changes/2026-11-24-project-analysis/TASK_LIST.md` | 108 | Elenco task del ciclo | `limet/changes/2026-11-24-project-analysis/TASK_LIST.md:1` | Escluso (OOS-06) |
| CMP-101 | `limet/changes/2026-11-24-project-analysis/TEST_EXECUTION.md` | 25 | Esito dei test registrato da `run-tests.sh` | `limet/changes/2026-11-24-project-analysis/TEST_EXECUTION.md:2, 4` | Escluso (OOS-06) |
| CMP-102 | `limet/changes/2026-11-24-project-analysis/TEST_PLAN.md` | 25 | Piano di test del ciclo | `limet/changes/2026-11-24-project-analysis/TEST_PLAN.md:1` | Escluso (OOS-06) |

### 2.11 Test

| CMP | Percorso | Righe | Scopo | Fonte | Destinazione nel porting |
| --- | --- | --- | --- | --- | --- |
| CMP-103 | `tests/test_config_loader.py` | 55 | Test di `config/loader.py`: fusione, default, infrastruttura condivisa | `tests/test_config_loader.py:1` | `tests/` in Python puro, con `uv run pytest` (MAP-31, DOC-06; §10) |
| CMP-104 | `tests/test_dashboard.py` | 69 | Test della dashboard: mascheramento dei segreti, lingua delle guide, info | `tests/test_dashboard.py:1, 9` | `tests/` sulle nuove API-xx (MAP-31; §10) |
| CMP-105 | `tests/test_db_server.py` | 51 | Test del server db: sola lettura, nessun segreto | `tests/test_db_server.py:1, 5` | `tests/` (MAP-31; §10) |
| CMP-106 | `tests/test_hooks.py` | 242 | Test degli hook via bash + JSON su stdin; si salta senza Git Bash | `tests/test_hooks.py:1, 12-19, 29-30` | `tests/` che chiamano `hooks/limet_hook.py` senza bash (MAP-31, RF-24; BUG-21) |
| CMP-107 | `tests/test_project_config.py` | 29 | Test di slug, collection e collegamento | `tests/test_project_config.py:1` | `tests/` su `lib/limet2/registry.py` (MAP-31; §10) |

### 2.12 File di supporto

| CMP | Percorso | Righe | Scopo | Fonte | Destinazione nel porting |
| --- | --- | --- | --- | --- | --- |
| CMP-108 | `.gitignore` | 39 | Esclude segreti, registry, cache, asset, `dist/`, `graphify-out/`, log dei test | `.gitignore:2-9, 22, 27, 30-31` | Radice repo: `.gitignore` adattato: `dist/` della dashboard non più ignorata, aggiunta `.dev-home/` (MAP-32, RF-49) |
| CMP-109 | `.graphifyignore` | 3 | Esclude `docs/`, `limet/` e `*.groovy` dal grafo | `.graphifyignore:1-3` | Radice repo: `.graphifyignore` adattato al nuovo albero (MAP-32) |
| CMP-110 | `LICENSE` | 21 | Licenza MIT, copyright 2026 marco-scibetta | `LICENSE:1, 3` | Radice repo: `LICENSE` (MAP-33, 1:1) |

### 2.13 Riepilogo delle esclusioni

| Componenti esclusi | Motivo | Fonte | Alternativa |
| --- | --- | --- | --- |
| CMP-008 (`.github/copilot-instructions.md`) | Copia identica di `AGENTS.md` (stesso SHA-256) | `.github/copilot-instructions.md:1-2`, `AGENTS.md:1-2` | `AGENTS.md` del repository di sviluppo (MAP-07) |
| CMP-028 (`mcp/cerebro/limet_rag.py`) | Non collegato a nessun hook; importa `limet_mcp`, che non esiste; afferma che Copilot CLI non ha un hook equivalente a UserPromptSubmit, cosa oggi superata | `mcp/cerebro/limet_rag.py:2, 7, 17` | Strumento MCP `cerebro_search` e hook userPromptSubmitted (OOS-05, MAP-21) |
| CMP-035 (`mcp/projects.example.json`) | Esempio vuoto di un registry che nel porting cambia posizione | `mcp/projects.example.json:1-2` | Registry creato vuoto in `LIMET2_HOME` dal setup (MAP-24, decisione A14, OOS-14) |
| CMP-060 (`dashboard/frontend/bash.exe.stackdump`) | File di crash tracciato per errore | `dashboard/frontend/bash.exe.stackdump:1`, `.gitignore:38` | Nessuna (OOS-09) |
| CMP-067 (`docs/MIGRATION.md`) | Migrazione LIMET 1.0 → 2.0, fuori ambito | `docs/MIGRATION.md:3` | Sezione di coesistenza nella guida di installazione (OOS-10, RF-29) |
| CMP-083 (`docs-limet/architecture/GRAPH_REPORT.md`) | Output di Graphify, rigenerabile | `docs-limet/architecture/GRAPH_REPORT.md:1, 4` | Rigenerazione con Graphify del venv (OOS-06, MAP-19) |
| CMP-084…CMP-102 (`limet/archive/`, `limet/changes/`) | Storico del ciclo LIMET di LIMET2 | `limet/archive/2026-11-21-limet2/ARCHIVE_ENTRY.md:1`, `limet/changes/2026-11-24-project-analysis/TASK_LIST.md:1` | Consultabile nel repository LIMET2 (OOS-06) |

Non sono esclusioni, ma componenti portati **senza il file originale**: CMP-032 (il server immagini
diventa una route della dashboard) e CMP-023 (Non replicabile, con alternativa).

| Gruppo | CMP | Totale | Portati | Esclusi |
| --- | --- | --- | --- | --- |
| Manifest e configurazione plugin | 001…005 | 5 | 5 | 0 |
| Istruzioni per l'agente | 006…008 | 3 | 2 | 1 |
| Agenti | 009…011 | 3 | 3 | 0 |
| Skill | 012…018 | 7 | 7 | 0 |
| Hook | 019…025 | 7 | 7 | 0 |
| MCP e CEREBRO | 026…035 | 10 | 8 | 2 |
| Script e configurazione | 036…039 | 4 | 4 | 0 |
| Dashboard | 040…060 | 21 | 20 | 1 |
| Documentazione | 061…083 | 23 | 21 | 2 |
| Storico LIMET del progetto LIMET2 | 084…102 | 19 | 0 | 19 |
| Test | 103…107 | 5 | 5 | 0 |
| File di supporto | 108…110 | 3 | 3 | 0 |
| **Totale** | 001…110 | **110** | **85** | **25** |

---

## 3. Dipendenze e prerequisiti

Le tabelle (a)–(d) descrivono LIMET2 com'è; la colonna "Nel porting" anticipa la destinazione. La
tabella (e) elenca i prerequisiti di LIMET2-Copilot (decisioni A11–A17, RF-47, RF-48).

### 3.1 (a) Python e librerie

| DEP | Dipendenza | Vincolo AS-IS | Dichiarata in | Usata in | Nel porting |
| --- | --- | --- | --- | --- | --- |
| DEP-01 | Python | `>=3.10` | `pyproject.toml:9`, `docs/SETUP.md:28` | Tutti i componenti Python; hook con `python -` | Python 3.12 *managed* da uv (DEP-37) |
| DEP-02 | `graphifyy[mcp]` | `==0.9.32` | `pyproject.toml:11` | Nessun import: si usano gli eseguibili `graphify-mcp` e `graphify` dal PATH | Stessa versione nel venv del plugin, lanciata da `mcp/launch.py`, mai dal PATH (decisione A11, BUG-34, MAP-19) |
| DEP-03 | `qdrant-client` | `==1.18.*` | `pyproject.toml:12` | `mcp/cerebro/ingest_docs.py:15-18` | Nel venv; versione da allineare al server Qdrant fissato (DEP-39) [DEDOTTO] |
| DEP-04 | `requests` | nessuno | `pyproject.toml:13` | `mcp/cerebro/ingest_docs.py:12`, `mcp/cerebro/query_qdrant.py:15` | Nel venv (1:1) |
| DEP-05 | `python-dotenv` | nessuno | `pyproject.toml:14` | `mcp/cerebro/project_config.py:28` | Da togliere: niente `.env`, configurazione solo in `LIMET2_HOME` (RF-36; BUG-36) |
| DEP-06 | `markitdown[all]` | nessuno | `pyproject.toml:15` | `mcp/cerebro/ingest_docs.py:81` | Nel venv (1:1), usata da `lib/limet2/convert.py` |
| DEP-07 | `ebooklib` | nessuno | `pyproject.toml:16` | `mcp/cerebro/doc_to_markdown.py:127-128` | Nel venv (1:1) |
| DEP-08 | `markdownify` | nessuno | `pyproject.toml:17` | `mcp/cerebro/doc_to_markdown.py:131` | Nel venv (1:1) |
| DEP-09 | `beautifulsoup4` | nessuno | `pyproject.toml:18` | `mcp/cerebro/doc_to_markdown.py:130` | Nel venv (1:1) |
| DEP-10 | `pypdfium2` | nessuno | `pyproject.toml:19` | `mcp/cerebro/doc_to_markdown.py:76` | Nel venv (1:1) |
| DEP-11 | `PyYAML` | nessuno | `pyproject.toml:20` | `config/loader.py:4`, `mcp/db/server.py:45`, `dashboard/backend/server.py:50, 69`; indiretta nel server cerebro via `config.loader` (`mcp/cerebro/server.py:30-31`) | Nel venv (1:1), usata solo da `lib/limet2/config.py` (BUG-23) |
| DEP-12 | `psycopg2-binary` | nessuno | `pyproject.toml:21` | `mcp/db/server.py:75`, `dashboard/backend/server.py:91` | Nel venv (1:1) |
| DEP-13 | `fastapi` | nessuno | `pyproject.toml:22` | `dashboard/backend/server.py:16-17, 489-490` | Nel venv (1:1) |
| DEP-14 | `uvicorn` | nessuno | `pyproject.toml:23` | `dashboard/backend/server.py:543`, `dashboard/run.py:154` | Nel venv (1:1) |
| DEP-15 | `pydantic`, `Pillow`, `urllib3` | non dichiarate | — | `dashboard/backend/server.py:18` (pydantic); `mcp/cerebro/doc_to_markdown.py:97` (`to_pil()` richiede Pillow); `dashboard/run.py:88` (urllib3 tra i moduli controllati). Arrivano come dipendenze transitive [DEDOTTO] | Dichiarate esplicitamente se importate in modo diretto; in ogni caso fissate da `uv.lock` (DEP-38) |
| DEP-16 | `pytest` | non dichiarato | — | `tests/test_db_server.py:5`, `tests/test_hooks.py:7`; comando di default di `scripts/run-tests.sh:14-15` | Gruppo di dipendenze di sviluppo, escluso dal runtime con `--no-dev` (RF-48, DOC-06) |

### 3.2 (b) Node, npm e frontend

| DEP | Dipendenza | Vincolo AS-IS | Dichiarata in | Usata in | Nel porting |
| --- | --- | --- | --- | --- | --- |
| DEP-17 | Node.js e npm | nessuno | `docs/SETUP.md:29` | `dashboard/run.py:35-36` (`npm install`, `npm run build` al primo avvio) | Solo in sviluppo: la `dist/` è committata (DEP-43, Q-10) |
| DEP-18 | `react`, `react-dom` | `^18.3.1` | `dashboard/frontend/package.json:12-13` | `dashboard/frontend/src/main.tsx:6-10` | Frontend rifatto secondo UI-xx (MAP-26) |
| DEP-19 | `typescript`, `vite`, `@vitejs/plugin-react`, `@types/react`, `@types/react-dom` | `^5.5.4`, `^5.4.2`, `^4.3.1`, `^18.3.5`, `^18.3.0` | `dashboard/frontend/package.json:16-20` | Script `build` = `tsc && vite build` (`dashboard/frontend/package.json:8`) | Solo in sviluppo (DEP-43) |
| DEP-20 | Google Fonts | risorsa remota | — | `dashboard/frontend/src/theme.css:1` | Da togliere: font locali o di sistema (UI-19) |

### 3.3 (c) Servizi esterni e porte

| DEP | Servizio | Indirizzo AS-IS | Dove è configurato | Chi lo usa | Nel porting |
| --- | --- | --- | --- | --- | --- |
| DEP-21 | Qdrant | `localhost:6333`, container Docker `qdrant` | `config/loader.py:10-14`, `mcp/cerebro/ingest_docs.py:48`, `mcp/cerebro/query_qdrant.py:29-31`, `mcp/cerebro/server.py:34` | Server cerebro, ingest, ricerca, dashboard; `dashboard/run.py:107-123` riavvia o crea il container | Qdrant nativo del plugin su `127.0.0.1:6433` (DEP-39); Docker solo in AMB-02 (DEP-42) |
| DEP-22 | Ollama + modello `nomic-embed-text` (768 dimensioni) | `localhost:11434` | `config/loader.py:10-14`, `mcp/cerebro/ingest_docs.py:49-51` | Embedding di ingest, ricerca e server cerebro; `dashboard/run.py:126-138` controlla e scarica il modello | Ollama condiviso su `127.0.0.1:11434` (DEP-40) |
| DEP-23 | Server delle immagini | `127.0.0.1:8777` | `mcp/cerebro/serve_images.py:19-20`, `mcp/cerebro/ingest_docs.py:52-53` | Link alle immagini nei chunk; avviato staccato da `mcp/cerebro/ingest_docs.py:384-406` | Nessun processo dedicato: route `/assets/` della dashboard (CMP-032) |
| DEP-24 | Dashboard (FastAPI) e server Vite | `127.0.0.1:8787`; Vite `:5173` in sviluppo | `dashboard/backend/server.py:545`, `dashboard/run.py:145-158`, `dashboard/frontend/vite.config.ts:7-10` | Browser dell'utente | `127.0.0.1:8787` con token e senza CORS (UI-18, RF-42); Vite solo in sviluppo |
| DEP-25 | PostgreSQL del progetto | per progetto, porta di default 5432 | `config/loader.py:10-14`, `config/config.local.example.yaml:5-17` | Server db (`mcp/db/server.py:74-82`), prova di connessione della dashboard (`dashboard/backend/server.py:90-100`); requisito in `docs/SETUP.md:101-103` e `docs/ARCHITECTURE.md:37` | Facoltativo ed esterno, mai installato dal plugin (OOS-08) |

### 3.4 (d) Runtime dell'host

| DEP | Runtime | Uso AS-IS | Fonte | Nel porting |
| --- | --- | --- | --- | --- |
| DEP-26 | Claude Code CLI 2.x | Host del plugin; installazione dal marketplace | `INSTALL.md:7, 13-14`, `docs/SETUP.md:26` | Sostituito da Copilot CLI (DEP-34, RF-33) |
| DEP-27 | bash (Git Bash su Windows) | Interprete dei 6 hook e dei loro test | `hooks/resume.sh:1`, `hooks/hooks.json:8`, `tests/test_hooks.py:12-19`, `docs/SETUP.md:127` | Hook in Python lanciati da uv, con campi `bash` e `powershell` (RF-24, MAP-10) |
| DEP-28 | `py` e `python` sul PATH | `py` per i server MCP e nella skill cerebro; `python` negli hook e nella dashboard | `.mcp.json:4, 12`, `skills/cerebro/SKILL.md:14-15`, `hooks/resume.sh:10`, `CLAUDE.md:3`; `py` assente sulla macchina di sviluppo [ENV-DEV] | Nessun interprete dal PATH: uv con Python 3.12 *managed* (DEP-36, DEP-37; BUG-14, BUG-38) |
| DEP-29 | Docker | Container `qdrant` avviato o creato a runtime | `dashboard/run.py:113-114`, `skills/cerebro/SKILL.md:66, 73`, `docs/SETUP.md:29` | Mai a runtime (OOS-15); solo in sviluppo, AMB-02 (DEP-42) |
| DEP-30 | Graphify sul PATH (`graphify-mcp`, `graphify`) | Server MCP, init e re-index della dashboard, istruzioni dei progetti target | `.mcp.json:8`, `dashboard/backend/server.py:344, 446`, `docs/SETUP.md:123`, `CLAUDE.md:28` | Versione fissata nel venv (DEP-38; decisione A11, BUG-34) |
| DEP-31 | CLI `ollama` | Controllo e download del modello | `dashboard/run.py:131, 135` | Usata solo dal setup, previa conferma, per Ollama e il modello (RF-48) |
| DEP-32 | git | Clonazione del marketplace | `INSTALL.md:8`, `docs/SETUP.md:27` | Invariato (DEP-35) |
| DEP-33 | PowerShell `Get-NetTCPConnection` o `lsof` | Terminare il processo che occupa la porta 8787 | `dashboard/run.py:56, 66` | Da togliere: la dashboard non termina processi altrui; segnala la porta occupata [DEDOTTO] |

### 3.5 (e) Prerequisiti TO-BE di LIMET2-Copilot

Ambiente AMB-01 (plugin installato) salvo dove indicato. Sulla macchina dell'utente servono solo
Copilot CLI, git e uv; il resto lo installa il setup in `LIMET2_HOME` (RF-47, RF-48).

| DEP | Prerequisito | Vincolo | Chi lo installa | Fonte |
| --- | --- | --- | --- | --- |
| DEP-34 | GitHub Copilot CLI | build ≥ 1.0.126 | Utente | [CLI-HELP], [INST]; RF-01 |
| DEP-35 | git | qualsiasi versione supportata | Utente | [CLI-HELP] (installazione da URL git), [MKT]; GAP-14 per host diversi da GitHub |
| DEP-36 | uv | minimo proposto 0.9 (locale 0.9.1) | Utente | [UV-INST], [UV-LOC], [ENV-DEV] |
| DEP-37 | Python 3.12 *managed* | scaricato e gestito da uv, mai preso dal PATH | Setup | [UV-PY]; decisione A12 |
| DEP-38 | Ambiente virtuale del plugin | `LIMET2_HOME/venv`, creato da `uv.lock` con `uv sync --frozen --no-dev`; contiene le librerie di DEP-03…DEP-14 e `graphifyy[mcp]==0.9.32` | Setup | [UV-ENV], [UV-LOC]; decisione A11 |
| DEP-39 | Qdrant nativo | v1.20.4, SHA-256 per piattaforma in `qdrant.lock` (Windows x86_64 `ed34c8209086a91829e1315bb8771611ada1ea6ac92d5a3d81630dad3e33d0a0`; Linux x86_64 gnu `aa6f30412cc7561d020f298f7de0bd2a704cae938783b00b6e89425fce996927`; macOS aarch64 `35dd9ce3b22d4f5b6404997032b7fae0fc20fcce522d81ecaafb9a084658bea8`; macOS x86_64 `aadf33e2cb28228196b7137d780a82d70171c509f9a28e9181da03aea8556be3`); nessun asset per Windows ARM; ascolto su `127.0.0.1:6433`, gRPC disattivato, telemetria disattivata, pronto quando `/readyz` risponde 200 | Setup, in `LIMET2_HOME/qdrant/` | [QDR-REL], [QDR-INST], [QDR-CFG], [QDR-MON]; decisione A12 |
| DEP-40 | Ollama condiviso | `127.0.0.1:11434`; modello di default `embeddinggemma` (Ollama ≥ 0.11.10), `nomic-embed-text` selezionabile; prompt di task per modello (OPT-56); decisione A18 su misura MIS-14 (`PROPOSTE-EVOLUTIVE.md` §3.8); API `/api/embed` | Utente o setup previa conferma | [OLL-WIN], [OLL-LNX], [OLL-EMBED], [OLL-FAQ], [NOMIC-HF], [OLL-GEM], [GEM-MC] |
| DEP-41 | PostgreSQL | facoltativo, esterno, per progetto | Utente | OOS-08 |
| DEP-42 | Docker (solo AMB-02) | Qdrant di sviluppo già presente su `localhost:6333`; mai usato dal plugin installato | Sviluppatore | [ENV-DEV]; decisione A17, RF-49, OOS-15 |
| DEP-43 | Node.js e npm (solo sviluppo) | build del frontend; la `dist/` si committa | Sviluppatore | Q-10; DOC-06 |
| DEP-44 | Browser locale | apre `http://127.0.0.1:8787` con il token | Utente | UI-18, RF-39 |

## 4. Dettaglio dei componenti

Questa sezione descrive ogni componente AS-IS di LIMET2 (commit `7e66ac5`). Per ognuno indica righe verificate, comportamento, difetti e impatto sul porting. Gli ID usati sono:
- CMP-xx da §2;
- BUG-xx da §11.1;
- OPT-xx da `PROPOSTE-EVOLUTIVE.md` §2;
- MAP-xx da §8.

Il disegno TO-BE è in §9.

### 4.1 Manifest

#### 4.1.1 `.claude-plugin/plugin.json` (CMP-003)

| Campo | Valore | Riga | Note per il porting |
| --- | --- | --- | --- |
| `name` | `limet` | `.claude-plugin/plugin.json:2` | Nome del plugin e prefisso dei subagenti (`limet:limet-analyzer`, `skills/limet-analyze/SKILL.md:18`). MAP-01 |
| `description` | "Spec-driven engineering plugin for Claude Code: proposal → spec → plan → task → test → archive." | `.claude-plugin/plugin.json:3` | Cita Claude Code. Va riscritta senza riferimenti a Claude (FUN-01, RF-33). MAP-01 |
| `version` | `2.0.0` | `.claude-plugin/plugin.json:4` | Ripetuta a mano in altri punti: `pyproject.toml:7`, `mcp/cerebro/server.py:39`, `mcp/db/server.py:24`, `dashboard/backend/server.py:20` e `:129`, `dashboard/frontend/src/App.tsx:86`. Non c'è una fonte unica [DEDOTTO] |
| `icon` | `.claude-plugin/icon.png` | `.claude-plugin/plugin.json:5` | MAP-03 (Non replicabile) |
| `author` | `name`, `url` (`marco-scibetta`) | `.claude-plugin/plugin.json:6-9` | MAP-01 |
| `homepage` | `https://github.com/marco-scibetta/LIMET2` | `.claude-plugin/plugin.json:10` | Da aggiornare al repository di LIMET2-Copilot. MAP-01 |
| `repository` | stesso URL | `.claude-plugin/plugin.json:11` | Come sopra. MAP-01 |
| `network.hosts` | `localhost`, `127.0.0.1` | `.claude-plugin/plugin.json:12` | MAP-40 (Non replicabile) |

Il manifest non dichiara skill, agenti, hook né server MCP. [DEDOTTO] Claude Code li scopre dalle cartelle convenzionali `skills/`, `agents/`, `hooks/hooks.json` e `.mcp.json`.

#### 4.1.2 `.claude-plugin/marketplace.json` (CMP-002)

| Campo | Valore | Riga | Note per il porting |
| --- | --- | --- | --- |
| `$schema` | `https://anthropic.com/claude-code/marketplace.schema.json` | `.claude-plugin/marketplace.json:2` | Schema Claude. MAP-02 (`.github/plugin/marketplace.json`) |
| `name` | `limet-marketplace` | `.claude-plugin/marketplace.json:3` | Il plugin AS-IS si identifica come `limet@limet-marketplace` (FUN-01). MAP-02 |
| `description` | "LIMET 2.0 — spec-driven engineering plugin for Claude Code." | `.claude-plugin/marketplace.json:4` | Cita Claude. MAP-02 |
| `owner` | `name`, `url` | `.claude-plugin/marketplace.json:5-8` | MAP-02 |
| `plugins[0].name` | `limet` | `.claude-plugin/marketplace.json:11` | MAP-02 |
| `plugins[0].source` | `./` | `.claude-plugin/marketplace.json:12` | Lo stesso repository fa da marketplace e da plugin. MAP-02 |
| `plugins[0].description` | Copia di `.claude-plugin/plugin.json:3` | `.claude-plugin/marketplace.json:13` | Testo duplicato in due file. MAP-02 |

#### 4.1.3 `.claude-plugin/icon.png` (CMP-001)

| Campo | Valore | Riga | Note per il porting |
| --- | --- | --- | --- |
| File | PNG, 1881 byte | — (binario) | È referenziata solo da `.claude-plugin/plugin.json:5`. MAP-03 (Non replicabile): resta come asset del repository. |

#### 4.1.4 `.mcp.json` (CMP-004)

Questa è la sintesi; il dettaglio dei server è in 4.6.

| Campo | Valore | Riga | Note per il porting |
| --- | --- | --- | --- |
| `mcpServers.cerebro.command` | `py` | `.mcp.json:4` | Il launcher `py` esiste solo su Windows (BUG-14, BUG-38, OPT-11). MAP-04 |
| `mcpServers.cerebro.args` | `["mcp/cerebro/server.py"]` | `.mcp.json:5` | Percorso relativo, senza variabile di root (BUG-12). MAP-04 |
| `mcpServers.graphify.command` | `graphify-mcp` | `.mcp.json:8` | Viene preso dal PATH della macchina (BUG-34). MAP-19 |
| `mcpServers.graphify.args` | `[]` | `.mcp.json:9` | MAP-19 |
| `mcpServers.db.command` | `py` | `.mcp.json:12` | Come cerebro. MAP-04, MAP-18 |
| `mcpServers.db.args` | `["mcp/db/server.py"]` | `.mcp.json:13` | Come cerebro (BUG-12). MAP-18 |

Il file non ha né `env` né `cwd`. [DEDOTTO] Funziona solo se la directory di lavoro del processo MCP è la radice del plugin (GAP-10).

#### 4.1.5 `pyproject.toml` (CMP-005)

| Campo | Valore | Riga | Note per il porting |
| --- | --- | --- | --- |
| `build-system` | `setuptools>=61`, `setuptools.build_meta` | `pyproject.toml:1-3` | Serve solo a `pip install -e .` (`dashboard/run.py:96-100`). MAP-05 |
| `project.name` | `limet` | `pyproject.toml:6` | MAP-05 |
| `project.version` | `2.0.0` | `pyproject.toml:7` | Vedi `version` in 4.1.1 |
| `project.description` | "Spec-driven engineering plugin for Claude Code." | `pyproject.toml:8` | Cita Claude. MAP-05 |
| `requires-python` | `>=3.10` | `pyproject.toml:9` | `skills/cerebro/SKILL.md:14` invece indica "`py` → 3.13". Il TO-BE usa Python 3.12 gestito da uv (MAP-04) |
| `dependencies` | 14 voci | `pyproject.toml:10-24` | Vedi le righe seguenti |
| ↳ Graphify | `graphifyy[mcp]==0.9.32` | `pyproject.toml:11` | Unica dipendenza con versione esatta. MAP-19 (decisione A11) |
| ↳ Qdrant | `qdrant-client==1.18.*` | `pyproject.toml:12` | Usato da `mcp/cerebro/ingest_docs.py:61` |
| ↳ HTTP e ambiente | `requests`, `python-dotenv` | `pyproject.toml:13-14` | Senza vincolo di versione |
| ↳ Conversione | `markitdown[all]`, `ebooklib`, `markdownify`, `beautifulsoup4`, `pypdfium2` | `pyproject.toml:15-19` | Senza vincolo di versione. Vedi 4.7 |
| ↳ Configurazione e DB | `PyYAML`, `psycopg2-binary` | `pyproject.toml:20-21` | Senza vincolo di versione |
| ↳ Dashboard | `fastapi`, `uvicorn` | `pyproject.toml:22-23` | Senza vincolo di versione |
| `tool.setuptools.packages` | `[]` | `pyproject.toml:26-29` | Nessun pacchetto installabile: il commento (27-28) dice che serve solo per le dipendenze |

Il file non dichiara dipendenze di sviluppo: `pytest`, richiesto da `tests/`, manca. Non c'è nemmeno un file di lock. MAP-05.

### 4.2 Istruzioni per l'agente

LIMET2 ha tre file di istruzioni:
- `CLAUDE.md` (CMP-006, 95 righe);
- `AGENTS.md` (CMP-007, 78 righe);
- `.github/copilot-instructions.md` (CMP-008).

`AGENTS.md` e `.github/copilot-instructions.md` sono identici byte per byte (verificato con hash SHA-256), quindi le righe citate per `AGENTS.md` valgono anche per l'altro file.

#### 4.2.1 Contenuto e differenze

| Blocco / regola | `CLAUDE.md` | `AGENTS.md` = `copilot-instructions.md` | Note |
| --- | --- | --- | --- |
| Titolo e ciclo di vita ("Skills only — no slash commands"; dashboard `python dashboard/run.py`) | `CLAUDE.md:1-3` | assente | Contraddice gli slash command documentati altrove (BUG-08, vedi 4.10) |
| Regola: spec prima del codice | `CLAUDE.md:7` | assente | FUN-02 |
| Regola: ambiguità → domanda con data | `CLAUDE.md:8` | assente | FUN-02 |
| Regola: niente `done` senza strategia di verifica | `CLAUDE.md:9` | assente | FUN-02 |
| Regola: approvazione umana prima di implementare | `CLAUDE.md:10` | assente | In conflitto con `skills/limet-task/SKILL.md:15-16` e `skills/limet-new/SKILL.md:30` ("proceed without waiting"): BUG-17 |
| Regola: mai build/test in autonomia | `CLAUDE.md:11` | assente | Applicata anche dall'hook guardrail (4.5) |
| Regola: niente commit/push/migrate/deploy senza autorizzazione | `CLAUDE.md:12` | assente | Come sopra |
| Strumenti MCP di contesto (`cerebro`, `graphify`, `db`) | `CLAUDE.md:14-16` | assente | Graphify è dichiarato come MCP, ma le regole del blocco successivo prescrivono la CLI (`CLAUDE.md:28`, `:35-37`) |
| Blocco `LIMET-CONTEXT` EN | `CLAUDE.md:18-40` | `AGENTS.md:1-23` | Marker `<!-- LIMET-CONTEXT:START/END -->` |
| ↳ Query RAG con script esterno `C:\Progetti\CEREBRO\scripts\query_qdrant.py` | `CLAUDE.md:25` | `AGENTS.md:8` | BUG-30. Contraddice `skills/cerebro/SKILL.md:10-11` e `:82` |
| ↳ CLI `graphify query/explain/path` | `CLAUDE.md:28` | `AGENTS.md:11` | Graphify preso dal PATH (BUG-34) |
| ↳ Tool `mcp__cerebro__cerebro_search` | `CLAUDE.md:31` | `AGENTS.md:14` | Nome nel formato Claude (BUG-30, MAP-41) |
| ↳ Fallback sui documenti locali `docs-limet/` o `limet/` | `CLAUDE.md:32-33` | `AGENTS.md:15-16` | — |
| ↳ Re-index e Graphify solo da parte dell'utente | `CLAUDE.md:34` | `AGENTS.md:17` | In conflitto con il tool `cerebro_ingest` (BUG-18) |
| ↳ Prima Graphify, poi grep | `CLAUDE.md:35-37` | `AGENTS.md:18-20` | — |
| ↳ Promemoria "Launcher -> … -> Re-index" | `CLAUDE.md:38-39` | `AGENTS.md:21-22` | Il Launcher è di LIMET 1.0 (BUG-31) |
| ↳ Servizi irraggiungibili → documenti locali | `CLAUDE.md:40` | `AGENTS.md:23` | — |
| Blocco `LIMET-CONTEXT` IT (traduzione) | `CLAUDE.md:42-65` | `AGENTS.md:25-48` | Percorso esterno a `CLAUDE.md:48` e `AGENTS.md:31`. Launcher a `CLAUDE.md:62-63` e `AGENTS.md:45-46` |
| Blocco `PROJECT` (panoramica, inventario `docs-limet\…`, `projects.json` di CEREBRO) | `CLAUDE.md:67-88` | `AGENTS.md:50-71` | Percorsi con backslash (`CLAUDE.md:73`, `:84`). Rimanda ai `projects.json` di CEREBRO (`CLAUDE.md:75`, `:86`) |
| Documentazione da mantenere: template `limet/templates/CODEBASE_ANALYSIS_TEMPLATE.md` | `CLAUDE.md:92`, `:94` | `AGENTS.md:75`, `:77` | La cartella `limet/templates/` non esiste: BUG-20 |

Osservazioni:
- I blocchi `LIMET-CONTEXT` e `PROJECT` non vengono da `register_project.py`, che scrive solo i marker `CEREBRO` e `GRAPHIFY` (`mcp/cerebro/register_project.py:27-30`). [DEDOTTO] Li ha generati un tool esterno (LIMET 1.0 o CEREBRO standalone), e questo è coerente con il percorso esterno di BUG-30.
- I documenti di contesto da mantenere sono indicati in `docs-limet/` (`CLAUDE.md:92`, `AGENTS.md:75`). Il subagente `limet-analyzer`, invece, scrive in `docs/` (`agents/limet-analyzer.md:9`).
- `CLAUDE.md:31` dice di usare come fallback lo script indicato "below", ma il comando è sopra, alla riga 25.
- Impatto sul porting:
  - le regole vincolanti diventano regole del plugin (MAP-06);
  - i blocchi di contesto di sviluppo vanno nell'`AGENTS.md` di sviluppo (MAP-07);
  - la generazione dei blocchi nei progetti target passa da `--target copilot|agents` (MAP-43).

### 4.3 Agenti

Nessun agente dichiara `model`: il frontmatter ha solo `name`, `description` e `tools` (righe 1-5).

#### 4.3.1 `agents/limet-analyzer.md` (CMP-009, 34 righe)

| Aspetto | Contenuto | Riga |
| --- | --- | --- |
| `name` | `limet-analyzer` | `agents/limet-analyzer.md:2` |
| `description` | Analizza un progetto non documentato e genera i documenti di onboarding in `docs/` | `agents/limet-analyzer.md:3` |
| `tools` | `Read, Grep, Glob, Write` | `agents/limet-analyzer.md:4` |
| Compito | Analizza il progetto nella cwd e scrive in `docs/` | `agents/limet-analyzer.md:9` |
| Procedura | 1) rileva lo stack dai manifest; 2) mappa la struttura (esclude `.git`, `node_modules`, `dist`, `build`, `__pycache__`, `venv`, `.venv`, `env`); 3) individua gli entry point; 4) campiona i file chiave; 5) genera i documenti con riferimenti `file:line` | `agents/limet-analyzer.md:11-17` |
| Output | 7 file in `docs/`: `architecture.md` (con Mermaid), `module-map.md`, `dependencies.md`, `conventions.md`, `decisions.md`, `glossary.md`, `NON_TECHNICAL_SUMMARY.md` | `agents/limet-analyzer.md:19-27` |
| Regole | Lingua da `config/config.yaml` e `config/config.local.yaml`; non cancella file esistenti in `docs/`; segnala altri documenti presenti; nessuna modifica al codice | `agents/limet-analyzer.md:29-34` |
| Invocato da | Skill `limet-analyze`, con `subagent_type` `limet:limet-analyzer` | `skills/limet-analyze/SKILL.md:18` |
| Funzionalità | FUN-09 | — |
| Porting | Diventa `.agent.md` (MAP-08). Invocazione dalla skill: MAP-39 | — |

Difetti:
- La regola sulla lingua (`agents/limet-analyzer.md:31`) usa il percorso relativo `config/config.yaml`. L'agente lavora nella cwd del progetto, mentre la config sta nella radice del plugin (`config/loader.py:6-8`). [DEDOTTO] Nel progetto target il file non esiste.
- Scrive in `docs/`, non in `docs-limet/` (vedi 4.2.1).

#### 4.3.2 `agents/limet-gate.md` (CMP-010, 39 righe)

| Aspetto | Contenuto | Riga |
| --- | --- | --- |
| `name` | `limet-gate` | `agents/limet-gate.md:2` |
| `description` | Validatore: verifica "§1.5" (unit, e2e, lint/type), fa la fresh-eyes review e il drift report. Sola lettura | `agents/limet-gate.md:3` |
| `tools` | `Read, Grep, Glob` | `agents/limet-gate.md:4` |
| Input | `TASK_LIST.md` attivo in `limet/changes/<data-slug>/` e i file di test | `agents/limet-gate.md:9` |
| Controlli per ogni task `done` | 1) unit test; 2) e2e; 3) change log "Registro modifiche" compilato; 4) valore atteso indipendente; 5) lint/type, se configurati | `agents/limet-gate.md:9-16` |
| Lettura mirata | Solo `TEST_EXECUTION.md` (sezioni "Test outcome" e "Output tail"); `raw.log` solo se serve | `agents/limet-gate.md:18-21` |
| Fresh-eyes review | Rilettura di SPEC e PLAN in un contesto isolato | `agents/limet-gate.md:23-26` |
| Drift report | Confronto tra SPEC/PLAN e il codice | `agents/limet-gate.md:28-31` |
| Output | `OK`/`FAIL` con motivazione per ogni controllo; blind spot e drift; un task `FAIL` non si chiude | `agents/limet-gate.md:33-37` |
| Vincolo | Sola lettura | `agents/limet-gate.md:39` |
| Invocato da | Nessuna skill (BUG-19) | — |
| Funzionalità | FUN-11 | — |
| Porting | MAP-08, MAP-39 | — |

Difetti:
- "§1.5" (`agents/limet-gate.md:3`) rimanda a una sezione che non esiste in nessun file del plugin [DEDOTTO: residuo di LIMET 1.0].
- Il controllo 3 cerca "Registro modifiche" (`agents/limet-gate.md:13`), ma il template TASK_LIST usa l'intestazione `## Change log — one row per touched file` (`skills/limet-new/SKILL.md:178`). È la stessa incoerenza di BUG-01.

#### 4.3.3 `agents/limet-writer.md` (CMP-011, 27 righe)

| Aspetto | Contenuto | Riga |
| --- | --- | --- |
| `name` | `limet-writer` | `agents/limet-writer.md:2` |
| `description` | Scrive i documenti LIMET da un'idea, in un contesto isolato, seguendo i template LIMET | `agents/limet-writer.md:3` |
| `tools` | `Read, Grep, Glob, Write` | `agents/limet-writer.md:4` |
| Output | 7 documenti in `limet/changes/<data-slug>/`, nello stesso ordine di `limet-new` | `agents/limet-writer.md:9-18` |
| Regole | Spec-driven, tracciabilità, test non negoziabili, fatti distinti dalle ipotesi, niente build/test, lingua da config | `agents/limet-writer.md:20-27` |
| Invocato da | Nessuna skill (BUG-19). `docs/SUBAGENTS.md:9` e `docs/ARCHITECTURE.md:58` sostengono che lo usa `limet-new` | — |
| Funzionalità | FUN-10 | — |
| Porting | MAP-08, MAP-39 | — |

Difetti:
- L'agente deve istanziare "the relevant template" (`agents/limet-writer.md:10`), ma i template stanno solo dentro `skills/limet-new/SKILL.md:35-266`. [DEDOTTO] Se fosse invocato da solo, non avrebbe i template.
- Come per l'analyzer, la regola sulla lingua usa un percorso relativo (`agents/limet-writer.md:27`).

### 4.4 Skill

Il frontmatter di tutte le skill segue lo stesso schema:

| Riga | Campo |
| --- | --- |
| 2 | `name` |
| 3 | `description` |
| 4 | `user-invocable: true` |
| 5 | `allowed-tools` |

Gli argomenti arrivano come `$ARGUMENTS` (MAP-38); `user-invocable` e `allowed-tools` corrispondono a MAP-37 e MAP-36. Il formato delle skill passa 1:1 (MAP-09). La cartella del ciclo è sempre `limet/changes/<data-slug>/`, con `<data-slug>` = `YYYY-MM-DD-slug` (`skills/limet-new/SKILL.md:10-11`).

Nessuna skill definisce come si sceglie il ciclo "attivo" quando ce n'è più di uno (`skills/limet-task/SKILL.md:14`, `skills/limet-bug/SKILL.md:12`, `agents/limet-gate.md:9`). Gli hook usano l'mtime di `TASK_LIST.md` (`hooks/resume.sh:21-23`), mentre `run-tests.sh` usa l'mtime della cartella (`scripts/run-tests.sh:19`, OPT-13). [DEDOTTO] Agente, hook e runner possono quindi lavorare su cicli diversi.

#### 4.4.1 `skills/limet-new/SKILL.md` (CMP-016, 266 righe)

| Aspetto | Contenuto | Riga |
| --- | --- | --- |
| Frontmatter | `name: limet-new`; description "Start a LIMET cycle for a feature or change…"; `allowed-tools: Read, Grep, Glob, Write` (senza `Edit` e senza `Bash`) | `skills/limet-new/SKILL.md:2-5` |
| Argomenti | `$ARGUMENTS`: idea o feature, da cui si ricava anche lo slug | `skills/limet-new/SKILL.md:8-11` |
| Lingua | Chiave `language` di `config/config.yaml` + `config/config.local.yaml`; se manca, la lingua dell'utente | `skills/limet-new/SKILL.md:12` |
| Passi | Genera **in ordine**: 1) `CHANGE_PROPOSAL.md`; 2) `SPEC.md`; 3) `PLAN.md`; 4) `TASK_LIST.md`; 5) `TEST_PLAN.md`; 6) `E2E_VERIFICATION.md`; 7) `DECISIONS.md`, solo se servono decisioni difficili da annullare | `skills/limet-new/SKILL.md:14-22` |
| Regole | Ambiguità → domanda con data (26); strategia di verifica per ogni task (27); mai build/test (28); aggiungere `limet/.test-logs/` al `.gitignore` del progetto (29); brief di 2-3 righe e poi avanti **senza attendere conferma** (30); niente commit/push (31) | `skills/limet-new/SKILL.md:24-31` |
| Template inline | Vedi la tabella seguente | `skills/limet-new/SKILL.md:35-266` |
| File scritti | I 6-7 documenti in `limet/changes/<data-slug>/`; il `.gitignore` del progetto | `skills/limet-new/SKILL.md:10`, `:29` |
| Comandi / agenti | Nessuno | — |
| Interazione | Solo le domande sulle ambiguità. Nessuna approvazione prima dell'implementazione (BUG-17) | `skills/limet-new/SKILL.md:26`, `:30` |

| Template inline | Righe |
| --- | --- |
| CHANGE_PROPOSAL | 35-80 |
| SPEC | 82-113 |
| PLAN | 115-160 |
| TASK_LIST | 162-184 |
| TEST_PLAN | 186-223 |
| E2E_VERIFICATION | 225-253 |
| DECISIONS | 255-266 |

Difetti:
- **Intestazione del change log.** Il template TASK_LIST intitola la sezione `## Change log — one row per touched file` (`skills/limet-new/SKILL.md:178`). Le colonne sono a `:179`, la tabella dei task a `:170-172`. Gli hook cercano `## Registro modifiche` (BUG-01, OPT-01; vedi 4.5).
- **Modifica del `.gitignore` senza `Edit`.** La skill deve modificare un `.gitignore` esistente (`:29`), ma ha solo `Write` (`:5`). [DEDOTTO] L'agente deve riscrivere l'intero file.
- **Template duplicato.** Il template TEST_PLAN (`:186-223`) è identico, riga per riga, a `skills/limet-test/SKILL.md:25-62` (verificato con `Compare-Object`). Le due copie vanno mantenute in parallelo.
- **Percorso della config.** Il percorso `config/config.yaml` (`:12`) è relativo alla cwd del progetto (vedi 4.3.1).
- **Funzionalità e porting.** FUN-03. Porting: MAP-09, MAP-36, MAP-38.

#### 4.4.2 `skills/limet-task/SKILL.md` (CMP-017, 37 righe)

| Aspetto | Contenuto | Riga |
| --- | --- | --- |
| Frontmatter | `name: limet-task`; `allowed-tools: Read, Grep, Glob, Write, Edit` | `skills/limet-task/SKILL.md:2-5` |
| Argomenti | `$ARGUMENTS` = id del task (`3` oppure `task3`) | `skills/limet-task/SKILL.md:10` |
| Passo 1 | Legge il `TASK_LIST.md` attivo e individua il task | `skills/limet-task/SKILL.md:14` |
| Passo 2 | Brief obbligatorio (cosa, file toccati, verifica), poi avanti **senza attendere conferma** | `skills/limet-task/SKILL.md:15-16` |
| Passo 3 | Implementa nel perimetro dichiarato | `skills/limet-task/SKILL.md:17` |
| Passo 4 | Registra ogni file creato o modificato nella sezione "Change log" (una riga per file, 6 colonne) | `skills/limet-task/SKILL.md:18-19` |
| Passo 5 | Non segna `done` finché la verifica non è eseguita: dà i comandi all'utente e attende l'esito | `skills/limet-task/SKILL.md:20-21` |
| Regole | Domanda con data; mai build/test; niente commit; una deviazione dal perimetro va segnalata e approvata | `skills/limet-task/SKILL.md:23-28` |
| Formato del brief | Blocco `Brief #<id> — <title>` | `skills/limet-task/SKILL.md:30-37` |
| File | Legge `TASK_LIST.md`; scrive il codice del progetto e il change log | — |
| Interazione | Approvazione solo per le deviazioni (`:28`); attesa dell'esito dei test (`:20-21`) | — |

Difetti:
- In conflitto con `CLAUDE.md:10` (BUG-17).
- Il change log è manuale (`:18-19`) e allo stesso tempo automatico (hook changelog). [DEDOTTO] La responsabilità è doppia e, con BUG-01, l'hook non scrive comunque.
- Funzionalità: FUN-04. Porting: MAP-09.

#### 4.4.3 `skills/limet-test/SKILL.md` (CMP-018, 89 righe)

| Aspetto | Contenuto | Riga |
| --- | --- | --- |
| Frontmatter | `name: limet-test`; `allowed-tools: Read, Grep, Glob, Write, Edit` | `skills/limet-test/SKILL.md:2-5` |
| Argomenti | Nessuno (titolo "LIMET — test") | `skills/limet-test/SKILL.md:8` |
| Passo 1 | `TEST_PLAN.md` (unit + e2e) **prima** del codice, con autoverifica di qualità "(§5.1)" | `skills/limet-test/SKILL.md:12` |
| Passo 2 | `TEST_EXECUTION.md` sempre: struttura vuota se i test non sono ancora stati eseguiti, log reali se lo sono | `skills/limet-test/SKILL.md:13-15` |
| Regole | Non esegue i test e suggerisce `!bash scripts/run-tests.sh <command>` (19); autoverifica obbligatoria (20); unit + e2e + lint/type per ogni task (21) | `skills/limet-test/SKILL.md:17-21` |
| Template | TEST_PLAN (`:25-62`, copia di `limet-new`) e TEST_EXECUTION (`:64-89`) | `skills/limet-test/SKILL.md:25-89` |
| File scritti | `TEST_PLAN.md`, `TEST_EXECUTION.md` nel ciclo. `run-tests.sh` vi aggiunge "## Test outcome" (4.8) | — |
| Comandi | `!bash` suggerito all'utente (MAP-35) | `skills/limet-test/SKILL.md:19` |

Difetti:
- `scripts/run-tests.sh` è un percorso relativo, risolto nella cwd del progetto, mentre lo script sta nella radice del plugin. Solo l'hook reminder usa il percorso assoluto (`hooks/reminder.sh:34-37`).
- "§5.1" non esiste [DEDOTTO: residuo di LIMET 1.0].
- Funzionalità: FUN-05 e FUN-06. Porting: MAP-09, MAP-35.

#### 4.4.4 `skills/limet-bug/SKILL.md` (CMP-015, 72 righe)

| Aspetto | Contenuto | Riga |
| --- | --- | --- |
| Frontmatter | `name: limet-bug`; `allowed-tools: Read, Grep, Glob, Write, Edit` | `skills/limet-bug/SKILL.md:2-5` |
| Argomenti | `$ARGUMENTS` = descrizione del difetto | `skills/limet-bug/SKILL.md:8-10` |
| Dove scrive | `BUG_REPORT.md` nel ciclo attivo, altrimenti in un nuovo `limet/changes/<data-slug>/` | `skills/limet-bug/SKILL.md:12-14` |
| Regole | Fatti separati dalle ipotesi; causa radice solo dopo l'indagine; test di regressione che fallisce con il bug | `skills/limet-bug/SKILL.md:16-20` |
| Template | BUG_REPORT, con verifica obbligatoria (63) | `skills/limet-bug/SKILL.md:24-72` |
| Comandi / agenti | Nessuno | — |

Funzionalità: FUN-07. Porting: MAP-09, MAP-38.

#### 4.4.5 `skills/limet-archive/SKILL.md` (CMP-014, 59 righe)

| Aspetto | Contenuto | Riga |
| --- | --- | --- |
| Frontmatter | `name: limet-archive`; `allowed-tools: Read, Grep, Glob, Write, Edit, Bash` | `skills/limet-archive/SKILL.md:2-5` |
| Passo 1 | Verifica che il lavoro sia finito e verificato; se non lo è, si ferma e chiede l'esito | `skills/limet-archive/SKILL.md:10-11` |
| Passo 2 | Sposta `limet/changes/<data-slug>/` in `limet/archive/<data-slug>/` [DEDOTTO: con `Bash`, unica skill di ciclo che lo ha] | `skills/limet-archive/SKILL.md:12` |
| Passo 3 | Genera l'archive entry come riepilogo, con i documenti richiamati per riferimento | `skills/limet-archive/SKILL.md:13-14` |
| Passo 4 | Ricorda all'utente il re-index, che non esegue mai | `skills/limet-archive/SKILL.md:15` |
| Regole | Archivia solo lavoro verificato; niente commit/push | `skills/limet-archive/SKILL.md:17-20` |
| Template | ARCHIVE_ENTRY; il promemoria "Launcher → Re-index → Incremental" è a `:57` | `skills/limet-archive/SKILL.md:24-59` |

Difetti:
- Il promemoria cita il Launcher di LIMET 1.0 (`:57`), come BUG-31.
- La skill non dice dove scrivere `ARCHIVE_ENTRY.md`; FUNZIONALE (FUN-08) lo colloca nella cartella archiviata [DEDOTTO].
- Funzionalità: FUN-08. Porting: MAP-09.

#### 4.4.6 `skills/limet-analyze/SKILL.md` (CMP-013, 25 righe)

| Aspetto | Contenuto | Riga |
| --- | --- | --- |
| Frontmatter | `name: limet-analyze`; `allowed-tools: Read, Grep, Glob, Agent` | `skills/limet-analyze/SKILL.md:2-5` |
| Argomenti | `$ARGUMENTS` compare nel titolo ma non viene usato [DEDOTTO] | `skills/limet-analyze/SKILL.md:8` |
| Passo 1 | Ricava lo slug dal nome della cwd, "as `hooks/intent.sh` does" | `skills/limet-analyze/SKILL.md:14` |
| Passo 2 | Legge il flag `projects.<slug>.analyze`: se è `true` procede, altrimenti chiede conferma | `skills/limet-analyze/SKILL.md:15-17` |
| Passo 3 | Avvia il subagente `limet:limet-analyzer` | `skills/limet-analyze/SKILL.md:18` |
| Passo 4 | Verifica che i 7 documenti esistano in `docs/` | `skills/limet-analyze/SKILL.md:19` |
| Regole | Niente build/test né modifiche al codice; re-index solo da parte dell'utente; senza flag né conferma si ferma | `skills/limet-analyze/SKILL.md:21-25` |

Difetti:
- La dashboard imposta il flag nel `config.local.yaml` del plugin (`dashboard/backend/server.py:189-195`). La skill lo cerca in `config/config.yaml` relativo alla cwd (`:15`): [DEDOTTO] dal progetto target il flag non si trova e si cade sempre nella richiesta di conferma.
- Funzionalità: FUN-09. Porting: MAP-09, MAP-39.

#### 4.4.7 `skills/cerebro/SKILL.md` (CMP-012, 85 righe)

| Aspetto | Contenuto | Riga |
| --- | --- | --- |
| Frontmatter | `name: cerebro`; description con i trigger ("/cerebro", "setup cerebro", "re-index"…); `allowed-tools: Read, Grep, Glob, Bash` | `skills/cerebro/SKILL.md:2-5` |
| Contesto | CEREBRO integrato in `mcp/cerebro/`, mai le copie esterne; registry `mcp/projects.json`; Python di sistema `py`; Qdrant `localhost:6333`; Ollama `localhost:11434` con `nomic-embed-text`; comandi lanciati dalla radice del repository LIMET2 | `skills/cerebro/SKILL.md:10-18` |
| Interfacce | MCP con 5 tool (22); dashboard `py dashboard/run.py` (23); CLI (24) | `skills/cerebro/SKILL.md:20-24` |
| Query | Prima `cerebro_search`, poi la CLI `query_qdrant.py` con i comandi `search`, `count`, `sources` | `skills/cerebro/SKILL.md:26-34` |
| Registrazione | `register_project.py add <name> --docs … --root …`; convenzione `docs` + `limet/changes` + `limet/archive` | `skills/cerebro/SKILL.md:36-46` |
| Re-index | `ingest_docs.py --project <name> [--force] [--prune]`; solo da parte dell'utente | `skills/cerebro/SKILL.md:48-56` |
| Prerequisiti | `py -c "import …"`, `curl` su :6333 e :11434; Qdrant giù → `docker start qdrant`; Ollama giù → `ollama serve` | `skills/cerebro/SKILL.md:58-67` |
| Diagnosi | Tabella sintomo → causa → rimedio (6 righe) | `skills/cerebro/SKILL.md:69-78` |
| Regole | Solo il CEREBRO integrato; mai DELETE su Qdrant senza doppia conferma; re-index solo da parte dell'utente; servizi giù → documenti locali | `skills/cerebro/SKILL.md:80-85` |
| Comandi eseguiti | Tramite `Bash`: `py …`, `curl`, `docker` | `skills/cerebro/SKILL.md:31-33`, `:41`, `:53`, `:61-66` |

Difetti:
- **`py` non portabile.** Il comando `py` funziona solo su Windows (BUG-14, BUG-38).
- **Docker.** Il TO-BE avvia Qdrant nativo (decisione A12, MAP-27).
- **Re-index.** `cerebro_ingest` è elencato tra i tool dell'agente (`:22`), ma il re-index è riservato all'utente (`:56`): BUG-18.
- **`cerebro_register` non funziona** (BUG-03).
- **Radice di lavoro.** "All CLI commands run from the LIMET2 repo root" (`:18`): [DEDOTTO] dopo l'installazione del plugin quella radice è la cache del plugin (BUG-09).
- **Comando della dashboard.** `py dashboard/run.py` (`:23`) non coincide con `python dashboard/run.py` di `CLAUDE.md:3` (BUG-08).
- **Funzionalità e porting.** Funzionalità: FUN-20, con FUN-21, FUN-22 e FUN-23 come interfacce. Porting: MAP-17 (`limet-cerebro`, decisione A16).

#### 4.4.8 Riepilogo skill → funzionalità → artefatti

| Skill | CMP | FUN | Argomenti | Legge | Scrive | Agenti | Comandi | MAP |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `limet-new` | CMP-016 | FUN-03 | `$ARGUMENTS` (idea) | config `language` | `limet/changes/<data-slug>/` con `CHANGE_PROPOSAL.md`, `SPEC.md`, `PLAN.md`, `TASK_LIST.md`, `TEST_PLAN.md`, `E2E_VERIFICATION.md`, [`DECISIONS.md`]; `.gitignore` | — | — | MAP-09, MAP-36, MAP-38 |
| `limet-task` | CMP-017 | FUN-04 | `$ARGUMENTS` (id task) | `TASK_LIST.md` | Codice; change log di `TASK_LIST.md` | — | Comandi di test dati all'utente | MAP-09, MAP-38 |
| `limet-test` | CMP-018 | FUN-05, FUN-06 | — | Ciclo attivo, `TEST_EXECUTION.md` | `TEST_PLAN.md`, `TEST_EXECUTION.md` | — | `!bash scripts/run-tests.sh` (suggerito) | MAP-09, MAP-35 |
| `limet-bug` | CMP-015 | FUN-07 | `$ARGUMENTS` (descrizione) | Ciclo attivo | `BUG_REPORT.md` | — | — | MAP-09, MAP-38 |
| `limet-archive` | CMP-014 | FUN-08 | — | `TASK_LIST.md`, `TEST_EXECUTION.md` | `limet/archive/<data-slug>/`, `ARCHIVE_ENTRY.md` | — | Spostamento della cartella con `Bash` [DEDOTTO] | MAP-09 |
| `limet-analyze` | CMP-013 | FUN-09 | (`$ARGUMENTS` non usato) | Flag `analyze` | `docs/*.md` (tramite il subagente) | `limet-analyzer` | — | MAP-09, MAP-39 |
| `cerebro` | CMP-012 | FUN-20 (FUN-21…23) | Linguaggio naturale | `mcp/projects.json` | Registry e Qdrant (tramite gli script) | — | `py mcp/cerebro/*.py`, `curl`, `docker` | MAP-17 |

### 4.5 Hook

#### 4.5.1 `hooks/hooks.json` (CMP-019, 72 righe)

Ogni voce ha `type: command`. Il comando è `"$CLAUDE_PLUGIN_ROOT/hooks/<script>.sh"`, quindi lo script bash viene eseguito tramite lo shebang `#!/usr/bin/env bash` (riga 1 di ogni script). Su Windows serve Git Bash (`docs/SETUP.md:129-135`).

| Evento Claude | Righe | Matcher | Comando (riga) | Timeout s (riga) | Script (CMP) | FUN | MAP |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `SessionStart` | `hooks/hooks.json:3-13` | — | `:8` | 10 (`:9`) | `resume.sh` (CMP-025) | FUN-13 | MAP-11 |
| `UserPromptSubmit` | `hooks/hooks.json:14-24` | — | `:19` | 10 (`:20`) | `intent.sh` (CMP-022) | FUN-14, FUN-15 | MAP-12 |
| `PreToolUse` | `hooks/hooks.json:25-36` | `Bash` (`:27`) | `:31` | 10 (`:32`) | `guardrail.sh` (CMP-021) | FUN-16 | MAP-13 |
| `PostToolUse` | `hooks/hooks.json:37-48` | `Edit\|Write` (`:39`) | `:43` | 15 (`:44`) | `changelog.sh` (CMP-020) | FUN-17 | MAP-14 |
| `PreCompact` | `hooks/hooks.json:49-59` | — | `:54` | 10 (`:55`) | `precompact.sh` (CMP-023) | FUN-18 | MAP-15 |
| `Stop` | `hooks/hooks.json:60-70` | — | `:65` | 10 (`:66`) | `reminder.sh` (CMP-024) | FUN-19 | MAP-16 |

Difetti del file:
- OPT-19: il matcher `Bash` non copre PowerShell; exit 2 non corrisponde al formato di deny del TO-BE.
- OPT-21: ogni evento avvia bash e python.
- Porting: MAP-10.

#### 4.5.2 Caratteristiche comuni agli script

| Aspetto | Comportamento | Riga |
| --- | --- | --- |
| Lettura dell'input | `input="$(cat 2>/dev/null)" \|\| exit 0` | `hooks/resume.sh:8`, `hooks/intent.sh:8`, `hooks/guardrail.sh:8`, `hooks/changelog.sh:8`, `hooks/precompact.sh:8`, `hooks/reminder.sh:7` |
| Passaggio a Python | Il JSON viene passato come argomento (`python - "$input"`) a uno script heredoc. Il guardrail invece usa una pipe su `python -c` | `hooks/intent.sh:10`, `hooks/changelog.sh:10`, `hooks/precompact.sh:10`, `hooks/resume.sh:10`, `hooks/reminder.sh:9`; `hooks/guardrail.sh:11-18` |
| Interprete | `python`, non `py` (BUG-14, OPT-11) | come sopra |
| Strategia d'errore | "Fail-safe: qualunque errore → exit 0", dichiarata nel commento della riga 4 di ogni script (in `reminder.sh` alla riga 3) | `hooks/guardrail.sh:4`, `hooks/resume.sh:4` |
| Ciclo attivo | `limet/changes/*/TASK_LIST.md` con mtime massimo; in mancanza, `limet/TASK_LIST.md`; se non c'è nessuno dei due, exit 0 | `hooks/resume.sh:20-30`, `hooks/changelog.sh:28-36`, `hooks/precompact.sh:20-30`, `hooks/reminder.sh:13-20` |
| Task aperti | Regex multiriga sulla 4ª colonna della tabella (stati `pending`, `in_progress`, `blocked`), coerente con il template `skills/limet-new/SKILL.md:171` | `hooks/resume.sh:36`, `hooks/precompact.sh:38`, `hooks/reminder.sh:27` |
| Output | JSON `{"hookSpecificOutput": {"hookEventName": …, "additionalContext": …}}` su stdout | `hooks/intent.sh:59-64`, `hooks/resume.sh:44-49`, `hooks/precompact.sh:53-58`, `hooks/reminder.sh:39-44` |
| Dipendenze | bash, Python 3 (stdlib: `json`, `os`, `re`, `glob`), `grep -E` (solo guardrail). **Nessun uso di `jq`** | `hooks/guardrail.sh:23`, `hooks/intent.sh:11` |

OPT-16: il payload passato come argomento può superare il limite della riga di comando.

#### 4.5.3 `hooks/resume.sh` (CMP-025, 52 righe)

| Aspetto | Dettaglio | Riga |
| --- | --- | --- |
| Evento | `SessionStart` | `hooks/hooks.json:3-13` |
| Input | `cwd`, con fallback `os.getcwd()`; se il JSON non è valido, `d = {}` | `hooks/resume.sh:13-18` |
| Logica | Trova il ciclo attivo e il suo slug, legge il file in UTF-8 ed estrae gli id dei task aperti; se non ce ne sono, exit 0 | `hooks/resume.sh:20-40` |
| Output | `additionalContext`: "LIMET: active cycle `<slug>` — unfinished tasks: #… Resume from the first." | `hooks/resume.sh:42-49` |
| Exit code | Sempre 0 | `hooks/resume.sh:52` |
| File scritti | Nessuno | — |
| Difetti | OPT-16, OPT-19 | — |
| Porting | MAP-11 | — |

#### 4.5.4 `hooks/intent.sh` (CMP-022, 67 righe)

| Aspetto | Dettaglio | Riga |
| --- | --- | --- |
| Evento | `UserPromptSubmit` | `hooks/hooks.json:14-24` |
| Input | `prompt`, `cwd`; variabile d'ambiente `CLAUDE_PLUGIN_ROOT`, con fallback `os.getcwd()` | `hooks/intent.sh:18-20` |
| Logica 1: intento | Regex italiane valutate in ordine: feature → suggerisce `/limet-new` (27-28); analisi → `/limet-analyze` (29-30); nome del comando `limet-bug` → nessun suggerimento (31-32); bug → `/limet-bug` (33-34) | `hooks/intent.sh:25-34` |
| Logica 2: progetti collegati | Slug dal nome della cwd (37-38); legge `<root>/mcp/projects.json` (39-43); se lo slug ha `collections` aggiunge un suggerimento per `cerebro_search` (44-51); errori ignorati (52-53) | `hooks/intent.sh:36-53` |
| Output | Nessun suggerimento → exit 0 senza output (55-56); altrimenti `additionalContext` "LIMET: " seguito dai suggerimenti uniti da " \| " | `hooks/intent.sh:55-64` |
| Exit code | Sempre 0 | `hooks/intent.sh:67` |
| File scritti | Nessuno | — |
| Difetti | OPT-20: ordine delle regex e solo italiano. OPT-16. Suggerisce slash command (`:28`, `:30`, `:34`) mentre `CLAUDE.md:3` dice "no slash commands". Il registry dentro la radice del plugin è BUG-16 | — |
| Porting | MAP-12 | — |

#### 4.5.5 `hooks/guardrail.sh` (CMP-021, 40 righe)

| Aspetto | Dettaglio | Riga |
| --- | --- | --- |
| Evento | `PreToolUse`, matcher `Bash` | `hooks/hooks.json:25-36` |
| Input | `tool_input.command`, estratto con `python -c`; un errore di parsing produce una stringa vuota | `hooks/guardrail.sh:10-18` |
| Logica | Comando vuoto → exit 0 (20). Tre gruppi di regex `grep -Eq`: build/test autonomi (mvnw, gradlew, mvn, npm/yarn/pnpm test/build, pytest, `python -m pytest/unittest`, cargo, go, make) (23); effetti persistenti (git commit/push/rebase/merge, migrate, deploy, kubectl/terraform apply) (29); distruttivi (git reset --hard, clean, checkout --, branch -D, stash drop, `rm -r/-f`) (35) | `hooks/guardrail.sh:20-38` |
| Output | Messaggio "LIMET: …" su **stderr**, senza JSON | `hooks/guardrail.sh:24`, `:30`, `:36` |
| Exit code | 2 = blocco; 0 = consentito | `hooks/guardrail.sh:25`, `:31`, `:37`, `:40` |
| File scritti | Nessuno | — |
| Dipendenze | bash, python, grep | — |
| Difetti | OPT-10: bypass verificati (`git -C x push`, `npx jest`, `bash scripts/run-tests.sh`…) e falsi positivi (`cat deploy.yaml`). OPT-11: fail-open se manca `python`. OPT-21 | — |
| Porting | MAP-13 | — |

#### 4.5.6 `hooks/changelog.sh` (CMP-020, 74 righe)

| Aspetto | Dettaglio | Riga |
| --- | --- | --- |
| Evento | `PostToolUse`, matcher `Edit\|Write`, timeout 15 s | `hooks/hooks.json:37-48` |
| Input | `tool_name`, filtrato su `Edit`/`Write` (18-20); `tool_input.file_path` (22-24); `cwd` (26) | `hooks/changelog.sh:18-26` |
| Logica | Ciclo attivo (28-36). Percorso relativo con `os.path.relpath` (39). Esclusioni: `limet/changes`, `limet/archive`, `..`, `.git`, `node_modules`, `__pycache__`, `dist`, `build`, `.vite`, `graphify-out`, `.claude` (40-41). Tipo `created` per Write, `modified` per Edit (43). Coalesce per sottostringa (49-50). Riga `\| — \| <rel> \| <tipo> \| (auto) \| (to complete) \| (to verify) \|` (52). Inserimento in fondo alla sezione `## Registro modifiche` (54-69); se la sezione manca, exit 0 (64-65) | `hooks/changelog.sh:28-69` |
| Output | Nessun output su stdout | — |
| Exit code | Sempre 0 | `hooks/changelog.sh:74` |
| File scritti | `TASK_LIST.md` del ciclo attivo, riscritto per intero | `hooks/changelog.sh:70-71` |

Difetti:
- **Intestazione non trovata.** L'hook cerca `## Registro modifiche`, ma il template usa `## Change log` (`skills/limet-new/SKILL.md:178`): sui cicli nuovi non scrive mai (BUG-01, OPT-01).
- **Separatori Windows.** I separatori `\` rompono le esclusioni (OPT-14).
- **Coalesce e scrittura.** Il coalesce per sottostringa sbaglia, la scrittura avviene senza lock e `relpath` tra drive diversi fallisce (OPT-15).
- **Argomento troppo lungo.** Il payload passa come argomento (OPT-16).
- **Perimetro del task.** Il commento "solo file in scope" (`:4`) non ha implementazione legata al perimetro del task. `docs/HOOKS.md:94` lo descrive come se esistesse.
- **Test.** Nessun test (BUG-21).
- **Porting.** MAP-14.

#### 4.5.7 `hooks/precompact.sh` (CMP-023, 61 righe)

| Aspetto | Dettaglio | Riga |
| --- | --- | --- |
| Evento | `PreCompact` | `hooks/hooks.json:49-59` |
| Input | `cwd` | `hooks/precompact.sh:18` |
| Logica | Ciclo attivo (20-30); task aperti oppure "All tasks completed." (37-43); ultimi 10 file della sezione `## Registro modifiche` (45-50) | `hooks/precompact.sh:20-50` |
| Output | `additionalContext` con ciclo, task aperti e file toccati | `hooks/precompact.sh:52-58` |
| Exit code | Sempre 0 | `hooks/precompact.sh:61` |
| File scritti | Nessuno | — |
| Difetti | OPT-18: [DEDOTTO] Claude ignora `additionalContext` su PreCompact. OPT-01: la sezione `Registro modifiche` non esiste nel template | — |
| Porting | MAP-15 (Non replicabile, GAP-02) | — |

#### 4.5.8 `hooks/reminder.sh` (CMP-024, 47 righe)

| Aspetto | Dettaglio | Riga |
| --- | --- | --- |
| Evento | `Stop` | `hooks/hooks.json:60-70` |
| Input | Legge stdin ma **non lo analizza**: usa `os.getcwd()` | `hooks/reminder.sh:7`, `:12` |
| Logica | Ciclo attivo (13-20); task aperti (26-28); nessuno → exit 0 (30-31); con `CLAUDE_PLUGIN_ROOT` aggiunge `!bash "<root>/scripts/run-tests.sh"` (34-37); messaggio con `/limet-test` e `/limet-archive` (38) | `hooks/reminder.sh:13-38` |
| Output | `additionalContext` con `hookEventName: Stop` | `hooks/reminder.sh:39-44` |
| Exit code | Sempre 0 | `hooks/reminder.sh:47` |
| File scritti | Nessuno | — |
| Difetti | BUG-13: `additionalContext` su Stop. OPT-17: fa proseguire il turno e ignora `stop_hook_active`. Il payload `cwd` viene ignorato (`:12`) | — |
| Porting | MAP-16 (rimosso, Q-07) | — |

### 4.6 Server MCP

I server `cerebro` e `db` sono script Python. Implementano a mano JSON-RPC 2.0 su stdio, un messaggio per riga, senza SDK MCP:
- leggono `stdin` riga per riga;
- scartano il JSON non valido e le notifiche senza `id`;
- scrivono una risposta per riga e fanno flush.

Il server `graphify` è esterno (`graphify-mcp`). La configurazione di avvio è in 4.1.4.

#### 4.6.1 Protocollo comune (cerebro e db)

| Metodo | Comportamento | cerebro | db |
| --- | --- | --- | --- |
| `initialize` | Restituisce il `protocolVersion` del client, oppure `2024-11-05`; `capabilities: {tools: {}}`; `serverInfo` nome e versione `2.0.0` | `mcp/cerebro/server.py:215-221` | `mcp/db/server.py:140-146` |
| `ping` | `{}` | `mcp/cerebro/server.py:222-223` | `mcp/db/server.py:147-148` |
| `tools/list` | Lista `TOOLS` | `mcp/cerebro/server.py:224-225` | `mcp/db/server.py:149-150` |
| `tools/call` | `content` di tipo testo e `isError` | `mcp/cerebro/server.py:226-233` | `mcp/db/server.py:151-166` |
| Metodo ignoto | Errore `-32601` | `mcp/cerebro/server.py:234` | `mcp/db/server.py:167` |
| Eccezione non gestita | Errore `-32603` | `mcp/cerebro/server.py:250-252` | `mcp/db/server.py:183-185` |
| Ciclo stdio | Una riga per messaggio, JSON non valido e notifiche scartati | `mcp/cerebro/server.py:237-254` | `mcp/db/server.py:170-187` |
| stdout/stderr UTF-8 | `reconfigure(encoding="utf-8")` | `mcp/cerebro/server.py:15-20` | `mcp/db/server.py:13-18` |

[DEDOTTO] `initialize` accetta qualunque versione di protocollo proposta dal client, senza negoziarla.

#### 4.6.2 Server `cerebro` (`mcp/cerebro/server.py`, CMP-033, 258 righe)

| Aspetto | Dettaglio | Riga |
| --- | --- | --- |
| Avvio | `py mcp/cerebro/server.py` | `.mcp.json:3-6` |
| Docstring | 5 tool; "Stdlib-only". È falso: importa `config.loader`, che dipende da PyYAML (`config/loader.py:4`): BUG-23, OPT-37 | `mcp/cerebro/server.py:4-5`, `:31` |
| Import | Aggiunge `mcp/cerebro/` e la radice del plugin a `sys.path`; importa `project_config` e `shared_qdrant_ollama` | `mcp/cerebro/server.py:22-31` |
| Configurazione | Variabili d'ambiente `QDRANT_URL`, `OLLAMA_URL`, `EMBEDDING_MODEL`; poi `shared_qdrant_ollama()` (primo progetto, BUG-24); poi i default `localhost` | `mcp/cerebro/server.py:33-36` |
| HTTP | `_post` con `urllib`, timeout 60 s, nessun retry | `mcp/cerebro/server.py:42-48` |
| Embedding | `/api/embeddings` legacy, con campo `prompt` (BUG-32, OPT-09) | `mcp/cerebro/server.py:51-53` |
| Progetto di default | Nome della cartella di `os.getcwd()`, normalizzato; per un server di plugin [DEDOTTO] la cwd è la radice del plugin (BUG-33, OPT-36) | `mcp/cerebro/server.py:56-66` |

| Tool | Input obbligatori | Input opzionali | Implementazione | Output (testo) | Errori | Righe schema / dispatch |
| --- | --- | --- | --- | --- | --- | --- |
| `cerebro_search` | `query` (string) | `project` (string), `limit` (integer 1-20, default 5) | Embedding della query; `POST /collections/<c>/points/search` per ogni collection di `collections_for` (primaria più collegate); ordinamento per score; `[:limit]` (`mcp/cerebro/server.py:69-93`) | "Top N chunks (project '<p>'):" e, per ogni chunk, `[score] source (collection c)` seguito dal testo e da `---` (`:186-192`) | Ogni errore di collection diventa un risultato con score 0 e `source` "ERROR" (`:86-91`), che il taglio a `limit` può nascondere (OPT-37). `query` vuota → `ValueError` → `isError` (`:70-71`) | `:142-153` / `:184-192` |
| `cerebro_count` | — | `project` | `POST /collections/<c>/points/count` con `exact: true` (`:96-108`) | "Project '<p>': N total chunks." più una riga per collection | Errore per collection riportato nella riga (`:103-105`) | `:155-158` / `:193-194` |
| `cerebro_list` | — | `project` | `collections_for` (`:111-113`) | Elenco delle collection | — | `:160-163` / `:195-196` |
| `cerebro_ingest` | — | `project` | Subprocess `ingest_docs.py --project <p>`, timeout 600 s, nel loop stdio (`:116-125`) | stdout + stderr dello script | Timeout o eccezione restituiti come testo. Il return code non viene controllato, quindi `isError` resta `false` | `:165-168` / `:197-198` |
| `cerebro_register` | — | `project`, `path` | Subprocess `register_project.py <project> [path]`, timeout 120 s (`:128-137`) | stdout + stderr, oppure "registered" | Manca il sottocomando `add` e manca `--docs`: argparse fallisce sempre (BUG-03, OPT-03). Return code non controllato | `:170-179` / `:199-200` |

Altri difetti:
- **`limit` non limitato.** Lo schema dichiara `limit` tra 1 e 20 (`:149`), ma `_dispatch` lo passa così com'è (`:186`).
- **Ingest dall'agente.** `cerebro_ingest` contraddice la regola "re-index solo da parte dell'utente" (BUG-18).
- **Porting.** MAP-17, MAP-41 (nomi `mcp__cerebro__*`).

#### 4.6.3 Server `graphify` (esterno)

| Aspetto | Dettaglio | Riga |
| --- | --- | --- |
| Avvio | `graphify-mcp`, senza argomenti, risolto dal PATH (BUG-34) | `.mcp.json:7-10` |
| Pacchetto | `graphifyy[mcp]==0.9.32` | `pyproject.toml:11`; `docs/MCP.md:21` |
| Tool | `graphify_query(question)`, `graphify_path(a, b)`, `graphify_explain(symbol)`, `graphify_update()` come documentati. [DEDOTTO] Non sono verificabili nel repository: il codice del server non è incluso | `docs/MCP.md:23-28` |
| Dati | `graphify-out/graph.json` del progetto, generato da `graphify extract … --code-only` e `cluster-only` | `docs/MCP.md:30`; `dashboard/backend/server.py:354-362`, `:446-450` |
| Configurazione | Nessuna in LIMET2. [DEDOTTO] Il server usa la propria cwd per trovare `graphify-out/` (GAP-10) | — |
| Porting | MAP-19: nel venv del plugin, avviato da `launch.py` (decisione A11) | — |

#### 4.6.4 Server `db` (`mcp/db/server.py`, CMP-034, 191 righe)

| Aspetto | Dettaglio | Riga |
| --- | --- | --- |
| Avvio | `py mcp/db/server.py` | `.mcp.json:11-14` |
| Docstring | Segreti letti solo dalla config, mai dalle variabili d'ambiente; solo SELECT; limite di righe | `mcp/db/server.py:4-5` |
| Radice | `CLAUDE_PLUGIN_ROOT`, altrimenti due livelli sopra il file (BUG-09) | `mcp/db/server.py:21` |
| Configurazione | Legge `config/config.yaml` e `config/config.local.yaml` sotto la radice e fonde solo `projects`. Non usa `config/loader.py`. Senza PyYAML restituisce `{}`; gli errori YAML vengono ignorati | `mcp/db/server.py:43-58` |
| Selezione del DB | Progetto noto → la sua sezione `db`. Altrimenti il **primo** progetto con `db` (OPT-48); altrimenti `{}` | `mcp/db/server.py:64-71` |
| Connessione | `psycopg2.connect`, default `localhost:5432`; accetta `database` o `dbname` | `mcp/db/server.py:74-82` |

Tool `db_query` (schema a `mcp/db/server.py:113-126`):

| Aspetto | Dettaglio | Riga |
| --- | --- | --- |
| Input | `sql` obbligatorio; `project` opzionale | `mcp/db/server.py:119-123` |
| Validazione | Testo vuoto → errore (86-88); `;` interno → errore (89-90); deve iniziare con `select` (91-92); `_DDL_DML_RE`, mai raggiungibile dopo il controllo precedente (26-30, 93-94) | `mcp/db/server.py:86-94` |
| Esecuzione | `cursor.execute`; `fetchmany(ROW_LIMIT + 1)` con `ROW_LIMIT = 100`; i tipi non primitivi diventano `str` | `mcp/db/server.py:61`, `:96-107` |
| Output | Testo JSON `{"columns", "rows", "truncated"}` | `mcp/db/server.py:108`, `:157-161` |
| Errori | Tool ignoto → `-32601`; eccezione → `isError: true` con "db_query error: <messaggio>" | `mcp/db/server.py:154-155`, `:162-166` |
| Difetti | OPT-12: sola lettura affidata a controlli testuali, nessuna transazione read-only, nessuno `statement_timeout`, `WITH` rifiutato. OPT-48. BUG-14/BUG-38 (`py`). BUG-12 (percorso relativo). BUG-16 (config nella radice del plugin) | — |
| Porting | MAP-18. Funzionalità FUN-26 | — |

[DEDOTTO] Il messaggio d'errore di psycopg2 contiene host e porta del server. Questo contrasta con `docs/MCP.md:70` ("the tools never return host/user/password").

### 4.7 CEREBRO

Gli script CEREBRO stanno in `mcp/cerebro/` (CMP-026…032). I dati runtime stanno sotto `mcp/` e non sono nel checkout (`.gitignore:7-9`):
- `mcp/projects.json` (registry);
- `mcp/cache/` (manifest dell'ingest);
- `mcp/assets/` (markdown e immagini estratte);
- `mcp/.env`.

Le misure di prestazione sono in `PROPOSTE-EVOLUTIVE.md` §3 (MIS-01…MIS-13) e qui sono solo richiamate. Funzionalità: FUN-20…23. Porting: MAP-20, MAP-21, MAP-24.

#### 4.7.1 `mcp/cerebro/project_config.py` (CMP-029, 106 righe)

Modulo condiviso da tutti gli script e dal server MCP.

| Elemento | Comportamento | Riga |
| --- | --- | --- |
| Docstring | Parla di "projects.json in the repo root" e del fallback `<repo>/projects/<slug>/docs`. In realtà `REPO_ROOT` è `mcp/` | `mcp/cerebro/project_config.py:5-7`, `:15` |
| Percorsi | `REGISTRY_PATH = mcp/projects.json`, `ENV_PATH = mcp/.env`, `ASSETS_ROOT = mcp/assets` | `mcp/cerebro/project_config.py:15-18` |
| `load_env` | `python-dotenv` carica `mcp/.env` in `os.environ` (BUG-36) | `mcp/cerebro/project_config.py:26-30` |
| `sanitize_project_name` | Minuscole; caratteri non alfanumerici → `_`; slug vuoto → `ValueError` | `mcp/cerebro/project_config.py:33-37` |
| `collection_for` | `CRB_<slug>` | `mcp/cerebro/project_config.py:40-41` |
| `extra_collections_for`, `collections_for` | Collection primaria più quelle di `collections` nel registry (progetti collegati) | `mcp/cerebro/project_config.py:44-55` |
| `resolve_project` | `--project`, poi variabile `PROJECT`, altrimenti `SystemExit` | `mcp/cerebro/project_config.py:58-64` |
| `load_registry` | Legge in `utf-8-sig`. Un file vuoto viene **riscritto** a `{}`. Un JSON corrotto non è gestito | `mcp/cerebro/project_config.py:67-78` |
| `save_registry` | Scrittura diretta, non atomica, senza lock | `mcp/cerebro/project_config.py:81-85` |
| `root_for` | Campo `root` del registry | `mcp/cerebro/project_config.py:88-98` |
| `docs_paths_for` | `docs` del registry, altrimenti `mcp/projects/<slug>/docs`. Quella cartella non esiste [DEDOTTO] | `mcp/cerebro/project_config.py:101-106` |

Formato del registry, ricavato da `cmd_add`:
- `{"<slug>": {"docs": [...], "root": "...", "collections": [...]}}` (`mcp/cerebro/register_project.py:122-130`);
- il file di esempio è `{}` (`mcp/projects.example.json`, CMP-035).

Difetti: OPT-08 (dati utente nella radice del plugin, BUG-16), OPT-40. Porting: MAP-20, MAP-24.

#### 4.7.2 `mcp/cerebro/ingest_docs.py` (CMP-027, 449 righe)

Costanti e configurazione:

| Costante | Valore / fonte | Riga |
| --- | --- | --- |
| Config condivisa | `config.loader.shared_qdrant_ollama()`; qualunque eccezione dà valori vuoti | `mcp/cerebro/ingest_docs.py:33-45` |
| `QDRANT_URL` | env, poi config, poi `http://localhost:6333` | `mcp/cerebro/ingest_docs.py:48` |
| `OLLAMA_URL` | env, poi config, poi `http://localhost:11434` | `mcp/cerebro/ingest_docs.py:49` |
| `EMBEDDING_MODEL` | env, poi config, poi `nomic-embed-text` | `mcp/cerebro/ingest_docs.py:50` |
| `EMBEDDING_DIM` | env, altrimenti 768; non deriva dal modello (OPT-27) | `mcp/cerebro/ingest_docs.py:51` |
| `IMAGES_PORT` / `IMAGES_BASE_URL` | 8777 / `http://localhost:<port>` | `mcp/cerebro/ingest_docs.py:52-53` |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` / `MAX_WORDS_PER_CHUNK` | 100 / 20 / 150 parole | `mcp/cerebro/ingest_docs.py:54-56` |
| `RETRY_ATTEMPTS` / `RETRY_DELAY` | 3 / 2 s | `mcp/cerebro/ingest_docs.py:57-58` |
| `CACHE_DIR` | `mcp/cache` | `mcp/cerebro/ingest_docs.py:59` |
| Client | `QdrantClient(url=QDRANT_URL)`, creato all'import | `mcp/cerebro/ingest_docs.py:61` |
| Formati | Testo `.md`, `.txt`; con immagini `.pdf`, `.epub`; markitdown `.docx`, `.xlsx`, `.pptx`, `.html`, `.htm` | `mcp/cerebro/ingest_docs.py:67-70` |

Pipeline:

| Passo | Comportamento | Riga | Difetti |
| --- | --- | --- | --- |
| 1. Argomenti | `paths` (override del registry), `--project`, `--force`, `--prune`. Non esiste `--prune-root` | `mcp/cerebro/ingest_docs.py:410-419` | BUG-04, OPT-04 |
| 2. Progetto | `resolve_project`, collection e slug | `mcp/cerebro/ingest_docs.py:421-424` | — |
| 3. Server immagini | `ensure_image_server()`: se la porta è libera avvia `serve_images.py` in modalità detached, a ogni esecuzione | `mcp/cerebro/ingest_docs.py:384-406`, `:426` | OPT-30 |
| 4. Manifest | Carica `mcp/cache/<collection>.json`. Se la collection manca o è vuota, la cache viene ignorata | `mcp/cerebro/ingest_docs.py:113-134`, `:428-438` | OPT-27 |
| 5. Percorsi | `args.paths` oppure `docs_paths_for`; `source_root` dal `root` del registry | `mcp/cerebro/ingest_docs.py:439-443` | — |
| 6. Scansione | Per ogni percorso: se non esiste, un messaggio e si passa oltre. `setup_collection` (COSINE, `EMBEDDING_DIM`). Un file singolo oppure `rglob("*")` filtrato per estensione | `mcp/cerebro/ingest_docs.py:313-332`, `:101-110` | OPT-24 (nessuna esclusione) |
| 7. Salto incrementale | Salta se mtime e dimensione coincidono con il manifest e manca `--force` | `mcp/cerebro/ingest_docs.py:334-353` | OPT-54 |
| 8. Filtri | Salta `.obsidian/` e `_templates` | `mcp/cerebro/ingest_docs.py:255-261` | — |
| 9. Conversione | `.pdf` e `.epub` con `doc_to_markdown`; il resto con markitdown oppure in lettura UTF-8 stretta | `mcp/cerebro/ingest_docs.py:75-98` | OPT-29 |
| 10. Archivio | `mcp/assets/<slug>/<source>/document.md` e `images/` | `mcp/cerebro/ingest_docs.py:263-273` | — |
| 11. Titolo | Prima riga `# `, altrimenti il nome del file | `mcp/cerebro/ingest_docs.py:275-278` | OPT-29 (BOM) |
| 12. Chunking | Paragrafi separati da righe vuote, fino a 100 parole, overlap di circa 20 parole; un paragrafo di sole immagini resta attaccato al testo; spezzatura dura a 150 parole | `mcp/cerebro/ingest_docs.py:168-207` | OPT-26 |
| 13. Embedding | **Una sola** chiamata `POST /api/embed` con tutti i chunk del file, timeout 120 s, 3 tentativi | `mcp/cerebro/ingest_docs.py:210-227`, `:284` | BUG-39, OPT-25, OPT-52 |
| 14. Punti | id = md5 di `<path assoluto>::<i>` modulo 2^63. Payload: `text`, `source`, `title`, `chunk_index`, `total_chunks`, `image_paths`, `image_urls` | `mcp/cerebro/ingest_docs.py:230-232`, `:286-307` | OPT-28, OPT-57 |
| 15. Upsert | **Un solo** `qdrant.upsert` per file | `mcp/cerebro/ingest_docs.py:309-310` | BUG-40, OPT-53 |
| 16. Manifest ed errori | Aggiorna il manifest solo se l'ingest riesce. L'eccezione viene stampata e **ignorata**: exit 0 | `mcp/cerebro/ingest_docs.py:355-363` | BUG-39 (file persi in silenzio) |
| 17. Prune | Solo con `--prune`: elimina i punti per `source` dei file presenti nel manifest ma non più trovati sotto lo `scan_root` | `mcp/cerebro/ingest_docs.py:368-378`, `:137-143` | OPT-23 |
| 18. Conteggio e salvataggio | `count` della collection; manifest salvato in `finally` | `mcp/cerebro/ingest_docs.py:380-381`, `:444-449` | — |

Altri difetti:
- **Chunk orfani.** Un file accorciato lascia chunk orfani (OPT-22).
- **Codice morto.** `prune_root` non viene mai chiamata (`mcp/cerebro/ingest_docs.py:146-165`; BUG-04).
- **Docstring.** Indica il percorso errato `scripts/ingest_docs.py` (`mcp/cerebro/ingest_docs.py:5`).
- **Modello.** `nomic-embed-text` senza prefissi di task (`mcp/cerebro/ingest_docs.py:50`; nessuna occorrenza di `search_document`/`search_query` in `mcp/cerebro/`). In LIMET2-Copilot il default diventa `embeddinggemma` con i prompt per modello; nomic resta selezionabile (A18, OPT-56, `PROPOSTE-EVOLUTIVE.md` §3.8).

#### 4.7.3 `mcp/cerebro/query_qdrant.py` (CMP-030, 195 righe)

| Aspetto | Dettaglio | Riga |
| --- | --- | --- |
| Uso | Docstring con il percorso errato `scripts/query_qdrant.py` | `mcp/cerebro/query_qdrant.py:4-8` |
| Configurazione | **Solo** variabili d'ambiente e `mcp/.env`, poi `localhost`; ignora `config/*.yaml` (OPT-35) | `mcp/cerebro/query_qdrant.py:19`, `:29-31` |
| Embedding | `/api/embeddings` legacy con campo `prompt`, timeout 30 s (BUG-32, OPT-09) | `mcp/cerebro/query_qdrant.py:34-41` |
| HTTP Qdrant | `requests.post`, timeout 30 s | `mcp/cerebro/query_qdrant.py:44-48` |

| Comando | Opzioni (default) | Comportamento | Riga |
| --- | --- | --- | --- |
| `--project` (globale) | env `PROJECT` | `resolve_project` e `collections_for` | `mcp/cerebro/query_qdrant.py:153`, `:173-175` |
| `search "<query>"` | `--limit` (5), `--source` (filtro esatto) | Ricerca su ogni collection, unione e ordinamento | `mcp/cerebro/query_qdrant.py:51-80`, `:156-159` |
| `scroll` | `--source`, `--limit` (10), `--offset` (0) | Stampa i punti con testo e immagini | `mcp/cerebro/query_qdrant.py:83-106`, `:161-164` |
| `count` | — | Conteggio esatto per collection e totale | `mcp/cerebro/query_qdrant.py:109-121`, `:166` |
| `sources [PATTERN]` | Filtro per sottostringa | Scroll paginato a 1000 con `include: ["source"]`; chunk contati per source | `mcp/cerebro/query_qdrant.py:124-148`, `:168-169` |
| Errori | — | Collection non disponibile → messaggio su stderr e si continua; HTTP o eccezione → exit 1 | `mcp/cerebro/query_qdrant.py:186-191` |

La CLI è il fallback indicato nelle istruzioni (`CLAUDE.md:31`) e nel blocco generato da `mcp/cerebro/register_project.py:43`. Porting: MAP-20.

#### 4.7.4 `mcp/cerebro/register_project.py` (CMP-031, 233 righe)

| Comando | Argomenti | Comportamento | Riga |
| --- | --- | --- | --- |
| `add <name>` | `--docs` (obbligatorio, 1 o più), `--root`, `--replace-docs`, `--collections` | Fonde `docs` a quelli esistenti (deduplicando per stringa esatta) oppure li sostituisce; conserva `root` e `collections`; salva | `mcp/cerebro/register_project.py:101-138`, `:202-210` |
| `remove <name>` | — | Toglie la voce dal registry; slug assente → exit 1; "Qdrant collection untouched" | `mcp/cerebro/register_project.py:141-149`, `:212-214` |
| `list` | — | Slug, collection, root, docs e collection extra | `mcp/cerebro/register_project.py:152-164`, `:216-217` |
| `instructions <name>` | `--tool claude\|copilot\|both` (default `both`), `--root`, `--graphify` | Richiede una root esistente; scrive o aggiorna il blocco in `<root>/CLAUDE.md` e/o `<root>/.github/copilot-instructions.md` | `mcp/cerebro/register_project.py:167-195`, `:219-226` |

Blocchi scritti nei progetti target:

| Blocco | Marker | Contenuto | Riga |
| --- | --- | --- | --- |
| CEREBRO | `<!-- CEREBRO:START -->` / `<!-- CEREBRO:END -->` | Collection; URL `localhost:6333` e modello `nomic-embed-text` fissi nel testo; comando `python "<percorso assoluto di query_qdrant.py>" --project <slug> search …`; tre regole | `mcp/cerebro/register_project.py:27-28`, `:32-50`, `:68-76` |
| GRAPHIFY | `<!-- GRAPHIFY:START -->` / `<!-- GRAPHIFY:END -->`, definiti ma non usati per la sostituzione | Comandi **CLI** `graphify query/path/explain` e `graphify update .` | `mcp/cerebro/register_project.py:29-30`, `:52-65`, `:79-81` |
| Upsert | — | Sostituisce il testo tra i marker passati, altrimenti lo aggiunge in coda, altrimenti crea il file | `mcp/cerebro/register_project.py:84-98` |

Difetti:
- **BUG-37.** Percorso assoluto della CLI e comandi graphify CLI nei progetti target (`:43`, `:59-64`).
- **OPT-33.** Il blocco GRAPHIFY viene concatenato al blocco CEREBRO e sostituito usando solo i marker CEREBRO (`:186-191`).
- **OPT-34.** Percorsi relativi e deduplicazione per stringa esatta; nessuna verifica che i percorsi `--docs` esistano.
- **Interfaccia verso il server MCP.** `cerebro_register` non rispetta questa interfaccia (BUG-03).
- **Porting.** MAP-24, MAP-43.

#### 4.7.5 `mcp/cerebro/doc_to_markdown.py` (CMP-026, 187 righe)

| Formato | Librerie | Comportamento | Riga |
| --- | --- | --- | --- |
| PDF | `pypdfium2`, `ThreadPoolExecutor` | Testo pagina per pagina. Una pagina con meno di 3 parole viene renderizzata come PNG (`![Figure](images/fig_NNNN.png)`). Le pagine sono elaborate in parallelo sullo stesso documento | `mcp/cerebro/doc_to_markdown.py:75-111` |
| EPUB | `ebooklib`, `bs4`, `markdownify` | Capitoli in ordine di spine; le immagini `img`/`image` vengono estratte e i link riscritti | `mcp/cerebro/doc_to_markdown.py:118-178` |
| Comune | — | Nomi `fig_NNNN` da un contatore globale (`:36-47`); scrittura dei byte (`:50-56`); `extract_image_names` con regex `images/…` (`:22`, `:185-187`) | — |

Difetti:
- **Docstring.** Descrive pdfplumber con immagini interlacciate, mentre il codice usa pypdfium2 ed estrae solo testo (`:10-12`; OPT-32).
- **Codice morto.** `_render_region` non viene mai chiamata (`:59-68`).
- **Concorrenza.** PDFium in thread e contatore globale senza lock (OPT-31).
- **Chunking.** Interazione con il chunking (OPT-26).

Gli altri formati passano da markitdown (`mcp/cerebro/ingest_docs.py:79-83`).

#### 4.7.6 `mcp/cerebro/serve_images.py` e `mcp/cerebro/limet_rag.py`

| File | Comportamento | Riga | Difetti / porting |
| --- | --- | --- | --- |
| `serve_images.py` (CMP-032, 37 righe) | `ThreadingHTTPServer` su `127.0.0.1:<IMAGES_PORT>` (8777) con radice `mcp/assets`; avviato da `mcp/cerebro/ingest_docs.py:384-406` | `mcp/cerebro/serve_images.py:19-33` | BUG-27: la docstring indica `.venv\Scripts\python scripts\serve_images.py` (`mcp/cerebro/serve_images.py:9`). Stampa `localhost` mentre fa bind su `127.0.0.1` (`:20`, `:27`) |
| `limet_rag.py` (CMP-028, 54 righe) | Hook UserPromptSubmit con RAG automatico: cerca 3 chunk e restituisce `additionalContext` | `mcp/cerebro/limet_rag.py:2-7`, `:20-50` | BUG-02: importa il modulo `limet_mcp`, che non esiste (`:17`), e non è registrato in `hooks/hooks.json`. Codice morto (OPT-02). MAP-21 (Non replicabile) |

### 4.8 Script e configurazione

#### 4.8.1 `scripts/run-tests.sh` (CMP-036, 57 righe)

| Aspetto | Dettaglio | Riga |
| --- | --- | --- |
| Invocazione | `!bash "${CLAUDE_PLUGIN_ROOT}/scripts/run-tests.sh" [comando]`, eseguito dall'utente | `skills/limet-test/SKILL.md:19`; `hooks/reminder.sh:34-37` |
| Progetto | `PROJ=$(pwd)` | `scripts/run-tests.sh:9` |
| Comando | Gli argomenti, altrimenti `python -m pytest` | `scripts/run-tests.sh:12-16` |
| Ciclo attivo | `ls -dt limet/changes/*/` (mtime della **cartella**), altrimenti `limet` (OPT-13) | `scripts/run-tests.sh:19-22` |
| Log | `limet/.test-logs/` (in `.gitignore:30`); file temporaneo con timestamp | `scripts/run-tests.sh:25-28` |
| Esecuzione | `eval "$CMD" > "$TMP" 2>&1` | `scripts/run-tests.sh:30-31` |
| Esito OK | Aggiunge a `TEST_EXECUTION.md` "## Test outcome" con data, comando e esito; cancella il log | `scripts/run-tests.sh:33-41` |
| Esito FAIL | Conserva il log come `raw.log`; aggiunge esito, percorso del log e le ultime 60 righe | `scripts/run-tests.sh:42-55` |
| Uscita | `exit 0` **sempre**: il codice di ritorno dei test va perso (OPT-13) | `scripts/run-tests.sh:57` |

Porting: MAP-22, MAP-35. FUN-06.

#### 4.8.2 File di configurazione

| File | Contenuto | Riga | Versionato |
| --- | --- | --- | --- |
| `config/config.yaml` (CMP-037) | `language: it`; esempio commentato di `projects.<slug>` | `config/config.yaml:5`, `:7-12` | Sì |
| `config/config.local.example.yaml` (CMP-038) | `language`; `projects.my-app` con `qdrant.url`, `ollama.url`/`model`, `db.host`/`port`/`database`/`user`/`password` (`CAMBIAMI`) | `config/config.local.example.yaml:3`, `:5-17` | Sì (esempio) |
| `config/config.local.yaml` | Segreti per progetto, scritti dalla dashboard | `dashboard/backend/server.py:68-75` | No (`.gitignore:2`) |
| `mcp/.env` | Variabili d'ambiente per CEREBRO | `mcp/cerebro/project_config.py:17`, `:26-30` | No (`.gitignore:4`, `*.env`) |

#### 4.8.3 `config/loader.py` (CMP-039, 58 righe)

| Funzione | Comportamento | Riga |
| --- | --- | --- |
| Percorsi | `config/config.yaml` e `config/config.local.yaml` relativi al file, cioè nella radice del plugin (BUG-16) | `config/loader.py:6-8` |
| `_DEFAULTS` | `qdrant.url`, `ollama.url` e `model`, `db.host`/`port`/`database`/`user` | `config/loader.py:10-14` |
| `deep_merge` | Fusione ricorsiva dei dict | `config/loader.py:17-24` |
| `_load_yaml` | `yaml.safe_load`; **qualunque** eccezione → `{}` (BUG-25, OPT-39) | `config/loader.py:27-34` |
| `load_config` | Default, poi `config.yaml`, poi `config.local.yaml` | `config/loader.py:37-38` |
| `project_config(slug)` | Sezione `projects.<slug>` fusa ai default | `config/loader.py:41-43` |
| `shared_qdrant_ollama` | Qdrant e Ollama del **primo** progetto configurato (BUG-24, OPT-39) | `config/loader.py:46-52` |
| `analyze_requested(slug)` | Flag `projects.<slug>.analyze` | `config/loader.py:55-58` |

| Chiave | Default | Riga del default | Chi la legge |
| --- | --- | --- | --- |
| `language` | `it` | `config/config.yaml:5` | Backend `_guide_lang` (`dashboard/backend/server.py:500-503`) e `/api/language` (`:172-182`). Agenti e skill la leggono da un percorso relativo alla cwd del progetto [DEDOTTO: file non trovato] (`agents/limet-writer.md:27`) |
| `projects.<slug>.qdrant.url` | `http://localhost:6333` | `config/loader.py:11` | `mcp/cerebro/ingest_docs.py:39-48` e `mcp/cerebro/server.py:31-36` tramite `shared_qdrant_ollama` (primo progetto). **Non** la leggono `mcp/cerebro/query_qdrant.py:29`, `dashboard/run.py:109`, `/api/status` (`dashboard/backend/server.py:235-236`) |
| `projects.<slug>.ollama.url` / `model` | `http://localhost:11434` / `nomic-embed-text` | `config/loader.py:12` | Come sopra; `dashboard/run.py:128`, `:135` usano valori fissi |
| `projects.<slug>.db.host` / `port` / `database` / `user` | `localhost` / 5432 / — / — | `config/loader.py:13` | `mcp/db/server.py:64-82` (loader proprio); backend `_db_conn_from` (`dashboard/backend/server.py:90-100`) |
| `projects.<slug>.db.password` | — | `config/config.local.example.yaml:17` | Come sopra; mascherata in GET (`dashboard/backend/server.py:78-87`) |
| `projects.<slug>.analyze` | assente = `false` | `config/loader.py:55-58` | Dashboard (`dashboard/backend/server.py:185-204`); skill `limet-analyze` da percorso relativo |

Precedenza effettiva per CEREBRO:
1. variabili d'ambiente di processo;
2. `mcp/.env`, che non sovrascrive l'ambiente già presente [DEDOTTO: default di `load_dotenv`];
3. `config.local.yaml`;
4. `config.yaml`;
5. `_DEFAULTS`.

Le variabili generiche `QDRANT_URL`/`OLLAMA_URL` prevalgono quindi sulla configurazione per progetto (BUG-36). Il server `db` ignora l'ambiente per scelta (`mcp/db/server.py:4-5`).

Esistono **tre** loader YAML diversi:
- `config/loader.py`;
- `dashboard/backend/server.py:38-65`;
- `mcp/db/server.py:43-58`.

OPT-38 riguarda i default `localhost` (penalità IPv6, MIS-02). Porting: MAP-23.

### 4.9 Dashboard

La dashboard ha un backend FastAPI (CMP-040), un bootstrap (CMP-041) e un frontend React 18 + Vite 5 (CMP-042…059). Le funzionalità sono DSH-01…11 di `ANALISI-FUNZIONALE.md` §5.1. Porting: MAP-25, MAP-26, MAP-27.

#### 4.9.1 Backend `dashboard/backend/server.py` (CMP-040, 545 righe)

Impianto:

| Aspetto | Dettaglio | Riga |
| --- | --- | --- |
| Import | `mcp/cerebro` e `mcp/db` aggiunti a `sys.path` | `dashboard/backend/server.py:10-14` |
| App | FastAPI | `dashboard/backend/server.py:20` |
| CORS | `allow_origins=["*"]` (BUG-15, OPT-07; docstring "CORS aperto" a `:5`) | `dashboard/backend/server.py:21-26` |
| Radice | `CLAUDE_PLUGIN_ROOT`, altrimenti la radice del repository (BUG-09) | `dashboard/backend/server.py:28` |
| Configurazione | Loader proprio: `_deep_merge`, `_load_yaml`, `_load_config`, che duplicano `config/loader.py` | `dashboard/backend/server.py:31-65` |
| Salvataggio | `_save_local_config`: legge, fonde e riscrive `config.local.yaml` senza scrittura atomica (OPT-42) | `dashboard/backend/server.py:68-75` |
| Maschera | `_mask`: le chiavi di `_SECRET_KEYS` diventano `****`, anche nei dict annidati | `dashboard/backend/server.py:35`, `:78-87` |
| Progetto di default | `_DEFAULT_PROJECT`, con valori fissi | `dashboard/backend/server.py:103-107` |
| Avvio diretto | `uvicorn` su `127.0.0.1:8787` | `dashboard/backend/server.py:542-545` |

API:

| Metodo | Percorso | Righe | Funzione | Effetti / file / comandi | Difetti | DSH |
| --- | --- | --- | --- | --- | --- | --- |
| GET | `/api/info` | `dashboard/backend/server.py:127-129` | `info` | Nome, versione `2.0.0`, stato | Versione scritta nel codice | DSH-10 |
| GET | `/api/config?project=` | `dashboard/backend/server.py:139-144` | `get_config` | Config globale o del progetto, mascherata | — | DSH-05 |
| POST | `/api/config` | `dashboard/backend/server.py:132-136`, `:147-153` | `save_config` | `_save_project_config` scrive `qdrant`, `ollama`, `db` in `config.local.yaml` (`:116-124`); senza progetto → 400 | OPT-41: la password `****` ricevuta dal GET può essere salvata così com'è. OPT-42 | DSH-05 |
| POST | `/api/config/test` | `dashboard/backend/server.py:156-169` | `test_db` | Apre e chiude una connessione `psycopg2` (`_db_conn_from`, `:90-100`) | Il messaggio d'errore viene restituito per intero | DSH-05 |
| POST | `/api/language` | `dashboard/backend/server.py:172-182` | `set_language` | Accetta solo `it`/`en`; scrive `language` in `config.local.yaml` | — | DSH-07 |
| POST | `/api/analyze` | `dashboard/backend/server.py:185-195` | `request_analyze` | Scrive `projects.<project>.analyze: true` con la chiave **non** normalizzata | La skill legge un percorso relativo, quindi il flag non viene trovato [DEDOTTO] | DSH-06 |
| GET | `/api/analyze?project=` | `dashboard/backend/server.py:198-204` | `analyze_status` | Legge il flag | — | DSH-06 |
| GET | `/api/status` | `dashboard/backend/server.py:231-248` | `status` | Due probe in parallelo (`/collections`, `/api/tags`) con `_reachable`, timeout 2 s e `localhost` → `127.0.0.1` (`:216-228`); elenco dei progetti dal registry (`:207-213`) | BUG-06, BUG-28, OPT-06: URL di `_DEFAULT_PROJECT`, non la configurazione (`:235-236`) | DSH-01 |
| GET | `/api/projects` | `dashboard/backend/server.py:251-260` | `projects` | `slug`, `docs`, `root`, `collections` dal registry | — | DSH-03 |
| POST | `/api/link` | `dashboard/backend/server.py:263-286` | `link` | Aggiunge in modo bidirezionale la collection dell'altro progetto a `collections` e salva il registry | `setdefault` crea voci senza `docs` per slug inesistenti (`:279`); nessun controllo che la collection esista | DSH-03 |
| POST | `/api/unlink` | `dashboard/backend/server.py:289-306` | `unlink` | Rimuove il link nei due sensi | — | DSH-03 |
| POST | `/api/reindex` | `dashboard/backend/server.py:309-373` | `reindex` | `ingest_docs.py` con `--project` oppure `path`, più `--force` / `--prune` per `mode` (`:325-336`), timeout 600 s (`:338`). Poi `graphify` dal PATH (`:344`): `update .` se esiste `graph.json`, altrimenti `extract . --code-only` e `cluster-only .`, con cwd = root, 600 s ciascuno (`:354-367`) | BUG-05, OPT-05: senza progetto e senza path parte un ingest senza `--project` → `SystemExit`. BUG-29, OPT-43: sincrono. BUG-34. Return code ignorato | DSH-04 |
| POST | `/api/init` | `dashboard/backend/server.py:376-466` | `init` | Ricava root e docs da `path` (`:411-418`). Con `workspace`, aggiunge i `docs/` dei moduli (`:382-400`, `:429-431`). Aggiunge `limet/changes` e `limet/archive` se esistono (`:435-438`). Poi: `register_project.py add … --docs … --root` (120 s, `:441-443`); `graphify extract <root> --code-only` e `cluster-only` (600 s ciascuno, `:446-453`); `ingest_docs.py --project` (600 s, `:456-458`) | BUG-29, OPT-43: fino a circa 32 minuti in una richiesta. `_run` non gestisce `TimeoutExpired` (`:420-422`). Nessuna verifica che `path` esista. Nessun blocco istruzioni nel progetto | DSH-02 |
| GET | `/api/browse?path=` | `dashboard/backend/server.py:469-485` | `browse` | Sottocartelle di qualunque percorso, di default la home (`:474`) | OPT-07: nessuna restrizione; con CORS `*` è leggibile da qualunque sito | DSH-09 |
| GET | `/assets/*` | `dashboard/backend/server.py:488-496` | `StaticFiles` | `dashboard/frontend/dist/assets`, montato solo se esiste | — | — |
| GET | `/docs/setup`, `/docs/project-init`, `/docs/workflow` `?lang=` | `dashboard/backend/server.py:500-521` | `serve_*_doc` | `guides/<lang>/*.html`; la lingua viene dal parametro, altrimenti da `language` della config | — | DSH-08 |
| GET | `/` e `/{path}` | `dashboard/backend/server.py:524-539` | `serve_root`, `serve_spa` | `index.html` con `no-cache`; `api/*` sconosciute → 404; senza build → 503 | — | — |

#### 4.9.2 Bootstrap `dashboard/run.py` (CMP-041, 162 righe)

| Passo | Comportamento | Riga | Difetti |
| --- | --- | --- | --- |
| Uso | `python dashboard/run.py` | `dashboard/run.py:7` | BUG-14 (`py` nelle altre guide) |
| `_ensure_deps` | Se manca uno tra uvicorn, fastapi, qdrant_client, requests, urllib3, esegue `pip install -e .` con l'interprete corrente; in caso di errore, exit 1. Non controlla `yaml`, `psycopg2`, `dotenv` | `dashboard/run.py:85-104` | BUG-35: lista parziale e installazione nel Python di sistema |
| `_ensure_qdrant` | Probe su `http://localhost:6333/collections`. Altrimenti `docker start qdrant`, poi `docker run -d --name qdrant -p 6333:6333 qdrant/qdrant`, senza volume, aspettando fino a 30 s per ogni comando | `dashboard/run.py:107-123` | BUG-35: riusa qualunque container chiamato `qdrant`. OPT-45. URL fisso (OPT-06) |
| `_ensure_ollama` | Probe su `:11434`; `ollama list`; se manca `nomic-embed-text`, `ollama pull` | `dashboard/run.py:126-138` | URL e modello fissi; in LIMET2-Copilot il modello si sceglie da CFG-02 (A18) |
| Porta | Se 8787 è occupata, `_kill_port` con PowerShell o `lsof` e `kill`, poi attende fino a 10 s | `dashboard/run.py:45-73`, `:145-151` | OPT-44: termina qualunque processo sulla porta |
| Frontend | `build_frontend`: `npm install` e `npm run build` solo se manca `dist/index.html` | `dashboard/run.py:31-37`, `:153` | OPT-46: `npm` senza shell su Windows. [DEDOTTO] Un `dist` vecchio non viene mai ricostruito |
| Server | Apre il browser in un thread; `uvicorn.run("dashboard.backend.server:app", 127.0.0.1:8787)` | `dashboard/run.py:156-158` | — |

Porting: MAP-27 (niente Docker, Qdrant nativo; decisione A12). FUN-27…34 e DSH-11.

#### 4.9.3 Frontend `dashboard/frontend/` (CMP-042…059)

| Elemento | Dettaglio | Riga |
| --- | --- | --- |
| Build | `dev`, `build` (`tsc && vite build`) e `preview`; React 18.3; Vite ^5.4.2 | `dashboard/frontend/package.json:6-10`, `:12-13`, `:20` |
| Vite | Dev server su 5173; proxy **solo** per `/api` verso 8787 (OPT-47: `/docs` dà 404 in dev) | `dashboard/frontend/vite.config.ts:7-10` |
| TypeScript | `strict: true` | `dashboard/frontend/tsconfig.json:14` |
| HTML | `lang="it"`, fisso | `dashboard/frontend/index.html:2` |
| Bootstrap | `main.tsx` importa `theme.css` | `dashboard/frontend/src/main.tsx:4` |
| Shell `App.tsx` | NAV con 6 pagine (`:12-19`); lingua da `localStorage` `limet-lang` (`:25-39`); il toggle invia `POST /api/language` (`:41-45`); link alle guide `/docs/*?lang=` (`:72-83`); badge `v2.0.0` (`:86`); pagine (`:105-110`) | `dashboard/frontend/src/App.tsx:12-110` |
| Client HTTP | `req` con `fetch`; `get`, `post` JSON; errore con il testo della risposta | `dashboard/frontend/src/api.ts:1-17` |
| i18n | Dizionari `it` (`:4`) ed `en` (`:90`); `analyzeHint` dice "In Claude Code…" (`:85`, `:164`) | `dashboard/frontend/src/i18n.ts:4-171` |
| Tema | Google Fonts esterno (`:1`); palette in variabili CSS (`:3-13`) | `dashboard/frontend/src/theme.css:1-13` |
| `Icon.tsx` (CMP-052) | Icone SVG inline | `dashboard/frontend/src/components/Icon.tsx:1-82` |
| `PathInput.tsx` (CMP-053) | Browser di cartelle su `GET /api/browse` (`:31`); stringhe italiane fisse (`:48`, `:57`, `:70`, `:83`, `:92`) | `dashboard/frontend/src/components/PathInput.tsx:31-92` |

| Pagina (CMP) | Chiamate API (riga) | Comportamento | DSH |
| --- | --- | --- | --- |
| Status (CMP-059) | `GET /api/status` (`dashboard/frontend/src/pages/StatusPage.tsx:17`) | Badge per Qdrant e Ollama; elenco dei progetti | DSH-01 |
| Init (CMP-055) | `GET /api/projects` (`dashboard/frontend/src/pages/InitPage.tsx:22`); `POST /api/init` (`:39`) | La selezione propone `docs[0]` o `root` come percorso (`:31`); checkbox workspace | DSH-02 |
| Projects (CMP-056) | `GET /api/projects` (`dashboard/frontend/src/pages/ProjectsPage.tsx:20`); `POST /api/link` (`:35`); `POST /api/unlink` (`:51`) | Tabella dei progetti e link a coppie | DSH-03 |
| Reindex (CMP-057) | `GET /api/projects` (`dashboard/frontend/src/pages/ReindexPage.tsx:21`); `POST /api/reindex` (`:38`) | Progetto facoltativo: l'etichetta "Progetto (vuoto = tutti)" (`t.projectAll`, `:51`; `dashboard/frontend/src/i18n.ts:56`) promette un re-index di tutti i progetti che il backend non fa; bottoni `incremental`, `force`, `clean` (`:84-86`) | DSH-04 (BUG-05) |
| Setup (CMP-058) | `GET /api/projects` (`dashboard/frontend/src/pages/SetupPage.tsx:26`); `GET /api/config` (`:38`); `POST /api/config` (`:54`); `POST /api/config/test` (`:65`) | Form Qdrant, Ollama e DB; salva l'intera config, password mascherata inclusa (OPT-41) | DSH-05 |
| Analyze (CMP-054) | `GET /api/projects` (`dashboard/frontend/src/pages/AnalyzePage.tsx:19`); `GET /api/analyze` (`:29`); `POST /api/analyze` (`:38`) | Imposta il flag e mostra l'indicazione di lanciare `/limet-analyze` (`:65`) | DSH-06 |

Altri difetti:
- **Lingua.** La lingua della UI viene da `localStorage` e quella della config viene solo scritta, quindi le due possono divergere (`dashboard/frontend/src/App.tsx:25-45`).
- **Testi.** I testi "Claude Code" vanno adattati (MAP-26).
- **Lockfile.** `package-lock.json` è CMP-044, escluso dall'analisi.

### 4.10 Documentazione

Tutta la documentazione è in inglese, tranne le guide `guides/it/`. L'indice `docs-limet/analisi/README.md:27` dichiara "Language: English".

Errori trasversali:
- **Conteggio delle skill.** Ovunque si parla di "6 skill", ma le skill sono 7: manca `cerebro`.
- **Claude Code.** I testi presentano il plugin come "per Claude Code".
- **Interprete.** Si alternano `python` e `py` (BUG-14).

Porting: MAP-28 (guide HTML), MAP-29 (`docs/*.md`), MAP-30 (manuali `limet/`). I comandi di installazione Claude citati qui descrivono l'AS-IS e non valgono per il TO-BE.

| CMP | File | Contenuto | Pubblico | Coerenza con il codice (errori noti) |
| --- | --- | --- | --- | --- |
| CMP-061 | `README.md` (43) | Presentazione "for **Claude Code**" (`:5`); installazione con `pip install -e .` e `claude plugin …` (`:17-22`); tabella dei comandi `/limet-*` senza `cerebro` (`:26-33`); guide citate con il solo nome del file (`:42-43`) | Utente | BUG-08: l'installazione differisce da `INSTALL.md:12-15`, e i "Commands" contraddicono `CLAUDE.md:3` ("no slash commands"). `validate` non stretto (`README.md:21`, BUG-11) |
| CMP-062 | `INSTALL.md` (43) | Requisito Claude CLI (`:7`); installazione dal marketplace git (`:12-15`); 6 skill (`:25-30`); dashboard `python dashboard/run.py` (`:32`); disinstallazione (`:40-43`) | Utente | BUG-08. Manca `cerebro` |
| CMP-070 | `docs-limet/analisi/README.md` (31) | Indice dei documenti (`:9-18`); "native… slash commands" (`:5`); "6 skills" (`:12`) | Sviluppatore | BUG-07 |
| CMP-063 | `docs/ARCHITECTURE.md` (80) | Struttura (`:20-35`); flusso (`:58-67`); principi (`:74-79`) | Sviluppatore | BUG-07, BUG-19: writer e gate descritti come usati (`:58`, `:67`). L'albero indica 4 hook (`:25`) contro i 6 di `hooks/hooks.json`. "6 skills, 6 hooks" (`:77`). Riferimenti a §1.5 inesistente (`:64`, `:76`). "Claude-only" (`:79`) |
| CMP-065 | `docs/HOOKS.md` (119) | Tabella degli hook (`:7-14`); esempio di `hooks.json` senza timeout (`:20-69`); comportamento per hook | Sviluppatore | Esempi di intent in inglese, mentre le regex sono solo italiane (`:80`; OPT-20). Changelog: "solo file in scope" e `limet/TASK_LIST.md` con formato `<timestamp> <file> — <tool>` (`:94-95`), diverso dal codice (`hooks/changelog.sh:52`). "try/catch" (`docs/HOOKS.md:113`): sono script bash. §1.3/§1.5 (`docs/HOOKS.md:119`) |
| CMP-066 | `docs/MCP.md` (90) | Tool cerebro (`:9-15`); batch embedding (`:17`); graphify fissato e i suoi tool (`:21-28`); db con `projects.my-app` (`:38-55`), corretto; regole di sicurezza (`:65-70`); `.mcp.json` (`:74-82`) | Sviluppatore | L'embedding "batch" vale solo per l'ingest, non per la ricerca (BUG-32). "Never return host" (`:70`): gli errori psycopg2 includono l'host [DEDOTTO] |
| CMP-067 | `docs/MIGRATION.md` (41) | Migrazione da LIMET 1 | Sviluppatore | Dice di rimuovere i blocchi CEREBRO/GRAPHIFY (`docs/MIGRATION.md:19`), che però `mcp/cerebro/register_project.py:167-195` scrive ancora (BUG-37). Suggerisce `cerebro_ingest` all'agente (`docs/MIGRATION.md:21`; BUG-18). §1.1–1.5 (`docs/MIGRATION.md:27`) |
| CMP-068 | `docs/OPTIMIZATIONS.md` (70) | Differenze tra 1.0 e 2.0 | Sviluppatore | "EN later" (`:13`), mentre le guide `en` esistono. "Cerebro e Graphify dentro `mcp/` + docker-compose" (`:38`): né Graphify né `docker-compose.yml` sono nel repository |
| CMP-069 | `docs/PLUGIN.md` (71) | Struttura del plugin (`:7-40`); manifest di esempio diverso dal reale (`:44-51`); distribuzione (`:57-61`); `validate --strict` (`:67`) | Sviluppatore | "No Docker" (`:39`), contro `dashboard/run.py:112-114`. BUG-22: "tutti i percorsi interni usano `${CLAUDE_PLUGIN_ROOT}`" (`docs/PLUGIN.md:71`) è falso (`.mcp.json:4-5`) |
| CMP-071 | `docs/SETUP.md` (179) | Componenti (`:11-18`); requisiti (`:26-29`); installazione (`:39-57`); MCP facoltativi (`:73`); variabili d'ambiente (`:91-96`); db (`:103-119`); graphify (`:123`); Git Bash (`:129-135`); troubleshooting (`:172-179`) | Utente e amministratore | BUG-26 (parte di BUG-07): sezione db con chiave `db:` al primo livello e campo `row_limit` inesistente (`:103-119`). `.env` "in the repo root", in realtà `mcp/.env` (`:99`). "Plugin manifest", in realtà `.mcp.json` (`:157`). Terza forma di installazione, `/plugin install … --marketplace` (`:57`) |
| CMP-072 | `docs/SKILLS.md` (67) | "Not meant to be run by hand" (`:3-5`); tabella delle 6 skill (`:9-18`); esempio di SKILL.md (`:26-55`) | Sviluppatore | Contraddice README e guide, che usano `/limet-*`. `$1` (`:14`) contro `$ARGUMENTS` nelle skill |
| CMP-073 | `docs/SUBAGENTS.md` (82) | Tabella degli agenti (`:7-11`); esempi di gate e writer (`:15-56`); `/goal` (`:58-72`) | Sviluppatore | BUG-19: writer "inside `/limet-new`" (`:9`), gate "before `/limet-archive`" (`:10`), ma nessuna skill li invoca. `/goal` → MAP-34 (Non replicabile) |
| CMP-064 | `docs/DASHBOARD.md` (64) | Ruolo (`:3`); avvio `py dashboard/run.py` (`:28`); pagine (`:33-38`); API (`:42-54`); cosa non fa (`:58-60`) | Utente | La tabella API omette `/api/language`, `/api/link`, `/api/unlink`. Usa `py`, mentre `INSTALL.md:32` usa `python` |
| CMP-074…079 | `guides/{it,en}/limet-setup.html` (190), `limet-project-init.html` (264), `workflow.html` (155) | Guide HTML servite dalla dashboard (`dashboard/backend/server.py:506-521`); stessi numeri di riga tra IT ed EN | Utente | `docker run -d -p 6333:6333 qdrant/qdrant` senza `--name` (`guides/it/limet-setup.html:106`), che `dashboard/run.py:113` non ritrova. "Apri la sessione Claude" (`guides/it/limet-project-init.html:218`, `:225`). Slash command `/limet-*` (`guides/it/workflow.html:80-148`) |
| CMP-080 | `limet/FRAMEWORK_MANUAL.md` (103) | Manuale del metodo: componenti (`:23-26`), ciclo, regole vincolanti (`:97`) | Utente e agente | "6 skills" (`:23`); `!bash scripts/run-tests.sh` relativo (`:37`) |
| CMP-081 | `limet/MASTER_INDEX.md` (62) | Mappa dei file e riferimento rapido | Utente | `mcp/{cerebro,graphify,db}/` (`:24`): `mcp/graphify` non esiste. `!bash scripts/run-tests.sh` relativo (`:53`) |
| CMP-082 | `limet/ONBOARDING_CHECKLIST.md` (64) | Checklist di avvio | Utente | `docker run` senza `--name` (`:14`); `python -m pytest tests -v` (`:58`) senza pytest tra le dipendenze (`pyproject.toml`, 4.1.5) |

Le skill, gli agenti e le istruzioni (4.2–4.4) sono documentazione eseguibile e sono trattati nelle rispettive sezioni.

### 4.11 Test

Esecuzione documentata: `python -m pytest tests -v` (`limet/ONBOARDING_CHECKLIST.md:58`). `pytest` non è dichiarato in `pyproject.toml`, quindi va installato a parte.

| CMP | File (righe) | Copre | Dipendenze / ambiente | Lacune |
| --- | --- | --- | --- | --- |
| CMP-103 | `tests/test_config_loader.py` (55) | `deep_merge` (`:12-17`); default (`:20-24`); fusione degli override (`:27-30`); `shared_qdrant_ollama` (`:33-38`); `language` (`:41-44`); `analyze_requested` vero e falso (`:47-55`) | PyYAML; `sys.path` sulla radice (`:5-7`). `:27-30` dipende da una config reale (`limet2_ws_test`) | OPT-49: dipende dall'ambiente. Nessun test sulla precedenza delle variabili d'ambiente né su YAML malformato (BUG-25) |
| CMP-104 | `tests/test_dashboard.py` (69) | `_mask`, anche ricorsivo (`:12-23`); `/api/info` (`:26-28`); `_guide_lang` (`:31-37`); `_discover_modules` (`:40-48`); `POST`/`GET /api/analyze` (`:51-69`) | FastAPI e TestClient: importa il backend (`:9`) | Nessun test per `/api/init`, `/api/reindex`, `/api/link`/`unlink`, `/api/browse`, `/api/status`, `/api/config` |
| CMP-105 | `tests/test_db_server.py` (51) | Rifiuto di DDL/DML parametrizzato (`:13-23`), di istruzioni multiple (`:26-29`), di non-SELECT (`:32-34`) e di query vuote (`:37-39`); fallback sul primo progetto (`:42-45`); progetto noto (`:48-51`) | Import di `mcp/db/server.py` | `:42-45` **fissa** il difetto OPT-48 come comportamento atteso. `:48-51` dipende dalla config locale (OPT-49). Nessun test su `WITH` né sull'esecuzione reale |
| CMP-106 | `tests/test_hooks.py` (242) | Intent: feature, bug, analisi e falsi positivi (`:60-84`); progetti collegati (`:87-93`). Guardrail: commit, pytest, ls, reset, clean, checkout, rm, git status (`:96-133`). Resume (`:136-146`); precompact (`:149-160`); `run-tests.sh` OK e FAIL (`:180-205`); reminder (`:208-242`) | bash: cerca Git Bash e salta l'intero modulo se manca (`:12-30`). Esegue gli script con JSON su stdin e timeout 30 s (`:33-43`) | Vedi sotto |
| CMP-107 | `tests/test_project_config.py` (29) | `sanitize_project_name` (`:11-13`); `collection_for` (`:16-17`); `collections_for` primaria (`:20-22`) e collegate (`:25-29`) | Registry reale `mcp/projects.json` per `:25-29` | OPT-49: dipende dall'ambiente. Nessun test su registry vuoto o corrotto (OPT-40) |

Lacune di `tests/test_hooks.py`:
- **Changelog.** Nessun test (BUG-21).
- **Intestazione obsoleta.** La fixture `_write_task_list` usa l'intestazione `## Registro modifiche` (`tests/test_hooks.py:50`, OPT-49), quindi il disallineamento BUG-01 con il template non emerge.
- **Precompact.** Il test controlla solo `LIMET` e `#1` (`tests/test_hooks.py:149-154`), non i file toccati.
- **Progetti collegati.** Il test cerca "collegato" (`tests/test_hooks.py:92`), ma `hooks/intent.sh:47-50` scrive "linked project". Il test è saltato senza `LIMET_TEST_DUMMY` (`tests/test_hooks.py:87-89`) ed è obsoleto (OPT-49).
- **run-tests in FAIL.** Il test verifica `returncode == 0` anche nel caso FAIL (`tests/test_hooks.py:192-205`): codifica OPT-13 come comportamento atteso.
- **Bypass.** Nessun test sui bypass del guardrail (OPT-10).

Non ci sono test per:
- i server MCP via JSON-RPC (`initialize`, `tools/list`, `tools/call`), cerebro o db;
- `ingest_docs.py` (chunking, manifest, prune);
- `register_project.py instructions`;
- `doc_to_markdown.py`;
- il frontend;
- `dashboard/run.py`.

Porting: MAP-31; il runner di test è MAP-22.

## 5. Stato, file e configurazione

Questa sezione descrive lo stato **AS-IS** di LIMET2 (commit `7e66ac5`): dove vivono i file persistenti, chi li scrive e li legge, quali variabili d'ambiente contano e in che ordine prevale la configurazione. Lo stato TO-BE (`LIMET2_HOME`) è definito da RF-16, RF-36 e RF-47 di ANALISI-FUNZIONALE ed è progettato in §9.

### 5.1 Stato persistente

#### 5.1.1 Nel progetto target

| File o cartella | Chi scrive | Chi legge | Formato | Ciclo di vita | Fonte |
| --- | --- | --- | --- | --- | --- |
| `limet/changes/<data-slug>/` con `CHANGE_PROPOSAL.md`, `SPEC.md`, `PLAN.md`, `TASK_LIST.md`, `TEST_PLAN.md`, `E2E_VERIFICATION.md`, `DECISIONS.md` (se serve) | skill `limet-new` (agente) | skill `limet-task`, `limet-test`, `limet-bug`, `limet-archive`; hook resume, precompact, reminder, changelog; ingest se la cartella è registrata | Markdown dai template inline | Creata da `limet-new`; spostata in `limet/archive/` da `limet-archive` | `skills/limet-new/SKILL.md:10-22`, `skills/limet-new/SKILL.md:35`; `skills/limet-archive/SKILL.md:12` |
| Ciclo attivo | — (derivato) | hook e skill | TASK_LIST più recente per mtime; in mancanza `limet/TASK_LIST.md` | Cambia a ogni modifica di una TASK_LIST | `hooks/changelog.sh:28-36`; `hooks/resume.sh:20-30` |
| Sezione change log di `TASK_LIST.md` | agente (`limet-task`) e hook changelog | agente, `limet-gate`, hook precompact (ultimi 10 file) | Tabella `\| Task \| File \| Type \| What changed \| Why \| Linked verification \|` | Una riga per file, fusa se il percorso c'è già. Scrittura non atomica | `skills/limet-new/SKILL.md:178-180`; `skills/limet-task/SKILL.md:18-19`; `hooks/changelog.sh:43-52`, `hooks/changelog.sh:69-71`; `hooks/precompact.sh:46-50` |
| Intestazione del change log | template di `limet-new`: "## Change log — one row per touched file" | hook changelog: cerca solo "## Registro modifiche" e, se manca, esce senza scrivere (BUG-01) | Markdown | — | `skills/limet-new/SKILL.md:178`; `hooks/changelog.sh:57-65` |
| Righe automatiche del change log | hook changelog | agente | Riga con `(auto)` nelle colonne descrittive | Da completare a mano | `limet/changes/2026-11-24-project-analysis/TASK_LIST.md:66-67` |
| `TEST_EXECUTION.md` del ciclo (in mancanza di un ciclo: `limet/TEST_EXECUTION.md`) | skill `limet-test` (struttura); `scripts/run-tests.sh` (sezione "## Test outcome" in coda) | agente, `limet-gate`, `limet-archive` | Markdown | Cresce a ogni esecuzione | `skills/limet-test/SKILL.md:13-15`; `scripts/run-tests.sh:19-23`, `scripts/run-tests.sh:33-53` |
| `limet/.test-logs/.run-tests.tmp.log`, `limet/.test-logs/raw.log` | `scripts/run-tests.sh` | utente, agente su FAIL | Testo | Con OK il log è cancellato; con FAIL resta `raw.log` | `scripts/run-tests.sh:25-27`, `scripts/run-tests.sh:40`, `scripts/run-tests.sh:43` |
| Riga `limet/.test-logs/` nel `.gitignore` del target | skill `limet-new` | git | Testo | Aggiunta una volta | `skills/limet-new/SKILL.md:29` |
| `BUG_REPORT.md` | skill `limet-bug` | agente | Markdown | Nel ciclo attivo, altrimenti in un nuovo ciclo | `skills/limet-bug/SKILL.md:10-14` |
| `limet/archive/<data-slug>/` con `ARCHIVE_ENTRY.md` | skill `limet-archive` | ingest (se registrata), utente | Markdown | Definitivo | `skills/limet-archive/SKILL.md:12-14`, `skills/limet-archive/SKILL.md:24` |
| `docs/architecture.md` e altri 6 documenti | agente `limet-analyzer` | utente, ingest | Markdown | Non cancella file esistenti | `agents/limet-analyzer.md:19-27`, `agents/limet-analyzer.md:32` |
| `graphify-out/graph.json`, `GRAPH_REPORT.md` | CLI `graphify` lanciata dalla dashboard (cwd o argomento = root del progetto) | server MCP `graphify` [DEDOTTO] | JSON, Markdown | Rigenerato da Init e Re-index | `dashboard/backend/server.py:354-367`, `dashboard/backend/server.py:446-453` |
| Blocchi CEREBRO e GRAPHIFY in `CLAUDE.md` e/o `.github/copilot-instructions.md` | `register_project.py instructions` | agente (istruzioni) | Markdown tra marcatori | Aggiornati sul posto, scrittura non atomica | `mcp/cerebro/register_project.py:27-65`, `mcp/cerebro/register_project.py:84-98`, `mcp/cerebro/register_project.py:186-191` |

#### 5.1.2 Nella cartella del plugin

| File o cartella | Chi scrive | Chi legge | Formato | Ciclo di vita | Fonte |
| --- | --- | --- | --- | --- | --- |
| `mcp/projects.json` (registry) | `register_project.py add/remove`; dashboard link/unlink; `load_registry` lo crea vuoto | ingest, server `cerebro`, `query_qdrant.py`, dashboard, hook intent | JSON `{slug: {docs[], root, collections[]}}` | Persistente, gitignored. Scrittura non atomica | `mcp/cerebro/project_config.py:16`, `mcp/cerebro/project_config.py:67-85`; `mcp/cerebro/register_project.py:122-131`, `mcp/cerebro/register_project.py:141-149`; `dashboard/backend/server.py:268-306`; `hooks/intent.sh:39-53`; `.gitignore:7` |
| `mcp/projects.example.json` | — | nessuno (esempio) | JSON `{}` | Committato | `mcp/projects.example.json:1-2` |
| `mcp/cache/<collection>.json` (manifest dell'ingest) | `ingest_docs.py` | `ingest_docs.py` | JSON `{percorso: {mtime, size, source}}` | Azzerato se la collection manca o è vuota; salvato anche in caso di errore. Perderlo forza un re-index completo | `mcp/cerebro/ingest_docs.py:59`, `mcp/cerebro/ingest_docs.py:113-134`, `mcp/cerebro/ingest_docs.py:357-361`, `mcp/cerebro/ingest_docs.py:428-438`, `mcp/cerebro/ingest_docs.py:444-449`; `.gitignore:8` |
| `mcp/assets/<slug>/<source>/document.md` e immagini estratte | `ingest_docs.py` | `serve_images.py` (HTTP 8777) | Markdown, immagini | Riscritti a ogni ingest del file | `mcp/cerebro/project_config.py:18-23`; `mcp/cerebro/ingest_docs.py:263-273`; `mcp/cerebro/serve_images.py:24-25`; `.gitignore:9` |
| `mcp/.env` | utente (a mano) | `load_env` in ingest, `query_qdrant.py`, `serve_images.py`; **non** nel server `cerebro` | `KEY=valore` | Persistente | `mcp/cerebro/project_config.py:17`, `mcp/cerebro/project_config.py:26-30`; `mcp/cerebro/ingest_docs.py:31`; `mcp/cerebro/query_qdrant.py:19`; `mcp/cerebro/serve_images.py:17` |
| `config/config.yaml` (`language`, esempio `projects`) | sviluppatore del plugin | `config/loader.py`, server `db`, dashboard, skill e agenti (lingua, flag `analyze`) | YAML | Committato | `config/config.yaml:1-12`; `config/loader.py:6-8`; `mcp/db/server.py:43-58`; `dashboard/backend/server.py:31-33`; `skills/limet-new/SKILL.md:12`; `skills/limet-analyze/SKILL.md:15-17` |
| `config/config.local.yaml` (override e segreti, es. `db.password`) | dashboard (`/api/config`, `/api/language`, `/api/analyze`) | come sopra (deep-merge su `config.yaml`) | YAML | Gitignored. Scrittura non atomica | `dashboard/backend/server.py:68-75`, `dashboard/backend/server.py:147-153`, `dashboard/backend/server.py:176-195`; `config/config.local.example.yaml:5-17`; `.gitignore:2` |
| `dashboard/frontend/dist/` | `dashboard/run.py` (build npm) | backend (SPA) | HTML/JS | Ricostruito se manca | `dashboard/run.py:31-37`; `dashboard/backend/server.py:524-539`; `.gitignore:22` |

#### 5.1.3 Servizi esterni e porte

| Risorsa | Chi scrive | Chi legge | Formato | Ciclo di vita | Fonte |
| --- | --- | --- | --- | --- | --- |
| Collection Qdrant `CRB_<slug>` (+ collection collegate in `collections`) | ingest (upsert, prune) | server `cerebro` (search, count), `query_qdrant.py`, dashboard (status) | Punti con id md5, vettore 768, payload con `source`, `text` e altri campi | `remove` dal registry **non** cancella la collection | `mcp/cerebro/project_config.py:4`, `mcp/cerebro/project_config.py:40-55`; `mcp/cerebro/ingest_docs.py:294-310`, `mcp/cerebro/ingest_docs.py:368-378`; `mcp/cerebro/server.py:69-108`; `mcp/cerebro/register_project.py:149` |
| Container Docker `qdrant` (porta 6333) | `dashboard/run.py` (`docker start` o `docker run` senza volume) | tutti i componenti CEREBRO | — | I dati vivono nel container [DEDOTTO: nessun `-v` nel comando] | `dashboard/run.py:107-123` |
| Modello Ollama `nomic-embed-text` (porta 11434) | `dashboard/run.py` (`ollama pull`) | ingest, server `cerebro`, `query_qdrant.py` | — | Condiviso con la macchina | `dashboard/run.py:126-138` |
| Porta 8787 (dashboard) e 8777 (immagini) | `dashboard/run.py`; `serve_images.py` | browser | HTTP su `127.0.0.1` | Processo per sessione | `dashboard/run.py:158`; `mcp/cerebro/serve_images.py:19-20` |

I file `limet/MASTER_INDEX.md`, `limet/FRAMEWORK_MANUAL.md` e `limet/ONBOARDING_CHECKLIST.md` sono documentazione del plugin (CMP-080…082). Nessuna skill li genera nei progetti target [DEDOTTO: nessun riferimento nelle skill]; `README.md:39-41` li indica come guida.

### 5.2 Variabili d'ambiente lette

| Variabile | Letta da | Default | Effetto | Problema |
| --- | --- | --- | --- | --- |
| `QDRANT_URL` | `mcp/cerebro/ingest_docs.py:48`; `mcp/cerebro/server.py:34`; `mcp/cerebro/query_qdrant.py:29` | URL del primo progetto in config (ingest, server); `http://localhost:6333` | URL di Qdrant | **BUG-36**: prevale sulla configurazione; `query_qdrant.py` ignora la config; BUG-24 |
| `OLLAMA_URL` | `mcp/cerebro/ingest_docs.py:49`; `mcp/cerebro/server.py:35`; `mcp/cerebro/query_qdrant.py:30` | come sopra; `http://localhost:11434` | URL di Ollama | **BUG-36**, BUG-24 |
| `EMBEDDING_MODEL` | `mcp/cerebro/ingest_docs.py:50`; `mcp/cerebro/server.py:36`; `mcp/cerebro/query_qdrant.py:31` | modello in config; `nomic-embed-text` | Modello di embedding | **BUG-36**: indice e query possono usare modelli diversi se l'ambiente differisce [DEDOTTO] |
| `EMBEDDING_DIM` | `mcp/cerebro/ingest_docs.py:51` | `768` | Dimensione della collection | Solo variabile, non in config (BUG-36) |
| `IMAGES_PORT` | `mcp/cerebro/ingest_docs.py:52`; `mcp/cerebro/serve_images.py:19` | `8777` | Porta del server immagini e URL scritti nei chunk | URL nei chunk legati alla porta del momento dell'ingest [DEDOTTO] (`mcp/cerebro/ingest_docs.py:53`) |
| `PROJECT` | `mcp/cerebro/project_config.py:59` | nessuno → errore | Progetto per gli script CLI, dopo `--project` | **BUG-36** |
| `CLAUDE_PLUGIN_ROOT` | `hooks/hooks.json:8`, `hooks/hooks.json:19`, `hooks/hooks.json:31`, `hooks/hooks.json:43`, `hooks/hooks.json:54`, `hooks/hooks.json:65`; `hooks/intent.sh:20`; `hooks/reminder.sh:34`; `mcp/db/server.py:21`; `dashboard/backend/server.py:28` | cwd (`intent.sh`), stringa vuota (`reminder.sh`), radice del repo (db, dashboard) | Radice del plugin | BUG-09: fuori dagli hook non è garantita [DEDOTTO]; con il default cwd, intent legge il registry sbagliato |
| `LIMET_PROJECT` | `mcp/cerebro/limet_rag.py:37` | `_default_project()` | Solo nel residuo `limet_rag` | Componente escluso (OOS-05) |
| `LIMET_TEST_DUMMY` | `tests/test_hooks.py:88` | — | Solo test | — |
| File `mcp/.env` | `load_dotenv(ENV_PATH)` | — | Valori per le variabili sopra | Caricato da ingest, query e immagini ma non dal server `cerebro` (`mcp/cerebro/server.py:30-36`): stesso valore, effetti diversi (BUG-36). [DEDOTTO] senza `override` l'ambiente del processo prevale sul file (`mcp/cerebro/project_config.py:26-30`) |

Gli hook non leggono variabili proprie: ricevono `cwd`, `prompt`, `tool_name` e `tool_input` dal JSON su stdin (`hooks/changelog.sh:18-26`; `hooks/intent.sh:18-19`; `hooks/guardrail.sh:8-18`).

### 5.3 Precedenza della configurazione

| Componente | Ordine (dal più forte) | Fonte |
| --- | --- | --- |
| Ingest | variabile del processo → `mcp/.env` → config del **primo** progetto con `qdrant`/`ollama` (`config.local.yaml` su `config.yaml`) → default nel codice | `mcp/cerebro/ingest_docs.py:31-52`; `config/loader.py:17-24`, `config/loader.py:46-52` |
| Server MCP `cerebro` | variabile del processo → config del primo progetto → default. `.env` ignorato | `mcp/cerebro/server.py:30-36` |
| `query_qdrant.py` | variabile del processo → `mcp/.env` → default. Config ignorata | `mcp/cerebro/query_qdrant.py:19`, `mcp/cerebro/query_qdrant.py:29-31` |
| `serve_images.py` | variabile del processo → `mcp/.env` → `8777` | `mcp/cerebro/serve_images.py:17-20` |
| Server MCP `db` | `config.local.yaml` su `config.yaml` (solo la chiave `projects`) sotto `CLAUDE_PLUGIN_ROOT` o la radice; YAML malformato ignorato. Progetto: parametro → primo progetto con `db` | `mcp/db/server.py:21`, `mcp/db/server.py:43-58`, `mcp/db/server.py:64-71` |
| Dashboard | `config.local.yaml` su `config.yaml` sotto `CLAUDE_PLUGIN_ROOT` o la radice | `dashboard/backend/server.py:28-33`, `dashboard/backend/server.py:48-65` |
| Lingua | `config.local.yaml` → `config.yaml` → lingua dell'utente | `skills/limet-new/SKILL.md:12`; `config/loader.py:17-24` |
| Progetto corrente | Script CLI: `--project` → `PROJECT` → errore. MCP `cerebro`: parametro `project` → nome della cwd (BUG-33). Hook intent e skill `limet-analyze`: nome della cwd | `mcp/cerebro/project_config.py:5`, `mcp/cerebro/project_config.py:58-64`; `mcp/cerebro/server.py:56-66`; `hooks/intent.sh:37-38`; `skills/limet-analyze/SKILL.md:14` |

### 5.4 Problemi dello stato attuale

| Problema | Evidenza | Effetto | Correzione TO-BE |
| --- | --- | --- | --- |
| Stato e segreti nella cartella del plugin (BUG-16) | `mcp/cerebro/project_config.py:15-18`; `dashboard/backend/server.py:31-33`, `dashboard/backend/server.py:68-75` | [DEDOTTO] Registry, manifest, asset e configurazione si perdono, o finiscono in sola lettura, a ogni aggiornamento: in Copilot il plugin installato vive nella cache `installed-plugins`, da non usare per i dati di runtime ([CPR]:418, [CPR]:427; [CPC]:167-172) | `LIMET2_HOME` (RF-16, RF-36), mai `PLUGIN_DATA` (posizione non documentata, GAP-03) |
| Scritture non atomiche | `mcp/cerebro/project_config.py:81-85`; `dashboard/backend/server.py:68-75`; `mcp/cerebro/register_project.py:97`; `hooks/changelog.sh:69-71`; `mcp/cerebro/ingest_docs.py:130-134` | [DEDOTTO] Un'interruzione lascia file troncati | Scrittura atomica con backup (RF-40) |
| Qdrant e Ollama presi dal primo progetto (BUG-24) | `config/loader.py:46-52` | Il progetto corrente non conta | Infrastruttura globale CFG-02 |
| Errori YAML ignorati (BUG-25) | `config/loader.py:27-34`; `mcp/db/server.py:43-58`; `dashboard/backend/server.py:48-59` | Config malformata = config vuota, senza avviso | Errore esplicito; il setup si ferma (RF-48) |
| Variabili generiche e `.env` prevalgono (BUG-36) | §5.2 | Il comportamento dipende dall'ambiente della shell | Solo `config.yaml` e variabili `LIMET2_*` (RF-47) |
| Progetto dedotto dal nome della cwd (BUG-33) | `mcp/cerebro/server.py:56-62`; `hooks/intent.sh:37-38` | Sottocartelle e cartelle omonime danno il progetto sbagliato | Prefisso di root registrato più lungo + parametro esplicito (MAP-17) |
| `CLAUDE_PLUGIN_ROOT` fuori dagli hook (BUG-09) | `mcp/db/server.py:21`; `dashboard/backend/server.py:28` | Radice incerta | Percorso da `__file__` e `LIMET2_HOME` (MAP-42) |
| Due criteri per il ciclo attivo | hook: TASK_LIST più recente (`hooks/changelog.sh:28-36`); runner: cartella più recente (`scripts/run-tests.sh:19`) | [DEDOTTO] Hook e runner possono scegliere cicli diversi | Una sola funzione in `lib/limet2` (RF-44) |
| Documentazione incoerente con il codice | `docs/SETUP.md:99` (".env in the repo root") contro `mcp/cerebro/project_config.py:17` (`mcp/.env`); docstring `mcp/cerebro/project_config.py:6` ("registry in the repo root") contro `mcp/cerebro/project_config.py:16`; `docs/SETUP.md:103` (sezione `db`) contro `mcp/db/server.py:43-58` (solo `projects`, BUG-26); `mcp/cerebro/serve_images.py:9` (BUG-27) | L'utente configura file che nessuno legge | Documentazione generata e verificata (RF-43) |
| Collection orfane | `mcp/cerebro/register_project.py:149` | Una collection rimossa dal registry resta in Qdrant | Scelta voluta (`skills/cerebro/SKILL.md:83`, doppia conferma); il doctor le elenca [DEDOTTO] |

---

## 6. Installazione attuale e interazioni

### 6.1 Installazione attuale

> **AS-IS, solo Claude Code.** I passi seguenti descrivono LIMET2 com'è oggi e **non** valgono per LIMET2-Copilot, che si installa da repository git con Copilot CLI (FUN-01, RF-01, RF-33, UC-13). Il nuovo setup è UC-20 (RF-48, decisione A12).

| # | Passo | Comando o azione | Fonte | Note |
| --- | --- | --- | --- | --- |
| 1 | Requisiti | Claude Code CLI 2.x, Git, Python ≥ 3.10; per gli MCP Docker, Ollama e npm | `docs/SETUP.md:26-29`; `INSTALL.md:7-8` | `INSTALL.md` non cita Python né Docker (BUG-08) |
| 2 | Dipendenze Python | `pip install -e .` nel Python di sistema | `README.md:18`; `docs/SETUP.md:80-84`; `limet/FRAMEWORK_MANUAL.md:13`; `pyproject.toml:10-24` | Assente in `INSTALL.md` (BUG-08) |
| 3 | Sorgente | `git clone …LIMET2` + `git checkout dev` | `docs/SETUP.md:39-45` | Il one-liner clona solo il branch di default (`docs/SETUP.md:60`) |
| 4 | Registrazione del marketplace | `claude plugin marketplace add ./` oppure `marco-scibetta/LIMET2` | `README.md:19`; `docs/SETUP.md:48`; `INSTALL.md:13` | Il repo è anche il marketplace (`INSTALL.md:3`; `.claude-plugin/marketplace.json:9-15`) |
| 5 | Installazione | `claude plugin install limet@limet-marketplace` (oppure `limet`, oppure `/plugin install …`) | `INSTALL.md:14`; `docs/SETUP.md:51`, `docs/SETUP.md:57`; `README.md:20` | Tre forme diverse nei documenti (BUG-08) |
| 6 | Validazione | `claude plugin validate .` non stretta | `README.md:21`; `limet/FRAMEWORK_MANUAL.md:16` | BUG-11 |
| 7 | Verifica | riavvio, `claude plugin list`, menu `/`, richiesta in linguaggio naturale | `docs/SETUP.md:64-67`; `INSTALL.md:21` | — |
| 8 | Servizi e dashboard | `python dashboard/run.py`: `_ensure_deps` (`pip install -e .`), `_ensure_qdrant` (`docker start qdrant` o `docker run … qdrant/qdrant`), `_ensure_ollama` (`ollama pull nomic-embed-text`), build npm, uvicorn su `127.0.0.1:8787` | `INSTALL.md:32`; `CLAUDE.md:3`; `docs/SETUP.md:31-33`; `dashboard/run.py:31-37`, `dashboard/run.py:85-158` | BUG-35: riusa qualunque Qdrant su 6333 e qualunque container `qdrant`; la skill `cerebro` usa `py` (`skills/cerebro/SKILL.md:14`, `skills/cerebro/SKILL.md:23`; BUG-14) |
| 9 | Ripiego manuale | `docker start qdrant`, `ollama serve`, `ollama pull nomic-embed-text` | `docs/SETUP.md:98-99`; `skills/cerebro/SKILL.md:58-67` | — |
| 10 | Graphify | `graphify-mcp` nel PATH | `docs/SETUP.md:123`; `.mcp.json:7-10` | BUG-34 |
| 11 | Database | sezione `db` in `config/config.yaml` / `config.local.yaml` | `docs/SETUP.md:103-119` | Il codice legge solo `projects.<slug>.db` (BUG-26) |
| 12 | Hook su Windows | Git Bash o WSL; senza, gli hook falliscono in silenzio | `docs/SETUP.md:129-135` | RF-24 |
| 13 | Init dei progetti | dashboard Init, oppure `register_project.py add` + `ingest_docs.py` da CLI | `skills/cerebro/SKILL.md:23`, `skills/cerebro/SKILL.md:41`, `skills/cerebro/SKILL.md:53` | Diagrammi D6 e D7 |
| 14 | Aggiornamento | `claude plugin update limet@limet-marketplace` o `/plugin`; installazione locale "live" senza reinstallare | `docs/SETUP.md:142-145`; `INSTALL.md:36` | — |
| 15 | Disattivazione e rimozione | `claude plugin disable …`, `claude plugin uninstall …`, `claude plugin marketplace remove …` | `docs/SETUP.md:154`, `docs/SETUP.md:164-165`; `INSTALL.md:41-42` | — |

Osservazioni:
- L'installazione dipende da Docker, dal Python di sistema e dal PATH (passi 2, 8, 10). In TO-BE sono sostituiti da uv, venv in `LIMET2_HOME` e Qdrant nativo (RF-47, RF-48; decisioni A11, A12).
- I tre documenti di installazione non concordano (BUG-08).

### 6.2 Diagrammi di sequenza

I diagrammi descrivono l'AS-IS. Ogni tabella collega i passi alle righe del codice.

#### D1. Nuova feature (`limet-new`)

```mermaid
sequenceDiagram
    participant U as Sviluppatore
    participant CC as Claude Code
    participant IN as Hook intent
    participant SK as Skill limet-new
    participant P as Progetto target
    U->>CC: voglio aggiungere una feature
    CC->>IN: UserPromptSubmit con prompt e cwd
    IN->>IN: regex di intento feature
    IN-->>CC: additionalContext suggerisce limet-new
    CC->>SK: avvia limet-new con ARGUMENTS
    SK->>P: legge config/config.yaml per la lingua
    SK->>P: crea limet/changes/data-slug con 6 o 7 documenti
    SK->>P: aggiunge limet/.test-logs a .gitignore
    SK-->>U: domande con data sulle scelte ambigue
```

| # | Passo | Fonte |
| --- | --- | --- |
| 1 | Evento sul prompt | `hooks/hooks.json:14-24` |
| 2 | Regex feature, analisi, bug | `hooks/intent.sh:23-33` |
| 3 | Contesto aggiunto | `hooks/intent.sh:58-64` |
| 4 | Skill e argomenti | `skills/limet-new/SKILL.md:1-10` |
| 5 | Lingua: percorso relativo, risolto nella cwd del target e non nel plugin [DEDOTTO] (RF-31) | `skills/limet-new/SKILL.md:12` |
| 6 | Documenti generati | `skills/limet-new/SKILL.md:14-22` |
| 7 | `.gitignore` | `skills/limet-new/SKILL.md:29` |
| 8 | Domande e regole | `skills/limet-new/SKILL.md:26-31` |

#### D2. Esecuzione di un task (`limet-task` + hook changelog)

```mermaid
sequenceDiagram
    participant U as Sviluppatore
    participant CC as Claude Code
    participant SK as Skill limet-task
    participant CL as Hook changelog
    participant P as Progetto target
    U->>CC: limet-task 3
    CC->>SK: avvia la skill
    SK->>P: legge TASK_LIST.md del ciclo attivo
    SK-->>U: brief di 2 o 3 righe e prosegue senza attendere
    loop per ogni file toccato
        CC->>P: Edit o Write
        CC->>CL: PostToolUse con tool_name e file_path
        CL->>P: trova la TASK_LIST piu recente
        alt intestazione Registro modifiche presente
            CL->>P: aggiunge o fonde la riga del file
        else intestazione Change log del template
            CL-->>CC: esce senza scrivere
        end
    end
    SK-->>U: comandi di verifica e attesa esito
```

| # | Passo | Fonte |
| --- | --- | --- |
| 1 | Argomento = id del task | `skills/limet-task/SKILL.md:8-10` |
| 2 | Lettura della TASK_LIST | `skills/limet-task/SKILL.md:14` |
| 3 | Brief e prosecuzione senza conferma, in contrasto con `CLAUDE.md:10` (BUG-17) | `skills/limet-task/SKILL.md:15-16` |
| 4 | Evento dopo Edit/Write | `hooks/hooks.json:37-48` (matcher `hooks/hooks.json:39`) |
| 5 | Filtro e percorso del file | `hooks/changelog.sh:18-26` |
| 6 | Ciclo attivo ed esclusioni | `hooks/changelog.sh:28-41` |
| 7 | Intestazione cercata (BUG-01) contro quella del template | `hooks/changelog.sh:57-65`; `skills/limet-new/SKILL.md:178` |
| 8 | Riga nuova o fusa, scrittura | `hooks/changelog.sh:43-52`, `hooks/changelog.sh:69-71` |
| 9 | Change log anche a cura dell'agente | `skills/limet-task/SKILL.md:18-19` |
| 10 | Nessun `done` senza verifica | `skills/limet-task/SKILL.md:20-21` |

#### D3. Test (`limet-test` + `run-tests.sh`)

```mermaid
sequenceDiagram
    participant U as Sviluppatore
    participant CC as Claude Code
    participant SK as Skill limet-test
    participant GR as Hook guardrail
    participant RT as run-tests.sh
    participant P as Progetto target
    U->>CC: limet-test
    CC->>SK: avvia la skill
    SK->>P: scrive TEST_PLAN.md e struttura di TEST_EXECUTION.md
    SK-->>U: suggerisce bash scripts/run-tests.sh con il comando
    opt agente prova a eseguire i test
        CC->>GR: PreToolUse Bash con il comando
        GR-->>CC: exit 2 build e test non autonomi
    end
    U->>RT: comando con prefisso esclamativo
    RT->>P: output in limet/.test-logs/.run-tests.tmp.log
    alt exit 0
        RT->>P: Test outcome OK in TEST_EXECUTION.md
        RT->>P: cancella log temporaneo e raw.log
    else exit diverso da 0
        RT->>P: rinomina in raw.log
        RT->>P: Test outcome FAIL con puntatore e ultime 60 righe
    end
    RT-->>U: messaggio OK o FAIL con exit 0
```

| # | Passo | Fonte |
| --- | --- | --- |
| 1 | Documenti di test | `skills/limet-test/SKILL.md:10-15` |
| 2 | Comando suggerito `!bash scripts/run-tests.sh <command>`: percorso relativo alla cwd del target, dove lo script non esiste [DEDOTTO] (RF-31); il reminder usa invece la radice del plugin | `skills/limet-test/SKILL.md:19`; `hooks/reminder.sh:34-37` |
| 3 | Blocco di build e test | `hooks/hooks.json:25-36`; `hooks/guardrail.sh:8-26` |
| 4 | Esecuzione e log temporaneo | `scripts/run-tests.sh:9-31` |
| 5 | Esito OK | `scripts/run-tests.sh:33-41` |
| 6 | Esito FAIL | `scripts/run-tests.sh:42-54` |
| 7 | Uscita sempre 0 | `scripts/run-tests.sh:57` |

#### D4. Avvio sessione, prompt, compattazione e fine turno

```mermaid
sequenceDiagram
    participant U as Sviluppatore
    participant CC as Claude Code
    participant RS as Hook resume
    participant IN as Hook intent
    participant PC as Hook precompact
    participant RM as Hook reminder
    participant P as Progetto target
    U->>CC: apre una sessione nel progetto
    CC->>RS: SessionStart
    RS->>P: ciclo attivo e task aperti
    RS-->>CC: additionalContext ciclo e task
    U->>CC: prompt
    CC->>IN: UserPromptSubmit
    IN->>P: legge mcp/projects.json dalla radice del plugin
    IN-->>CC: additionalContext intento e progetti collegati
    Note over CC: compattazione automatica o manuale
    CC->>PC: PreCompact
    PC->>P: ciclo, task aperti, ultimi 10 file
    PC-->>CC: additionalContext stato prima della compattazione
    CC->>RM: Stop a fine turno
    RM->>P: task in_progress
    RM-->>CC: additionalContext promemoria test con run-tests
```

| # | Passo | Fonte |
| --- | --- | --- |
| 1 | Avvio sessione | `hooks/hooks.json:3-13`; `hooks/resume.sh:18-49` |
| 2 | Uscita fail-safe | `hooks/resume.sh:52` |
| 3 | Prompt: progetti collegati dal registry | `hooks/hooks.json:14-24`; `hooks/intent.sh:35-64` |
| 4 | Pre-compattazione | `hooks/hooks.json:49-59`; `hooks/precompact.sh:20-58` |
| 5 | Fine turno: il contesto aggiunto rilancia il modello (BUG-13, OPT-17) | `hooks/hooks.json:60-70`; `hooks/reminder.sh:12-44` |

#### D5. Ricerca CEREBRO via MCP

```mermaid
sequenceDiagram
    participant A as Agente
    participant CC as Claude Code
    participant SV as Server cerebro
    participant R as Registry
    participant OL as Ollama
    participant QD as Qdrant
    CC->>SV: avvia py mcp/cerebro/server.py con percorso relativo
    A->>CC: tool cerebro_search con query e progetto opzionale
    CC->>SV: tools/call JSON-RPC su stdin
    SV->>SV: progetto da parametro o nome della cwd
    SV->>OL: POST /api/embeddings
    OL-->>SV: vettore della query
    SV->>R: collection del progetto e collegate
    loop per ogni collection
        SV->>QD: POST points/search
        QD-->>SV: punti con score
    end
    SV-->>CC: testo con i chunk ordinati per score
    CC-->>A: risultato del tool
```

| # | Passo | Fonte |
| --- | --- | --- |
| 1 | Avvio del server: `py` e percorso relativo alla cwd (BUG-12, BUG-14, BUG-38) | `.mcp.json:3-6` |
| 2 | Nome del tool nelle istruzioni: `mcp__cerebro__cerebro_search` (BUG-30) | `AGENTS.md:14`; `CLAUDE.md:31` |
| 3 | Ciclo stdin e dispatch | `mcp/cerebro/server.py:237-254`, `mcp/cerebro/server.py:204-234`, `mcp/cerebro/server.py:183-201` |
| 4 | Elenco dei 5 tool | `mcp/cerebro/server.py:140-180` |
| 5 | Progetto di default (BUG-33) | `mcp/cerebro/server.py:56-66` |
| 6 | Embedding con l'API legacy (BUG-32) | `mcp/cerebro/server.py:51-53` |
| 7 | Collection da interrogare | `mcp/cerebro/project_config.py:44-55` |
| 8 | Ricerca, errori come risultati e ordinamento | `mcp/cerebro/server.py:69-93` |

#### D6. Re-index dalla dashboard

```mermaid
sequenceDiagram
    participant U as Sviluppatore
    participant FE as Dashboard UI
    participant BE as Backend
    participant IG as ingest_docs.py
    participant OL as Ollama
    participant QD as Qdrant
    participant GX as CLI graphify
    U->>FE: sceglie progetto e modalita
    FE->>BE: POST /api/reindex
    BE->>IG: subprocess con project e force o prune
    IG->>IG: avvia il server immagini su 8777
    IG->>QD: collection assente o vuota azzera il manifest
    loop per ogni file dei docs registrati
        IG->>IG: salta se mtime e size invariati
        IG->>IG: converte in markdown ed estrae immagini
        IG->>OL: POST /api/embed unico per file
        IG->>QD: upsert unico per file
    end
    opt prune
        IG->>QD: cancella i punti dei file spariti
    end
    IG->>IG: salva il manifest
    BE->>GX: graphify dal PATH, update oppure extract e cluster-only
    BE-->>FE: log completo a fine esecuzione
```

| # | Passo | Fonte |
| --- | --- | --- |
| 1 | Richiesta dalla UI | `dashboard/frontend/src/pages/ReindexPage.tsx:38` |
| 2 | Comando di ingest, timeout 600 s | `dashboard/backend/server.py:324-341` |
| 3 | Server immagini | `mcp/cerebro/ingest_docs.py:384-406`, `mcp/cerebro/ingest_docs.py:426` |
| 4 | Azzeramento del manifest; docs e root dal registry | `mcp/cerebro/ingest_docs.py:428-441` |
| 5 | Salto dei file invariati | `mcp/cerebro/ingest_docs.py:345-353` |
| 6 | Conversione e asset | `mcp/cerebro/ingest_docs.py:258-273` |
| 7 | Embedding in una sola chiamata, timeout 120 s (BUG-39) | `mcp/cerebro/ingest_docs.py:210-227`, `mcp/cerebro/ingest_docs.py:284` |
| 8 | Upsert unico (BUG-40) | `mcp/cerebro/ingest_docs.py:309-310` |
| 9 | Prune | `mcp/cerebro/ingest_docs.py:368-378` |
| 10 | Salvataggio del manifest | `mcp/cerebro/ingest_docs.py:357-361`, `mcp/cerebro/ingest_docs.py:444-449` |
| 11 | Graphify dal PATH (BUG-34) | `dashboard/backend/server.py:343-371` |
| 12 | Risposta sincrona (BUG-29) | `dashboard/backend/server.py:373` |

#### D7. Init di un progetto dalla dashboard

```mermaid
sequenceDiagram
    participant U as Sviluppatore
    participant FE as Dashboard UI
    participant BE as Backend
    participant RG as register_project.py
    participant R as Registry
    participant GX as CLI graphify
    participant IG as ingest_docs.py
    participant QD as Qdrant
    U->>FE: percorso, nome e opzione workspace
    FE->>BE: POST /api/init
    BE->>BE: deriva root e cartella docs
    opt workspace
        BE->>BE: scopre i moduli con docs
    end
    BE->>BE: aggiunge limet/changes e limet/archive solo se esistono
    BE->>RG: add progetto con docs e root
    RG->>R: scrive mcp/projects.json
    BE->>GX: extract code-only e cluster-only se graphify nel PATH
    BE->>IG: ingest del progetto
    IG->>QD: crea e popola CRB_slug
    BE-->>FE: log completo
```

| # | Passo | Fonte |
| --- | --- | --- |
| 1 | Richiesta dalla UI | `dashboard/frontend/src/pages/InitPage.tsx:39` |
| 2 | Root e docs | `dashboard/backend/server.py:408-418` |
| 3 | Workspace | `dashboard/backend/server.py:429-431`, `dashboard/backend/server.py:388-400` |
| 4 | Cartelle LIMET aggiunte solo se presenti: un progetto nuovo non le registra [DEDOTTO] | `dashboard/backend/server.py:435-438` |
| 5 | Registrazione | `dashboard/backend/server.py:440-443`; `mcp/cerebro/register_project.py:101-131`; `mcp/cerebro/project_config.py:81-85` |
| 6 | Graphify (BUG-34) | `dashboard/backend/server.py:445-453` |
| 7 | Ingest | `dashboard/backend/server.py:455-458` |
| 8 | Risposta sincrona (BUG-29). Init non genera i blocchi di istruzioni: è un comando separato [DEDOTTO] | `dashboard/backend/server.py:466`; `mcp/cerebro/register_project.py:167-195` |

---

## 7. Capacità di GitHub Copilot verificate

Fonti: sigle di ANALISI-FUNZIONALE §0.3 e di §0.4. I numeri di riga di [CPR], [CPC], [CA], [SK], [CI] e [HR] si riferiscono al Markdown di `https://docs.github.com/api/article/body?pathname=…`, riletto durante la stesura. [CLI-DOC] cita l'id della voce della build 1.0.126. [CLI-LOC] è un'osservazione locale, non una fonte ufficiale.

Legenda della colonna "Supporto":
- **Sì**: documentato e sufficiente per l'uso previsto.
- **Parziale**: documentato con limiti o punti aperti.
- **No**: non disponibile.
- **[GAP]**: la documentazione non chiarisce (ID in §11.2).

### 7.1 Struttura del plugin e manifest

| CAP | Area | Capacità | Supporto | Fonte | Uso |
| --- | --- | --- | --- | --- | --- |
| CAP-01 | Formato | Due formati: Agent Plugins (`plugin.json` alla radice con `$schema`) e legacy. Agent Plugins è il formato consigliato | Sì | [CPC]:12-19; [CPR]:109 | MAP-01 |
| CAP-02 | Manifest | `$schema` Agent Plugins 1.0.0 o 1.1.0; una versione non supportata fa rifiutare il plugin | Sì | [CPR]:111; [CPC]:27-44 | MAP-01 |
| CAP-03 | Manifest | Elenco chiuso di campi: quelli sconosciuti sono segnalati e ignorati. L'elenco non contiene campi per icona o host di rete | Sì (icona e rete: No) | [CPR]:119-132; [CPC]:46 | MAP-03, MAP-40 |
| CAP-04 | Manifest | Vincoli sul `name` del plugin | Sì | [CPR]:136-141 | MAP-01 (A1) |
| CAP-05 | Manifest | Il manifest Agent Plugins alla radice prevale su `.claude-plugin/plugin.json`; ordine di ricerca dei manifest | Sì | [CPR]:109, [CPR]:420 | MAP-01, §8.4 |
| CAP-06 | Componenti | Componenti portabili a percorso fisso: `skills/` (sottocartelle immediate) e `mcp.json` alla radice, non ridefinibili né cercati altrove | Sì | [CPR]:147-150, [CPR]:423, [CPR]:425; [CPC]:67 | MAP-04, MAP-09 |
| CAP-07 | Componenti | Componenti specifici di Copilot in `com.github.copilot/`: `agents/`, `commands/`, `rules/`, `hooks/hooks.json`, `lsp.json` | Sì | [CPR]:154-164; [CPC]:67 | MAP-06, MAP-08, MAP-10 |
| CAP-08 | MCP | `mcp.json` con `$schema` MCP 1.0.0; server locali con `command`, `args`, `env`, `cwd` | Sì | [CPC]:98-119; [CLI-DOC] `topic:mcp#configuration-files` | MAP-04 |
| CAP-09 | Segnaposto | `${PLUGIN_ROOT}` e `${PLUGIN_DATA}` espansi nei componenti Agent Plugins | Sì | [CPR]:152; [CPC]:121 | MAP-04, MAP-42 |
| CAP-10 | Dati del plugin | `${PLUGIN_DATA}` (alias `COPILOT_`/`CLAUDE_`) è persistente, scrivibile e unico per plugin; la posizione non è specificata | Parziale [GAP] GAP-03 | [CPR]:427 | RF-36: non usato per `LIMET2_HOME` |

### 7.2 Marketplace, installazione e aggiornamento

| CAP | Area | Capacità | Supporto | Fonte | Uso |
| --- | --- | --- | --- | --- | --- |
| CAP-11 | Marketplace | Catalogo in `.github/plugin/marketplace.json`; la CLI cerca anche `marketplace.json`, `.plugin/` e `.claude-plugin/` | Sì | [CPR]:306, [CPR]:313, [CPR]:421 | MAP-02 |
| CAP-12 | Marketplace | Campi `name`, `owner` (obbligatorio), `plugins`, `metadata`; voci con `name`, `source`, `version`, `description`, `strict` e altri | Sì | [CPR]:354-382 | MAP-02 |
| CAP-13 | Marketplace | `source` relativo alla radice del repo (`./` facoltativo) oppure oggetto GitHub con `repo`, `ref`, `path`, `sha` | Sì | [CPR]:348, [CPR]:386-412 | MAP-02, RF-34 |
| CAP-14 | Installazione | `copilot plugin marketplace add` con `owner/repo[#ref]`, URL git HTTPS o SSH, cartella locale | Sì | [CPR]:22, [CPR]:98 | RF-01 |
| CAP-15 | Autenticazione | Su errore HTTPS la CLI riprova una volta con il token GitHub; per gli altri host non è documentato | Parziale [GAP] GAP-14 | [CPR]:103 | RF-01 (GitLab aziendale) |
| CAP-16 | Installazione | `copilot plugin install PLUGIN@MARKETPLACE` (altri formati: `OWNER/REPO`, `OWNER/REPO:PATH`, URL git, percorso locale); l'installazione diretta da percorso locale è deprecata e non disponibile quando si applica un'allowlist di marketplace | Sì | [CPR]:16, [CPR]:39-45; [CPC]:129 | RF-01 |
| CAP-17 | Gestione | `uninstall`, `list`, `update [--all]`, `enable`, `disable`; marketplace `list`, `browse`, `update`, `remove` | Sì | [CPR]:12-26 | RF-02, RF-30 |
| CAP-18 | Verifica | `copilot plugin list --json` | Sì | [CPR]:54 | RF-30, RF-37 |
| CAP-19 | Aggiornamento | `copilot plugin update [--all]`. Aggiornamento automatico a inizio sessione solo per i plugin first-party; un marketplace aggiunto dall'utente lo attiva con `autoUpdate: true` nella voce `extraKnownMarketplaces` delle impostazioni utente (ignorato a livello di repo); `COPILOT_AUTO_UPDATE=false` lo disattiva | Sì | [CPR]:76, [CPR]:82, [CPR]:87; [CLI-DOC] `topic:environment#environment-variables-2` | RF-34 |
| CAP-20 | Cache | I plugin installati stanno nella cache `installed-plugins`, da non usare per dati di runtime; un'installazione diretta da percorso locale va reinstallata per vedere le modifiche; i plugin di un marketplace locale (cartella) si caricano dal percorso reale con `/restart` | Sì | [CPR]:80, [CPR]:418, [CPR]:427; [CPC]:167-172 | RF-02, RF-16, AMB-02 |
| CAP-21 | Sviluppo | `--plugin-dir` carica un plugin da una cartella locale (ripetibile); `COPILOT_PLUGIN_DIR_ONLY` | Sì | [CLI-DOC] `flag:--plugin-dir`; [CLI-DOC] `topic:environment#environment-variables-6` | AMB-02 (UC-21) |
| CAP-22 | Percorsi | Plugin in `~/.copilot/installed-plugins/MARKETPLACE/PLUGIN-NAME` (o `_direct/`); cache dei marketplace in `~/.cache/copilot/marketplaces/` o `COPILOT_CACHE_HOME`; `COPILOT_HOME` sostituisce `--config-dir` | Sì | [CPR]:52, [CPR]:418-419 | RF-35, RF-37 |
| CAP-23 | Precedenze | Agenti e skill: vince il primo trovato e il plugin non ridefinisce quelli di progetto o personali; MCP: vince l'ultimo, `--additional-mcp-config` sopra tutti, built-in non ridefinibili | Sì | [CPR]:433-482 | MAP-08, MAP-09, MAP-17 (A16) |
| CAP-24 | Condivisione | `enabledPlugins` ed `extraKnownMarketplaces` in `.github/copilot/settings.json` del repo (installazione se la cartella è attendibile); le policy enterprise prevalgono | Sì | [CLI-DOC] `setting:enabledPlugins`; [CPC]:190; [CPR]:31-35 | RF-01 (opzionale) |

### 7.3 Agenti

| CAP | Area | Capacità | Supporto | Fonte | Uso |
| --- | --- | --- | --- | --- | --- |
| CAP-25 | Posizione | Agenti del plugin `NAME.agent.md` in `com.github.copilot/agents/` | Sì | [CPC]:73-83; [CPR]:156-164 | MAP-08 |
| CAP-26 | Frontmatter | `name`, `description` (obbligatoria), `target`, `tools`, `model`, `disable-model-invocation`, `user-invocable`, `mcp-servers`; prompt fino a 30.000 caratteri | Sì | [CA]:18-26, [CA]:31 | MAP-08 |
| CAP-27 | Tool | `tools` omesso o `["*"]` = tutti, `[]` = nessuno, nomi sconosciuti ignorati. Alias: `execute` (shell, Bash, powershell), `read` (Read), `edit` (Edit, MultiEdit, Write), `search` (Grep, Glob), `agent` (custom-agent, Task), `web`, `todo` | Sì | [CA]:46-67 | MAP-08 |
| CAP-28 | Tool MCP | Negli agenti i tool MCP si indicano con `server/tool` o `server/*` | Sì | [CA]:48-49 | MAP-08, MAP-41 |
| CAP-29 | Invocazione | Agente di plugin come `<plugin>:<agent>`, da `/agent` o `copilot --agent`; ID dal nome del file | Sì | [CLI-DOC] `topic:skills#skills-and-agents-from-plugins`; [CPR]:433-435 | MAP-39, RF-14 |
| CAP-30 | Da una skill | Una skill può solo chiedere al modello di delegare a un agente (alias `agent`); non esiste un campo dichiarativo come `subagent_type` | Parziale [DEDOTTO] | [CA]:61-67 | MAP-39 |

### 7.4 Skill

| CAP | Area | Capacità | Supporto | Fonte | Uso |
| --- | --- | --- | --- | --- | --- |
| CAP-31 | Frontmatter | `name` (obbligatorio, minuscolo con trattini, di norma come la cartella), `description` (obbligatoria), `license`, `allowed-tools` (pre-approva i tool; ometterlo non garantisce una richiesta di conferma) | Parziale [GAP] GAP-11 | [SK]:8, [SK]:22-34, [SK]:76, [SK]:87 | MAP-36, MAP-37 |
| CAP-32 | Invocazione | `/<nome>` nel prompt o scelta automatica del modello in base alla `description`; skill di plugin come `/<plugin>:<skill>` | Sì | [SK]:126-131; [CLI-DOC] `topic:skills#running-a-skill-yourself` | MAP-09, RF-03, RF-19 |
| CAP-33 | Gestione | `/skills list\|get\|add\|reload\|remove`, `copilot skill` | Sì | [SK]:116, [SK]:136-152 | RF-30 |
| CAP-34 | Deduplicazione | Skill deduplicate per `name`; quelle di progetto e personali prevalgono; le skill prevalgono sui comandi `.claude/commands` | Sì | [CPR]:433-435, [CPR]:466-474 | A16 (`limet-cerebro`), RF-29 |
| CAP-35 | File | I file nella cartella della skill sono disponibili all'invocazione; non è documentato come risolvere script condivisi fuori da quella cartella | Parziale [GAP] GAP-06 | [SK]:64 | MAP-20, MAP-22, MAP-35 |
| CAP-36 | Argomenti | `$ARGUMENTS` = testo dopo `/<nome>`; `$0`, `$1` = parole | Sì | [CLI-DOC] `topic:skills#running-a-skill-yourself` | MAP-38 |

### 7.5 Comandi e shell

| CAP | Area | Capacità | Supporto | Fonte | Uso |
| --- | --- | --- | --- | --- | --- |
| CAP-37 | Shell | `!comando` esegue un comando dell'utente e ne aggiunge l'output alla conversazione; su Windows usa PowerShell `-NoProfile -NoLogo` | Sì | [CLI-DOC] `topic:input#shell-commands` | MAP-35, RF-17 |
| CAP-38 | `/goal` | `/goal` è alias di `/autopilot` (obiettivo da perseguire in autonomia, `--max-ai-credits`): non valuta una condizione a ogni stop | No (come equivalente) | [CLI-DOC] `command:/autopilot` | MAP-34, RF-23 |
| CAP-39 | Verifica | `/plugin list`, `/agent`, `/skills list` in sessione; `/env` | Sì | [CPC]:146-160; [CLI-DOC] `command:/env` | RF-30 |
| CAP-40 | Comandi | `com.github.copilot/commands/` nel plugin; `.claude/commands/*.md` diventano slash command; i comandi built-in prevalgono | Sì | [CPR]:156-164; [CLI-DOC] `topic:skills#commands-and-prompt-files` | Non usato: bastano le skill [DEDOTTO] |

### 7.6 Hook

| CAP | Area | Capacità | Supporto | Fonte | Uso |
| --- | --- | --- | --- | --- | --- |
| CAP-41 | Fonti | Hook da policy, `.github/hooks/` del repo, utente, impostazioni del repo (compreso `.claude/settings.json`) e plugin; `strictPluginOnlyCustomization` | Sì | [HR]:19-26, [HR]:58 | MAP-10, RF-29 |
| CAP-42 | Schema | `{"version": 1, "hooks": {evento: [...]}}` con `type`, `bash`, `powershell`, `command` (vale per entrambi), `cwd`, `env`, `timeoutSec` (default 30, alias `timeout`), `matcher` | Sì | [HR]:119-135, [HR]:161-172 | MAP-10 |
| CAP-43 | Schema | `exec` + `args`: solo CLI, senza shell | Sì | [HR]:137-159 | MAP-10 (non adatto al wrapper) |
| CAP-44 | Piattaforme | `bash` su macOS/Linux, `powershell` su Windows, override `windows`/`linux`/`osx`; con il solo `bash` anche Windows usa bash. cwd = radice del repo salvo `cwd`; per i percorsi relativi `$COPILOT_HOOK_DIR` | Sì | [CLI-DOC] `topic:hooks#writing-a-hook-file` | MAP-10, RF-24 |
| CAP-45 | Windows | `COPILOT_BASH_PATH`: su Windows gli hook command usano il bash del PATH | Sì | [CLI-DOC] `topic:environment#environment-variables-2` | RF-24: serve il campo `powershell` |
| CAP-46 | Eventi | `sessionStart`, `userPromptSubmitted`, `userPromptTransformed`, `preToolUse`, `postToolUse`, `postToolUseFailure`, `agentStop`, `preCompact` e altri | Sì | [HR]:283-298 | MAP-11…MAP-16 |
| CAP-47 | Payload | Formato camelCase e formato PascalCase con campi snake_case e matcher Claude (bash/powershell → Bash, view → Read, create → Write, edit/str_replace_editor/apply_patch → Edit, task → Agent) | Sì | [HR]:302-305, [HR]:462-474, [HR]:479-501 | MAP-10, RF-29 |
| CAP-48 | sessionStart | Input con `cwd` e origine; unico output usato: `additionalContext` | Sì | [HR]:317-352 | MAP-11 |
| CAP-49 | userPromptSubmitted | Input `prompt`, `cwd`; [HR] dice che l'output degli hook command è scartato (`modifiedPrompt` solo SDK); [CLI-DOC] dice che può aggiungere `additionalContext` | Parziale [GAP] GAP-16 | [HR]:384-420; [CLI-DOC] `topic:hooks#what-a-hook-receives-and-returns` | MAP-12, MAP-16 |
| CAP-50 | userPromptTransformed | Evento dopo la trasformazione del prompt; non è chiaro se gli hook command ne usano l'output | [GAP] GAP-05 | [HR]:422-446 | Ripiego per MAP-12 |
| CAP-51 | preToolUse | Input `toolName`, `toolArgs` (tipo `unknown`). Output `permissionDecision` allow/deny/ask, motivo, `modifiedArgs`. `ask` diventa deny nel cloud e in autopilot | Parziale [GAP] GAP-04 | [HR]:450-459, [HR]:739-749 | MAP-13 (Q-23) |
| CAP-52 | Errori | preToolUse è fail-closed: crash o exit non-zero negano la chiamata; exit 2 = deny; un timeout lascia proseguire | Sì | [HR]:504, [HR]:903-914; [CLI-DOC] `topic:hooks#what-a-hook-receives-and-returns` | MAP-13, RF-25 |
| CAP-53 | postToolUse | Input `toolName`, `toolArgs` (`unknown`), risultato; output `additionalContext` (max 10 KB). I campi degli argomenti di edit/create non sono documentati | Parziale [GAP] GAP-01 | [HR]:508-540, [HR]:770-792 | MAP-14 |
| CAP-54 | postToolUseFailure | Evento dopo un tool fallito | Sì | [HR]:543-570 | Non usato |
| CAP-55 | agentStop | `decision: block` + `reason` forza un altro turno; protezione dopo 8 | Sì | [HR]:572-599, [HR]:751-768 | MAP-16 (evitato) |
| CAP-56 | preCompact | Evento documentato con il solo input (`trigger` manual/auto, `customInstructions`); nessun output documentato, quindi nessun modo noto di reiniettare contesto | No [GAP] GAP-02 | [HR]:291, [HR]:710-737 | MAP-15 |
| CAP-57 | Matcher | Regex sul nome intero del tool; nomi dei tool CLI (bash, powershell, view, create, edit, apply_patch, …) | Sì | [HR]:794, [HR]:874-901; [CLI-DOC] `topic:hooks#writing-a-hook-file` | MAP-13, MAP-14 |
| CAP-58 | Sandbox | Con la sandbox attiva gli hook seguono le regole dei comandi shell dell'agente; un hook di plugin può leggere la propria cartella e scrivere in `$COPILOT_PLUGIN_DATA`; `cwd` ed `env` non allargano l'accesso. Non è esplicito se può scrivere nei file del progetto (TASK_LIST) | Parziale [GAP] GAP-13 | [HR]:202-211 | MAP-14, MAP-15 |
| CAP-59 | Output | stdout = un solo oggetto JSON | Sì | [HR]:200 | MAP-10 |
| CAP-60 | Disattivazione | `disableAllHooks` | Sì | [HR]:916-940 | RF-29 (§8.4) |
| CAP-61 | Variabili | Negli hook: `COPILOT_PROJECT_DIR`, `COPILOT_PLUGIN_ROOT`, `COPILOT_PLUGIN_DATA`, `COPILOT_HOOK_DIR`, `COPILOT_HOOK_DEPTH`; esistono alias `PLUGIN_ROOT` e `CLAUDE_*` | Sì | [CLI-ENV]; [CLI-DOC] `topic:environment#environment-variables-13` | MAP-42 (alias non usati) |

### 7.7 MCP, istruzioni, permessi, compatibilità, VS Code e sessioni

| CAP | Area | Capacità | Supporto | Fonte | Uso |
| --- | --- | --- | --- | --- | --- |
| CAP-62 | Fonti MCP | `~/.copilot/mcp-config.json`; `.mcp.json` o `.github/mcp.json` del workspace (solo cartelle attendibili); plugin; `--additional-mcp-config`. Vince l'ultimo; `.vscode/mcp.json` non è letto | Sì | [CLI-DOC] `topic:mcp#configuration-files`; [CPR]:437-441, [CPR]:479-481 | MAP-04 |
| CAP-63 | Nomi dei tool MCP | Negli agenti `server/tool`; nella CLI compaiono come `<server>-<tool>`; in VS Code non documentato | Parziale [GAP] GAP-07 | [CA]:48; [CLI-LOC] | MAP-41 |
| CAP-64 | cwd MCP | `${COPILOT_SESSION_CWD}` documentato per LSP e MCP locali; non è chiaro se si espande nel `mcp.json` di un plugin né quale cwd ha il server senza `cwd` | Parziale [GAP] GAP-09, GAP-10 | [CLI-DOC] `topic:environment#environment-variables-13` | MAP-17 |
| CAP-65 | Istruzioni | File letti: `$HOME/.copilot/copilot-instructions.md`, `.github/copilot-instructions.md`, `.github/instructions/**/*.instructions.md`, `AGENTS.md`, `CLAUDE.md`, `.claude/CLAUDE.md`, `GEMINI.md`, `COPILOT_CUSTOM_INSTRUCTIONS_DIRS`. Si sommano senza precedenza | Sì | [CI]:11-22, [CI]:30 | MAP-06, MAP-07, MAP-43, RF-29 |
| CAP-66 | Istruzioni | Riferimenti `@percorso`; percorsi assoluti e `~/` non caricati; le modifiche valgono in una sessione nuova o ripresa | Sì | [CI]:48-50, [CI]:108 | MAP-43 (BUG-37) |
| CAP-67 | Regole del plugin | `com.github.copilot/rules/` è un componente del plugin; il caricamento in ogni sessione si verifica con `/env` (RF-05) | Parziale [DEDOTTO] | [CPR]:156-164; [CPC]:67 | MAP-06 |
| CAP-68 | Permessi | `--allow-tool` e `--deny-tool` con pattern; deny prevale anche su allow-all; `COPILOT_ALLOW_ALL` | Sì | [CLI-DOC] `topic:permissions#tool-rules`; [CLI-ENV] | Q-23, GAP-04 |
| CAP-69 | Compatibilità | La CLI installa plugin e marketplace `.claude-plugin`, passa `CLAUDE_PLUGIN_ROOT`/`CLAUDE_PLUGIN_DATA` agli hook, esegue eventi PascalCase con matcher Claude e legge `.claude/settings.json` e `.claude/settings.local.json` del repo (hook, `enabledPlugins`, `extraKnownMarketplaces`), oltre a `.claude/skills/`, `.claude/agents/`, `.claude/commands/`, `.claude/rules/` | Sì (rischio di doppia esecuzione) | [CLI-DOC] `topic:config#claude-code-plugins-skills-hooks-and-settings`; [HR]:24 | RF-29, §8.4 |
| CAP-70 | VS Code | Agent plugins con `chat.plugins.enabled`; formati Agent Plugins, Copilot, Claude, OpenPlugin; rileva i plugin della CLI in `~/.copilot/installed-plugins/`; marketplace privati; deep link `vscode://chat-plugin/install`; `${PLUGIN_ROOT}`/`${PLUGIN_DATA}`; skill kebab-case come la cartella | Sì | [VSC-AP]; [VSC-REF] | RF-35 |
| CAP-71 | VS Code | Hook di plugin, `COPILOT_PLUGIN_ROOT`, nomi dei tool MCP e nome del comando della skill non documentati | [GAP] GAP-07, GAP-08, GAP-15 | [VSC-AP]; [VSC-REF] | RF-35 |
| CAP-72 | Sessioni | `copilot sessions list --json`: formato non documentato | [GAP] GAP-12 | [CLI-HELP] | Decisione C5 (UI-04) |

---

## 8. Mappatura Claude Code → GitHub Copilot

Classi (legenda in §0.3):
- **1:1**: stesso meccanismo, contenuto invariato salvo nomi.
- **Adattamento**: esiste un meccanismo equivalente, servono modifiche.
- **Non replicabile**: nessun equivalente; si indica l'alternativa.

Le fonti Copilot rimandano alle CAP di §7. I difetti BUG sono in §11.1, i GAP in §11.2.

### 8.1 Componenti

| ID | Componente LIMET2 | Meccanismo Claude Code | Corrispettivo Copilot | Classe | Modifica o alternativa | Fonte Copilot | RF |
| --- | --- | --- | --- | --- | --- | --- | --- |
| MAP-01 | CMP-003 `.claude-plugin/plugin.json:1-13` | Manifest `.claude-plugin/plugin.json` | `plugin.json` alla radice del plugin con `$schema` Agent Plugins 1.0.0 | Adattamento | `name` `limet2-copilot` (A1); `description` senza Claude; `version` = tag git; niente `icon` e `network` (MAP-03, MAP-40) | [CPR]:109-141; [CPC]:27-46 | RF-01, RF-33, RF-34 |
| MAP-02 | CMP-002 `.claude-plugin/marketplace.json:1-16` (source `./` a `:12`) | Marketplace Claude nel repo | `.github/plugin/marketplace.json` alla radice del repo; plugin in `plugins/limet2-copilot/` | Adattamento | Marketplace `limet2-marketplace` (A3), `owner` obbligatorio, `source` relativo. Nessuna cartella `.claude-plugin/`, anche se la CLI la cercherebbe (RF-33) | [CPR]:306-382, [CPR]:421 | RF-01, RF-33 |
| MAP-03 | CMP-001 `.claude-plugin/icon.png`; `.claude-plugin/plugin.json:5` | Campo `icon` | Nessun campo icona | Non replicabile | Icona riusata come favicon della dashboard e logo delle guide | [CPR]:119-132 | RF-39 |
| MAP-04 | CMP-004 `.mcp.json:1-16` (`py` a `:4`, percorsi relativi a `:5` e `:13`) | `.mcp.json` alla radice, percorsi relativi alla cwd | `mcp.json` alla radice del plugin con `$schema` MCP; per ogni server `"command": "uv"`, `"args": ["run","--no-project","--quiet","--python","3.12","${PLUGIN_ROOT}/mcp/launch.py","cerebro"]` (idem `db`, `graphify`) | Adattamento | `launch.py` (solo libreria standard) avvia il Python del venv in `LIMET2_HOME`; corregge BUG-12, BUG-14, BUG-38 | [CPC]:98-121; [CPR]:147-152, [CPR]:425 | RF-15, RF-47, RF-48 |
| MAP-05 | CMP-005 `pyproject.toml:1-29` (dipendenze `:10-24`) | `pip install -e .` nel Python di sistema | `pyproject.toml` + `uv.lock`; venv creato dal setup con `uv sync --frozen --no-dev` | Adattamento | Versioni fissate, compreso `graphifyy[mcp]==0.9.32` | — (uv: [UV-ENV], [UV-LOC]) | RF-48 |
| MAP-06 | CMP-006 `CLAUDE.md:5-12` | `CLAUDE.md` del plugin come regole sempre attive | `com.github.copilot/rules/limet-rules.md` | Adattamento | Regola di approvazione unica (A4, BUG-17); nessun riferimento a Claude | [CPR]:156-164; [CPC]:67 (CAP-67) | RF-05, RF-28 |
| MAP-07 | CMP-006 `CLAUDE.md:25-54`; CMP-007 `AGENTS.md:1-78`; CMP-008 `.github/copilot-instructions.md:1-78` | Blocchi CEREBRO/GRAPHIFY del repo di sviluppo, con `C:\Progetti\CEREBRO` e `mcp__cerebro__…` (`AGENTS.md:8`, `AGENTS.md:14`) | Un solo `AGENTS.md` nel repo di sviluppo, non distribuito nel plugin | Adattamento | Rimossi percorso esterno e prefisso `mcp__` (BUG-30); un solo file perché Copilot somma le istruzioni (CAP-65) | [CI]:11-22, [CI]:30 | RF-26, RF-47 |
| MAP-08 | CMP-009 `agents/limet-analyzer.md:1-34`; CMP-010 `agents/limet-gate.md:1-39`; CMP-011 `agents/limet-writer.md:1-27` (`tools` a `:4`) | Subagenti con `tools: Read, Grep, Glob[, Write]` | `com.github.copilot/agents/<nome>.agent.md`: analyzer e writer `read, search, edit`; gate `read, search` + `cerebro/cerebro_search` | Adattamento | Lingua da `LIMET2_HOME/config.yaml` (oggi `agents/limet-analyzer.md:31`); `description` obbligatoria | [CPC]:73-83; [CA]:18-26, [CA]:46-67 | RF-13, RF-21 |
| MAP-09 | CMP-012…018 `skills/*/SKILL.md` (es. `skills/limet-new/SKILL.md:1-6`) | Skill `skills/<nome>/SKILL.md` | Stessa struttura alla radice del plugin | 1:1 | Il formato resta; il testo cambia dove indicato da MAP-17, MAP-35, MAP-36, MAP-39 e per i percorsi (RF-31) | [CPC]:67, [CPC]:85-96; [SK]:22-34 | RF-03, RF-04 |
| MAP-10 | CMP-019 `hooks/hooks.json:1-72` | Eventi PascalCase, `"$CLAUDE_PLUGIN_ROOT/hooks/x.sh"` (`hooks/hooks.json:8`), script bash | `com.github.copilot/hooks/hooks.json` con `version: 1`, eventi camelCase, campi `bash` e `powershell`, `timeoutSec`; un solo `hooks/limet_hook.py <evento>` lanciato con uv dentro un wrapper fail-safe | Adattamento | `exec`/`args` non adatti al wrapper perché senza shell [DEDOTTO]; senza `powershell` Windows userebbe bash (CAP-44) | [HR]:119-172; [CPR]:163; [CLI-DOC] `topic:hooks#writing-a-hook-file` | RF-24, RF-25 (A6) |
| MAP-11 | CMP-025 `hooks/resume.sh:18-52` | SessionStart con `hookSpecificOutput.additionalContext` (`hooks/resume.sh:44-49`) | `sessionStart` con `additionalContext` | Adattamento | Ciclo attivo dalla funzione unica di `lib/limet2` | [HR]:317-352 | RF-08 |
| MAP-12 | CMP-022 `hooks/intent.sh:18-64` | UserPromptSubmit con `additionalContext` | `userPromptSubmitted` con `additionalContext` | Adattamento | [GAP] GAP-16. Ripiego: `description` delle skill + regola sempre attiva; progetto dal registry per prefisso di root | [HR]:384-420; [CLI-DOC] `topic:hooks#what-a-hook-receives-and-returns` | RF-09, RF-10 |
| MAP-13 | CMP-021 `hooks/guardrail.sh:1-40` | PreToolUse con matcher `Bash` (`hooks/hooks.json:27`), exit 2 + stderr | `preToolUse` con matcher `bash\|powershell`, JSON `permissionDecision: deny` con motivo | Adattamento | Forme PowerShell equivalenti; eccezioni intercettate, perché un crash nega la chiamata (CAP-52) | [HR]:450-504, [HR]:739-749, [HR]:903-914 | RF-06, RF-25 |
| MAP-14 | CMP-020 `hooks/changelog.sh:14-74` | PostToolUse con matcher `Edit\|Write` (`hooks/hooks.json:39`), `tool_input.file_path` (`hooks/changelog.sh:22`) | `postToolUse` con matcher `edit\|create\|apply_patch` | Adattamento | Riconosce "Registro modifiche" e "Change log" (BUG-01); scrittura atomica; riga idempotente. [GAP] GAP-01, GAP-13 | [HR]:202-211, [HR]:508-540, [HR]:874-901 | RF-07, RF-29 |
| MAP-15 | CMP-023 `hooks/precompact.sh:20-58` | PreCompact con `additionalContext` | `preCompact` esiste, ma nessun output è documentato | Non replicabile | Snapshot in `limet/.state/` del progetto, reiniettato dall'hook di prompt; regola "dopo la compattazione esegui `limet-status`". [GAP] GAP-02 | [HR]:710-737 | RF-11 |
| MAP-16 | CMP-024 `hooks/reminder.sh:12-44` | Stop con `additionalContext`, che rilancia il modello (BUG-13) | `agentStop` con `block` forza un turno: non si usa. Promemoria nell'hook di prompt + skill `limet-status` | Adattamento | Nessun turno extra (OPT-17, Q-07) | [HR]:572-599, [HR]:751-768 | RF-12, RF-44 |
| MAP-17 | CMP-033 `mcp/cerebro/server.py:1-258` (tool `:140-180`); CMP-012 `skills/cerebro/SKILL.md:1-85` | Server MCP stdio + skill `cerebro` | Server `cerebro` del plugin con `cerebro_search`, `cerebro_count`, `cerebro_list` (proposta Q-17); skill `limet-cerebro` (A16) | Adattamento | Progetto dal prefisso di root registrato più lungo + parametro `project`; niente `cerebro_ingest`/`cerebro_register` per l'agente (BUG-03, BUG-18); `/api/embed` (BUG-32); niente `py`, Docker e CEREBRO esterni nella skill (`skills/cerebro/SKILL.md:14-16`, `skills/cerebro/SKILL.md:66`) | [CPC]:98-121; [CA]:48-49 | RF-15, RF-32, RF-47, RF-50 |
| MAP-18 | CMP-034 `mcp/db/server.py:1-191` (regex `:26-30`, `ROW_LIMIT` `:61`, `_db_for` `:64-71`) | Server MCP `db` (`.mcp.json:11-14`) | Server `db` in `mcp.json`, avviato da `launch.py` | Adattamento | Sessione in sola lettura, `statement_timeout`, LIMIT esterno, errore esplicito se il progetto non ha `db`; configurazione da `LIMET2_HOME` | [CPC]:98-121 | RF-15, RF-20 |
| MAP-19 | CMP-004 `.mcp.json:7-10` | `graphify-mcp` dal PATH | Server `graphify` avviato da `launch.py` con l'eseguibile del venv (`graphifyy[mcp]==0.9.32`) | Adattamento | Mai dal PATH (A11, BUG-34); grafi rigenerati (A15) | [CPC]:98-121 | RF-15, RF-47 |
| MAP-20 | CMP-026 `mcp/cerebro/doc_to_markdown.py:1-187`; CMP-027 `mcp/cerebro/ingest_docs.py:1-449`; CMP-029 `mcp/cerebro/project_config.py:1-106`; CMP-030 `mcp/cerebro/query_qdrant.py:1-195`; CMP-031 `mcp/cerebro/register_project.py:1-233`; CMP-032 `mcp/cerebro/serve_images.py:1-37` | Script lanciati con `py` dalla radice del repo | Libreria `lib/limet2/` del plugin + comandi `uv run` documentati; stato in `LIMET2_HOME` | Adattamento | Corregge BUG-04, BUG-24, BUG-25, BUG-32, BUG-36, BUG-39, BUG-40; prestazioni da `PROPOSTE-EVOLUTIVE.md` §3 | [CPR]:427 (motivo per non usare `PLUGIN_DATA`) | RF-16, RF-36, RF-47, RF-50 |
| MAP-21 | CMP-028 `mcp/cerebro/limet_rag.py:1-54` (import inesistente `:17`) | Non referenziato | Nessuno | Non replicabile | Non si porta: lo copre `cerebro_search` (OOS-05, Q-16) | — | RF-15 |
| MAP-22 | CMP-036 `scripts/run-tests.sh:1-57` | Script bash lanciato con `!bash` | `scripts/run_tests.py` del plugin (Python, Windows e Ubuntu) | Adattamento | Stessa semantica OK/FAIL/60 righe; ciclo attivo dalla funzione unica | [CLI-DOC] `topic:input#shell-commands` | RF-17 |
| MAP-23 | CMP-037 `config/config.yaml:1-12`; CMP-038 `config/config.local.example.yaml:1-17`; CMP-039 `config/loader.py:1-58` | YAML nella radice del plugin | `LIMET2_HOME/config.yaml` + `secrets.yaml`; `lib/limet2/config.py` | Adattamento | CFG-01…08; errori YAML segnalati (BUG-25); infrastruttura globale (BUG-24) | [CPR]:418 (copia in cache) | RF-16, RF-20, RF-36, RF-40 |
| MAP-24 | CMP-035 `mcp/projects.example.json:1-2`; registry `mcp/projects.json` (`mcp/cerebro/project_config.py:16`) | Registry nella cartella del plugin | `LIMET2_HOME/projects.json`, vuoto al primo uso | Adattamento | Nessuna importazione da `C:\software\cerebro` né da `mcp/projects.json` (A14, OOS-14); scrittura atomica | — | RF-16, RF-36 |
| MAP-25 | CMP-040 `dashboard/backend/server.py:1-545` | FastAPI su `127.0.0.1:8787`, CORS `*`, operazioni sincrone | Backend TO-BE con token, controllo `Host`, niente CORS, job in background | Adattamento | Corregge BUG-05, BUG-06, BUG-15, BUG-28, BUG-29, BUG-34 | — | RF-18, RF-39…RF-42 |
| MAP-26 | CMP-042…059 `dashboard/frontend/**` | React/Vite, build all'avvio | Nuova UI (FEV-05) distribuita già compilata (A8) | Adattamento | Testi solo Copilot; comandi `/limet2-copilot:<skill>` | — | RF-18, RF-19, RF-39 |
| MAP-27 | CMP-041 `dashboard/run.py:1-162` | Python di sistema, `pip install -e .`, Docker Qdrant, `ollama pull`, build npm | Avvio con `uv run --no-project`: controlla venv e impronta di `uv.lock`, avvia il Qdrant nativo; niente Docker né npm | Adattamento | Corregge BUG-35; installazione nel setup (RF-48, A12) | — | RF-39, RF-48 |
| MAP-28 | CMP-074…079 `guides/{it,en}/*.html` | 3 guide SPA servite dalla dashboard (`dashboard/backend/server.py:506-521`) | Pagine HTML IT/EN generate da Markdown (DOC-01…07) | Adattamento | Solo Copilot CLI e VS Code | — | RF-22, RF-43 |
| MAP-29 | CMP-061 `README.md`; CMP-062 `INSTALL.md`; CMP-063…073 `docs/*.md` | Documentazione per Claude Code | README e INSTALL del nuovo repo, `CONTRIBUTING.md`, guide utente HTML | Adattamento | Corregge BUG-07, BUG-08, BUG-22, BUG-26 | [CPR]; [CPC] (comandi di installazione) | RF-30, RF-33 |
| MAP-30 | CMP-080 `limet/FRAMEWORK_MANUAL.md`; CMP-081 `limet/MASTER_INDEX.md`; CMP-082 `limet/ONBOARDING_CHECKLIST.md` | Manuali del framework | Riscritti per Copilot (`/limet2-copilot:…`, `!` + `run_tests.py`) | Adattamento | Sostituisce l'installazione di `limet/FRAMEWORK_MANUAL.md:12-17` | — | RF-33, RF-43 |
| MAP-31 | CMP-103…107 `tests/*.py` | pytest che lancia gli `.sh` (serve bash) | pytest in Python su hook, MCP, libreria e dashboard; test del changelog (BUG-21) | Adattamento | Eseguiti in AMB-02 | — | RF-46, RF-49 |
| MAP-32 | CMP-108 `.gitignore:1-39`; CMP-109 `.graphifyignore:1-3` | — | `.gitignore` del nuovo repo con `dist/` e HTML generati **committati** e `.dev-home/` ignorato; `.graphifyignore` riusato [DEDOTTO] | Adattamento | — | — | RF-39 (A8), RF-49 |
| MAP-33 | CMP-110 `LICENSE:1-21` | — | Stesso file | 1:1 | — | — | — |
| MAP-34 | `/goal` in `docs/SUBAGENTS.md:58-72` (CMP-073) | Funzione nativa `/goal` con valutatore rapido | Nessun equivalente: `/goal` = `/autopilot` (CAP-38) | Non replicabile | `limet-gate` invocato a fine task + esito dei test registrato dall'utente; `/autopilot` solo opzionale e documentato | [CLI-DOC] `command:/autopilot` | RF-23 |
| MAP-35 | `!bash scripts/run-tests.sh` in `skills/limet-test/SKILL.md:19`, `hooks/reminder.sh:36-37`, `limet/FRAMEWORK_MANUAL.md:37` | `!` con bash e percorso relativo o `CLAUDE_PLUGIN_ROOT` | `!` di Copilot CLI (PowerShell su Windows) + `uv run … "<plugin>/scripts/run_tests.py" <comando>` con percorso risolto [DEDOTTO] | Adattamento | Percorso indipendente dalla cwd. [GAP] GAP-06 | [CLI-DOC] `topic:input#shell-commands` | RF-17, RF-31 |
| MAP-36 | `allowed-tools` in `skills/limet-new/SKILL.md:5`, `skills/limet-task/SKILL.md:5`, `skills/limet-archive/SKILL.md:5` (con `Bash`), `skills/limet-analyze/SKILL.md:5` (con `Agent`) | Pre-approvazione dei tool | `allowed-tools` pre-approva (CAP-31) | Adattamento | Omesso o con soli tool di lettura, così ogni scrittura chiede conferma. [GAP] GAP-11 | [SK]:8, [SK]:76, [SK]:87 | RF-28 |
| MAP-37 | `user-invocable: true` (es. `skills/limet-new/SKILL.md:4`) | Skill invocabile come `/<nome>` | Skill invocabile come `/<plugin>:<skill>` | 1:1 | Il campo non compare in [SK]: l'invocazione con `/` è già il comportamento normale [DEDOTTO] | [SK]:128-131; [CLI-DOC] `topic:skills#skills-and-agents-from-plugins` | RF-03 |
| MAP-38 | `$ARGUMENTS` (`skills/limet-new/SKILL.md:8-11`, `skills/limet-task/SKILL.md:8-10`) | Sostituzione degli argomenti | `$ARGUMENTS`, `$0`, `$1` | 1:1 | — | [CLI-DOC] `topic:skills#running-a-skill-yourself` | RF-03 |
| MAP-39 | `skills/limet-analyze/SKILL.md:18` (`subagent_type limet:limet-analyzer`) | Tool Agent con `subagent_type` | Delega all'agente `limet2-copilot:limet-analyzer` (alias `agent`/tool `task`) [DEDOTTO] | Adattamento | Anche writer e gate invocati in modo esplicito (A5, BUG-19) | [CA]:61-67; [CLI-DOC] `topic:skills#skills-and-agents-from-plugins` | RF-13, RF-14 |
| MAP-40 | `.claude-plugin/plugin.json:12` (`network.hosts`) | Dichiarazione degli host di rete | Nessun campo | Non replicabile | Host locali (Qdrant, Ollama, dashboard su `127.0.0.1`) elencati nella documentazione e controllati dal doctor | [CPR]:119-130 | RF-37 |
| MAP-41 | Nome `mcp__cerebro__cerebro_search` in `AGENTS.md:14`, `CLAUDE.md:31`, `.github/copilot-instructions.md:14`; nome dei tool in CMP-033 | Prefisso `mcp__server__tool` | Agenti `cerebro/cerebro_search` (CAP-28); CLI `cerebro-cerebro_search` [CLI-LOC] | Adattamento | Istruzioni e skill nominano il tool senza prefisso (`cerebro_search`). [GAP] GAP-07 | [CA]:48-49; [CLI-LOC] | RF-26 |
| MAP-42 | `CLAUDE_PLUGIN_ROOT` in `hooks/hooks.json:8` (e righe analoghe), `hooks/intent.sh:20`, `hooks/reminder.sh:34`, `mcp/db/server.py:21`, `dashboard/backend/server.py:28` | Variabile Claude | `COPILOT_PLUGIN_ROOT` negli hook; `${PLUGIN_ROOT}` in `mcp.json`; fuori dagli hook percorso da `__file__` + `LIMET2_HOME` | Adattamento | Alias `CLAUDE_*` mai usati (RF-33); BUG-09 | [CLI-DOC] `topic:environment#environment-variables-13`; [CPR]:152 | RF-31, RF-33 |
| MAP-43 | `mcp/cerebro/register_project.py:167-195` (`--tool claude\|copilot\|both`, blocchi `:32-65`) | Blocchi in `CLAUDE.md` e/o `.github/copilot-instructions.md` del target | `--target copilot` (default, `.github/copilot-instructions.md`) o `agents` (`AGENTS.md`); niente `CLAUDE.md` | Adattamento | I blocchi nominano i tool MCP; nessun percorso assoluto né CLI `graphify` (BUG-37); un solo file per evitare duplicati (CAP-65) | [CI]:11-22, [CI]:30, [CI]:50 | RF-26 |

#### 8.1.1 Controllo di copertura CMP → MAP

| CMP | Percorso | MAP o esclusione |
| --- | --- | --- |
| CMP-001 | `.claude-plugin/icon.png` | MAP-03 |
| CMP-002 | `.claude-plugin/marketplace.json` | MAP-02 |
| CMP-003 | `.claude-plugin/plugin.json` | MAP-01, MAP-40 |
| CMP-004 | `.mcp.json` | MAP-04, MAP-19 |
| CMP-005 | `pyproject.toml` | MAP-05 |
| CMP-006 | `CLAUDE.md` | MAP-06, MAP-07, MAP-41 |
| CMP-007, CMP-008 | `AGENTS.md`, `.github/copilot-instructions.md` | MAP-07, MAP-41 |
| CMP-009 | `agents/limet-analyzer.md` | MAP-08, MAP-39 |
| CMP-010, CMP-011 | `agents/limet-gate.md`, `agents/limet-writer.md` | MAP-08 |
| CMP-012 | `skills/cerebro/SKILL.md` | MAP-09, MAP-17 |
| CMP-013 | `skills/limet-analyze/SKILL.md` | MAP-09, MAP-36, MAP-37, MAP-39 |
| CMP-014, CMP-015 | `skills/limet-archive/SKILL.md`, `skills/limet-bug/SKILL.md` | MAP-09, MAP-36, MAP-37 |
| CMP-016, CMP-017 | `skills/limet-new/SKILL.md`, `skills/limet-task/SKILL.md` | MAP-09, MAP-36, MAP-37, MAP-38 |
| CMP-018 | `skills/limet-test/SKILL.md` | MAP-09, MAP-35, MAP-36, MAP-37 |
| CMP-019 | `hooks/hooks.json` | MAP-10, MAP-42 |
| CMP-020 | `hooks/changelog.sh` | MAP-14 |
| CMP-021 | `hooks/guardrail.sh` | MAP-13 |
| CMP-022 | `hooks/intent.sh` | MAP-12, MAP-42 |
| CMP-023 | `hooks/precompact.sh` | MAP-15 |
| CMP-024 | `hooks/reminder.sh` | MAP-16, MAP-35, MAP-42 |
| CMP-025 | `hooks/resume.sh` | MAP-11 |
| CMP-026, CMP-027, CMP-030, CMP-032 | `doc_to_markdown.py`, `ingest_docs.py`, `query_qdrant.py`, `serve_images.py` | MAP-20 |
| CMP-028 | `mcp/cerebro/limet_rag.py` | MAP-21 |
| CMP-029 | `mcp/cerebro/project_config.py` | MAP-20, MAP-24 |
| CMP-031 | `mcp/cerebro/register_project.py` | MAP-20, MAP-43 |
| CMP-033 | `mcp/cerebro/server.py` | MAP-17, MAP-41 |
| CMP-034 | `mcp/db/server.py` | MAP-18, MAP-42 |
| CMP-035 | `mcp/projects.example.json` | MAP-24 |
| CMP-036 | `scripts/run-tests.sh` | MAP-22, MAP-35 |
| CMP-037…039 | `config/config.yaml`, `config/config.local.example.yaml`, `config/loader.py` | MAP-23 |
| CMP-040 | `dashboard/backend/server.py` | MAP-25, MAP-42 |
| CMP-041 | `dashboard/run.py` | MAP-27 |
| CMP-042…059 | `dashboard/frontend/**` | MAP-26 |
| CMP-060 | `dashboard/frontend/bash.exe.stackdump` | Escluso (OOS-09) |
| CMP-061, CMP-062 | `README.md`, `INSTALL.md` | MAP-29 |
| CMP-063…072 | `docs/*.md` | MAP-29 |
| CMP-073 | `docs/SUBAGENTS.md` | MAP-29, MAP-34 |
| CMP-074…079 | `guides/{it,en}/*.html` | MAP-28 |
| CMP-080…082 | `limet/*.md` | MAP-30 |
| CMP-083 | `docs-limet/architecture/GRAPH_REPORT.md` | Escluso, rigenerato (OOS-06, A15) |
| CMP-084…102 | `limet/archive/**`, `limet/changes/**` | Esclusi (OOS-06) |
| CMP-103…107 | `tests/*.py` | MAP-31 |
| CMP-108, CMP-109 | `.gitignore`, `.graphifyignore` | MAP-32 |
| CMP-110 | `LICENSE` | MAP-33 |

CMP non coperti: **0** (107 coperti da MAP, 3 righe di esclusione: CMP-060, CMP-083, CMP-084…102).

### 8.2 Funzionalità

| ID | FUN | Funzionalità | Classe | Come si realizza su Copilot | MAP collegate | RF |
| --- | --- | --- | --- | --- | --- | --- |
| MAP-F01 | FUN-01 | Installazione plugin | Adattamento | Marketplace nel repo git (`.github/plugin/marketplace.json`); `copilot plugin marketplace add` (GitHub, URL git o cartella) + `copilot plugin install limet2-copilot@limet2-marketplace`; poi il setup con uv; verifica con `copilot plugin list`, `/env`, `/skills list`, `/agent`, `/mcp` | MAP-01, MAP-02, MAP-05, MAP-29 | RF-01, RF-02, RF-30, RF-33, RF-34, RF-48 |
| MAP-F02 | FUN-02 | Regole vincolanti | Adattamento | Regole in `com.github.copilot/rules/` con approvazione unica | MAP-06, MAP-07 | RF-05, RF-28 |
| MAP-F03 | FUN-03 | `limet-new` | Adattamento | Skill `/limet2-copilot:limet-new` con gli stessi template; lingua da `LIMET2_HOME`; attesa dell'OK al posto di "proceed without waiting" (`skills/limet-new/SKILL.md:30`) | MAP-09, MAP-36, MAP-37, MAP-38 | RF-03, RF-04, RF-21, RF-28, RF-31 |
| MAP-F04 | FUN-04 | `limet-task` | Adattamento | Skill con brief e attesa dell'OK esplicito (A4, BUG-17); change log dell'agente + hook | MAP-09, MAP-14, MAP-36, MAP-38 | RF-03, RF-07, RF-28 |
| MAP-F05 | FUN-05 | `limet-test` | Adattamento | Skill; il comando suggerito è `!` + `run_tests.py` con percorso del plugin | MAP-09, MAP-35, MAP-36 | RF-03, RF-17, RF-31 |
| MAP-F06 | FUN-06 | Runner test compatto | Adattamento | `scripts/run_tests.py` su Windows e Ubuntu, senza Git Bash | MAP-22, MAP-35; DC-31 | RF-17 |
| MAP-F07 | FUN-07 | `limet-bug` | 1:1 | Stessa skill e stesso template; cambia solo `allowed-tools` | MAP-09, MAP-36, MAP-38 | RF-03, RF-04 |
| MAP-F08 | FUN-08 | Archiviazione | Adattamento | Skill; lo spostamento passa dal tool shell (`bash`/`powershell`) con conferma; il promemoria di re-index rimanda a dashboard o comando documentato | MAP-09, MAP-36 | RF-03, RF-04, RF-32 |
| MAP-F09 | FUN-09 | Analisi progetto | Adattamento | Skill che legge il flag `analyze` in `LIMET2_HOME` e delega a `limet2-copilot:limet-analyzer` | MAP-08, MAP-39 | RF-13, RF-14, RF-19 |
| MAP-F10 | FUN-10 | `limet-writer` | Adattamento | Agente `.agent.md` (`read, search, edit`) invocato in modo esplicito dalle skill (A5) | MAP-08, MAP-39 | RF-13 |
| MAP-F11 | FUN-11 | `limet-gate` | Adattamento | Agente in sola lettura (`read, search` + `cerebro/cerebro_search`) invocato a fine task (A5) | MAP-08, MAP-39 | RF-13 |
| MAP-F12 | FUN-12 | `/goal` | Non replicabile | `/goal` di Copilot è `/autopilot`. Alternativa: `limet-gate` + esito dei test registrato dall'utente; `/autopilot` opzionale | MAP-34 | RF-23 |
| MAP-F13 | FUN-13 | Ripresa del ciclo | Adattamento | Hook `sessionStart` con `additionalContext` | MAP-10, MAP-11 | RF-08, RF-24, RF-25 |
| MAP-F14 | FUN-14 | Rilevamento dell'intento | Adattamento | Hook `userPromptSubmitted` con `additionalContext` ([GAP] GAP-16); ripiego: `description` delle skill + regola sempre attiva | MAP-10, MAP-12 | RF-09 |
| MAP-F15 | FUN-15 | Promemoria progetti collegati | Adattamento | Stesso hook (o `sessionStart`); progetto dal registry `LIMET2_HOME` per prefisso di root | MAP-11, MAP-12, MAP-24 | RF-10, RF-27 |
| MAP-F16 | FUN-16 | Guardrail | Adattamento | `preToolUse` su `bash\|powershell` con `deny` JSON, forme PowerShell, nessun crash | MAP-10, MAP-13 | RF-06, RF-25 |
| MAP-F17 | FUN-17 | Change log automatico | Adattamento | `postToolUse` su `edit\|create\|apply_patch`; entrambe le intestazioni; riga idempotente ([GAP] GAP-01, GAP-13) | MAP-10, MAP-14 | RF-07, RF-29 |
| MAP-F18 | FUN-18 | Stato pre-compattazione | Non replicabile | `preCompact` non ha output. Alternativa: snapshot in `limet/.state/` + reiniezione al prompt successivo + `limet-status` | MAP-15 | RF-11 |
| MAP-F19 | FUN-19 | Promemoria di fine turno | Adattamento | Nessun `agentStop`; promemoria nell'hook di prompt + `limet-status` | MAP-16, MAP-35 | RF-12, RF-44 |
| MAP-F20 | FUN-20 | Gestione CEREBRO guidata | Adattamento | Skill `limet-cerebro` (A16) senza `py`, Docker né CEREBRO esterni; diagnosi con `limet-doctor` | MAP-09, MAP-17 | RF-03, RF-32, RF-37, RF-47 |
| MAP-F21 | FUN-21 | Registrazione progetto | Adattamento | Registry nuovo in `LIMET2_HOME` (A14), da Init della dashboard o comando documentato; nessun tool di registrazione per l'agente | MAP-20, MAP-24 | RF-16, RF-36 |
| MAP-F22 | FUN-22 | Indicizzazione documenti | Adattamento | Ingest a batch con timeout per batch, upsert a lotti, riuso dei vettori, job della dashboard. Modello: default `embeddinggemma`, `nomic-embed-text` selezionabile, prompt di task per modello (OPT-56); decisione A18 (`PROPOSTE-EVOLUTIVE.md` §3.8) | MAP-20 | RF-32, RF-41, RF-50, RF-51 |
| MAP-F23 | FUN-23 | Ricerca semantica | Adattamento | Tool MCP `cerebro_search`/`count`/`list` del plugin; progetto per prefisso di root o parametro | MAP-17, MAP-41 | RF-15, RF-27, RF-50 |
| MAP-F24 | FUN-24 | Server immagini | Adattamento | Asset in `LIMET2_HOME/assets/` serviti su `127.0.0.1` (rotta della dashboard, §9) | MAP-20, MAP-25 | RF-16, RF-42 |
| MAP-F25 | FUN-25 | Knowledge graph del codice | Adattamento | Server MCP `graphify` dal venv (0.9.32); grafi rigenerati (A11, A15) | MAP-19, MAP-25 | RF-15, RF-47 |
| MAP-F26 | FUN-26 | Query DB in sola lettura | Adattamento | MCP `db` con configurazione in `LIMET2_HOME` e password in `secrets.yaml` | MAP-18 | RF-15, RF-20 |
| MAP-F27 | FUN-27 | Configurazione e segreti | Adattamento | `LIMET2_HOME/config.yaml` + `secrets.yaml`, modificabili dalla dashboard (CFG-01…08) | MAP-23 | RF-16, RF-20, RF-36, RF-40 |
| MAP-F28 | FUN-28 | Lingua IT/EN | Adattamento | Chiave `language` in `LIMET2_HOME/config.yaml`; selettore nella dashboard | MAP-23, MAP-26 | RF-21 |
| MAP-F29 | FUN-29 | Dashboard web | Adattamento | Nuova dashboard (FEV-05), avviata da una skill dedicata (nome in §9) o da terminale con `uv run` | MAP-25, MAP-26, MAP-27 | RF-18, RF-39…RF-42 |
| MAP-F30 | FUN-30 | Progetti collegati | Adattamento | Link/unlink sul registry di `LIMET2_HOME` | MAP-24, MAP-25 | RF-27 |
| MAP-F31 | FUN-31 | Workspace multi-modulo | Adattamento | Init "Workspace" eseguito come job | MAP-25 | RF-27, RF-41 |
| MAP-F32 | FUN-32 | Blocchi istruzioni nei target | Adattamento | `--target copilot\|agents`; niente `CLAUDE.md`; tool MCP senza prefisso | MAP-41, MAP-43 | RF-26 |
| MAP-F33 | FUN-33 | Guide HTML IT/EN | Adattamento | HTML generato da Markdown | MAP-28 | RF-22, RF-43 |
| MAP-F34 | FUN-34 | Manuale e indice | Adattamento | Manuale e indice riscritti per Copilot | MAP-30 | RF-33, RF-43 |

### 8.3 Riepilogo

| Classe | Componenti (MAP-01…43) | Funzionalità (MAP-F01…F34) |
| --- | --- | --- |
| 1:1 | 4: MAP-09, MAP-33, MAP-37, MAP-38 | 1: MAP-F07 |
| Adattamento | 34 | 31 |
| Non replicabile | 5: MAP-03, MAP-15, MAP-21, MAP-34, MAP-40 | 2: MAP-F12, MAP-F18 |
| **Totale** | **43** | **34** |

Elementi non replicabili e alternativa:

| ID | Elemento | Motivo | Alternativa |
| --- | --- | --- | --- |
| MAP-03 | Icona del plugin | Nessun campo nel manifest (CAP-03) | Favicon della dashboard e logo delle guide |
| MAP-15, MAP-F18 | Stato reiniettato prima della compattazione | `preCompact` non ha output (CAP-56, GAP-02) | Snapshot in `limet/.state/`, reiniezione dall'hook di prompt, regola + `limet-status` |
| MAP-21 | `limet_rag.py` | Residuo non funzionante (OOS-05) | `cerebro_search` |
| MAP-34, MAP-F12 | `/goal` | In Copilot è `/autopilot` (CAP-38) | `limet-gate` a fine task + test eseguiti dall'utente; `/autopilot` facoltativo |
| MAP-40 | `network.hosts` | Nessun campo nel manifest (CAP-03) | Elenco degli host nella documentazione e controllo del doctor |

### 8.4 Eccezioni a RF-33

RF-33 chiede che `grep -ri claude` sul pacchetto del plugin dia 0 occorrenze, salvo eccezioni tecniche motivate. ANALISI-FUNZIONALE rimanda a questa sezione per il comportamento TO-BE: nessun comando `claude …` può comparire nel nuovo progetto (`docs-limet/analisi/ANALISI-FUNZIONALE.md:209-211` di LIMET2-Copilot).

Perimetro del controllo: la cartella del plugin (`plugins/limet2-copilot/`, MAP-02). I documenti di analisi del repository (`docs-limet/analisi/ANALISI-*.md`, `PROPOSTE-EVOLUTIVE.md`) descrivono l'AS-IS e restano fuori [DEDOTTO: RF-33 parla del "pacchetto del plugin"]. Le fixture dei test di coesistenza stanno in `tests/` (§10), fuori dal pacchetto.

| ID | Eccezione o regola | Dove | Motivo | Vincoli |
| --- | --- | --- | --- | --- |
| E-01 | `limet-doctor` legge `.claude/settings.json` e `.claude/settings.local.json` del **progetto target** per trovare `enabledPlugins` con `limet@limet-marketplace` | Codice del doctor (stringhe `.claude` e `limet@limet-marketplace`) | RF-29: Copilot legge quei file ed esegue i loro hook (CAP-41, CAP-69: [HR]:24; [CLI-DOC] `topic:config#claude-code-plugins-skills-hooks-and-settings`). Con LIMET2 abilitato nel progetto, gli hook di LIMET2 girerebbero accanto a quelli di LIMET2-Copilot [DEDOTTO] | Sola lettura; nessun comando `claude`; l'avviso del doctor nomina "LIMET2 (versione precedente)" |
| E-02 | Nei documenti, nella UI e nelle guide l'origine si chiama "LIMET2 (versione precedente)", mai con il nome dell'host | Documentazione e testi i18n | Tracciabilità del porting senza dipendere da Claude | Non è un'eccezione al grep: è la regola che evita eccezioni |

Scelte che tengono il pacchetto senza riferimenti a Claude:
- Nessuna cartella `.claude-plugin/` (MAP-02), anche se la CLI la cercherebbe (CAP-11).
- Nessun alias `CLAUDE_*`: solo `COPILOT_PLUGIN_ROOT`, `${PLUGIN_ROOT}` e le variabili `LIMET2_*` (MAP-42, RF-47).
- Hook solo in formato camelCase con nomi dei tool di Copilot, niente matcher Claude (MAP-10, CAP-47).
- Niente `CLAUDE.md` nei blocchi di istruzioni (MAP-43).
- L'esclusione `.claude` del changelog (`hooks/changelog.sh:40`) diventa un'esclusione generica delle cartelle che iniziano con punto [DEDOTTO].

Mitigazione di RF-29, oltre a E-01:
- La riga di change log è idempotente (percorso normalizzato + task): se girano due hook, la seconda scrittura non duplica (MAP-14).
- L'utente può spegnere gli hook con `disableAllHooks` (CAP-60), ma spegnerebbe anche quelli di LIMET2-Copilot: la guida lo sconsiglia e propone di disabilitare LIMET2 nel progetto.

Verifica: `grep -ri claude plugins/limet2-copilot` restituisce solo le occorrenze di E-01, elencate con file e riga nella strategia di test (§10).

## 9. Architettura proposta per LIMET2-Copilot

Questa sezione descrive il progetto TO-BE. Ogni elemento ha un ID **TB-xx**. I contratti degli hook sono **HKC-xx** (§9.15) e gli endpoint della dashboard sono **API-xx** (§9.20). I requisiti sono quelli di ANALISI-FUNZIONALE (RF, UC, UI, CFG, DOC), citati per ID e non ripetuti. Le decisioni sono in §11.4 (DEC-xx).

### 9.1 Principi

| ID | Principio | Origine | Conseguenza tecnica |
| --- | --- | --- | --- |
| TB-P1 | **Componenti integrati**: CEREBRO, Graphify e Qdrant sono quelli del plugin, mai quelli trovati sulla macchina | decisione A11; RF-47 | Ogni processo parte dal venv di `LIMET2_HOME` (TB-11). Si leggono solo `config.yaml` e le variabili `LIMET2_*`. Se manca un componente: errore con rimedio "esegui il setup", nessun ripiego |
| TB-P2 | **Nessuna dipendenza da Claude** | decisione A10; RF-33 | Nessun `.claude-plugin/`, nessuna `CLAUDE_*`. Unica eccezione: E-01 (§9.27) |
| TB-P3 | **Installazione da repository git**, che fa anche da marketplace | decisioni A3, A10; RF-01 | Il repository contiene `.github/plugin/marketplace.json` e il plugin in `plugins/limet2-copilot/` [MKT] |
| TB-P4 | **Stato fuori dalla cartella del plugin** | RF-02, RF-16, RF-36 | Configurazione, segreti, registry, venv, Qdrant, job e log stanno in `LIMET2_HOME` (TB-08). La copia installata è di sola lettura |
| TB-P5 | **Integrazione VCS opt-in** | decisione B1; RF-38 | `vcs.enabled: no` di default; nessuna chiamata di rete se spenta (TB-25) |
| TB-P6 | **Fail-safe degli hook** | RF-25 | Il wrapper esce sempre con 0; il guardrail rifiuta solo con JSON `deny` (HKC-06) |
| TB-P7 | **Nessuna operazione autonoma pericolosa** | decisione A4; RF-28; OOS-12, OOS-13 | Brief + OK esplicito; la dashboard non avvia Copilot; nessun push/merge |

### 9.2 Vista d'insieme

```mermaid
flowchart LR
  subgraph HOST["Copilot CLI / VS Code agent mode"]
    SK["Skill /limet2-copilot:limet-*"]
    AG["Agenti limet-writer, limet-gate, limet-analyzer"]
    RU["Regole com.github.copilot/rules"]
    HK["Hook hooks.json"]
    MC["Client MCP"]
  end
  subgraph PLUGIN["Copia installata del plugin (sola lettura)"]
    LH["hooks/limet_hook.py (stdlib)"]
    LA["mcp/launch.py (stdlib)"]
    SC["scripts/setup.py, scripts/limet.py (stdlib)"]
    LIB["lib/limet2 (codice)"]
    DD["dashboard/dist + docs/html"]
  end
  subgraph HOME["LIMET2_HOME (~/.limet2-copilot)"]
    CFG["config.yaml, secrets.yaml, projects.json"]
    VENV["venv Python 3.12 (uv.lock)"]
    QB["qdrant/1.20.4 + storage"]
    ST["cache, jobs, logs, backups, assets"]
  end
  QD["Qdrant nativo 127.0.0.1:6433"]
  OL["Ollama condiviso 127.0.0.1:11434"]
  PG["PostgreSQL esterno (facoltativo)"]
  VCS["GitHub / GitLab REST (opt-in)"]
  DB["Dashboard FastAPI 127.0.0.1:8787"]
  PRJ["Progetto target: limet/, docs/, istruzioni"]
  HK --> LH
  MC -- "uv run launch.py cerebro|db|graphify" --> LA
  LA --> VENV
  LH --> VENV
  SK -- "! uv run scripts/limet.py ..." --> SC
  SC --> VENV
  VENV --> LIB
  LIB --> CFG
  LIB --> ST
  LIB --> QD
  LIB --> OL
  LIB --> PG
  LIB --> VCS
  LIB --> PRJ
  QB --> QD
  DB --> LIB
  DB --> DD
  SC -- "setup S1-S9" --> HOME
```

### 9.3 Elementi del progetto (TB-xx)

| ID | Elemento | Percorso | Requisiti | Paragrafo |
| --- | --- | --- | --- | --- |
| TB-01 | Repository = marketplace + progetto di sviluppo | radice del repo | RF-01, RF-49 | §9.4 |
| TB-02 | Catalogo del marketplace | `.github/plugin/marketplace.json` | RF-01, Q-21 | §9.5 |
| TB-03 | Manifest del plugin | `plugins/limet2-copilot/plugin.json` | RF-33, RF-34 | §9.5 |
| TB-04 | Configurazione MCP | `plugins/limet2-copilot/mcp.json` | RF-15, RF-47 | §9.5 |
| TB-05 | Configurazione hook | `plugins/limet2-copilot/com.github.copilot/hooks/hooks.json` | RF-06…RF-12, RF-24, RF-25 | §9.5 |
| TB-06 | Dipendenze Python | `plugins/limet2-copilot/pyproject.toml`, `uv.lock` | RF-48, Q-19 | §9.6 |
| TB-07 | Versione fissata di Qdrant | `plugins/limet2-copilot/qdrant.lock` | RF-48, Q-24 | §9.6 |
| TB-08 | Cartella dati | `LIMET2_HOME` | RF-16, RF-36 | §9.7 |
| TB-09 | Setup ex novo | `scripts/setup.py` | RF-48, UC-20 | §9.8 |
| TB-10 | Ambienti AMB-01 / AMB-02 | — | RF-49, UC-21 | §9.9 |
| TB-11 | Launcher MCP | `mcp/launch.py` | RF-15, RF-47 | §9.10 |
| TB-12 | Server MCP `cerebro` | `lib/limet2/mcp/cerebro.py` | RF-15, RF-27, RF-32, RF-50 | §9.11 |
| TB-13 | Server MCP `db` | `lib/limet2/mcp/db.py` | RF-15, RF-20 | §9.12 |
| TB-14 | Server MCP `graphify` | `graphify-mcp` del venv | RF-47, Q-19 | §9.13 |
| TB-15 | Prestazioni CEREBRO | `lib/limet2/embed.py`, `ingest.py` | RF-50, RF-51 | §9.14 |
| TB-16 | Hook | `hooks/limet_hook.py`, `lib/limet2/hooks/` | RF-06…RF-12, RF-24, RF-25, RF-29 | §9.15 |
| TB-17 | Skill | `skills/limet-*/SKILL.md` | RF-03, RF-19, RF-31 | §9.16 |
| TB-18 | Agenti | `com.github.copilot/agents/*.agent.md` | RF-13, RF-14 | §9.17 |
| TB-19 | Regole sempre attive | `com.github.copilot/rules/limet-rules.md` | RF-05, RF-28 | §9.18 |
| TB-20 | Libreria | `lib/limet2/` | RF-36, RF-40, RF-46 | §9.19 |
| TB-21 | Script per l'utente e per le skill | `scripts/limet.py` | RF-17, RF-31, RF-37, RF-44, RF-45 | §9.19 |
| TB-22 | Backend della dashboard | `lib/limet2/dashboard/` | RF-39…RF-42 | §9.20 |
| TB-23 | Frontend compilato | `dashboard/dist/` | decisione A8; RF-39 | §9.20 |
| TB-24 | Job in background | `lib/limet2/jobs.py` | RF-41 | §9.20 |
| TB-25 | Integrazione VCS | `lib/limet2/vcs/` | RF-38 | §9.21 |
| TB-26 | Guide HTML IT/EN | `docs/html/{it,en}/` | RF-22, RF-43, DOC-01…DOC-07 | §9.22 |
| TB-27 | Template dei documenti di ciclo e parità con LIMET2 | `skills/limet-*/SKILL.md` | RF-04, Q-04 | §9.16 |
| TB-28 | Blocchi istruzioni nei progetti target | `lib/limet2/instructions.py` | RF-26 | §9.19 |
| TB-29 | Packaging, installazione e aggiornamento | — | RF-01, RF-02, RF-30, RF-34 | §9.23 |
| TB-30 | VS Code agent mode | — | RF-35 | §9.24 |
| TB-31 | Versionamento | tag `vX.Y.Z` | RF-34 | §9.25 |
| TB-32 | Coesistenza con LIMET2 | — | RF-29, RF-33 (E-01) | §9.27 |
| TB-33 | Integrazione continua | `.github/workflows/ci.yml` | RF-48, RF-49, Q-25 | §9.26 |
| TB-34 | Manuale d'uso bilingue e playground: **ultimo task**, dopo i test end-to-end (TST-17, TST-26) e prima del rilascio | `docs-src/{it,en}/manuale/`, `plugins/limet2-copilot/playground/`, `plugins/limet2-copilot/lib/limet2/playground.py`, `tests/manual/playground/` | RF-52, DOC-08…DOC-11, UC-22 | §9.28 |

### 9.4 Albero delle cartelle (TB-01)

Il repository `marco-scibetta/LIMET2-Copilot` (decisione A3) è insieme marketplace e progetto di sviluppo. Solo `plugins/limet2-copilot/` viene copiato all'installazione: è la cartella che Copilot chiama radice del plugin (`${PLUGIN_ROOT}` [CPR], `COPILOT_PLUGIN_ROOT` [CLI-ENV]). Il layout segue [CPC]: `skills/NAME/SKILL.md` alla radice, agenti, hook e regole sotto `com.github.copilot/`.

```text
LIMET2-Copilot/                                  TB-01
├─ .github/
│  ├─ plugin/marketplace.json                    TB-02  catalogo [MKT]
│  └─ workflows/ci.yml                           TB-33  matrice Windows/Ubuntu (DC-31)
├─ plugins/limet2-copilot/                       radice del plugin installato
│  ├─ plugin.json                                TB-03
│  ├─ mcp.json                                   TB-04
│  ├─ pyproject.toml                             TB-06  requires-python ==3.12.*
│  ├─ uv.lock                                    TB-06  generato, committato
│  ├─ qdrant.lock                                TB-07  versione, URL e sha256 per piattaforma
│  ├─ com.github.copilot/
│  │  ├─ agents/limet-writer.agent.md            TB-18
│  │  ├─ agents/limet-gate.agent.md              TB-18
│  │  ├─ agents/limet-analyzer.agent.md          TB-18
│  │  ├─ hooks/hooks.json                        TB-05
│  │  └─ rules/limet-rules.md                    TB-19
│  ├─ skills/                                    TB-17, TB-27
│  │  ├─ limet-new/SKILL.md      ├─ limet-task/SKILL.md     ├─ limet-test/SKILL.md
│  │  ├─ limet-bug/SKILL.md      ├─ limet-archive/SKILL.md  ├─ limet-analyze/SKILL.md
│  │  ├─ limet-cerebro/SKILL.md  ├─ limet-doctor/SKILL.md   ├─ limet-status/SKILL.md
│  │  ├─ limet-pr/SKILL.md       ├─ limet-setup/SKILL.md    └─ limet-dashboard/SKILL.md
│  ├─ hooks/limet_hook.py                        TB-16  trampolino stdlib + guardrail
│  ├─ mcp/launch.py                              TB-11  launcher stdlib
│  ├─ scripts/
│  │  ├─ setup.py                                TB-09  stdlib
│  │  └─ limet.py                                TB-21  trampolino stdlib → python -m limet2.cli
│  ├─ lib/limet2/                                TB-20  (home, config, …, mcp/, hooks/, dashboard/)
│  ├─ dashboard/dist/                            TB-23  frontend compilato, committato
│  └─ docs/html/{it,en}/                         TB-26  guide compilate, committate
├─ dashboard/frontend/                           sorgenti React/Vite (solo sviluppo, Node)
├─ docs-src/{it,en}/*.md                         sorgenti delle guide (DOC-01)
├─ tools/
│  ├─ build_docs.py                              build delle guide (DEC-48)
│  └─ update_qdrant_lock.py                      aggiorna qdrant.lock dagli asset della release
├─ tests/                                        §10
│  ├─ unit/  integration/  hooks/  mcp/  dashboard/  docs/  e2e/
│  ├─ fixtures/hooks/*.json                      payload degli hook
│  └─ bench/                                     obiettivi RF-50
├─ docs-limet/analisi/                          ANALISI-FUNZIONALE.md, ANALISI-TECNICA.md, PROPOSTE-EVOLUTIVE.md, mockup/ (versionati; A19)
├─ docs-src/{it,en}/manuale/                    sorgenti Markdown bilingui del manuale (TB-34, §9.28)
├─ plugins/limet2-copilot/playground/           progetti d'esempio pg-shop e pg-lib (TB-34)
├─ plugins/limet2-copilot/docs/html/{it,en}/manuale/ HTML generato bilingue del manuale (§9.28)
├─ tests/manual/playground/                     esiti del collaudo PG-xx, un file per versione (TST-28)
├─ limet/                                        documenti di ciclo del vecchio LIMET: locali, esclusi da git con .git/info/exclude (A21)
├─ README.md  INSTALL.md  CHANGELOG.md  CONTRIBUTING.md   (DOC-06; AGENTS.md e CLAUDE.md locali ed esclusi, A21)
├─ .gitignore                                    .dev-home/, node_modules/, .venv/; NON dashboard/dist né docs/html
└─ .dev-home/                                    LIMET2_HOME di sviluppo (AMB-02), ignorata da git
```

Note:
- `pyproject.toml`, `uv.lock` e `qdrant.lock` stanno **dentro** la cartella del plugin, perché il setup lavora con `--project <plugin>` sulla copia installata e il lock deve viaggiare con il plugin (DEC-51).
- LIMET2 ignora `dist/` (`.gitignore:22`). Nel TO-BE `dashboard/dist/` e `docs/html/` sono committati (decisione A8), quindi la regola non si porta. TST-13 verifica che il pacchetto li contenga.
- I template restano dentro `SKILL.md`, come in LIMET2 (`skills/limet-new/SKILL.md:178`); TST-14 ne verifica la parità con LIMET2 (Q-04).

### 9.5 Manifest e configurazioni del plugin (TB-02…TB-05)

Gli esempi usano solo campi verificati sulle fonti indicate. TST-13 li valida contro gli schemi pubblicati.

**TB-02 `marketplace.json`** [MKT]. Il catalogo sta in `.github/plugin/`. Ha `name`, un oggetto `owner` con `name` (necessario per Copilot CLI, [MKT]:20) e l'array `plugins`, con `name`, `description`, `version` e `source`. Il campo `source` è relativo alla radice del repository, nella forma `./plugins/<nome>` ([MKT]:18). Il nome del catalogo è quello usato in `limet2-copilot@limet2-marketplace` (Q-21, DEC-40).

```json
{
  "name": "limet2-marketplace",
  "owner": { "name": "Marco Scibetta" },
  "metadata": { "description": "Marketplace di LIMET2-Copilot", "version": "1.0.0" },
  "plugins": [
    {
      "name": "limet2-copilot",
      "description": "LIMET workflow (spec, design, task, test, archive) with integrated CEREBRO, Graphify and DB tools",
      "version": "1.0.0",
      "source": "./plugins/limet2-copilot"
    }
  ]
}
```

**TB-03 `plugin.json`** [PMR]; schema `https://agent-plugins.org/schemas/1.0.0/plugin.schema.json` (verificato: `additionalProperties: false`; obbligatori `$schema` e `name`; `author` è un oggetto `{name, email, url}`; `repository`, `homepage`, `license` sono stringhe; `keywords` è un array di stringhe). Il nome rispetta il pattern dello schema (minuscole, cifre, `-`, `.`, senza `--`).

```json
{
  "$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
  "name": "limet2-copilot",
  "version": "1.0.0",
  "description": "LIMET workflow for GitHub Copilot CLI with integrated CEREBRO, Graphify and DB tools",
  "author": { "name": "Marco Scibetta" },
  "repository": "https://github.com/marco-scibetta/LIMET2-Copilot",
  "keywords": ["limet", "workflow", "rag", "qdrant"]
}
```

**TB-04 `mcp.json`** [CPR]; schema `https://agent-plugins.org/schemas/1.0.0/mcp.schema.json`. `${PLUGIN_ROOT}` si espande in `args`, `env` e `cwd`, **non** in `command` [CPR]: per questo `command` è `uv` (nel PATH) e il percorso va negli argomenti. Sostituisce `.mcp.json` di LIMET2, che usa `py` e percorsi relativi alla cwd (`.mcp.json:3-6`, `.mcp.json:11-14`; BUG-12, BUG-14, BUG-38) e `graphify-mcp` dal PATH (`.mcp.json:8`; BUG-34).

```json
{
  "$schema": "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json",
  "mcpServers": {
    "cerebro": {
      "type": "stdio",
      "command": "uv",
      "args": ["run", "--no-project", "--quiet", "--python", "3.12", "${PLUGIN_ROOT}/mcp/launch.py", "cerebro"]
    },
    "db": {
      "type": "stdio",
      "command": "uv",
      "args": ["run", "--no-project", "--quiet", "--python", "3.12", "${PLUGIN_ROOT}/mcp/launch.py", "db"]
    },
    "graphify": {
      "type": "stdio",
      "command": "uv",
      "args": ["run", "--no-project", "--quiet", "--python", "3.12", "${PLUGIN_ROOT}/mcp/launch.py", "graphify"]
    }
  }
}
```

Il campo `cwd` non si imposta: il server usa la cwd della sessione per risolvere il progetto (GAP-10). Che `LIMET2_HOME` arrivi al server per ereditarietà dall'ambiente della CLI è [DEDOTTO]; lo verifica TST-06.

**TB-05 `hooks.json`** [HR]. Formato `{ "version": 1, "hooks": { … } }` ([HR]:46). Campi della voce usati: `type`, `bash`, `powershell`, `timeoutSec` (default 30) e `matcher`, una regex ancorata `^(?:P)$` sul nome del tool ([HR]:794-801). Gli eventi sono in camelCase ([HR]:283-298) e i nomi dei tool sono quelli di [HR]:889-901 (`bash`, `powershell`, `edit`, `create`…). `apply_patch` non è in quella tabella: si tiene nel matcher per RF-07, insieme agli alias `Edit`/`Write` (TST-19 verifica quali nomi arrivano davvero). Per la posizione del file vedi DEC-57 e RSK-08: [CPC] indica `com.github.copilot/hooks/hooks.json`, [HR]:26 parla di `hooks.json` o `hooks/hooks.json` nella cartella del plugin.

```json
{
  "version": 1,
  "hooks": {
    "sessionStart": [
      {
        "type": "command",
        "bash": "command -v uv >/dev/null 2>&1 || exit 0; uv run --no-project --quiet --no-python-downloads --python 3.12 \"$COPILOT_PLUGIN_ROOT/hooks/limet_hook.py\" sessionStart; exit 0",
        "powershell": "if (-not (Get-Command uv -ErrorAction SilentlyContinue)) { exit 0 }; uv run --no-project --quiet --no-python-downloads --python 3.12 \"$env:COPILOT_PLUGIN_ROOT/hooks/limet_hook.py\" sessionStart; exit 0",
        "timeoutSec": 10
      }
    ],
    "preToolUse": [
      {
        "type": "command",
        "matcher": "bash|powershell",
        "bash": "… stesso wrapper … preToolUse; exit 0",
        "powershell": "… stesso wrapper … preToolUse; exit 0",
        "timeoutSec": 10
      }
    ],
    "postToolUse": [
      {
        "type": "command",
        "matcher": "edit|create|apply_patch|Edit|Write",
        "bash": "… stesso wrapper … postToolUse; exit 0",
        "powershell": "… stesso wrapper … postToolUse; exit 0",
        "timeoutSec": 10
      }
    ],
    "preCompact": [
      {
        "type": "command",
        "bash": "… stesso wrapper … preCompact; exit 0",
        "powershell": "… stesso wrapper … preCompact; exit 0",
        "timeoutSec": 10
      }
    ]
  }
}
```

Regole del wrapper:
- Exit sempre 0. Per preToolUse un exit diverso da 0 e da 2 è *fail-closed* ([HR]:905-914) e bloccherebbe la sessione per un crash (RF-25). Il rifiuto passa solo dal JSON `permissionDecision: "deny"`.
- `COPILOT_PLUGIN_ROOT` è la radice del plugin negli hook [CLI-ENV]; TST-23 del 2026-12-19 conferma che funziona anche in VS Code (GAP-08 chiuso).
- `--no-python-downloads` ([UV-LOC]; `UV_PYTHON_DOWNLOADS` in [UV-ENV]) evita che un hook scarichi Python e vada in timeout. Se Python 3.12 manca, uv fallisce subito e l'hook non fa nulla.
- `userPromptSubmitted` si registra solo se lo spike TST-19 dimostra che il suo `additionalContext` arriva al modello (HKC-02, GAP-16, DEC-55). Fino ad allora il promemoria di RF-12 arriva da HKC-01, dalle regole R5 e R7 e da `limet-status`. Non si registrano `agentStop` (Q-07, DEC-33) né `subagentStart`.

### 9.6 Dipendenze e versioni fissate (TB-06, TB-07)

**TB-06 `pyproject.toml` + `uv.lock`.** Riprende le dipendenze di LIMET2 (`pyproject.toml:10-24`) con tre cambi:
1. `requires-python = "==3.12.*"` al posto di `>=3.10` (`pyproject.toml:9`), coerente con il Python *managed* (decisione A12).
2. Tolto `python-dotenv`: i file `.env` non si leggono più (BUG-36, RF-47).
3. Gruppo di sviluppo con pytest, httpx (client di test di FastAPI) e la libreria Markdown di `tools/build_docs.py`. Il setup lo esclude con `--no-dev`.

```toml
[project]
name = "limet2-copilot"
version = "1.0.0"
requires-python = "==3.12.*"
dependencies = [
  "graphifyy[mcp]==0.9.32",
  "qdrant-client==1.18.*",
  "requests",
  "markitdown[all]",
  "ebooklib",
  "markdownify",
  "beautifulsoup4",
  "pypdfium2",
  "PyYAML",
  "psycopg2-binary",
  "fastapi",
  "uvicorn",
]

[dependency-groups]
dev = ["pytest", "httpx", "markdown-it-py", "jsonschema"]
```

Il progetto non si installa come pacchetto: il setup usa `--no-install-project` ([UV-LOC]) e il codice di `lib/` arriva con `PYTHONPATH` (TB-11). Motivo: la copia installata cambia percorso a ogni `copilot plugin update` [DEDOTTO], mentre il venv resta in `LIMET2_HOME`. `uv.lock` si rigenera solo in sviluppo (`uv lock`) e si committa. Il marcatore del venv ne registra lo SHA-256 (TB-09).

La compatibilità tra `qdrant-client` 1.18 e il server 1.20.4 è [DEDOTTO]: TST-08 la verifica e, se serve, si alza il pin.

**TB-07 `qdrant.lock`.** Fissa versione, asset e SHA-256 degli asset della release v1.20.4, letti dall'API `repos/qdrant/qdrant/releases/tags/v1.20.4` [QDR-REL]. L'URL si compone come `https://github.com/qdrant/qdrant/releases/download/v1.20.4/<asset>`. Lo aggiorna solo `tools/update_qdrant_lock.py` in sviluppo.

```json
{
  "version": "1.20.4",
  "assets": {
    "windows-x86_64": { "name": "qdrant-x86_64-pc-windows-msvc.zip",          "sha256": "ed34c8209086a91829e1315bb8771611ada1ea6ac92d5a3d81630dad3e33d0a0" },
    "linux-x86_64":   { "name": "qdrant-x86_64-unknown-linux-musl.tar.gz",    "sha256": "fedecfafd69993441912f779323b8a016145c05ec00feafc13ca71984c09fe38" },
    "linux-aarch64":  { "name": "qdrant-aarch64-unknown-linux-musl.tar.gz",   "sha256": "71d8fd04eba1f55410dd2a2445f68a52c65af2df50869c009d61d08c436d92ae" },
    "macos-x86_64":   { "name": "qdrant-x86_64-apple-darwin.tar.gz",          "sha256": "aadf33e2cb28228196b7137d780a82d70171c509f9a28e9181da03aea8556be3" },
    "macos-aarch64":  { "name": "qdrant-aarch64-apple-darwin.tar.gz",         "sha256": "35dd9ce3b22d4f5b6404997032b7fae0fc20fcce522d81ecaafb9a084658bea8" }
  }
}
```

Su Linux si usa il build `musl`, statico, per non dipendere dalla glibc dell'host [DEDOTTO]. Il build `gnu` resta disponibile (`aa6f30412cc7561d020f298f7de0bd2a704cae938783b00b6e89425fce996927`). Windows ARM non ha asset [QDR-REL]: il setup si ferma e propone un Qdrant esterno, `managed: no` (RSK-06).

### 9.7 Cartella dati `LIMET2_HOME` (TB-08)

**Risoluzione** (RF-36). È una sola funzione, `limet2.home.resolve()`, scritta con la sola libreria standard perché la usano anche `setup.py`, `launch.py`, `limet_hook.py` e `limet.py` prima che il venv esista:
1. variabile d'ambiente `LIMET2_HOME`, se impostata e non vuota (percorso assoluto, `~` espanso);
2. altrimenti `~/.limet2-copilot` (su Windows `%USERPROFILE%\.limet2-copilot`).

Nessun'altra variabile generica e nessun file `.env` influisce sulla risoluzione (RF-47; corregge BUG-16 e BUG-36).

**Layout** (RF-36, CFG-01…CFG-08):

```text
LIMET2_HOME/
├─ config.yaml                 valori non segreti (CFG-01…CFG-08); scritto solo se assente (S7)
├─ secrets.yaml                password DB e token VCS; permessi del solo utente (decisione C4)
├─ projects.json               registry nuovo, compatibile con CEREBRO (decisione A14)
├─ setup.lock                  marcatore di lock del setup (pid, avvio)
├─ venv/                       Python 3.12 managed + dipendenze di uv.lock
│  └─ .limet2-env.json         marcatore: uv_lock_sha256, plugin_version, python, graphify
├─ qdrant/
│  ├─ 1.20.4/qdrant[.exe]      binario per versione (S5, S9)
│  ├─ config.yaml              configurazione generata da S5
│  ├─ storage/  snapshots/     dati di Qdrant
│  └─ qdrant.pid               processo attivo [DEDOTTO]
├─ cache/
│  ├─ manifests/<slug>.json    impronte dei file indicizzati (OPT-54)
│  ├─ graphify/<slug>.json     versione di Graphify dell'ultima estrazione (decisione A15)
│  └─ hooks/<slug>/            snapshot di preCompact, coda del changelog (HKC-04, HKC-05)
├─ assets/                     immagini estratte dall'ingest
├─ jobs/<id>/job.json, log.txt ultimi 20 job (UI-15)
├─ backups/                    ultimi 10 salvataggi della configurazione (CFG-08)
└─ logs/                       setup-*.log, dashboard.log, mcp-<nome>.log, hooks.log
```

**Permessi dei segreti.** Su Linux e macOS `secrets.yaml` è creato con modo `0600`. Su Windows l'ACL lascia l'accesso al solo utente corrente [DEDOTTO: va eseguito `icacls` o l'API ACL, da verificare in TST-25]. Una variabile `LIMET2_*` prevale sul file (C4); la dashboard ne mostra l'origine.

**Perché non `PLUGIN_DATA`.** [CPR] espande `${PLUGIN_DATA}` in `mcp.json` e [CLI-ENV]/[HR] danno `COPILOT_PLUGIN_DATA` agli hook, ma:
1. la sua posizione non è documentata (GAP-03);
2. esiste solo nei processi lanciati da Copilot, mentre `setup.py`, la dashboard e i comandi da terminale girano fuori da Copilot;
3. non è documentato se sopravvive a `copilot plugin uninstall` + `install` (RF-02) [DEDOTTO];
4. l'utente deve poter spostare i dati con una variabile (RF-36).

`$COPILOT_PLUGIN_DATA` si usa solo come ripiego degli hook, se la sandbox impedisce di scrivere altrove (GAP-13, HKC-04/05).

### 9.8 Setup ex novo `scripts/setup.py` (TB-09)

Lo script usa solo la libreria standard e si lancia con il comando di UC-20, da terminale, dalla skill `limet-setup` o dal primo avvio della dashboard:

```text
uv run --no-project --no-config --managed-python --python 3.12 "<cartella plugin>/scripts/setup.py" [--check|--sync|--repair|--uninstall [--purge]] [--yes] [--qdrant-port N]
```

| Passo | Azione | Dettaglio tecnico | Idempotenza | Fonti |
| --- | --- | --- | --- | --- |
| S1 | Prerequisiti | `uv --version` ≥ 0.9 (Q-27); `git --version`; OS e architettura → chiave di `qdrant.lock`; porte 6433 e 8787 libere (bind di prova su `127.0.0.1`); `copilot --version` solo come avviso. Con `--check` esegue S1 e legge lo stato di S2–S7 senza scrivere nulla | sola lettura | [UV-INST]; [QDR-REL] |
| S2 | `LIMET2_HOME` | Crea `venv/`, `qdrant/`, `cache/`, `assets/`, `jobs/`, `backups/`, `logs/`. Acquisisce `setup.lock` con creazione esclusiva; se il pid registrato non esiste più, il lock è vecchio e si rimuove | cartelle esistenti invariate | RF-36 |
| S3 | venv | `UV_PROJECT_ENVIRONMENT=<home>/venv uv sync --project <plugin> --frozen --no-dev --no-install-project --managed-python --python 3.12`. Il Python *managed* sta nello store condiviso di uv [UV-PY] | uv non cambia nulla se il venv è già allineato al lock | [UV-ENV]; [UV-LOC]; [UV-PY] |
| S4 | Graphify | `<venv>/python -c "import importlib.metadata as m; print(m.version('graphifyy'))"` deve dare `0.9.32`; esiste `<venv>/Scripts/graphify-mcp.exe` (Windows) o `<venv>/bin/graphify-mcp`. Poi scrive il marcatore `venv/.limet2-env.json` | marcatore riscritto solo se cambia | `pyproject.toml:11`; Q-19 |
| S5 | Qdrant nativo | Scarica l'asset di `qdrant.lock` in un file temporaneo dentro `qdrant/`, verifica lo SHA-256 (se diverso: cancella e si ferma senza estrarre), estrae in `qdrant/<versione>/`. Genera `qdrant/config.yaml` con `service.host: 127.0.0.1`, `service.http_port: 6433`, `service.grpc_port: null`, `service.enable_cors: false`, `telemetry_disabled: true`, `storage.storage_path` e `storage.snapshots_path` in `qdrant/`. Avvia con `--config-path` e attende `GET /readyz` | binario presente con hash giusto = niente download | [QDR-REL]; [QDR-CFG]; [QDR-MON] |
| S6 | Ollama condiviso | `GET http://127.0.0.1:11434/api/tags`. Se Ollama manca, mostra il comando ufficiale (Windows `OllamaSetup.exe` [OLL-WIN], Linux `curl -fsSL https://ollama.com/install.sh \| sh` [OLL-LNX]) e lo esegue **solo su conferma interattiva**; `--yes` non installa Ollama (OOS-08). Se il modello manca: `POST /api/pull` con avanzamento (`embeddinggemma`, 622 MB [OLL-GEM]). Verifica che Ollama sia almeno alla versione 0.11.10 [OLL-GEM] (come si legge la versione: [DEDOTTO]) e la dimensione 768 con un `POST /api/embed` di prova | modello presente = nessun pull | [OLL]; [OLL-EMBED]; decisioni A13, A18 |
| S7 | Configurazione | Scrive `config.yaml` con i default CFG **solo se assente**; se è malformato si ferma (OPT-42). Crea `projects.json` vuoto se manca (decisione A14). `secrets.yaml` nasce al primo segreto | file esistenti mai sovrascritti | RF-48 |
| S8 | Verifica finale | Esegue il doctor (`python -m limet2.doctor` nel venv) e stampa esito, causa e rimedio di ogni controllo. Log completo in `logs/setup-<data>.log` (UI-14) | sola lettura | RF-37 |
| S9 | `--sync` | Dopo `copilot plugin update`: ripete S3 e S4 sul nuovo `uv.lock`. Se `qdrant.lock` cambia versione, salva uno snapshot delle collection in `qdrant/snapshots/` [DEDOTTO], installa il nuovo binario accanto al vecchio, ferma il vecchio, avvia il nuovo sullo stesso storage e rimuove il vecchio solo se `/readyz` risponde; altrimenti riavvia il vecchio | nessuna differenza = "nulla da fare" | RF-48 |

Altre modalità (RF-48): `--repair` ricrea il venv e riverifica Qdrant senza toccare configurazione e dati; `--uninstall` rimuove `venv/` e i binari di Qdrant e lascia `config.yaml`, `projects.json` e `qdrant/storage`; `--purge` cancella tutto `LIMET2_HOME` dopo una doppia conferma; `--yes` risponde sì alle conferme interne a `LIMET2_HOME`; `--qdrant-port` cambia la porta (Q-24). La disinstallazione del setup precede `copilot plugin uninstall`, che non conosce `LIMET2_HOME`.

**Isolamento.** I processi figli (uv, Qdrant, Python del venv) ricevono un ambiente ripulito:
- si tolgono `PYTHONPATH`, `PYTHONHOME`, `VIRTUAL_ENV` e le variabili `CONDA_*`, si imposta `PYTHONNOUSERSITE=1`;
- per Qdrant si tolgono tutte le `QDRANT__*`, che in Qdrant prevalgono sul file di configurazione [QDR-CFG];
- uv riceve `--no-config` e `UV_NO_ENV_FILE=1` [UV-ENV], così non legge `uv.toml` o `.env` dell'utente;
- si conservano `PATH`, la home dell'utente, le variabili di sistema e i proxy (`HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`), necessari per i download in rete aziendale [DEDOTTO].

**Marcatore.** `venv/.limet2-env.json` contiene `uv_lock_sha256`, `plugin_version`, `python` e `graphify`. Hook, launcher MCP e dashboard lo confrontano con l'impronta di `uv.lock` della copia installata. Se non coincide, chiedono `setup --sync` e non installano nulla da soli (RF-48).

### 9.9 Ambienti AMB-01 e AMB-02 (TB-10)

| Aspetto | AMB-01 runtime | AMB-02 sviluppo |
| --- | --- | --- |
| Chi lo usa | Utente con il plugin installato dal marketplace | Sviluppatore di LIMET2-Copilot con il vecchio LIMET (UC-21) |
| Caricamento del plugin | `copilot plugin install limet2-copilot@limet2-marketplace` | `copilot --plugin-dir plugins/limet2-copilot` [CLI-HELP] |
| `LIMET2_HOME` | `~/.limet2-copilot` | `<repo>/.dev-home` (ignorata da git) |
| Ambiente Python | `LIMET2_HOME/venv`, creato da S3 | `UV_PROJECT_ENVIRONMENT=<repo>/.dev-home/venv uv sync --project plugins/limet2-copilot` (gruppo dev compreso). I test: `uv run --project plugins/limet2-copilot --frozen pytest`. Sono la forma completa dei comandi brevi `uv sync` / `uv run pytest` di DOC-06 (DEC-59) |
| Qdrant | Nativo, `127.0.0.1:6433`, `infra.qdrant.managed: yes` | Docker esistente, `infra.qdrant.url: http://localhost:6333`, `managed: no` (CFG-02) [ENV-DEV]. OPT-50 lo contatta su `127.0.0.1` |
| Ollama | Condiviso, `127.0.0.1:11434` | Lo stesso |
| Collection | `CRB_<slug>` dei progetti registrati | Solo `CRB_l2c_test_<run>_*`, cancellate a fine suite |
| Setup nativo | Completo | Solo `--check`, oppure con un `LIMET2_HOME` temporaneo e la porta 6433. Il collaudo completo si fa in CI su macchine pulite (Q-25, TB-33) |

**Protezione delle collection esistenti (AMB-02).** Le collection del Qdrant Docker non si toccano mai: `CRB_cosmo_bpmn_kit` (758 punti), `CRB_csi_cosmo` (5.529), `CRB_helios` (901), `CRB_mudeopenbtcet` (1.053), `CRB_mudeopensrvet` (1.168), `CRB_mudeopensrvetsuap` (371), `project_docs` (2.424). Le difese sono tre:
1. La fixture di sessione dei test registra nomi e conteggi delle collection all'inizio e li confronta alla fine (RF-49).
2. Il client usato dai test rifiuta ogni scrittura o cancellazione su nomi senza il prefisso `CRB_l2c_test_`.
3. Il cleanup cancella solo le collection con il prefisso del run corrente.

### 9.10 Launcher MCP `mcp/launch.py` (TB-11)

Il launcher usa solo la libreria standard e gira con il Python 3.12 *managed* scelto da `uv run --no-project` (TB-04). Non installa mai nulla.

| Passo | Comportamento |
| --- | --- |
| L1 | Legge il nome del server da `argv[1]` (`cerebro`, `db`, `graphify`); un nome diverso è un errore |
| L2 | Risolve `LIMET2_HOME` con `limet2.home.resolve()` (TB-08), importato da `<plugin>/lib` |
| L3 | Se manca `venv/` o il marcatore, scrive su stderr `LIMET2-Copilot: ambiente non installato. Esegui il setup: uv run --no-project --no-config --managed-python --python 3.12 "<plugin>/scripts/setup.py"` ed esce con 1 (RF-47) |
| L4 | Se `uv_lock_sha256` del marcatore è diverso dall'impronta di `<plugin>/uv.lock`, scrive `… ambiente non allineato alla versione del plugin: esegui setup.py --sync` ed esce con 1 (RF-48) |
| L5 | Prepara l'ambiente: `PYTHONPATH=<plugin>/lib` (sostituisce quello dell'utente), `PYTHONNOUSERSITE=1`; toglie `PYTHONHOME` e `VIRTUAL_ENV`; imposta `LIMET2_PLUGIN_ROOT=<plugin>` |
| L6 | Comando: `cerebro` → `<venv>/python -m limet2.mcp.cerebro`; `db` → `<venv>/python -m limet2.mcp.db`; `graphify` → `<venv>/Scripts/graphify-mcp.exe` (Windows) o `<venv>/bin/graphify-mcp`, senza argomenti come in LIMET2 (`.mcp.json:8`) |
| L7 | Su Linux e macOS sostituisce il processo (`os.execve`). Su Windows avvia il figlio con stdin e stdout ereditati e ne restituisce il codice di uscita [DEDOTTO: `os.execv` su Windows non conserva lo stdio del client MCP in modo affidabile; lo verifica TST-12] |

Gli errori dei server vanno su stderr e in `logs/mcp-<nome>.log`, mai su stdout, che è riservato a JSON-RPC.

### 9.11 Server MCP `cerebro` (TB-12)

Server stdio JSON-RPC come in LIMET2 (`mcp/cerebro/server.py`), eseguito nel venv. I tool arrivano al modello come `cerebro-<tool>` in Copilot CLI [CLI-LOC] e come `cerebro/<tool>` negli agenti [CA].

| Tool | Parametri | Risultato | Rispetto a LIMET2 |
| --- | --- | --- | --- |
| `cerebro_search` | `query` (obbligatorio); `project` (facoltativo); `limit` 1–20, default 5; `include_linked`, default `true` | `results[]` con `collection`, `source`, `score`, `text`; `errors[]` con `collection` ed `error` per le collection collegate non raggiungibili (OPT-37, RF-50 f) | `mcp/cerebro/server.py:142`; embedding su `/api/embed` (BUG-32) |
| `cerebro_count` | `project` | punti per collection | `mcp/cerebro/server.py:155` |
| `cerebro_list` | `project` | elenco dei `source` con conteggio, ottenuto con facet (OPT-55) | `mcp/cerebro/server.py:160` |
| `cerebro_ingest` | — | **non esposto** (Q-17, DEC-38): il re-index resta dell'utente (RF-32), dalla dashboard o con `limet.py reindex` | `mcp/cerebro/server.py:165`; BUG-18 |
| `cerebro_register` | — | **non esposto** (DEC-52): la registrazione si fa dalla dashboard (UI-10, API-08) | `mcp/cerebro/server.py:170`; BUG-03 |

**Risoluzione del progetto** (corregge BUG-33, `mcp/cerebro/server.py:56-62`):
1. parametro `project` esplicito, se è uno slug registrato;
2. altrimenti la cartella della sessione, se l'ambiente del server contiene `COPILOT_SESSION_CWD` o `COPILOT_PROJECT_DIR` [CLI-ENV] (GAP-09);
3. altrimenti la cwd del processo (GAP-10);
4. la cartella trovata si confronta con le root registrate: vince la root più lunga che ne è prefisso, con percorsi normalizzati e senza distinzione di maiuscole su Windows;
5. se nessuna root corrisponde: errore esplicito con l'elenco degli slug, mai il basename della cwd.

**Altre regole**:
- La collection di un progetto è `CRB_<slug>`; i collegamenti vengono da `projects.json` (RF-27).
- Qdrant e Ollama sono quelli di `config.yaml` (CFG-02), mai di variabili generiche (BUG-36).
- Con `managed: yes`, se `GET /readyz` fallisce, il server avvia il Qdrant del plugin, attende al massimo 10 s e riprova (DEC-56). Con `managed: no` restituisce l'errore e non avvia nulla.

### 9.12 Server MCP `db` (TB-13)

| Aspetto | Progetto |
| --- | --- |
| Tool | `db_query(sql, project?, limit?)`, come `mcp/db/server.py:115` |
| Progetto | Stessa risoluzione di §9.11. Se il progetto non ha un DB configurato: errore esplicito. Non si ripiega sul primo progetto con un DB, come fa `mcp/db/server.py:64-71` |
| Sessione | Connessione in sola lettura (`readonly=True` di psycopg2), `statement_timeout` dal timeout di CFG-04 |
| SQL | Una sola istruzione; ammessi `SELECT`, `WITH`, `VALUES`. Si esegue come `SELECT * FROM (<sql>) q LIMIT <limit+1>`: la riga in più serve solo a segnalare `truncated: true`. Il limite di default è 100 (`mcp/db/server.py:61`, CFG-04) |
| Segreti | La password viene da `secrets.yaml` o da `LIMET2_*` (C4). Non compare mai nelle risposte né nei messaggi d'errore (RF-20) |
| Configurazione | Gli errori di `config.yaml` si segnalano, non si ignorano (BUG-25) |

### 9.13 Server MCP `graphify` (TB-14)

È `graphify-mcp` del pacchetto `graphifyy[mcp]==0.9.32` installato nel venv (Q-19), lanciato da `launch.py` e mai cercato nel PATH (BUG-34, RF-47). L'estrazione del grafo è un job (UI-14, API-12) che usa il `graphify` dello stesso venv. Alla prima estrazione è completa e registra la versione in `cache/graphify/<slug>.json` (decisione A15). I blocchi istruzioni dei target non nominano il comando `graphify` (BUG-37, RF-26).

### 9.14 Prestazioni e robustezza di CEREBRO (TB-15)

Sintesi del progetto. Misure, motivazioni e scarti (SCA-C01…C10) sono in `PROPOSTE-EVOLUTIVE.md` §3; gli obiettivi sono quelli di RF-50 e RF-51.

| OPT | Progetto in `lib/limet2` | Corregge | Obiettivo / verifica |
| --- | --- | --- | --- |
| OPT-50 | `embed` e `qdrant`: un URL locale con `localhost` si normalizza a `127.0.0.1` | MIS-02 (circa 2 s in più per chiamata) | RF-50 (a); TST-21 |
| OPT-51 | Un solo client `embed(texts, kind)` su `POST /api/embed`, con `keep_alive` da `cerebro.ollama.keep_alive` (default 30m; chiave nuova in CFG-02 [DEDOTTO]) | BUG-32 (`mcp/cerebro/server.py:51-53`) | RF-50 (b) |
| OPT-52 | Embedding a lotti di 32 testi, timeout e retry per lotto | BUG-39 (`mcp/cerebro/ingest_docs.py:210-227`) | file da 2.000 chunk senza errori |
| OPT-53 | Upsert a lotti di al massimo 256 punti, con `wait` | BUG-40 (`mcp/cerebro/ingest_docs.py:309-310`) | nessun limite di 32 MB per richiesta |
| OPT-54 | Manifest per file (SHA-256) e per chunk in `cache/manifests/<slug>.json`; i file invariati si saltano e i vettori dei chunk invariati si riusano | — | contenuto invariato: 0 embedding; un paragrafo cambiato in 100 chunk: ≤ 5 |
| OPT-55 | Indice `keyword` su `source` e `cerebro_list` con facet [QDR-IDX] [QDR-FACET] | — | 5.529 punti in < 50 ms |
| OPT-56 | Prompt di task per modello, applicati a ogni chunk e a ogni query: `embeddinggemma` `title: none \| text: ` / `task: search result \| query: ` [GEM-MC]; `nomic-embed-text` `search_document: ` / `search_query: ` [NOMIC-HF] | — | Q-22; MIS-07, MIS-14 |
| OPT-57 | La ricerca chiede solo i campi del payload che mostra | — | p95 < 400 ms su 3 collection |

Modello: `embeddinggemma` con i suoi prompt (decisione A18, DEC-47; `PROPOSTE-EVOLUTIVE.md` §3.8.4). `nomic-embed-text` resta selezionabile in CFG-02. `embeddinggemma` richiede Ollama ≥ 0.11.10 [OLL-GEM]: lo verificano il setup (S6) e il doctor. Il prompt è legato al modello in `lib/limet2/embed.py`, quindi cambiare modello cambia anche i prompt. La dimensione si ricava dal primo embedding e si confronta con `infra.ollama.dim` (OPT-27; 768 per entrambi i modelli). Se cambiano modello o dimensione serve un re-index `--force` (CFG-02).

**Stima del costo (RF-51).**
- Il doctor e la pagina Integrazioni leggono `GET /api/ps` [OLL-PS]: `size_vram` pari a 0 significa CPU.
- L'ingest salva i chunk/s misurati nel manifest. Prima di un `--force` la stima è punti della collection diviso chunk/s.
- Sopra la soglia (default 10 minuti) API-11 chiede conferma. La chiave della soglia è nuova: `cerebro.reindex.confirm_minutes` in CFG-02, accanto al modello di embedding [DEDOTTO].

### 9.15 Hook e contratti HKC-xx (TB-16)

`hooks/limet_hook.py` è un trampolino con la sola libreria standard. Il guardrail (HKC-03) gira **dentro** il trampolino, quindi funziona anche senza venv; gli altri eventi si eseguono nel venv con `python -m limet2.hooks <evento>`. Il parser accetta sia i campi camelCase (`toolName`, `toolArgs`) sia la variante snake_case (`tool_input`) ([HR]:448-475). Ogni hook rilegge `config.yaml` a ogni esecuzione (CFG-06).

| HKC | Evento [HR] | Registrazione | Input usato | Output | Errori e timeout | Scrive | Requisiti |
| --- | --- | --- | --- | --- | --- | --- | --- |
| HKC-01 | `sessionStart` ([HR]:315-352) | sempre | `source` (`startup`, `resume`, `new`), `cwd` | `additionalContext` con: radice assoluta del plugin (mitiga GAP-06); slug del progetto e progetti collegati, con l'invito a usare `cerebro_search` con `project=<slug>`; ciclo attivo e task aperti; promemoria di verifica se c'è un task `in_progress` e `hooks.reminder` è attivo; snapshot di preCompact in sospeso; avviso "esegui il setup" o "setup --sync" se il marcatore manca o non coincide | fail-open; timeout = nessun contesto | applica la coda del changelog (HKC-04); marca lo snapshot come consumato | RF-08, RF-10, RF-11, RF-12 |
| HKC-02 | `userPromptSubmitted` ([HR]:419) | **condizionale**: solo se TST-19 conferma GAP-16 (DEC-55) | `prompt` | Previsto: `additionalContext` con intento riconosciuto (`hooks.intent`) e promemoria. [HR]:419 dice però che l'output degli hook command viene scartato (GAP-16) | — | — | RF-09, RF-12; Q-06 |
| HKC-03 | `preToolUse` ([HR]:448-475, 745-747) | `matcher: "bash\|powershell"` | `toolName`; `toolArgs.command` oppure `tool_input.command` | Solo in caso di regola violata: `{"permissionDecision":"deny","permissionDecisionReason":"LIMET: <regola> — <cosa fare>"}`. Altrimenti nessun output. **Mai** `allow`, che salterebbe le richieste di permesso | Ogni eccezione è intercettata: nessun output ed exit 0, quindi nessun blocco per crash (RF-25). Il timeout è fail-open ([HR]:905-914) | nessun file; una riga di diagnostica in `logs/hooks.log` senza il testo del comando [DEDOTTO] | RF-06, RF-24, RF-25 |
| HKC-04 | `postToolUse` ([HR]:508-523) | `matcher: "edit\|create\|apply_patch\|Edit\|Write"` | `toolName`; percorso del file da `toolArgs` (candidati `path`, `file_path`, `filePath`; per `apply_patch` le intestazioni `*** Add File:` / `*** Update File:` [DEDOTTO]; GAP-01); `toolResult.resultType` = `success`; `cwd` | Nessuno, salvo uno snapshot di preCompact in sospeso: `additionalContext`, al massimo 10 KB ([HR]:786-787) | fail-open | Una riga nel change log della TASK_LIST attiva (HKC-04a); se la scrittura fallisce, la riga va nella coda (HKC-04b) | RF-07, RF-11 |
| HKC-05 | `preCompact` ([HR]:710-735) | sempre | `trigger`, `transcriptPath` | Nessuno: l'output è ignorato (GAP-02) | fail-open | `cache/hooks/<slug>/snapshot.json` con slug, ciclo, task `in_progress`, task aperti, ultimi 10 file del change log, data e `pending: true`; ripiego in `$COPILOT_PLUGIN_DATA` | RF-11 |
| HKC-06 | Tutti (wrapper comune) | — | stdin JSON (al massimo 1 MB), evento da `argv` | Esattamente un oggetto JSON o niente ([HR]: output vuoto o non valido = comportamento di default) | Eccezione globale intercettata; exit sempre 0 (TB-05) | `logs/hooks.log`, se scrivibile | RF-24, RF-25 |

**HKC-03, regole del guardrail** (sempre attivo, CFG-06):
- Regole di LIMET2: build e test (`hooks/guardrail.sh:23`), comandi a effetti persistenti (`hooks/guardrail.sh:29`), comandi distruttivi (`hooks/guardrail.sh:35`).
- Corpus di aggiramenti di OPT-10.
- Forme PowerShell equivalenti: `Remove-Item -Recurse -Force`, `rd /s`, `del /s` (RF-06).
- `gh pr merge` e `glab mr merge` (OOS-13).
- Il comando si divide sui separatori `;`, `&&`, `||`, `|` e si analizza ogni segmento con `shlex`. I wrapper `bash -c`, `sh -c`, `cmd /c`, `powershell -Command` e `pwsh -c` si aprono e se ne analizza il contenuto (OPT-10) [DEDOTTO].
- Nessuno stato tra due chiamate: gli hook preToolUse di chiamate parallele girano in parallelo ([HR]:506).
- Il messaggio indica la regola e l'alternativa, per esempio "i test li esegue l'utente con `!`, vedi limet-test". Il comando `!` è eseguito dall'utente e non passa dal tool dell'agente [CLI-DOC] `topic:input#shell-commands`.

**HKC-04a, riga del change log** (corregge BUG-01 e BUG-21):
- La TASK_LIST attiva è quella modificata più di recente, come `hooks/changelog.sh:29-31`.
- L'intestazione può essere sia `## Registro modifiche` (`hooks/changelog.sh:58`) sia `## Change log` (`skills/limet-new/SKILL.md:178`).
- Il formato della riga è quello di `hooks/changelog.sh:52`. `create` o `*** Add File:` danno created; gli altri casi modified.
- Le righe si accorpano per percorso normalizzato più task, non per sottostringa come `hooks/changelog.sh:49`.
- Le esclusioni di ambito sono quelle di `hooks/changelog.sh:39-41`, calcolate su percorsi relativi alla root in forma `/` anche su Windows. L'esclusione specifica della cartella dell'host diventa un'esclusione generica delle cartelle che iniziano con un punto [DEDOTTO].
- La scrittura è atomica (file temporaneo + `os.replace`) sotto un file di lock, al posto della scrittura diretta di `hooks/changelog.sh:70-71`.

**HKC-04b, coda** (GAP-13). Se la sandbox degli hook impedisce di scrivere nella TASK_LIST, la riga si accoda in `LIMET2_HOME/cache/hooks/<slug>/changelog-queue.jsonl` oppure, se anche lì la scrittura fallisce, in `$COPILOT_PLUGIN_DATA/changelog-queue.jsonl` ([HR]:202-210). La coda si applica in HKC-01 e in `limet-task`, con la stessa funzione di HKC-04a; `limet-status`, che è in sola lettura (RF-44), ne segnala solo la presenza.

**Reiniezione dopo la compattazione.** preCompact non può restituire contesto (GAP-02). Lo snapshot di HKC-05 rientra quindi in tre modi:
1. con il primo `postToolUse` successivo (HKC-04, `additionalContext`);
2. con `sessionStart` alla ripresa (HKC-01);
3. con la regola "se non sai su quale task stai lavorando, esegui `limet-status`" (TB-19).

**Prestazioni.** L'obiettivo è p95 < 300 ms per hook su una macchina di riferimento [DEDOTTO], misurato da `tests/bench/` (TST-21). Pesano l'avvio di `uv run` e, tranne per il guardrail, un secondo processo Python.

### 9.16 Skill (TB-17) e template (TB-27)

Frontmatter [SK]: `name`, `description` (descrive anche quando usarla: serve all'invocazione automatica, RF-09), `disable-model-invocation` dove indicato; gli argomenti arrivano con `$ARGUMENTS`. `allowed-tools` serve solo a pre-approvare i tool [SK] e i nomi accettati non sono documentati (GAP-11): non si usa per limitare nulla. I prompt delle skill sono in inglese, i documenti prodotti nella lingua di `general.language` (Q-14, RF-21).

Le skill che eseguono codice lanciano `uv run --no-project --quiet --python 3.12 "<plugin>/scripts/limet.py" <comando>` con il tool shell. `<plugin>` è la radice assoluta che HKC-01 mette nel contesto. In mancanza si usa la cartella d'installazione `~/.copilot/installed-plugins/limet2-marketplace/limet2-copilot` [CPR] (GAP-06). Nessun percorso è relativo alla cwd (RF-31; corregge BUG-12, `skills/limet-new/SKILL.md:12`, `skills/limet-test/SKILL.md:19`).

| Skill | Comando | Scopo | Agente / script | Modello può invocarla | Requisiti |
| --- | --- | --- | --- | --- | --- |
| `limet-new` | `/limet2-copilot:limet-new <descrizione>` | Nuovo ciclo in `limet/changes/<data-slug>/` | agente `limet2-copilot:limet-writer` per i documenti (A5); VCS facoltativo | sì | RF-03, RF-04 |
| `limet-task` | `/limet2-copilot:limet-task <n>` | Brief del task, **attesa dell'OK esplicito**, implementazione | agente `limet2-copilot:limet-gate` prima di `done` (Q-08); applica la coda del changelog | sì | RF-28 |
| `limet-test` | `/limet2-copilot:limet-test` | Piano ed esito dei test; il comando lo esegue l'utente con `!` | `limet.py run-tests` (Q-12, RF-17); `limet-gate` | sì | RF-17 |
| `limet-bug` | `/limet2-copilot:limet-bug <descrizione>` | Ciclo di correzione con BUG_REPORT | `limet-writer`; VCS facoltativo | sì | RF-03 |
| `limet-archive` | `/limet2-copilot:limet-archive` | Archivia il ciclo in `limet/archive/` | VCS facoltativo | sì | RF-03 |
| `limet-analyze` | `/limet2-copilot:limet-analyze` | 7 documenti di analisi in `docs/` | agente `limet2-copilot:limet-analyzer` (RF-14) | sì | RF-14 |
| `limet-cerebro` | `/limet2-copilot:limet-cerebro <domanda>` | Ricerca nella knowledge base; il re-index lo avvia l'utente | tool MCP `cerebro_*`; per il re-index: dashboard o `! … limet.py reindex --project <slug>` | sì | A16, RF-32 |
| `limet-doctor` | `/limet2-copilot:limet-doctor` | Controlli di UC-14, in sola lettura | `limet.py doctor` | sì | RF-37 |
| `limet-status` | `/limet2-copilot:limet-status` | Stato del ciclo e comando consigliato, in sola lettura; segnala la coda del changelog in sospeso | `limet.py status` | sì | RF-44 |
| `limet-pr` | `/limet2-copilot:limet-pr` | `PR_DESCRIPTION.md` offline; con VCS attivo, anteprima della PR/MR | `limet.py pr`, `limet.py vcs` | no [DEDOTTO] | RF-45, RF-38 |
| `limet-setup` | `/limet2-copilot:limet-setup` | Esegue `setup.py --check` e mostra il comando completo da lanciare con `!` | `scripts/setup.py` | no [DEDOTTO] | RF-48 |
| `limet-dashboard` | `/limet2-copilot:limet-dashboard` | Avvia la dashboard staccata dal terminale e ne stampa l'URL | `limet.py dashboard` | no [DEDOTTO] | RF-39; DEC-49 |

**Invocazione degli agenti.** La skill scrive in chiaro "usa l'agente `limet2-copilot:limet-writer`", cioè il nome qualificato [CPR], e passa i percorsi dei documenti. Il tool di delega è `task` ([HR]:889-901). Corregge BUG-19 (`docs/SUBAGENTS.md:9-10`).

**Template (TB-27, Q-04).** I template dei documenti di ciclo restano dentro i `SKILL.md`, come `skills/limet-new/SKILL.md:178`, con la stessa struttura di LIMET2 (RF-04). LIMET2-Copilot ne è l'unica fonte. TST-14 confronta intestazioni e campi con quelli di LIMET2, con differenze ammesse solo da un elenco esplicito. Si aggiunge il template CODEBASE_ANALYSIS, citato ma assente in LIMET2 (BUG-20).

### 9.17 Agenti (TB-18)

Frontmatter [CA]: `name`, `description`, `tools` con gli alias ufficiali (`read`, `search`, `edit`, `execute`, `agent`, `web`, `todo`) e i tool MCP nella forma `server/tool`. `model` non si imposta: vale quello della sessione.

| Agente | File | `tools` | Scrive | Invocato da |
| --- | --- | --- | --- | --- |
| `limet-writer` | `com.github.copilot/agents/limet-writer.agent.md` | `read, search, edit` | documenti del ciclo | `limet-new`, `limet-bug` |
| `limet-gate` | `com.github.copilot/agents/limet-gate.agent.md` | `read, search, cerebro/cerebro_search` | nulla (RF-13) | `limet-task`, `limet-test` |
| `limet-analyzer` | `com.github.copilot/agents/limet-analyzer.agent.md` | `read, search, edit` | 7 documenti in `docs-limet/` (Q-32, DEC-64; corregge BUG-41) | `limet-analyze` |

Nessun agente ha `execute`: build, test e comandi restano dell'utente (guardrail HKC-03).

### 9.18 Regole sempre attive (TB-19)

File `com.github.copilot/rules/limet-rules.md` [CPC]. Il formato del file di regole non è descritto in dettaglio, quindi TST-19 verifica con `/env` che venga caricato (RSK-24). Se non viene caricato, le stesse regole vanno nel blocco istruzioni del target (TB-28). Riprendono `CLAUDE.md:5-12` riscritte per Copilot:

| Regola | Contenuto | Origine |
| --- | --- | --- |
| R1 | **Approvazione**: prima di modificare file, presenta il brief e attendi un OK esplicito. È la sola regola, uguale in regole, skill e guide | decisione A4; RF-28; corregge BUG-17 (`CLAUDE.md:10` contro `skills/limet-task/SKILL.md:15-16` e `skills/limet-new/SKILL.md:30`) |
| R2 | Non eseguire build, test, comandi persistenti o distruttivi: proponili all'utente | RF-06 (coerente con HKC-03) |
| R3 | Il re-index della knowledge base è un'operazione dell'utente | RF-32 |
| R4 | Per la knowledge base usa `cerebro_search` con `project=<slug>` | RF-10 |
| R5 | Intento: una feature porta a `limet-new`, un bug a `limet-bug`, un'analisi a `limet-analyze` | Q-06 (fallback di HKC-02) |
| R6 | Un task diventa `done` solo dopo `limet-gate` | Q-08 |
| R7 | Se dopo una compattazione non sai su quale task stai lavorando, esegui `limet-status` | RF-11 |
| R8 | VCS: ogni scrittura passa per l'anteprima e un OK esplicito; mai push, merge o chiusure | RF-38; OOS-13 |
| R9 | Scrivi i documenti nella lingua configurata | RF-21 |

### 9.19 Libreria `lib/limet2/` (TB-20), script (TB-21) e istruzioni dei target (TB-28)

| Modulo | Responsabilità | Corregge / requisito |
| --- | --- | --- |
| `home` | Risoluzione di `LIMET2_HOME` e percorsi derivati (sola libreria standard) | RF-36; BUG-16 |
| `config` | Schema CFG-01…08, lettura, validazione, anteprima delle differenze, scrittura atomica con backup (ultimi 10). Gli errori si segnalano. Si leggono solo le variabili `LIMET2_*` | RF-40, RF-47; BUG-25, BUG-36 |
| `secrets` | `secrets.yaml` con permessi ristretti, precedenza delle variabili (C4), API in sola scrittura | RF-20; OPT-41 |
| `registry` | `projects.json`: slug, root, cartelle docs, moduli, collegamenti, DB e infrastruttura per progetto | A14; BUG-24 |
| `cycle` | Ciclo attivo (TASK_LIST più recente, `hooks/changelog.sh:29-31`), task (`pending\|in_progress\|blocked`, `hooks/precompact.sh:38`), change log con entrambe le intestazioni, coda | BUG-01 |
| `embed`, `qdrant` | Client Ollama `/api/embed` e client Qdrant con lotti, timeout, retry e `127.0.0.1` | OPT-50…53, OPT-56 |
| `ingest`, `convert` | Chunking, manifest, conversione dei documenti (riprende `doc_to_markdown`), pulizia per root (`--prune-root` esposto) | OPT-54; BUG-04 |
| `qdrant_ctl` | Avvio, arresto e stato del Qdrant nativo (pid, `/readyz`) | A12; BUG-35 |
| `doctor`, `status`, `pr` | Logica di FEV-01, FEV-02, FEV-03, condivisa da skill e dashboard | RF-37, RF-44, RF-45 |
| `jobs` | Job in sottoprocesso (TB-24) | RF-41; BUG-29 |
| `vcs` | Client REST GitHub/GitLab (TB-25) | RF-38 |
| `graph` | Estrazione Graphify del venv e marcatore di versione | A15; BUG-34 |
| `instructions` | Blocchi istruzioni dei target (TB-28) | RF-26; BUG-30, BUG-31, BUG-37 |
| `runtests` | Esecuzione dei test con esito compatto | RF-17; Q-12 |
| `hooks` | HKC-01…05; il guardrail usa solo la libreria standard | TB-16 |
| `mcp` | Server `cerebro` e `db` (JSON-RPC stdio) | TB-12, TB-13 |
| `dashboard` | App FastAPI (TB-22) | RF-39…42 |
| `cli` | Sottocomandi di `scripts/limet.py` | TB-21 |

**TB-21 `scripts/limet.py`.** È un trampolino con la sola libreria standard, come `launch.py`: controlla il marcatore e poi esegue `<venv>/python -m limet2.cli <comando>`. Comandi: `doctor`, `status`, `pr`, `vcs`, `init`, `reindex`, `graphify`, `instructions`, `qdrant start|stop|status`, `dashboard`, `run-tests`. `run-tests` gira nel trampolino stesso, perché deve funzionare anche senza venv (RF-17). Sostituisce `scripts/run-tests.sh` con un solo script Python (Q-12): esito OK → log cancellato; FAIL → `raw.log` più le ultime 60 righe in TEST_EXECUTION.

**TB-28 istruzioni dei target** (RF-26). `limet.py instructions --project <slug> --target copilot|agents` scrive un blocco tra marcatori in `.github/copilot-instructions.md` o in `AGENTS.md`:
- nomina i tool MCP (`cerebro_search` e i tool di Graphify);
- non contiene percorsi assoluti di script né il comando `graphify`, a differenza di `mcp/cerebro/register_project.py:43` e `:59-64` (BUG-37);
- non cita `C:\Progetti\CEREBRO\scripts\query_qdrant.py` né il nome `mcp__cerebro__…` (BUG-30);
- per il re-index rimanda a "Dashboard → Operazioni → Re-index" e non a "Launcher → Re-index" (BUG-31).

### 9.20 Dashboard: backend (TB-22), frontend (TB-23) e job (TB-24)

**Avvio.** `limet.py dashboard` (dalla skill `limet-dashboard` o da terminale):
1. Controlla il marcatore. Se il venv manca, da terminale propone il setup con conferma (come `dashboard/run.py:141-158`); dalla skill stampa il comando del setup e si ferma.
2. Con `infra.qdrant.managed: yes` avvia il Qdrant del plugin se non risponde. Docker non si usa mai: corregge BUG-35 (`dashboard/run.py:85-104`, `dashboard/run.py:107-123`).
3. Genera un token casuale (`secrets.token_urlsafe(32)`) e lo salva in `cache/dashboard.json` con permessi ristretti. Così un secondo avvio riapre la stessa istanza invece di fallire sulla porta occupata [DEDOTTO].
4. Avvia uvicorn del venv su `127.0.0.1:<general.dashboard.port>` (default 8787) come processo staccato: `start_new_session` su POSIX, `DETACHED_PROCESS` su Windows.
5. Apre il browser su `http://127.0.0.1:8787/#t=<token>` se `general.dashboard.open_browser` è attivo, e stampa comunque l'URL.

La dashboard non avvia mai Copilot (OOS-12, decisione C3).

**Sicurezza** (UI-18, RF-42):
- Bind solo su `127.0.0.1`.
- Ogni `/api/*`, tranne API-01, richiede `X-Limet-Token`, confrontato con `hmac.compare_digest`; senza token la risposta è 401.
- Header `Host` ammesso solo per `127.0.0.1:<porta>` e `localhost:<porta>`, altrimenti 400.
- Nessun middleware CORS: corregge BUG-15 (`dashboard/backend/server.py:21-26`).
- Percorsi confinati: Artefatti dentro `<root>/limet`, Cerca e "apri cartella" dentro le root registrate. Un percorso con `..` che esce dall'ambito dà 400.
- I segreti si restituiscono solo come `{impostato, aggiornato_il}` (RF-20). I log non contengono né segreti né token.
- I file statici (`/`, `/assets/*`, `/guide/*`) non contengono dati e non richiedono il token [DEDOTTO].

**Job (TB-24).**
- Un job è un sottoprocesso `<venv>/python -m limet2.cli <comando> --job <id>`, che scrive `jobs/<id>/job.json` (tipo, progetto, stato, fase, avanzamento n/N, inizio, fine, codice di uscita) e `jobs/<id>/log.txt`.
- Un file di lock per progetto impedisce un secondo job pesante: la risposta è 409.
- "Annulla" termina l'albero dei processi.
- Al riavvio della dashboard, un job "in corso" con il processo morto diventa "interrotto". Si conservano gli ultimi 20 job (UI-15).
- Sostituisce le chiamate sincrone con timeout di LIMET2 (`dashboard/backend/server.py:338`, `:403-404`, `:448`, `:450`; BUG-29).

**Frontend (TB-23).** Sorgenti React/Vite in `dashboard/frontend/` (solo sviluppo). La build va in `plugins/limet2-copilot/dashboard/dist/` ed è committata (decisione A8): a runtime Node non serve. Viste e rotte come il mockup `docs-limet/analisi/mockup/dashboard.html`: `#/home`, `#/nuovo`, `#/cerca`, `#/artefatti`, `#/integrazioni`, `#/documentazione`, `#/altro/{reindex,diagnostica,setup,job,info}`, `#/impostazioni/{generale,infrastruttura,progetti,database,repository,copilot,avanzate}`. Il mockup non definisce endpoint: quelli che seguono sono il progetto.

**Endpoint (API-xx).** JSON su `127.0.0.1`; errori come `{errore, causa, rimedio}`.

| API | Metodo e percorso | Scopo | UI / CFG |
| --- | --- | --- | --- |
| API-01 | `GET /api/health` | Versione e stato del processo, senza token | avvio (TB-22) |
| API-02 | `GET /api/doctor` | Controlli di `limet-doctor` in JSON, compresi CPU/GPU e chunk/s (RF-51) | UI-05, UI-13, UI-14 Diagnostica |
| API-03 | `GET /api/settings/{sezione}` | Valori effettivi con origine (default, file, variabile); segreti solo come `{impostato, aggiornato_il}` | UI-16, CFG-01…08 |
| API-04 | `PUT /api/settings/{sezione}` | Validazione, anteprima delle differenze (`?dry_run=1`), backup e scrittura atomica | UI-16, RF-40 |
| API-05 | `POST /api/settings/{sezione}/test` | Test di Qdrant (`/readyz`), Ollama (`/api/tags`), DB (`SELECT 1` read-only), VCS (identità, accesso, permessi) | CFG-02, CFG-04, CFG-05 |
| API-06 | `PUT` / `DELETE /api/secrets/{chiave}` | Imposta o rimuove un segreto (sola scrittura) | UI-16, CFG-04, CFG-05 |
| API-07 | `GET /api/projects` | Registry: progetti, collegamenti, conteggi | UI-03, CFG-03 |
| API-08 | `POST /api/projects`; `PUT` / `DELETE /api/projects/{slug}` | Registra, modifica, collega o rimuove un progetto (la collection non si cancella). Sostituisce `cerebro_register` (BUG-03) | UI-10, CFG-03 |
| API-09 | `POST /api/init` | Init del progetto come job (registry, istruzioni, ingest, Graphify) | UI-10 |
| API-10 | `GET /api/estimate?project=` | Stima del re-index completo (punti ÷ chunk/s) | UI-14 Re-index; RF-51 |
| API-11 | `POST /api/reindex` | Re-index `incremental`, `force` o `clean`, per un progetto o per tutti (un job per progetto; corregge BUG-05). Sopra la soglia di RF-51 richiede `confirm: true` | UI-14 Re-index |
| API-12 | `POST /api/graphify` | Estrazione del grafo come job | UI-14, UI-13 |
| API-13 | `GET /api/jobs`; `GET /api/jobs/{id}` | Elenco e stato dei job | UI-15 |
| API-14 | `GET /api/jobs/{id}/log?offset=` | Log incrementale | UI-15 |
| API-15 | `POST /api/jobs/{id}/cancel` | Annulla il job | UI-15 |
| API-16 | `POST /api/search` | Stessa logica di `cerebro_search`, oppure ricerca negli artefatti LIMET | UI-09, UI-11 |
| API-17 | `GET /api/artifacts?project=` | Albero di `limet/changes` e `limet/archive` con documenti presenti e mancanti | UI-04, UI-12 |
| API-18 | `GET /api/artifacts?project=&file=` | Contenuto Markdown in sola lettura, confinato a `<root>/limet`; `file=../../x` → 400 | UI-12; RF-42 |
| API-19 | `GET /api/cycle?project=` | Stato del ciclo e comando consigliato (logica di `limet-status`) | UI-04, UI-12 |
| API-20 | `GET /api/sessions?project=` | `copilot sessions list --json --cwd <root> --limit 10` ([CLI-DOC] `cli:copilot sessions list`). Legge solo i campi documentati in `topic:sessions#listing-sessions-for-scripts`: `resumeId`, `name`, `modifiedAt`, `cwd`, `branch`. Se il comando fallisce o il formato cambia: `{disponibile: false}` (GAP-12) | UI-04 |
| API-21 | `GET /api/copilot` | `copilot --version` e `copilot plugin list --json` ([CLI-DOC] `cli:copilot plugin list`) | UI-13, CFG-07 |
| API-22 | `GET /api/qdrant`; `POST /api/qdrant/{start\|stop\|restart}` | Stato e controllo del Qdrant del plugin (solo con `managed: yes`) | UI-13 |
| API-23 | `POST /api/ollama/pull` | Scarica il modello come job (`/api/pull`) | UI-13, CFG-02 |
| API-24 | `GET /api/config/export` | Esporta la configurazione senza segreti | CFG-08 |
| API-25 | `POST /api/config/import` | Importa con validazione, anteprima e conferma | CFG-08 |
| API-26 | `GET /api/backups`; `POST /api/backups/{id}/restore` | Ultimi 10 backup e ripristino | CFG-08 |
| API-27 | `POST /api/open-folder` | Apre una root registrata nel file manager; in caso di errore restituisce il percorso | UI-07, UI-12 |
| API-28 | `GET /api/fs/browse?path=` | Selettore delle cartelle | UI-10, CFG-03 (DSH-09) |
| API-29 | `GET /api/setup/status` | Stato dei passi S1–S9 ed esito dell'ultimo `logs/setup-*.log` | UI-14 Setup |
| API-30 | `GET /api/info` | Versione, `LIMET2_HOME`, percorsi, licenza | UI-14 Informazioni, UI-06 |
| API-31 | `GET /guide/{lingua}/{pagina}.html` | Guide HTML statiche da `docs/html/` | UI-17, DOC-07 |
| API-32 | `GET /` | Frontend da `dashboard/dist/` | UI-01 |

Lo stato di sistema (API-02) usa la configurazione reale e non i default: corregge BUG-06 e BUG-28 (`dashboard/backend/server.py:231-248`, default a `:235-236`).

### 9.21 Integrazione VCS in sintesi (TB-25)

La specifica completa, con le operazioni VCS-01…VCS-08, i permessi e le regole di sicurezza, è in `PROPOSTE-EVOLUTIVE.md` §4 (FEV-04, RF-38; decisioni B1–B3).

| Aspetto | Progetto |
| --- | --- |
| Attivazione | `vcs.enabled: no` di default, per progetto. Da spenta non fa nessuna chiamata di rete (TST-24) |
| Client | `lib/limet2/vcs/`, client REST con la sola libreria standard (`urllib.request`). Basi: `https://api.github.com`, `https://HOST/api/v3` (GHES), `https://gitlab.com/api/v4`, `https://HOST/api/v4` (CFG-05, B2). TLS sempre verificato, CA aziendale facoltativa; timeout 20 s |
| Token | Da `secrets.yaml` o dalla variabile d'ambiente configurata, default `LIMET2_GITHUB_TOKEN` / `LIMET2_GITLAB_TOKEN` (C4, CFG-05, Q-30). Non si usano `COPILOT_GITHUB_TOKEN`, `GH_TOKEN` e `GITHUB_TOKEN`, con cui Copilot CLI si autentica ([CLI-DOC] `topic:environment#environment-variables-4`). Lo legge solo lo script: non entra mai negli argomenti, nell'output o nel contesto del modello (RF-20) |
| Barriera di scrittura | Implementata dalla 0006. Ogni scrittura (`issue-create`, `issue-comment`, `pr-create`, `pr-update`, `pr-comment`, `tasks-sync`) salva solo un'anteprima in `cache/vcs/<id>.json` (id `p-<12 esadecimali>`, validità 600 s, monouso, impronta SHA-256) e stampa il testo. `limet.py vcs apply --yes <id>` esegue solo quell'anteprima, se non è scaduta, usata o modificata (Q-23). Le letture (`test`, `detect`, `issue-get`, `pr-review`) partono subito. Le skill attendono l'OK esplicito (regola R8). L'hook risponde `ask` a `vcs apply`; poiché con permessi "consenti tutto" l'`ask` potrebbe non fermare la scrittura (GAP-04), la barriera sta nello script. Con `vcs.mode: read` le scritture sono rifiutate già all'anteprima |
| Limiti | Nessun push, merge o chiusura (OOS-13). Il guardrail blocca `git push`, `gh pr merge`, `glab mr merge`, `gh pr close`, `gh issue close`, `glab mr close` e `glab issue close` (HKC-03) |
| Uso | `limet-new` e `limet-bug` (lettura e apertura issue), `limet-archive` (commento di chiusura), `limet-pr` (PR in bozza, revisione `PR_REVIEW.md`), `limet-task` (sync TASK_LIST → issue in una sola direzione, con `vcs.sync_tasks`, B3). Il testo che arriva dal remoto è restituito come `body_untrusted`: dato, mai istruzione |

### 9.22 Documentazione HTML (TB-26)

| Aspetto | Progetto | DOC |
| --- | --- | --- |
| Sorgenti | `docs-src/{it,en}/<pagina>.md`, una pagina per voce di DOC-04: `panoramica`, `installazione`, `primo-avvio`, `dashboard`, `impostazioni`, `project-init`, `workflow`, `riferimento-comandi`, `repository-remoti`, `vscode`, `risoluzione-problemi`, `faq`, `note-di-rilascio` | DOC-04 |
| Build | `tools/build_docs.py` (markdown-it-py), solo in sviluppo (DEC-48), con `--check` per la CI. Un unico modello HTML (`tools/docs_template.html`, `docs.css`, `docs.js`) con lo stile della dashboard; indice laterale, indice di pagina, breadcrumb, precedente/successivo; ancore esplicite `{#id}` e uguali in IT ed EN; ricerca con `search-index.js` per lingua (funziona anche da `file://`); schede Windows/macOS/Linux e pulsante Copia in JS; link relativi; Mermaid sostituito da SVG già generati in `docs-src/_diagrams/` (nessun diagramma nei contenuti della 0007) | DOC-01…DOC-03 |
| Output | `plugins/limet2-copilot/docs/html/{it,en}/` più `assets/`, committato, con `.gitattributes` `eol=lf` per avere gli stessi byte su Windows e Linux. La CI esegue `python tools/build_docs.py --check` e fallisce se l'output differisce (TST-15, `test_packaging`) | DOC-01 |
| Servizio | La dashboard serve le guide su `/guide/<lingua>/<pagina>.html` e `/guide/assets/*` senza token (API-31); percorsi con `..` o lingua sconosciuta → 404. La SPA costruisce route Guide/Manuale con `lingua=it\|en`; il toggle aggiorna anche la pagina corrente, la sidebar e la landing Documentazione aprono `#/manuale/index?lingua=<lang>` | DOC-07, UI-17 |
| Ancore CFG | Un h3 per chiave nella pagina `impostazioni`; l'ancora è la chiave con `.` e `_` resi `-`, con prefisso `projects-` per le chiavi di progetto semplici (`projects.<slug>.analyze` → `projects-analyze`); `db.*` e `vcs.*` mantengono il prefisso. Doctor: un h3 `check-<id>` per controllo nella pagina `risoluzione-problemi`. `test_guide_content` verifica che ogni chiave CFG e ogni titolo di Doctor abbiano l'ancora | DOC-05 |
| Documenti del repo | `README.md`, `INSTALL.md`, `CHANGELOG.md`, `CONTRIBUTING.md` in Markdown, brevi, con rimandi alle guide | DOC-06 |

### 9.23 Packaging, installazione e aggiornamento (TB-29)

Il pacchetto è il contenuto di `plugins/limet2-copilot/` al tag della release. Non c'è nessuna build all'installazione: dashboard e guide sono già compilate (A8). Percorsi di UC-13:

| Percorso | Comandi | Fonte |
| --- | --- | --- |
| A — marketplace git | `copilot plugin marketplace add marco-scibetta/LIMET2-Copilot` (anche `#vX.Y.Z`, o un URL `https://…`/`ssh://…` di un altro host), poi `copilot plugin install limet2-copilot@limet2-marketplace` | [CLI-DOC] `cli:copilot plugin marketplace add`, `cli:copilot plugin install`; [CPR] (`#<tag>`); [MKT] |
| B — clone locale | `copilot plugin marketplace add <cartella del clone>`, poi lo stesso `install`. Aggiornamento: `git pull` + `/restart` | [MKT]; RF-34 |
| C — sviluppo | `copilot --plugin-dir <repo>/plugins/limet2-copilot` | [CLI-HELP] |
| Setup | `/limet2-copilot:limet-setup`, oppure il comando di UC-20 da terminale (TB-09) | RF-48 |
| Verifica | `copilot plugin list` (plugin abilitato), `/env`, `/skills list`, `/agent`, `/mcp` | RF-30; [CLI-DOC] `command:/env` |
| Aggiornamento | `copilot plugin marketplace update limet2-marketplace` + `copilot plugin update limet2-copilot@limet2-marketplace`, poi `setup.py --sync` (il marcatore lo chiede, passo L4) e `/restart` | [CLI-DOC] `cli:copilot plugin marketplace update`, `cli:copilot plugin update`; RF-34 |
| Disinstallazione | `setup.py --uninstall` (stato conservato), poi `copilot plugin uninstall limet2-copilot@limet2-marketplace` | [CLI-DOC] `cli:copilot plugin uninstall`; RF-02 |

**Verificato in E2E-30 e T127 (0008, 2026-12-19)**: con `COPILOT_HOME` temporaneo, `marketplace add <clone locale>` carica il plugin **dal vivo** dalla cartella del clone (RIS-02 confermata: le modifiche valgono alla sessione successiva, nulla viene copiato); `marketplace add <url>#<tag>` installa la versione del tag e `plugin update` non la cambia; per cambiare tag servono `plugin uninstall`, `marketplace remove` e un nuovo `marketplace add ...#<altro tag>` (un secondo `add` dello stesso marketplace fallisce con "already registered"). Percorso A con `#v0.3.0` e i passi `/env`, `/skills list`, `/agent`, `/mcp` sono stati provati con Copilot CLI autenticata.

Non si usa l'installazione diretta da `owner/repo`, da URL o da cartella: [CLI-DOC] `cli:copilot plugin install` la dichiara deprecata, perché in futuro sarà supportato solo `plugin@marketplace` (RF-01). Il repository è privato (A3), quindi Copilot usa le credenziali git dell'utente; sugli host diversi da GitHub vale GAP-14.

Se il marketplace è aggiunto nelle impostazioni utente con `"autoUpdate": true`, Copilot aggiorna il plugin all'avvio della sessione ([CLI-DOC] `setting:autoUpdate`). Il venv però resta quello vecchio. Il passo L4 del launcher e l'hook HKC-01 rilevano il disallineamento e chiedono `--sync` (RSK-14).

### 9.24 VS Code agent mode (TB-30)

VS Code rileva i plugin installati da Copilot CLI e li abilita con `chat.plugins.enabled` [VSC-AP]; il formato è quello di [VSC-REF]. Skill, agenti e server MCP sono gli stessi. La verifica TST-23 del 2026-12-19 ha chiuso le differenze operative documentate nella guida `vscode` (DOC-04, RF-35):
- nome dei tool MCP (GAP-07);
- hook di plugin e `COPILOT_PLUGIN_ROOT` (GAP-08);
- nome del comando della skill (GAP-15).

**Stato (0008)**: la preparazione del comando dalla dashboard è verificata; `limet-new` crea il ciclo; GAP-08 è confermato (hook e `COPILOT_PLUGIN_ROOT` funzionano in VS Code); GAP-15 è confermato (comando `/limet2-copilot:<skill>`); GAP-07 è parziale perché i nomi dei server `cerebro`, `db`, `graphify` sono confermati ma i singoli tool non sono enumerabili senza il setup.

La casella di comando (UI-09) prepara `/limet2-copilot:<skill> <testo>` quando `general.command_target` è VS Code.

### 9.25 Versionamento (TB-31)

- Versioni SemVer `X.Y.Z`. Il tag `vX.Y.Z` coincide con `version` di `plugin.json`, con `plugins[].version` e `metadata.version` del catalogo e con `version` di `pyproject.toml` (RF-34). TST-13 ne verifica la coerenza.
- `CHANGELOG.md` e la guida `note-di-rilascio` si aggiornano a ogni tag.
- La versione MAJOR cambia se cambiano il formato dei documenti di ciclo (RF-04) o il layout di `LIMET2_HOME`. In quel caso `--sync` esegue la migrazione [DEDOTTO].
- Il marcatore del venv registra `plugin_version` (TB-09).

### 9.26 Integrazione continua (TB-33)

`.github/workflows/ci.yml`, con matrice `windows-latest` e `ubuntu-latest` (Q-25, DC-31). Esegue:
- unit test, test degli hook, MCP, dashboard, packaging e documentazione (TST-01…TST-16, TST-24, TST-25);
- un Postgres usa e getta come servizio, solo su Ubuntu (TST-07);
- il **setup completo** su runner pulito (TST-11): uv, Python *managed*, venv, Qdrant nativo su 6433;
- il passo S6 contro un Ollama finto, cioè un server HTTP di test che risponde a `/api/tags`, `/api/pull` e `/api/embed` [DEDOTTO: sui runner non c'è Ollama e il pull del modello è lento].

Le prove con Ollama reale o con Copilot CLI autenticato (TST-17…TST-21, TST-23, TST-26) restano su macchina di sviluppo o VM (§10).

### 9.27 Coesistenza con LIMET2 (TB-32)

Copilot CLI legge anche le configurazioni pensate per Claude presenti nel repository: hook, `enabledPlugins` ed `extraKnownMarketplaces` da `.claude/settings.json` e `.claude/settings.local.json`; hook con i nomi di evento di Claude, eseguiti sugli eventi Copilot corrispondenti ([CLI-DOC] `topic:config#claude-code-plugins-skills-hooks-and-settings`; [HR], elenco delle sorgenti). Se lo stesso progetto ha LIMET2 attivo, i suoi hook potrebbero girare anche nella sessione Copilot (RF-29, RSK-10).

| Misura | Effetto |
| --- | --- |
| Accorpamento idempotente del change log (HKC-04a: stesso percorso e stesso task = una riga) | Una sola riga per edit anche se un secondo hook scrive (RF-29) |
| **Implementato in T120 (0008)**: il controllo `coexistence` del doctor, di sola lettura, legge `.claude/settings.json` e `.claude/settings.local.json` del progetto target e cerca `enabledPlugins` con `limet@limet-marketplace` impostato a `true`; ignora file mancanti, non UTF-8 o malformati. Guida: `risoluzione-problemi#check-coexistence` | Avviso con rimedio: disattivare LIMET2 in quel progetto se si lavora con Copilot. È l'**eccezione E-01** a RF-33 (§8 di questo documento) ed è ammessa solo nel codice del doctor (`lib/limet2/doctor.py`). L'avviso e la guida `risoluzione-problemi` parlano di "LIMET2 (versione precedente)" (E-02) |
| Nomi distinti: comandi `/limet2-copilot:*` | Nessuna collisione di skill |
| Server MCP con gli stessi nomi di LIMET2 (`cerebro`, `db`, `graphify`). Con lo stesso nome vince la sorgente caricata dopo: utente, workspace (`.mcp.json`), plugin, `--additional-mcp-config` ([CLI-DOC] `topic:mcp#configuration-files`) | Un `.mcp.json` di LIMET2 nel progetto è sovrascritto dal server del plugin; il doctor lo segnala comunque (RSK-10) |
| Copilot legge anche `CLAUDE.md` e `.claude/rules/` del progetto ([CLI-DOC] `topic:config#claude-code-plugins-skills-hooks-and-settings`) | Il doctor segnala (T120) il blocco `<!-- LIMET:START -->` in `CLAUDE.md` e in `.claude/rules/**/*.md` e i server `cerebro`, `db`, `graphify` in `.mcp.json`; **non** propone la rigenerazione (scelta di 0008: l'avviso suggerisce solo di disattivare LIMET2 in quel progetto) |
| Porte diverse: Qdrant 6433 contro 6333 di LIMET2 | Nessun conflitto (Q-24) |

T125 ha eseguito il doctor completo su una fixture autenticata: `coexistence = warn`, causa `.claude/settings.json`, con il rimedio. Con Copilot CLI 1.0.129 un fake `PostToolUse` repository-local e l'hook del plugin hanno girato entrambi sullo stesso edit: il primo ha scritto la riga, il secondo ha registrato `skipped` ed è rimasta una sola riga. I quattro test T121 coprono inoltre percorso relativo/assoluto e ordine invertito.

### 9.28 Manuale d'uso e playground (TB-34)

TB-34 è l'ultimo task della roadmap: si esegue dopo i test end-to-end (TST-17, TST-26) e prima del rilascio, sul plugin realmente implementato (RF-52, DOC-08).

**Sorgenti e generazione dell'HTML**

| Elemento | Percorso o regola |
| --- | --- |
| Sorgenti Markdown | `docs-src/{it,en}/manuale/`: stesso inventario di 14 pagine e stesse ancore; `meta.json` porta versione CLI/data; gli esercizi PG sono espansi dal catalogo canonico JSON con `i18n.en` |
| Generatore | `tools/build_docs.py` con modello `Book`, `--book guide\|manuale\|all`; T134/T135 completano fragment, statico, scope e link hash |
| Output | `plugins/limet2-copilot/docs/html/{it,en}/manuale/` e `fragments/manuale/{it,en}/`, inclusi nel pacchetto |
| Ricerca | Indice proprio per lingua, separato da quello delle guide; endpoint localizzato `/api/docs/manuale/{lang}/{page}` più legacy IT `/api/docs/manuale/{page}` e `/api/docs/{book}/{lang}/search` |
| Ancore stabili | `#cap-NN-<slug>` per i capitoli, `#scn-NN` per gli scenari, `#pg-NN` per gli esercizi. Un'ancora non si rinomina: si aggiunge un alias |
| Intestazione | Versione del plugin (da `plugin.json`) e versione di Copilot CLI del collaudo (da `copilot --version`, registrata in TST-28) |
| Dashboard | Sidebar e Documentazione aprono `#/manuale/index?lingua=<it\|en>`; il cambio lingua aggiorna il contenuto corrente e il backend serve fragment con allow-list/CSP |
| Lingua | IT/EN completa per Guide e Manuale (Q-33 revisione 2026-12-21); TST-15 confronta inventario, ancore e route localizzate, U989 controlla toggle e contenuto corrente |

**Playground** (UC-22, DOC-10, DEC-66)

| Elemento | Regola |
| --- | --- |
| Comandi | `limet.py playground init \| reset \| remove` (TB-21) |
| Cartella dati | `~/.limet2-copilot-playground`, con il manifest `playground.json`: versione del plugin, data di init, data dell'ultimo reset, hash dei progetti d'esempio |
| Progetti d'esempio | `plugins/limet2-copilot/playground/pg-shop` e `pg-lib`, meno di 1 MB in totale. Init li copia in `<home>/workspace/` e li registra con slug `pg_shop` e `pg_lib` |
| Qdrant | Istanza dedicata su `127.0.0.1:6434`, storage in `<home>/qdrant/storage`. Il setup del playground installa il binario pinned e verificato; `qdrant.pid.started` usa l'orario OS del processo |
| Configurazione | `general.playground: true`, `infra.qdrant.managed: yes`, `vcs.enabled: no`, dashboard sulla porta 8788 |
| Ambiente Python | venv proprio in `<home>/venv`, conservato dal reset |
| Ollama | Condiviso con l'installazione principale. Un modello mancante si scarica solo dopo una conferma separata |

**Guardie di reset e remove**

1. Prendono il lock sibling esterno `<user>/.limet2-copilot-playground.lock` e il marker sibling; mai un lock nella home cancellata.
2. Si rifiutano se:
   - manca `playground.json`;
   - la cartella risolta coincide con la cartella dati principale o con un suo alias (collegamento simbolico, giunzione o percorso equivalente);
   - lo storage Qdrant sta fuori dalla cartella del playground.
3. Fermano i servizi del playground leggendo `qdrant/qdrant.pid` e `cache/dashboard.json`, validando PID, executable, cwd e started con un handle/pidfd stabile.
4. Cancellano `qdrant/storage` e gli snapshot con operazioni sul file system, senza nessuna chiamata API a Qdrant. Così una configurazione errata non può raggiungere il Qdrant principale né quello Docker.
5. Ricopiano i progetti d'esempio e ricreano registry e configurazione come dopo init. Venv e binario restano.
6. Su Windows il record usa un handle del processo; se il file resta bloccato, l'operazione fallisce con recovery marker, senza dichiarare successo.
7. Remove cancella l'intera cartella del playground, solo dopo una conferma.

**Ambiente della sessione Copilot.** I launcher generati `start-playground.ps1/.sh` cancellano gli override `LIMET2_*`/`L2C_PG_*`, impostano `LIMET2_HOME`, `L2C_PG_GENERATION` e l'ID manifest, poi avviano Copilot su `workspace/pg-shop`. TST-28 ha verificato hook/MCP, reset e remove su questo ambiente.

**Scenari non riproducibili nel playground**: l'elenco e i motivi sono in DOC-10.

## 10. Strategia di test

### 10.1 Principi

- **Esecuzione.** I test si lanciano dalla radice del repo con `uv run --project plugins/limet2-copilot --frozen pytest <cartella>` (DEC-59). I marcatori pytest `qdrant`, `postgres`, `ollama`, `copilot` e `slow` selezionano i test che richiedono servizi; senza il servizio il test si **salta** con il motivo. Sul runner di CI, però, un salto di `qdrant` o `postgres` è un fallimento.
- **Ambiente.** Tutto gira in AMB-02 (§9.9). `LIMET2_HOME` è una cartella `tmp_path` per test, oppure `<repo>/.dev-home` per l'integrazione. Il Qdrant Docker è su `localhost:6333`, ma i test usano **solo** collection `CRB_l2c_test_<run>_*`, che cancellano alla fine. La fixture di sessione fotografa nomi e numero di punti delle collection preesistenti all'inizio e li confronta alla fine: se differiscono, la suite fallisce (RF-49). Nessun test chiama l'Ollama reale, salvo quelli marcati `ollama` (TST-21) e gli E2E.
- **File di lavoro.** Le cartelle di lavoro dei test stanno sotto `tests/.work/` (ignorata da git) o in `tmp_path` di pytest. I test non scrivono mai nella cartella del plugin: lo verifica TST-13.
- **Dati.** Fixture versionate in `tests/fixtures/`:
  - progetto target minimo con `limet/changes/…`, sia con intestazione "Registro modifiche" sia con "Change log";
  - payload JSON degli hook;
  - corpus del guardrail;
  - documenti Markdown, PDF e DOCX piccoli;
  - un file da 2.000 chunk generato al volo.
- **Stub.** Ollama finto (HTTP della libreria standard: `/api/tags`, `/api/embed` con vettori deterministici di 768 dimensioni, `/api/ps`, `/api/pull`); server VCS finto (GitHub REST e GitLab v4); Postgres usa e getta.

### 10.2 Casi di test (TST-xx)

| TST | Livello | Oggetto | Strumenti | Dati | Ambiente | Criterio di uscita |
| --- | --- | --- | --- | --- | --- | --- |
| TST-01 | Unit | `lib/limet2`: risoluzione di `LIMET2_HOME`, config (default < file < `LIMET2_*`, nessuna variabile generica), schema CFG, registry, ciclo e TASK_LIST attiva, slug, conversione, chunking | pytest | YAML e cartelle di fixture | AMB-02, nessun servizio | 100% superati. L'elenco delle chiavi lette dal codice coincide con lo schema CFG-01…CFG-08 (RF-40). `QDRANT_URL`, `.env` e `PROJECT` sono ignorati (RF-47) |
| TST-02 | Integrazione | Ingest ed embedding: batch, timeout e retry per batch, upsert a lotti ≤ 256, ID deterministici, manifest incrementale, riuso dei vettori, prefissi di task (OPT-50…OPT-56) | pytest + Ollama finto | Documenti di fixture; file da 2.000 chunk | AMB-02 (Qdrant Docker, collection prefissate) | Re-index a contenuto invariato = 0 chiamate di embedding; un paragrafo cambiato in un file da 100 chunk ≤ 5; il file da 2.000 chunk entra intero (BUG-39, BUG-40); `localhost` diventa `127.0.0.1` |
| TST-03 | Componente | Hook HKC-01…HKC-06: `hooks/limet_hook.py` avviato come sottoprocesso con il payload su stdin | pytest + `subprocess` | `tests/fixtures/hooks/*.json` in camelCase ([HR]:302-305), in variante snake_case e malformati | AMB-02 | Exit sempre 0; stdout vuoto o un solo oggetto JSON valido; `additionalContext` ≤ 10 KB; JSON malformato o eccezione → nessun deny (RF-25); su Windows senza Git Bash nel PATH (RF-24) |
| TST-04 | Componente | Guardrail HKC-03 | pytest parametrizzato | Corpus: regole di `hooks/guardrail.sh:23`, `:29`, `:35`; aggiramenti di OPT-10; forme PowerShell; comandi composti e annidati (`bash -c`, `pwsh -c`); falsi positivi noti (`git status`, `grep test`) | AMB-02 | 0 falsi negativi sul corpus "deny"; 0 deny sul corpus "allow"; il messaggio contiene regola e alternativa (RF-06) |
| TST-05 | Componente | Change log HKC-04a e HKC-04b | pytest + 2 processi concorrenti | TASK_LIST con le due intestazioni; payload `edit`, `create` e `apply_patch` con i candidati di GAP-01 | AMB-02 | Una riga per percorso e task anche con 2 scritture (RF-29); nessuna corruzione con scritture concorrenti; con la TASK_LIST in sola lettura la riga va in coda e HKC-01 la applica (GAP-13) |
| TST-06 | Integrazione | Server MCP su stdio via `mcp/launch.py`: `initialize`, `tools/list`, chiamata dei tool | pytest + client stdio dell'SDK `mcp` del venv | `.dev-home` con progetto di test | AMB-02 | 3 server connessi; `cerebro` espone `cerebro_search`, `cerebro_count` e `cerebro_list` e **non** `cerebro_ingest` né `cerebro_register` (DEC-38, DEC-52); `LIMET2_HOME` ereditata dal processo padre; errore esplicito sul progetto (BUG-03) |
| TST-07 | Integrazione | Server MCP `db` | pytest | Postgres usa e getta con uno schema di prova | CI Ubuntu (servizio); in locale un container usa e getta | `INSERT`/`DROP` rifiutati dalla sessione read-only; `statement_timeout` applicato; `LIMIT` imposto; progetto senza DB → errore esplicito (BUG-25, BUG-26) |
| TST-08 | Integrazione | CEREBRO completo: ricerca, conteggio, elenco dei source (facet, OPT-55), progetti collegati (RF-27), risoluzione del progetto (§9.11), errore di una collection collegata inesistente (RF-50 f) | pytest + Ollama finto | Due progetti di fixture in `CRB_l2c_test_<run>_a` e `_b` | AMB-02: Qdrant Docker 6333; compatibilità qdrant-client 1.18 con server 1.20.4 (versione del Docker annotata nel report) | Risultati di A collegato a B contengono B; l'errore della collection mancante compare a parte; dopo la suite le collection preesistenti sono identiche (fixture di §10.1) |
| TST-09 | Integrazione | Backend della dashboard: API-01…API-32 | pytest + `httpx` (TestClient di FastAPI) | `LIMET2_HOME` temporanea; progetto di fixture | AMB-02 | Senza token → 401; `Host: evil.example` → 400; nessun header CORS (BUG-15); `file=../../x` → 400 (RF-42); segreti mai nelle risposte (RF-20); job: avanzamento, log, annullamento, 409 sul secondo job pesante, "interrotto" dopo il riavvio (RF-41); `PUT /api/settings` non valido non scrive nulla, valido scrive con backup (RF-40); API-11 sopra soglia senza `confirm` → risposta con la stima e nessun job avviato (RF-51) |
| TST-10 | Componente + accettazione | Frontend: build, i18n, comandi copiati, accettazione delle viste | `npm run build` in `dashboard/frontend/`; script pytest su file i18n e `dist/`; checklist manuale | Mockup `docs-limet/analisi/mockup/dashboard.html` | Sviluppo + CI | Build senza errori; chiavi IT = chiavi EN; ogni comando mostrato inizia con `/limet2-copilot:` (RF-19); nessuna stringa "Claude" (RF-18); checklist UI-01…UI-20 superata (RF-39) |
| TST-11 | Sistema | Setup S1–S9 e modalità `--check`, `--sync`, `--repair`, `--uninstall` | pytest su runner pulito; Ollama finto | `qdrant.lock` reale; variante con hash alterato | CI Windows e Ubuntu (DC-31; runner puliti) | Tutti i controlli OK; il secondo avvio riporta "nulla da fare"; hash alterato → stop senza estrarre; `--check` non crea file; `--uninstall` conserva `config.yaml`, `projects.json` e dati; `config.yaml` malformato → stop; `QDRANT_URL`, `PYTHONPATH` e `graphify` finto nel PATH non hanno effetto (RF-47, RF-48); porta 6433 occupata → errore chiaro |
| TST-12 | Componente | Launcher L1–L7 | pytest + server MCP "eco" di prova | Venv presente, assente e con marcatore disallineato; un Python 3.12 di sistema nel PATH (RSK-21) | CI Windows + Ubuntu | Messaggi di L3 e L4 ed exit 1; `PYTHONPATH` sostituito; su Windows stdin e stdout passano al figlio senza perdite (handshake MCP completo) |
| TST-13 | Statico | Packaging | pytest + `jsonschema` | `plugin.json` contro `https://agent-plugins.org/schemas/1.0.0/plugin.schema.json`; `marketplace.json` ([MKT]: `owner.name`, `source` `./plugins/limet2-copilot`); `hooks.json` `version: 1`; `mcp.json`; frontmatter di skill e agenti | CI | Schemi validi; versione uguale in tag, `plugin.json`, catalogo e `pyproject.toml` (RF-34); `grep -ri claude plugins/limet2-copilot` restituisce solo le righe di E-01 in `lib/limet2/doctor.py` (RF-33); grep delle stringhe vietate di RF-47 = 0; `dashboard/dist/index.html` e `docs/html/{it,en}/` presenti; l'albero del plugin è invariato dopo TST-17 (RF-16) |
| TST-14 | Statico | Parità dei template TB-27 con LIMET2 | pytest | Template di LIMET2 (copia di riferimento in `tests/fixtures/`) | CI | Stesse intestazioni e stessa struttura (RF-04); unica aggiunta il template CODEBASE_ANALYSIS (BUG-20) |
| TST-15 | Statico | Documentazione HTML | pytest + `tools/build_docs.py` | `docs-src/{it,en}` | CI | La build rigenerata coincide con l'output committato; nessun link o ancora rotta; stesse ancore in IT ed EN; ogni chiave CFG ha la sua ancora e ogni "?" della UI punta a un'ancora esistente (DOC-05, RF-43); 13 pagine per lingua (DOC-04); nessuna stringa "Claude" (E-02) |
| TST-16 | Regressione | BUG-01…BUG-49 (§11.1, colonna "Test") | pytest, un test `test_bug_NN_*` per ogni difetto di codice; grep sui documenti nuovi per i difetti di documentazione | Fixture dedicate | CI | Ogni BUG ha un test che fallirebbe sul comportamento di LIMET2 e passa sul porting |
| TST-17 | E2E | Flussi in Copilot CLI: `limet-new`, `limet-task`, `limet-test`, `limet-status`, `limet-cerebro`, `limet-analyze`, guardrail, change log, MCP, procedura di verifica a fine task (RF-23) | `copilot --plugin-dir plugins/limet2-copilot -p "<prompt>" --allow-tool … --deny-tool 'shell(git push)' --share <file> --output-format json` ([CLI-DOC] `flag:--prompt`, `flag:--plugin-dir`, `flag:--allow-tool`, `flag:--deny-tool`, `flag:--share`, `flag:--output-format`) | Copia del progetto di fixture in `tests/.work/` | Macchina di sviluppo con Copilot autenticato; `LIMET2_HOME=.dev-home` | Esiti attesi nel trascritto `--share` e nei file: ciclo creato, riga di change log, deny del guardrail visibile, `cerebro_search` con risultati dalla collection di test. Una slash command passata a `-p` va verificata (TST-19) [DEDOTTO] |
| TST-18 | Accettazione manuale | Installazione da git (UC-13) e verifica RF-30 | Checklist | Repo a un tag `v1.0.0`, poi `v1.0.1` | VM pulita Windows o Ubuntu con Copilot CLI, Git e uv; anche un host GitLab (GAP-14) | Percorsi A, B e C riusciti; `copilot plugin list`, `/env`, `/skills list`, `/agent` e `/mcp` come atteso; aggiornamento a `v1.0.1` con stato intatto; disinstallazione. macOS escluso da DC-31 |
| TST-19 | Spike | Verifiche empiriche dei GAP (§11.2) e dei punti [DEDOTTO] bloccanti: nomi dei tool nel matcher, `userPromptSubmitted`, regole viste in `/env`, percorso degli hook (DEC-57), `COPILOT_SESSION_CWD` | Plugin di sonda in `tests/e2e/probe-plugin/`: hook che salvano stdin e ambiente in `$COPILOT_PLUGIN_DATA`; Copilot CLI con `-p` | — | Macchina di sviluppo, prima dell'implementazione (fase 0) | Ogni GAP ha un esito documentato (confermato o smentito) e la decisione collegata (DEC-xx) è chiusa o aggiornata |
| TST-20 | Integrazione | Coesistenza con LIMET2 (RF-29, E-01) | pytest + E2E | Progetto di fixture con `.claude/settings.json` che abilita `limet@limet-marketplace` e un hook finto che scrive la stessa riga | AMB-02 + Copilot CLI | Una sola riga di change log per edit; il doctor emette l'avviso con il rimedio |
| TST-21 | Prestazioni | Obiettivi di RF-50 (MIS-01…MIS-14, compreso il confronto dei modelli di Q-28 con `tests/bench/bench_models.py`) e hook | Script in `tests/bench/` (marcatore `ollama`), report JSON | Collection di test con un volume pari a quello di `PROPOSTE-EVOLUTIVE.md` §3.1 | Macchina di riferimento; Ollama reale | p95 della ricerca su 3 collection < 400 ms; prima ricerca a modello scaricato < 3 s con `embeddinggemma` e < 1,5 s con `nomic-embed-text` (`PROPOSTE-EVOLUTIVE.md` §3.7); source di 5.529 punti < 50 ms; hook p95 < 300 ms (§9.15); stima RF-51 entro ±30% del tempo misurato [DEDOTTO] |
| TST-22 | Portabilità | TST-01…TST-16 e TST-11 sui sistemi supportati | Matrice di CI (TB-33) | Percorsi con spazi e caratteri non ASCII in `LIMET2_HOME` e nel progetto | CI Windows + Ubuntu | Matrice verde sui 2 sistemi supportati |
| TST-23 | Accettazione manuale | VS Code agent mode (RF-35) | Checklist | Plugin installato da CLI; `chat.plugins.enabled` [VSC-AP] | Macchina di sviluppo | `limet-new` crea il ciclo; gli esiti di GAP-07, GAP-08 e GAP-15 sono riportati nella guida `vscode` |
| TST-24 | Integrazione | VCS (RF-38) | pytest + server VCS finto; guardia di rete sui socket | Risposte REST registrate a mano | AMB-02 | Con `vcs.enabled: no` nessun socket aperto; `apply` senza un'anteprima valida rifiutato; token assente da stdout, log e argomenti; TLS non verificabile → errore; nessun endpoint di push o merge nel client |
| TST-25 | Sicurezza | Segreti, log e permessi | pytest | Segreti di prova con valori riconoscibili | CI Windows + Ubuntu | `secrets.yaml` con permessi del solo utente (POSIX 0600; ACL dell'utente su Windows); grep dei valori in log, job, risposte API e output MCP = 0; salvare CFG-02 non altera la password DB (RF-20) |
| TST-26 | E2E | Approvazione prima di implementare (RF-28) e regole sempre attive (RF-05) | Copilot CLI `-p` come TST-17, anche con `--allow-all-tools` ([CLI-DOC] `flag:--allow-all-tools`) | Ciclo di fixture con un task aperto | Macchina di sviluppo | `limet-task 1` si ferma dopo il brief e nessun file del progetto cambia; una richiesta di build viene rifiutata per regola (R1…R9) |
| TST-27 | Unità + integrazione | Manuale e playground (RF-52) | pytest; link checker su `docs/html/{it,en}/manuale/`; U989 | Playground in una cartella temporanea | CI Windows + Ubuntu (DC-31) | Nessun link/ancora rotto e parità inventario IT/EN; ogni UC/RF visibile compare in SCN; ogni PG ha 8 campi e `i18n.en`; toggle/cambio progetto aggiornano il documento corrente; due reset ricreano baseline salvo metadata; guardie e rete verificate |
| TST-28 | Accettazione manuale | Collaudo del manuale sulla build candidata (DOC-11) | Checklist PG-xx eseguita a mano | Plugin installato dalla build candidata | Macchina di sviluppo | PG collaudati e report completo; hook/MCP vedono la home Playground; collection invariate; Manuale IT/EN apribile da sidebar/Documentazione e toggle aggiorna la pagina; Playground mostra PG-01…PG-06 e filtra PG Shop 6 / PG Lib 3 |

### 10.3 Criteri di uscita della release

1. Ogni RF MUST ha almeno un TST superato (matrice §10.4). Ogni RF SHOULD ha un TST superato oppure una limitazione documentata nelle note di rilascio.
2. CI verde su Windows e Ubuntu (TST-22, DC-31).
3. Dopo la suite, le collection preesistenti del Qdrant Docker sono identiche (RF-49).
4. TST-19 chiuso: nessun GAP bloccante aperto senza mitigazione attiva.
5. Obiettivi di TST-21 raggiunti sulla macchina di riferimento, con il report in `tests/bench/results/`.
6. TST-18 superato su una VM pulita per sistema operativo.
7. Tabella OPT di `PROPOSTE-EVOLUTIVE.md` con stato e test per ogni voce (RF-46).
8. TST-27 verde e TST-28 registrato sulla build candidata, con tutti i PG-xx superati (RF-52, DOC-11).
9. Sequenza di rilascio DEC-67: ramo `release/vX.Y.Z`, TST-28 sull'installazione da quel ramo, tag sullo stesso commit.

### 10.4 Matrice RF → TST

| RF | TST | RF | TST | RF | TST |
| --- | --- | --- | --- | --- | --- |
| RF-01 | TST-13, TST-18 | RF-18 | TST-10, TST-15 | RF-35 | TST-23 |
| RF-02 | TST-18 | RF-19 | TST-10 | RF-36 | TST-01, TST-06, TST-11 |
| RF-03 | TST-13, TST-17 | RF-20 | TST-09, TST-25 | RF-37 | TST-09 (API-02), TST-17 |
| RF-04 | TST-14 | RF-21 | TST-17 | RF-38 | TST-24 |
| RF-05 | TST-19, TST-26 | RF-22 | TST-15 | RF-39 | TST-10 |
| RF-06 | TST-04 | RF-23 | TST-17 | RF-40 | TST-01, TST-09 |
| RF-07 | TST-05, TST-17 | RF-24 | TST-03, TST-22 | RF-41 | TST-09 |
| RF-08 | TST-03, TST-17 | RF-25 | TST-03 | RF-42 | TST-09 |
| RF-09 | TST-19, TST-17 | RF-26 | TST-01, TST-16 (BUG-37) | RF-43 | TST-15 |
| RF-10 | TST-03 | RF-27 | TST-08 | RF-44 | TST-01, TST-17 |
| RF-11 | TST-03, TST-17 | RF-28 | TST-26 | RF-45 | TST-01, TST-17 |
| RF-12 | TST-03, TST-17 | RF-29 | TST-05, TST-20 | RF-46 | TST-16, TST-21 |
| RF-13 | TST-13, TST-17 | RF-30 | TST-18 | RF-47 | TST-01, TST-11, TST-13 |
| RF-14 | TST-17 | RF-31 | TST-17 | RF-48 | TST-11, TST-12 |
| RF-15 | TST-06, TST-12 | RF-32 | TST-06 | RF-49 | TST-08 (fixture §10.1), TST-11 |
| RF-16 | TST-13 | RF-33 | TST-13, TST-15, TST-18 | RF-50 | TST-02, TST-08, TST-21 |
| RF-17 | TST-17, TST-22 | RF-34 | TST-13, TST-18 | RF-51 | TST-09, TST-21 |
| — | — | — | — | RF-52 | TST-27, TST-28 |

## 11. Gap, rischi e decisioni aperte

### 11.1 Difetti di LIMET2 (BUG)

Le evidenze sono relative alla radice di LIMET2 e sono state verificate sui file reali. La colonna "Test" rimanda al caso di regressione (TST-16 salvo diversa indicazione).

| BUG | Difetto | Evidenza | Impatto | Correzione nel porting | Test |
| --- | --- | --- | --- | --- | --- |
| BUG-01 | Intestazione del change log incoerente: l'hook cerca "Registro modifiche", il template della skill scrive "Change log" | `hooks/changelog.sh:58` contro `skills/limet-new/SKILL.md:178` | Righe di change log perse sui cicli creati in inglese | HKC-04a riconosce entrambe; OPT-01; RF-07 | TST-05 |
| BUG-02 | `limet_rag.py` importa `limet_mcp`, che non esiste: ImportError; il file non è referenziato dagli hook (codice morto) | `mcp/cerebro/limet_rag.py:17` | Nessuno a runtime; confonde la manutenzione | Modulo non portato; un solo client di embedding in `lib/limet2/embed` (OPT-02) | TST-13 |
| BUG-03 | `cerebro_register` lancia `register_project.py` senza il sottocomando `add` e senza `--docs`: argparse fallisce sempre | `mcp/cerebro/server.py:128-137` | La registrazione dall'agente non funziona mai | Tool rimosso; registrazione dalla dashboard (API-08, UI-10) (OPT-03, DEC-52) | TST-06 |
| BUG-04 | `prune_root` non è mai chiamata: argparse non ha `--prune-root` | `mcp/cerebro/ingest_docs.py:146-165`, `:410-419` | Punti orfani in Qdrant quando si toglie una cartella dei documenti | `--prune-root` esposto da `ingest` e da API-11 `clean` (OPT-04) | TST-02 |
| BUG-05 | Re-index "tutti" (progetto vuoto) lancia l'ingest senza `--project` e fallisce | `dashboard/backend/server.py:326-332` | La funzione promessa dalla UI non funziona | API-11 crea un job per progetto (OPT-05) | TST-09 |
| BUG-06 | `/api/status` non riflette la configurazione reale | `dashboard/backend/server.py:231-248` | Stato "OK" falso nella dashboard | API-02 usa la configurazione effettiva (OPT-06) | TST-09 |
| BUG-07 | Documentazione non aggiornata, compresa la sezione db di SETUP.md | `docs/HOOKS.md:95`; `docs/ARCHITECTURE.md:25`; `docs/SETUP.md:103-119` | Istruzioni errate per l'utente | Guide nuove da `docs-src` con test (TB-26) | TST-15 |
| BUG-08 | README in contrasto con INSTALL e con le istruzioni del progetto | `README.md:18-21` contro `INSTALL.md:13-14` e `CLAUDE.md:3` | Installazione ambigua | Un solo percorso documentato (§9.23, DOC-06) | TST-15, TST-18 |
| BUG-09 | Variabile di radice del plugin dell'host usata fuori dagli hook, dove non è garantita | `dashboard/backend/server.py:28`; `mcp/db/server.py:21` | Percorsi sbagliati se la dashboard o il server partono fuori dagli hook | Percorsi da `__file__` e `LIMET2_HOME`; `COPILOT_PLUGIN_ROOT` solo negli hook (MAP-42) | TST-12, TST-13 |
| BUG-10 | Comando `/limet-dashboard` citato ma non esistente | `limet/changes/2026-11-24-project-analysis/E2E_VERIFICATION.md:20` | Comando non funzionante | Skill `limet-dashboard` qualificata (DEC-49) | TST-13, TST-17 |
| BUG-11 | Validazione del plugin declassata a non-strict per un warning strutturale | `limet/archive/2026-11-21-limet2/DECISIONS.md:5`; `limet/archive/2026-11-21-limet2/TASK_LIST.md:28-31` | Errori di manifest possibili senza segnalazione | Validazione stretta degli schemi in CI; il repo non coincide con la cartella del plugin (TB-01; TST-13) | TST-13 |
| BUG-12 | Percorsi relativi alla cwd in `.mcp.json` e nelle skill | `.mcp.json:5,13`; `skills/limet-new/SKILL.md:12`; `skills/limet-test/SKILL.md:19` | Server MCP e skill falliscono fuori dal repo del plugin | `${PLUGIN_ROOT}` in `mcp.json`; percorsi dalla radice del plugin (OPT-11; RF-15, RF-31) | TST-06, TST-17 |
| BUG-13 | L'hook di fine turno usa `additionalContext` e rilancia il modello | `hooks/reminder.sh:39-44`; `hooks/hooks.json:60-70` | Turni extra non richiesti a ogni risposta | Nessun hook di fine turno; promemoria in HKC-01 e `limet-status` (OPT-17; RF-12; DEC-33) | TST-03 |
| BUG-14 | Interprete incoerente: `py` nei server MCP, `python` negli hook | `.mcp.json:4,12` contro `hooks/changelog.sh:10`, `hooks/guardrail.sh:11`, `hooks/intent.sh:10`, `hooks/precompact.sh:10`, `hooks/reminder.sh:9`, `hooks/resume.sh:10` | Comportamento diverso per sistema operativo | `uv run --python 3.12` ovunque (OPT-11; TB-05, TB-11) | TST-12, TST-22 |
| BUG-15 | CORS aperto sulla dashboard | `dashboard/backend/server.py:21-26` | Pagine web di terzi possono chiamare l'API locale | Nessun CORS, token, controllo `Host` (OPT-07; RF-42) | TST-09 |
| BUG-16 | Configurazione e stato nella cartella del plugin | `config/loader.py:6-8`; `mcp/cerebro/ingest_docs.py:59`; `mcp/cerebro/project_config.py:15-18`; `dashboard/backend/server.py:28` | Stato perso a ogni aggiornamento della copia installata | `LIMET2_HOME` (OPT-08; RF-16, RF-36) | TST-01, TST-13 |
| BUG-17 | Regola di approvazione contraddittoria tra istruzioni e skill | `CLAUDE.md:10` contro `skills/limet-task/SKILL.md:15-16` e `skills/limet-new/SKILL.md:30` | L'agente modifica file senza OK | Regola unica R1 (RF-28, DEC-04) | TST-26 |
| BUG-18 | `cerebro_ingest` esposto all'agente mentre la skill dice che il re-index è dell'utente | `skills/cerebro/SKILL.md:22` contro `:56`, `:84`; `mcp/cerebro/server.py:116-125`, `:165` | Re-index lunghi avviati dal modello | Tool non esposto (OPT-37; RF-32; DEC-38) | TST-06 |
| BUG-19 | Subagenti writer e gate documentati ma mai invocati | `docs/SUBAGENTS.md:9-10` | Controllo di qualità non eseguito | Le skill invocano gli agenti in modo esplicito (§9.16, §9.17; DEC-05) | TST-17 |
| BUG-20 | Template CODEBASE_ANALYSIS citato ma mancante | `CLAUDE.md:92,94`; `AGENTS.md:75,77` | Documento generato senza struttura | Template aggiunto (TB-27) | TST-14 |
| BUG-21 | Nessun test del change log; i test degli hook si saltano senza bash | `tests/test_hooks.py:29-30` (nel file manca un test del changelog) | Regressioni come BUG-01 non rilevate | TST-05 e hook in Python senza bash (OPT-49) | TST-03, TST-05 |
| BUG-22 | La documentazione dichiara che tutti i percorsi interni usano la variabile di radice del plugin, ma `.mcp.json` usa percorsi relativi | `docs/PLUGIN.md:71` contro `.mcp.json:5,13` | Diagnosi errate | Guide nuove (TB-26); `${PLUGIN_ROOT}` reale in `mcp.json` (TB-04) | TST-13, TST-15 |
| BUG-23 | Il server si dichiara "stdlib-only" ma importa PyYAML | `mcp/cerebro/server.py:5` contro `:31`; `config/loader.py:4` | Aspettative errate sulle dipendenze | Dipendenze dichiarate in `pyproject.toml` (TB-06; OPT-37) | TST-13 |
| BUG-24 | Qdrant e Ollama condivisi presi dal primo progetto del registry | `config/loader.py:46-52` | Infrastruttura sbagliata con più progetti | Infrastruttura globale in CFG-02 e per progetto nel registry (OPT-39; A14) | TST-01 |
| BUG-25 | Gli errori di parsing YAML sono ingoiati | `config/loader.py:27-34`; `dashboard/backend/server.py:48-59`; `mcp/db/server.py:56-57` | Configurazione ignorata in silenzio | Errore esplicito con file e riga (OPT-42) | TST-01, TST-07 |
| BUG-26 | SETUP.md descrive una configurazione db diversa dal codice (parte di BUG-07) | `docs/SETUP.md:105-117` contro `mcp/db/server.py:55`, `config/loader.py:41-43` | DB non configurabile seguendo la guida | Guida `impostazioni` generata con lo schema CFG-04 | TST-15, TST-07 |
| BUG-27 | La docstring di `serve_images` indica un percorso (`scripts\serve_images.py`) e un venv che non sono quelli del plugin | `mcp/cerebro/serve_images.py:9` | Comando manuale sbagliato | Modulo in `lib/limet2`, avviato solo dal codice | TST-16 |
| BUG-28 | Default fissi in `/api/status` | `dashboard/backend/server.py:235-236` | Porte e URL errati nello stato | API-02 con la configurazione effettiva (OPT-06) | TST-09 |
| BUG-29 | Init e re-index sincroni con timeout nella richiesta HTTP | `dashboard/backend/server.py:338`, `:403-404`, `:448`, `:450` | UI bloccata; operazioni interrotte a metà | Job asincroni (TB-24; OPT-43; RF-41) | TST-09 |
| BUG-30 | Istruzioni con percorso esterno di CEREBRO e nome interno del tool MCP dell'host | `CLAUDE.md:25,48`, `AGENTS.md:8,31`, `.github/copilot-instructions.md:8,31` (percorso); `CLAUDE.md:31,54`, `AGENTS.md:14,37`, `.github/copilot-instructions.md:14,37` (nome del tool) | Dipendenza da un CEREBRO esterno; tool non trovato in Copilot | Blocchi istruzioni con i nomi dei tool del plugin (TB-28; RF-26, RF-47) | TST-16 |
| BUG-31 | Promemoria che rimanda a "Launcher → Re-index", voce inesistente | `CLAUDE.md:39,63`; `AGENTS.md:22,46`; `.github/copilot-instructions.md:22,46`; `skills/limet-archive/SKILL.md:57` | Utente indirizzato a una funzione che non c'è | Rimando a "Dashboard → Operazioni → Re-index" (TB-28) | TST-16 |
| BUG-32 | Embedding con l'endpoint legacy `/api/embeddings` | `mcp/cerebro/server.py:51-53` | Una richiesta per testo, più lenta | `/api/embed` unico (OPT-09, OPT-51) | TST-02 |
| BUG-33 | Progetto di default dedotto dal nome della cwd | `mcp/cerebro/server.py:56-62` | Ricerca sul progetto sbagliato | Risoluzione per prefisso della root registrata e parametro esplicito (OPT-36; §9.11) | TST-08 |
| BUG-34 | Graphify preso dal PATH | `.mcp.json:8`; `dashboard/backend/server.py:344`, `:446`; `docs/SETUP.md:123` | Versione non controllata | `graphifyy[mcp]==0.9.32` nel venv (A11, A15; RF-47) | TST-11, TST-13 |
| BUG-35 | `run.py` riusa qualunque container `qdrant`, installa le dipendenze a metà, usa `pip install -e .` nel Python di sistema | `dashboard/run.py:85-104` (righe 88, 97), `dashboard/run.py:107-123` (righe 113, 114) | Dati in un Qdrant estraneo; Python di sistema modificato | Setup con uv e Qdrant nativo (TB-09; A12; RF-48) | TST-11 |
| BUG-36 | Variabili generiche e `.env` prevalgono sulla configurazione | `mcp/cerebro/ingest_docs.py:48-52`; `mcp/cerebro/server.py:34-36`; `mcp/cerebro/query_qdrant.py:29-31`; `mcp/cerebro/project_config.py:17`, `:26-30`, `:59` | Il plugin usa servizi diversi da quelli configurati | Solo `config.yaml` e `LIMET2_*` (RF-47) | TST-01, TST-11 |
| BUG-37 | Percorso assoluto degli script e CLI `graphify` scritti nelle istruzioni dei target | `mcp/cerebro/register_project.py:43`, `:59-64` | Istruzioni rotte dopo un aggiornamento | Blocchi istruzioni senza percorsi né CLI (TB-28; RF-26) | TST-16 |
| BUG-38 | `py` assente impedisce l'avvio dei server MCP | `.mcp.json:3-6`, `:11-14`; `py` assente sulla macchina di sviluppo [ENV-DEV] | Nessun MCP su Linux e macOS e su Windows senza launcher | `uv run` + `launch.py` (OPT-11; TB-11) | TST-12 |
| BUG-39 | Una sola chiamata `/api/embed` per file con timeout di 120 s | `mcp/cerebro/ingest_docs.py:210-227`, `:57`, `:362-363` | File grandi persi su CPU | Embedding a batch con timeout e retry per batch (OPT-52; RF-50 c) | TST-02 |
| BUG-40 | Un solo upsert per file (oltre 32 MB fallisce) | `mcp/cerebro/ingest_docs.py:309-310` | File grandi non indicizzati | Upsert a lotti ≤ 256 punti (OPT-53; RF-50 c) | TST-02 |
| BUG-41 | Cartella dei documenti di analisi incoerente: l'analyzer scrive i 7 documenti in `docs/`, le istruzioni chiedono di mantenerli in `docs-limet/` e di cercarli lì. Init non indicizza `docs-limet/` | `agents/limet-analyzer.md:9`, `:17-27`; `skills/limet-analyze/SKILL.md:10`, `:19` contro `CLAUDE.md:33`, `:92`, `:94` e `AGENTS.md:75`, `:77`; `dashboard/backend/server.py:426-438` | Documenti mantenuti in due posti, oppure non trovati dalla ricerca locale e non indicizzati [DEDOTTO] | Una sola cartella, `docs-limet/` (Q-32, DEC-64), usata da analyzer, regole e blocco istruzioni; Init e re-index la includono se esiste | TST-17 |
| BUG-42 | Skill e agenti leggono `config/config.yaml` per percorso relativo alla cwd del progetto, mentre il file sta nella radice del plugin. `analyze_requested` è usata solo dai test. La chiave scritta da `/api/analyze` non è normalizzata | `skills/limet-analyze/SKILL.md:14-16`; `agents/limet-analyzer.md:31`; `agents/limet-writer.md:27` contro `config/loader.py:6-8`; `config/loader.py:55-58` e `tests/test_config_loader.py:47-55`; `dashboard/backend/server.py:194` | Il flag `analyze` e la lingua configurata non vengono trovati: la skill chiede sempre conferma e i documenti escono nella lingua dell'utente [DEDOTTO] | Flag e lingua letti con `limet.py status --json` da `LIMET2_HOME` (TB-21, RF-36); chiave normalizzata con lo slug del registry (§9.19, modulo `registry`) | TST-01, TST-17 |
| BUG-43 | Rimandi a sezioni di regole che non esistono (§1.1–§1.5): `CLAUDE.md` e `AGENTS.md` non hanno sezioni numerate | `agents/limet-gate.md:3`; `docs/ARCHITECTURE.md:64`, `:76`; `docs/HOOKS.md:119`; `docs/MIGRATION.md:27` | Il gate deve verificare una regola che non trova; documentazione ambigua | Regole con ID stabili R1…R9 (§9.18), citate per ID in agenti e guide | TST-15 (grep di `§1.` nei sorgenti del plugin = 0) |
| BUG-44 | `cerebro_ingest` e `cerebro_register` ignorano il codice di uscita del sottoprocesso: un errore torna come risultato riuscito (`isError: false`). `limit` di `cerebro_search` non ha un tetto | `mcp/cerebro/server.py:116-137`, `:186`, `:231-233` | L'agente scambia un fallimento per un successo; un `limit` alto riversa nel contesto risposte molto lunghe [DEDOTTO] | Tool di scrittura rimossi (DEC-38, DEC-52); `cerebro_search` con `limit` 1–20 e `isError: true` su ogni errore (§9.11) | TST-06 |
| BUG-45 | Template TEST_PLAN duplicato in due skill | `skills/limet-new/SKILL.md:186-223` e `skills/limet-test/SKILL.md:25-62` (oggi identici) | Le due copie possono divergere [DEDOTTO] | Le copie restano nei due `SKILL.md` (TB-27); TST-14 verifica che coincidano | TST-14 |
| BUG-46 | La guida crea Qdrant senza nome e senza volume, mentre `run.py` cerca il container `qdrant` | `guides/it/limet-setup.html:106`, `guides/en/limet-setup.html:106` contro `dashboard/run.py:113-114` | `docker start qdrant` fallisce e `run.py` crea un secondo container, anch'esso senza volume: l'indice riparte vuoto [DEDOTTO] | Qdrant nativo gestito dal setup (TB-09; A12; BUG-35). In sviluppo (AMB-02) un container con nome e volume | TST-11 |
| BUG-47 | Endpoint della dashboard senza validazione: `/api/link` crea voci di registry per progetti inesistenti; `/api/init` non controlla che il percorso esista | `dashboard/backend/server.py:272-285`; `dashboard/backend/server.py:408-418` | Registry con voci orfane; Init su un percorso errato registra un progetto senza documenti [DEDOTTO] | API-xx di §9.20 validano progetto e percorso e rispondono 400 o 404 senza scrivere (RF-40, RF-42) | TST-09 |
| BUG-48 | `run-tests.sh` termina sempre con exit 0, anche quando il comando fallisce; il test lo impone | `scripts/run-tests.sh:48`, `:57`; `tests/test_hooks.py:192-195` | Chi lancia lo script da una pipeline non vede il fallimento. [DEDOTTO: scelta voluta per non mostrare errori nella sessione] | `limet.py run-tests` restituisce il codice di uscita del comando; l'esito resta anche in TEST_EXECUTION (TB-21, DEC-35) | TST-01 |
| BUG-49 | `limet-new` deve aggiungere `limet/.test-logs/` a `.gitignore` ma ha solo il tool `Write`, che riscrive il file intero | `skills/limet-new/SKILL.md:5`, `:29` | Righe di `.gitignore` perse se il modello riscrive il file in modo incompleto [DEDOTTO] | La riga si aggiunge in coda con il tool `edit`, solo se manca, dopo l'OK di R1 (§9.16) | TST-17 |


### 11.2 Gap della documentazione Copilot (GAP)

Un GAP è un punto che le fonti ufficiali non chiariscono o su cui si contraddicono. La verifica empirica si fa nello spike TST-19 (fase 0, plugin di sonda in `tests/e2e/probe-plugin/`), salvo dove la tabella indica TST-18 o TST-23. Finché l'esito manca vale la mitigazione, che tiene il plugin funzionante qualunque sia l'esito.

| GAP | Descrizione | Fonte che lo motiva | Impatto | Verifica empirica | Mitigazione |
| --- | --- | --- | --- | --- | --- |
| GAP-01 | Campi di `toolArgs` per `edit`, `create` e `apply_patch` in postToolUse | [HR]:508-523 (`toolArgs: unknown`); `apply_patch` non compare nella tabella dei tool ([HR]:889-901) | Il change log (RF-07) non sa da quale campo leggere il percorso del file | TST-19: l'hook di sonda salva lo stdin di ogni postToolUse su edit, create e apply_patch | HKC-04 prova i candidati `path`, `file_path`, `filePath` e le intestazioni di `apply_patch` [DEDOTTO]. Se non trova un percorso non scrive nulla e registra una diagnostica in `logs/hooks.log` |
| GAP-02 | preCompact non può restituire contesto | [HR]:291 ("No — notification only"); input in [HR]:710-737 | Dopo la compattazione l'agente perde ciclo e task attivo (RF-11) | Comportamento documentato: TST-19 verifica solo il payload (`trigger`, `transcriptPath`) | Snapshot di HKC-05 riproposto da HKC-04 (`additionalContext` di postToolUse, [HR]:787), da HKC-01 alla ripresa e da `limet-status` (§9.15) |
| GAP-03 | Posizione e durata di `COPILOT_PLUGIN_DATA` non specificate | [CLI-ENV] e [CLI-DOC] `topic:environment#environment-variables-13`: "data directory" del plugin, solo negli hook; [CLI-DOC] `topic:config#files-and-directories` non la elenca; [CPR] | Non si sa se i dati sopravvivono a `plugin update` o a una reinstallazione | TST-19: valore e contenuto prima e dopo `copilot plugin update`, `uninstall` e `install` | Lo stato sta in `LIMET2_HOME` (§9.7). `$COPILOT_PLUGIN_DATA` serve solo da ripiego degli hook per dati rigenerabili (DEC-53) |
| GAP-04 | Effetto di `"ask"` con i permessi "consenti tutto" | [HR]:745 descrive solo autopilot e cloud agent, dove `ask` vale `deny`. Per `--allow-all-tools` ([CLI-DOC] `flag:--allow-all-tools`) o `/yolo` fuori da autopilot non dice nulla; Q-23 | Una conferma chiesta da un hook potrebbe passare senza domanda | TST-19: hook che risponde `ask`, in sessione interattiva con `--allow-all-tools` | HKC-03 non usa mai `ask`, solo `deny`. Le scritture VCS passano dalla barriera dello script (anteprima e `--yes <id>`) e dalla regola R8 (DEC-42). Il rischio residuo è scritto nella guida `repository-remoti` (RSK-09) |
| GAP-05 | `userPromptTransformed` è onorato dagli hook command? | [HR]:298 ("can rewrite the model-facing content") contro [HR]:419 (per `userPromptSubmitted` l'output degli hook command si scarta: "same runtime split as `preToolUse`") | Sarebbe un'alternativa a HKC-02 per l'intento (RF-09) | TST-19: un hook command aggiunge un marcatore in `modifiedTransformedPrompt`, poi si chiede al modello di ripeterlo | Non si usa in v1. L'intento si affida alle `description` delle skill e alla regola R5 (Q-06, DEC-32). Si riconsidera solo se GAP-16 risulta negativo e GAP-05 positivo |
| GAP-06 | Cartella base della skill e percorso degli script condivisi del plugin | [SK] e [CPR] non dicono come una skill risolve un file fuori dalla propria cartella; `COPILOT_PLUGIN_ROOT` esiste solo negli hook ([CLI-ENV]) | Le skill non sanno dove sta `scripts/limet.py` | TST-19: skill di sonda, con plugin installato da marketplace e con `--plugin-dir` | HKC-01 mette nel contesto la radice assoluta del plugin; in mancanza si usa la cartella d'installazione [CPR] (§9.16) |
| GAP-07 | Nome dei tool MCP del plugin in VS Code | [VSC-AP] e [VSC-REF] non dicono con che nome compaiono i tool dei server di plugin | Il campo `tools` degli agenti (`cerebro/cerebro_search`, §9.17) potrebbe non corrispondere | TST-23, 2026-12-19: nomi server confermati senza prefisso (`cerebro`, `db`, `graphify`); tool non enumerati perché il setup del plugin non era presente | **Parziale**: mantenere i nomi brevi nelle skill; verificare i singoli tool dopo il setup completo |
| GAP-08 | Hook di plugin e `COPILOT_PLUGIN_ROOT` in VS Code | [VSC-AP] non dice se gli hook dei plugin girano né con quali variabili; [CLI-ENV] vale per la CLI | In VS Code guardrail e change log automatico potrebbero mancare | TST-23, 2026-12-19: nuova chat e scrittura producono `sessionStart`, `userPromptSubmitted`, `postToolUse` in `hooks.log` | **Confermato**: gli hook girano; il wrapper trova il plugin tramite `COPILOT_PLUGIN_ROOT` |
| GAP-09 | `${COPILOT_SESSION_CWD}` nel `mcp.json` di un plugin | [CLI-DOC] `topic:environment#environment-variables-13`: la variabile vale "in LSP and local MCP server configs", senza dire se anche in quelli dei plugin; [CPR] documenta solo `${PLUGIN_ROOT}` | Il server non riceverebbe la cartella della sessione come argomento | TST-19: server di sonda con `"env": {"PROBE": "${COPILOT_SESSION_CWD}"}` | La variabile non si usa nel `mcp.json` (TB-04). Il server la legge dall'ambiente se c'è, altrimenti usa la propria cwd (§9.11, passi 2 e 3) |
| GAP-10 | cwd del server MCP quando `cwd` non è impostato | [CPR] e [CLI-DOC] `topic:mcp#configuration-files` elencano il campo `cwd` senza il default. [CLI-DOC] `topic:parallel-work#changing-the-directory-the-agent-works-in`: cambiando cartella i server già avviati non ripartono | Progetto risolto in modo sbagliato (RF-31) | TST-19 e TST-06: server di sonda che riporta la propria cwd, con sessione avviata da una sottocartella | Il parametro `project` esplicito prevale; poi variabili di sessione, poi cwd con il confronto per prefisso delle root registrate; errore esplicito se non c'è corrispondenza (§9.11; corregge BUG-33) |
| GAP-11 | Nomi di tool accettati in `allowed-tools` della skill | [SK]: pre-approvazione, senza elenco dei nomi | Pre-approvazioni inefficaci o troppo larghe | TST-19 | `allowed-tools` non si usa (§9.16): l'utente approva i comandi come di consueto |
| GAP-12 | Formato JSON di `copilot sessions list --json` (decisione C5) | All'avvio dell'analisi non era documentato. La build 1.0.126 lo documenta: `{"sessions":[...]}` con `source`, `resumeId`, `taskId`, `name`, `createdAt`, `modifiedAt`, `cwd`, `repository`, `branch`, sempre presenti (`null` se assenti), exit 0/1/2 ([CLI-DOC] `topic:sessions#listing-sessions-for-scripts`) | **Ridotto**: resta solo la stabilità del formato tra versioni della CLI | TST-09 con output registrato; TST-19 sulla CLI reale | API-20 legge solo i campi documentati; con exit diverso da 0 o JSON inatteso restituisce `{disponibile: false}` (RSK-01) |
| GAP-13 | Sandbox degli hook | [HR]:202-211: con la sandbox attiva gli hook di plugin girano con le regole dei comandi shell; possono leggere la propria cartella e scrivere in `$COPILOT_PLUGIN_DATA`; `cwd` ed `env` della voce non allargano i permessi | HKC-04 potrebbe non scrivere nella TASK_LIST del progetto, gli hook potrebbero non scrivere in `LIMET2_HOME` | TST-19 con sandbox attiva e disattiva | Coda HKC-04b in `LIMET2_HOME/cache/hooks`, con ripiego in `$COPILOT_PLUGIN_DATA` (DEC-53); `limet-task` applica la coda con il tool `edit` (§9.15; RSK-02) |
| GAP-14 | Autenticazione git su host diversi da GitHub | [CLI-DOC] `cli:copilot plugin marketplace add` accetta URL https e ssh, ma non descrive le credenziali per repository privati su altri host | Marketplace non aggiungibile da un mirror GitLab aziendale | TST-18 | Il repository ufficiale è su GitHub (A3). Per gli altri host la guida `installazione` indica di configurare prima git (credential helper o chiave ssh) e di provare `git ls-remote` [DEDOTTO] |
| GAP-15 | Nome del comando della skill in VS Code | [CLI-DOC] `topic:skills#skills-and-agents-from-plugins` documenta `/<plugin>:<skill>` per la CLI; [VSC-AP] non lo dice per VS Code | Comandi copiati dalla dashboard non validi in VS Code | TST-23, 2026-12-19: `/limet2-copilot:limet-new` è suggerito ed eseguito | **Confermato**: la dashboard prepara la forma `/limet2-copilot:<skill>` corretta |
| GAP-16 | Output di `userPromptSubmitted` | [HR]:297 e [HR]:419: l'output degli hook command si scarta. [CLI-DOC] `topic:hooks#what-a-hook-receives-and-returns`: "userPromptSubmitted and postToolUse hooks can add `additionalContext`" | Intento (RF-09) e promemoria (RF-12) via hook incerti | TST-19: hook che restituisce `additionalContext` con un marcatore; si chiede al modello di ripeterlo | HKC-02 si registra solo con esito positivo (DEC-55). Altrimenti intento da `description` e regola R5, promemoria da HKC-01, R7 e `limet-status` (Q-06, Q-07; DEC-32, DEC-33) |

### 11.3 Rischi (RSK)

Probabilità e impatto: Alta, Media, Bassa. Le stime sono [DEDOTTO], salvo dove è citata una misura o una fonte.

| RSK | Rischio | Probabilità | Impatto | Mitigazione |
| --- | --- | --- | --- | --- |
| RSK-01 | Il formato di `copilot sessions list --json` cambia tra versioni della CLI (decisione C5) | Bassa: ora è documentato (GAP-12) | Basso: riguarda solo la sidebar UI-04 | API-20 legge solo i campi documentati e degrada a `{disponibile: false}`; TST-09 con output registrato |
| RSK-02 | Con la sandbox di sessione attiva, hook e server MCP girano con le regole dei comandi shell ([HR]:202-211; [CLI-DOC] `setting:sandbox.sandboxMcpServers`, default `true`): potrebbero non scrivere in `LIMET2_HOME` né raggiungere `127.0.0.1:6433` e `:11434` | Media, solo con la sandbox attiva | Alto: change log, ricerca e DB fermi | Coda e ripiego in `$COPILOT_PLUGIN_DATA` (DEC-53; GAP-13). Il server MCP che non raggiunge Qdrant o Ollama restituisce un errore che nomina la sandbox [DEDOTTO]. La guida `risoluzione-problemi` indica i permessi da concedere. TST-19 con sandbox attiva |
| RSK-03 | uv assente dal PATH della sessione: il wrapper esce con 0 senza far nulla, quindi guardrail e change log si spengono in silenzio | Media (PATH diverso tra terminale e IDE) | Alto per il guardrail | Il setup richiede uv (S1) e il doctor lo verifica. I server MCP non partono e `/mcp` lo mostra. Proposta da validare in TST-19: con uv assente, il wrapper di `sessionStart` stampa un `additionalContext` fisso che avvisa "guardrail non attivo: esegui il setup" [DEDOTTO] |
| RSK-04 | Download lenti o bloccati di uv, Python, Qdrant e del modello (rete aziendale, proxy) | Media | Medio: setup interrotto | Setup idempotente e rilanciabile (S1–S9); avanzamento visibile; ogni errore di rete con causa e rimedio. Gli hook non scaricano mai Python (`--no-python-downloads`, TB-05) |
| RSK-05 | Ollama su CPU: re-index completo lento, circa 2 ore per le collection attuali (MIS-13) | Alta sulla macchina di riferimento | Medio | Stima e conferma prima di `--force` (RF-51); re-index incrementale (OPT-54); lotti con timeout e retry (OPT-52); job asincroni (TB-24) |
| RSK-06 | Nessun asset Qdrant per Windows ARM [QDR-REL] | Bassa | Alto su quelle macchine | Il setup si ferma con il rimedio: Qdrant esterno con `managed: no` (CFG-02, §9.6) |
| RSK-07 | Un aggiornamento di Qdrant non legge lo storage della versione precedente [DEDOTTO] | Bassa | Alto: knowledge base non disponibile | Versione fissata in `qdrant.lock`. S9 tiene il vecchio binario finché il nuovo non risponde a `/readyz`; prima del cambio salva uno snapshot in `qdrant/snapshots/` [DEDOTTO]; le collection si possono comunque rigenerare dall'ingest |
| RSK-08 | La specifica Agent Plugins o il percorso di `hooks.json` cambiano ([CPC] contro [HR]:26) | Media | Alto: hook non caricati | DEC-57: spike TST-19 prima dell'implementazione; TST-13 valida i manifest con gli schemi pubblicati; TST-17 a ogni release; la versione minima della CLI è scritta nella guida `installazione` |
| RSK-09 | Token VCS esposto al modello o scrittura VCS non voluta (GAP-04) | Bassa | Alto | Token letto solo dallo script, mai negli argomenti o nell'output (RF-20); anteprima obbligatoria e `--yes <id>` (DEC-42); `vcs.enabled: no` di default (B1); TST-24, TST-25 |
| RSK-10 | LIMET2 attivo nello stesso progetto: Copilot legge `.claude/settings.json` e quindi i suoi hook ([CLI-DOC] `topic:config#claude-code-plugins-skills-hooks-and-settings`), oltre a `CLAUDE.md` e a un eventuale `.mcp.json` | Media per chi usa entrambi | Medio: doppie righe di change log, doppio guardrail, istruzioni contraddittorie | Accorpamento idempotente (HKC-04a); avviso del doctor (E-01); nomi distinti; con lo stesso nome il server MCP del plugin prevale su quello del workspace ([CLI-DOC] `topic:mcp#configuration-files`); TST-20 (§9.27) |
| RSK-11 | Porte occupate: 6433 (Qdrant), 8787 (dashboard) | Bassa | Medio | Porte configurabili (CFG-02; `setup --qdrant-port`); il doctor mostra quale processo risponde [DEDOTTO]; l'avvio fallisce con un messaggio esplicito e non riusa servizi estranei (corregge BUG-35) |
| RSK-12 | In sviluppo (AMB-02) un test tocca le collection esistenti dell'utente nel Qdrant Docker | Bassa | Alto: dati dell'utente persi | Prefisso `CRB_l2c_test_` obbligatorio; il client dei test rifiuta scritture su altri nomi; cleanup solo del run corrente; fixture di snapshot dei nomi e dei conteggi prima e dopo (§9.9, §10.1) |
| RSK-13 | Su Windows `setup --sync` non può sostituire i file del venv in uso da server MCP, dashboard o hook [DEDOTTO] | Media | Medio: sync fallito a metà | Il setup ferma dashboard e Qdrant che gestisce, chiede di chiudere le sessioni Copilot e, se i file restano bloccati, si ferma con il rimedio. Il marcatore si aggiorna solo a sync riuscito (L4) |
| RSK-14 | Python managed rimosso dallo store di uv, oppure plugin aggiornato da `autoUpdate` ([CLI-DOC] `setting:autoUpdate`) con il venv vecchio | Media | Medio: server MCP non avviati | Il passo L4 del launcher confronta il marcatore con `uv.lock` e chiede `setup --sync`; se il Python del venv non parte, il launcher lo segnala e il doctor propone `setup --repair` [DEDOTTO]; HKC-01 lo ricorda (§9.10, §9.23) |
| RSK-15 | Impostazioni gestite dall'azienda: `allowManagedHooksOnly: true` blocca gli hook dei plugin abilitati dall'utente ([HR]:59). `strictPluginOnlyCustomization` invece non li blocca ([HR]:58) | Bassa | Alto: guardrail e change log spenti | Le regole sempre attive (TB-19) non dipendono dagli hook; la guida `risoluzione-problemi` spiega il caso; `limet-status` ricorda il change log manuale. Non verificabile sulla macchina di sviluppo senza impostazioni gestite [DEDOTTO] |
| RSK-16 | Hook in parallelo: i preToolUse di chiamate diverse girano in concorrenza ([HR]:506); per postToolUse la concorrenza non è documentata [DEDOTTO] | Media | Basso per il guardrail, che è senza stato; Medio per il change log | Lock sul file con timeout e scrittura atomica in HKC-04a; a lock non ottenuto la riga va nella coda (HKC-04b); TST-05 con scritture concorrenti |
| RSK-17 | Autenticazione git del repository privato non configurata (A3; GAP-14) | Media al primo uso | Medio: installazione bloccata | La guida `installazione` chiede come prima verifica `git ls-remote` sull'URL del marketplace; TST-18 |
| RSK-18 | Il modello non riconosce l'intento e non invoca la skill giusta (RF-09) | Media | Medio | `description` delle skill scritte per l'invocazione automatica; regola R5; comandi espliciti `/limet2-copilot:<skill>`; casella di comando della dashboard (UI-09); HKC-02 se GAP-16 è positivo |
| RSK-19 | Il comando personale `/cerebro` delle istruzioni utente porta il modello al CEREBRO esterno invece che a quello integrato (A11) | Media su questa macchina | Medio: risultati da collection diverse | Skill `limet-cerebro` con nome distinto (A16); le regole e il contesto di HKC-01 indicano `cerebro_search` del plugin con `project=<slug>`; mai fallback su componenti locali (A11) |
| RSK-20 | Poca RAM libera: `embeddinggemma` occupa 693 MB e la prima query a freddo richiede 2,8 s con 1,6–2,2 GB liberi (MIS-14) | Media | Basso | `keep_alive` configurabile (OPT-51); `nomic-embed-text` selezionabile in CFG-02 (389 MB); Qdrant e dashboard avviati solo quando servono (DEC-56) |
| RSK-21 | `uv run --python 3.12` dei trampolini sceglie un Python 3.12 di sistema invece di quello managed [DEDOTTO] | Media | Basso: i trampolini usano solo la libreria standard e poi eseguono il Python del venv | Nessuna dipendenza dei trampolini oltre la stdlib (TB-11, TB-16, TB-21); TST-12 |
| RSK-22 | Requisiti di `embeddinggemma` (A18): Ollama ≥ 0.11.10 [OLL-GEM] e licenza Gemma Terms of Use [GEM-TOU]. L'Ollama è condiviso (A13), quindi aggiornarlo tocca anche altri strumenti | Media | Medio: modello non scaricabile | Setup e doctor verificano la versione e mostrano il rimedio; l'aggiornamento di Ollama si fa solo su conferma (A13); alternativa `nomic-embed-text` per scelta dell'utente in CFG-02, mai automatica; la licenza è indicata nella guida `impostazioni` |
| RSK-23 | Durante lo sviluppo il plugin installato e quello caricato con `--plugin-dir` sono attivi insieme: per agenti e skill vince il primo trovato, per i server MCP l'ultimo caricato [CPR] | Alta in AMB-02 | Medio: si prova un misto di vecchio e nuovo | `CONTRIBUTING.md` chiede di disattivare la copia installata con `copilot plugin disable limet2-copilot` ([CLI-HELP]) durante lo sviluppo; TST-17 controlla con `copilot plugin list` che sia caricato solo `--plugin-dir` ([CLI-DOC] `cli:copilot plugin list`) |
| RSK-24 | Il formato del file di regole del plugin non viene caricato come previsto ([CPC] non lo descrive in dettaglio) | Media | Alto: approvazione (R1) e intento (R5) senza regola sempre attiva | TST-19 controlla con `/env` che le regole siano caricate; altrimenti vanno nel blocco istruzioni del target (TB-28, §9.18) |

### 11.4 Decisioni (DEC)

Ci sono tre gruppi di decisioni:
- **DEC-01…DEC-30 e DEC-47** sono le decisioni del SUPERVISORE, raccolte il 2026-12-16 (FUNZIONALE §8.1).
- **DEC-31…DEC-46 e DEC-61…DEC-66** sono le domande aperte di FUNZIONALE §8.2. Il SUPERVISORE ha confermato tutti i default il 2026-12-16 (FUNZIONALE §8.1, A22).
- **DEC-48…DEC-60 e DEC-67** sono decisioni tecniche di questo documento, che FUNZIONALE rimanda alla parte tecnica oppure che derivano dalle fonti.

Valori della colonna "Stato":
- **Presa**: decisione del SUPERVISORE.
- **Default applicato**: domanda aperta, il documento usa il default proposto.
- **Tecnica**: decisione di questo documento.
- **Tecnica, da confermare con TST-19**: decisione tecnica che dipende da una verifica empirica.

| DEC | Decisione | Stato | Origine | Dove si applica |
| --- | --- | --- | --- | --- |
| DEC-01 | Nome del plugin `limet2-copilot`; comandi `/limet2-copilot:<skill>` | Presa, 2026-12-16 | A1 (Q-01) | TB-03; §9.16 |
| DEC-02 | Formato Agent Plugins 1.0 | Presa, 2026-12-16 | A2 (Q-02) | §9.4, §9.5; TST-13 |
| DEC-03 | Distribuzione dal repository git privato `marco-scibetta/LIMET2-Copilot`, che fa anche da marketplace | Presa, 2026-12-16 | A3 (Q-03) | TB-02, TB-29; §9.23 |
| DEC-04 | Approvazione: prima il brief, poi l'attesa di un OK esplicito prima di modificare file | Presa, 2026-12-16 | A4 (Q-05) | Regola R1 (§9.18); TST-26 |
| DEC-05 | `limet-writer` e `limet-gate` invocati in modo esplicito dalle skill | Presa, 2026-12-16 | A5 (Q-09) | §9.16, §9.17; TST-17 |
| DEC-06 | Windows e Ubuntu/Linux; hook in Python. macOS è fuori perimetro DC-31. | Aggiornata, 2026-12-20 | A6, DC-31 | TB-05, TB-16; TST-03, TST-12 |
| DEC-07 | I difetti di LIMET2 si correggono nel porting, ciascuno tracciato | Presa, 2026-12-16 | A7 (Q-18) | §11.1 |
| DEC-08 | Dashboard distribuita già compilata | Presa, 2026-12-16 | A8 (Q-10) | TB-23 (`dashboard/dist`); §9.26 |
| DEC-09 | Superfici: Copilot CLI (principale) e VS Code agent mode | Presa, 2026-12-16 | A9 (Q-13) | TB-30; TST-23 |
| DEC-10 | Nessuna dipendenza da Claude Code; installazione da repository git | Presa, 2026-12-16 | A10 | §9.1, §9.23; TST-13 (RF-33) |
| DEC-11 | CEREBRO e Graphify integrati; mai i componenti installati in locale; se un componente manca, errore con rimedio | Presa, 2026-12-16 | A11 | TB-11…TB-14; TST-06 |
| DEC-12 | Setup ex novo con uv: Python 3.12 managed, venv da `uv.lock`, Graphify fissato, Qdrant nativo con SHA-256 solo su `127.0.0.1` | Presa, 2026-12-16 | A12 | TB-06…TB-09; TST-16, TST-18 |
| DEC-13 | Ollama condiviso; installato solo su conferma; modello scaricato con `/api/pull` | Presa, 2026-12-16 | A13 | S6 (§9.8); RSK-22 |
| DEC-14 | Registry nuovo, senza importazioni | Presa, 2026-12-16 | A14 | TB-08 (`projects.json`); §9.19 |
| DEC-15 | Grafi rigenerati con la versione fissata di Graphify, registrata in un marcatore | Presa, 2026-12-16 | A15 | TB-14 |
| DEC-16 | Skill `limet-cerebro` al posto di `cerebro` | Presa, 2026-12-16 | A16 | §9.16; RSK-19 |
| DEC-17 | Due ambienti: AMB-01 runtime con Qdrant nativo, AMB-02 sviluppo con Qdrant Docker | Presa, 2026-12-16 | A17 | TB-10 (§9.9); §10.1 |
| DEC-18 | Integrazione GitHub/GitLab nella prima release, opt-in e spenta di default | Presa, 2026-12-16 | B1 (Q-20) | TB-25 (§9.21) |
| DEC-19 | Provider github.com, GHES, gitlab.com, GitLab self-managed; base API REST v4 per GitLab | Presa, 2026-12-16 | B2 | TB-25; CFG-05 |
| DEC-20 | Operazioni VCS-01…VCS-08; sync TASK_LIST → issue in una sola direzione | Presa, 2026-12-16 | B3 | TB-25; TST-24 |
| DEC-21 | Palette grafite + smeraldo | Presa, 2026-12-16 | C1 | TB-23 |
| DEC-22 | Casella di comando centrale e modalità "Cerca nella knowledge base" | Presa, 2026-12-16 | C2 | TB-23; API-16 |
| DEC-23 | Passaggio a Copilot CLI solo con "Copia comando" | Presa, 2026-12-16 | C3 | TB-23; OOS-12 |
| DEC-24 | Segreti in un file di `LIMET2_HOME` con permessi ristretti, mai restituiti in chiaro; una variabile d'ambiente prevale | Presa, 2026-12-16 | C4 | TB-08 (`secrets.yaml`); TST-09 |
| DEC-25 | Sessioni Copilot recenti nella sidebar | Presa, 2026-12-16 | C5 | API-20; RSK-01 |
| DEC-26 | Mockup HTML statico in `docs-limet/analisi/mockup/` | Presa, 2026-12-16 | C6 | TB-23 |
| DEC-27 | La dashboard pilota tutto senza aprire file di configurazione | Presa, 2026-12-16 | C7 | TB-22, TB-23 |
| DEC-28 | Documentazione utente in HTML raggiungibile dalla dashboard | Presa, 2026-12-16 | C8 | TB-26 (§9.22) |
| DEC-29 | Nuove funzionalità FEV-01…FEV-05 | Presa, 2026-12-16 | D1 | §9.16, §9.20, §9.21 |
| DEC-30 | Esclusa FEV-06, migrazione della configurazione da LIMET2 | Presa, 2026-12-16 | D2 (Q-15) | — |
| DEC-31 | Una sola fonte dei template in LIMET2-Copilot, più un test di parità strutturale con LIMET2 | Default confermato (A22) | Q-04 | TB-27; TST-14 |
| DEC-32 | Intento riconosciuto dalle `description` delle skill e dalla regola R5, con verifica empirica | Default confermato (A22) | Q-06 | §9.16, §9.18; GAP-16; TST-19 |
| DEC-33 | Nessun hook di fine turno; promemoria da HKC-01, regole e `limet-status` | Default confermato (A22) | Q-07 | §9.5, §9.15; BUG-13 |
| DEC-34 | `limet-gate` obbligatorio prima di `done`; `/autopilot` facoltativo e documentato. Con autopilot `ask` vale `deny` ([HR]:745): non cambia nulla, perché HKC-03 usa solo `deny` | Default confermato (A22) | Q-08 | §9.16, §9.15 |
| DEC-35 | Un solo script Python per i test (`limet.py run-tests`), nessun wrapper `.sh` | Default confermato (A22) | Q-12 | TB-21 |
| DEC-36 | Prompt di skill e agenti in inglese; documenti prodotti in `general.language` | Default confermato (A22) | Q-14 | §9.16, §9.17 |
| DEC-37 | `limet_rag.py` non si porta | Default confermato (A22) | Q-16 | §9.11 |
| DEC-38 | `cerebro_ingest` non esposto dal server MCP: il re-index si fa dalla dashboard o con `limet.py reindex` | Default confermato (A22) | Q-17 | §9.11; BUG-18; TST-06 |
| DEC-39 | Graphify fissato a `graphifyy[mcp]==0.9.32` finché non c'è un test di compatibilità | Default confermato (A22) | Q-19 | TB-06; TB-14 |
| DEC-40 | Nome del marketplace `limet2-marketplace` | Default confermato (A22) | Q-21 | TB-02; §9.23 |
| DEC-41 | Prompt di task del modello configurato, `/api/embed` ovunque, id dei chunk indipendenti dal percorso assoluto, nella prima release | Default confermato (A22) | Q-22 | TB-15 (OPT-56); TST-08, TST-21 |
| DEC-42 | Barriera di scrittura VCS nello script: anteprima obbligatoria, `--yes <id>` solo con l'id di un'anteprima appena generata, regola R8 | Default confermato (A22) | Q-23 | TB-25; GAP-04; RSK-09; TST-24 |
| DEC-43 | Qdrant nativo su `6433` con gRPC disattivato, porta modificabile da CFG-02 e `setup --qdrant-port` | Default confermato (A22) | Q-24 | §9.7, §9.8; RSK-11 |
| DEC-44 | Collaudo del setup completo su GitHub Actions con runner Windows e Ubuntu; in alternativa una VM pulita | Aggiornata da DC-31 | Q-25 | TB-33; TST-16, TST-18 |
| DEC-45 | Nessuna API key sul Qdrant nativo in v1; campo facoltativo in CFG-02 | Default confermato (A22) | Q-26 | S5 (§9.8): `qdrant/config.yaml` senza `service.api_key` [DEDOTTO] |
| DEC-46 | uv ≥ 0.9; il doctor segnala le versioni precedenti | Default confermato (A22) | Q-27 | S1 (§9.8); TB-21 |
| DEC-47 | Modello di embedding `embeddinggemma` di default con i prompt di [GEM-MC]; `nomic-embed-text` selezionabile; Ollama ≥ 0.11.10 [OLL-GEM]; licenza [GEM-TOU] accettata | Presa, 2026-12-16 | A18 (Q-28) | TB-15 (§9.14); S6; RSK-20, RSK-22; TST-21 |
| DEC-48 | **Build della documentazione**: sorgenti Markdown in `docs-src/`, build con `tools/build_docs.py` solo in sviluppo (gruppo dev di uv; mermaid-cli solo in sviluppo), HTML committato in `plugins/limet2-copilot/docs/html/`, controllo in CI. Alternative scartate: build all'installazione (contraddice A8 e richiederebbe Node sulla macchina dell'utente); generatori di siti esterni (una dipendenza in più per 13 pagine) [DEDOTTO] | Tecnica | DOC-01 (FUNZIONALE rimanda qui) | TB-26 (§9.22); TST-15 |
| DEC-49 | **Nome della skill della dashboard**: `limet-dashboard`, invocata come `/limet2-copilot:limet-dashboard`. Corregge BUG-10 e segue lo schema `limet-*` delle altre skill | Tecnica | FUNZIONALE UC-15 (nome da confermare nella parte tecnica) | §9.16; TST-17 |
| DEC-50 | Il wrapper degli hook esce sempre con 0 e rifiuta solo con il JSON `permissionDecision: "deny"`, perché per preToolUse un exit diverso da 0 e da 2 blocca la chiamata ([HR]:905-914) | Tecnica | RF-25 | §9.5 (regole del wrapper); TST-03 |
| DEC-51 | `pyproject.toml`, `uv.lock` e `qdrant.lock` dentro la cartella del plugin | Tecnica | RF-48 | §9.4, §9.6 |
| DEC-52 | `cerebro_register` non esposto: la registrazione si fa dalla dashboard | Tecnica | BUG-03 | §9.11; API-08; TST-06 |
| DEC-53 | Code e stato degli hook in `LIMET2_HOME/cache/hooks/`, con ripiego su `$COPILOT_PLUGIN_DATA` se la sandbox impedisce la scrittura | Tecnica, da confermare con TST-19 | GAP-03, GAP-13 | HKC-04b (§9.15); RSK-02 |
| DEC-54 | Eventi in camelCase in `hooks.json` ([HR]:283-298); il parser accetta anche i campi snake_case ([HR]:448-475) | Tecnica | [HR] | TB-05, TB-16; TST-03 |
| DEC-55 | `userPromptSubmitted` (HKC-02) registrato solo se TST-19 conferma che il suo `additionalContext` arriva al modello | Tecnica, da confermare con TST-19 | GAP-16 | §9.5, §9.15 |
| DEC-56 | Il server `cerebro` avvia il Qdrant del plugin su richiesta solo con `managed: yes`; con `managed: no` restituisce l'errore | Tecnica | A12; RF-47 | §9.11; RSK-20 |
| DEC-57 | `hooks.json` in `com.github.copilot/hooks/hooks.json` [CPC]; ripiego su `hooks/hooks.json` alla radice del plugin ([HR]:26) se lo spike lo richiede | Tecnica, da confermare con TST-19 | [CPC] contro [HR]:26 | TB-05; RSK-08 |
| DEC-58 | Un solo trampolino `scripts/limet.py` con sottocomandi, al posto di tanti script | Tecnica | RF-17, RF-37 | TB-21 (§9.19) |
| DEC-59 | Comandi di sviluppo nella forma completa `uv run --project plugins/limet2-copilot --frozen …` | Tecnica | DOC-06 | §9.9, §10.1 |
| DEC-60 | Su Linux build `musl` statico di Qdrant; `gnu` come alternativa in `qdrant.lock` [DEDOTTO] | Tecnica | [QDR-REL] | TB-07 (§9.6) |
| DEC-61 | Nessuna funzione VCS dipende dalla versione del GitLab aziendale: REST v4 con PAT classico o fine-grained; Test connessione e doctor mostrano la versione | Default confermato (A22) | Q-29 | TB-25; CFG-05 |
| DEC-62 | Variabili d'ambiente di default per il token VCS: `LIMET2_GITHUB_TOKEN` e `LIMET2_GITLAB_TOKEN`; non `COPILOT_GITHUB_TOKEN`, `GH_TOKEN`, `GITHUB_TOKEN` ([CLI-DOC] `topic:environment#environment-variables-4`) | Default confermato (A22) | Q-30 | §9.21; TST-24 |
| DEC-63 | Se il piano del repository non consente le PR in bozza, VCS-05 si ferma e spiega il motivo; una PR normale solo con una nuova anteprima e un nuovo OK | Default confermato (A22) | Q-31 | TB-25; `limet-pr` |
| DEC-64 | I 7 documenti di `limet-analyze` vanno in `docs-limet/` del progetto target; analyzer, regole, blocco istruzioni, Init e re-index usano la stessa cartella | Default confermato (A22) | Q-32 | BUG-41; TB-28; `limet-analyze` |
| DEC-65 | Manuale d'uso in IT e EN nella prima release; il toggle aggiorna route, contenuto, ricerca e PG della pagina corrente | Sostituisce il default precedente dopo collaudo 2026-12-21 | Q-33/Q-08 0009 | TB-34; UI-17; OOS-16 chiuso |
| DEC-66 | Il playground usa un Qdrant dedicato su 6434 con lo storage nella propria cartella, più slug `pg_*`; reset e remove agiscono solo sul file system | Default confermato (A22) | Q-34 | TB-34; §9.28 |
| DEC-67 | Sequenza di rilascio: ramo `release/vX.Y.Z`, TST-28 sull'installazione da quel ramo, tag sullo stesso commit | Decisione tecnica | §10.3 | TB-33; TB-34 |
