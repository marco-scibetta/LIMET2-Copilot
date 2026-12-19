## 1. Criteri e nuove funzionalità accettate

Questa sezione elenca le nuove funzionalità (FEV) accettate per LIMET2-Copilot e i criteri con cui sono state scelte. Le proposte scartate sono in §5. I requisiti corrispondenti sono in `ANALISI-FUNZIONALE.md` §6 (RF-37…RF-45), i casi d'uso in `ANALISI-FUNZIONALE.md` §4 (UC-14…UC-19).

### 1.1 Criteri di selezione

Ogni proposta è stata valutata con sei criteri. Una proposta entra solo se li rispetta tutti.

| ID | Criterio | Domanda di verifica | Esempio |
| --- | --- | --- | --- |
| CRI-01 | Utilità reale per l'utente LIMET | Risolve un problema osservato in LIMET2 o richiesto dal SUPERVISORE? | FEV-02 sostituisce il promemoria che rilancia il modello a fine turno (`hooks/reminder.sh:27-44`, OPT-17) |
| CRI-02 | Costo di manutenzione contenuto | La dimensione stimata è piccola? La logica è condivisa tra skill, hook e dashboard? Si può testare senza servizi esterni? | FEV-01 e la Diagnostica della dashboard usano gli stessi controlli (RF-37, UI-14) |
| CRI-03 | Nessuna dipendenza nuova, se evitabile | Bastano la libreria standard di Python o i pacchetti già presenti nel venv del plugin (`uv.lock`, RF-48)? | FEV-04 usa `urllib` e `ssl` invece di `gh`, `glab` o di un SDK (§4.4) |
| CRI-04 | Opt-in per tutto ciò che va in rete | La funzione chiama servizi diversi da Qdrant e Ollama locali? Allora è spenta di default e si attiva per progetto | FEV-04: `vcs.enabled: false` (CFG-05, RF-38) |
| CRI-05 | Niente overengineering | La funzione duplica Copilot CLI o richiede un servizio in più? Allora si scarta | Chat nella dashboard e orchestrazione multi-agente: scartate (SCA-04, SCA-06) |
| CRI-06 | Coerenza con le regole LIMET | Rispetta l'approvazione esplicita (Q-05, RF-28), il divieto di build/test autonomi (`CLAUDE.md:11`) e di commit/push senza autorizzazione (`CLAUDE.md:12`)? | FEV-04 non fa mai push (OOS-13) |

Come si è deciso:
1. L'analisi ha proposto FEV-01…FEV-06 e le ha valutate con CRI-01…CRI-06.
2. Il SUPERVISORE ha deciso il 2026-12-16 (`ANALISI-FUNZIONALE.md` §8.1, gruppo D):
   - D1: accettate FEV-01…FEV-05;
   - D2: esclusa FEV-06 (Q-15 = NO).
3. Per FEV-04 valgono anche le decisioni del gruppo B: B1 prima release, opt-in; B2 provider; B3 tutte e otto le operazioni, sync in una sola direzione.
4. Per FEV-05 valgono le decisioni del gruppo C (C1…C8).

### 1.2 Nuove funzionalità (FEV)

Le dimensioni sono stime [DEDOTTO] in righe di Python, esclusi i test.

#### FEV-01 — `limet-doctor` (diagnostica)

| Voce | Contenuto |
| --- | --- |
| Problema risolto | LIMET2 non ha un controllo unico dell'ambiente. `dashboard/run.py` installa le dipendenze solo se manca uno di cinque moduli (`dashboard/run.py:88`). Se Qdrant non parte stampa solo un avviso (`dashboard/run.py:123`). Un indice vuoto o Ollama spento si scoprono durante il lavoro [DEDOTTO]. In LIMET2-Copilot i componenti sono di più (uv, venv del plugin, Qdrant nativo, Graphify fissato: RF-47, RF-48). Senza uv gli hook non partono e il guardrail è inattivo (UC-14) |
| Comportamento | Esegue in sola lettura i controlli di UC-14, passo 2: uv, ambiente del plugin, cartella dati, configurazione, Qdrant del plugin, Ollama e modello, Graphify, DB se configurato, plugin installato, repository remoto se `vcs.enabled: true` (Test connessione di §4.5, solo letture). Segnala come Informazione le installazioni estranee e non le usa (RF-47). Mostra CPU o GPU e chunk/s dell'ultimo ingest (RF-51). Con un progetto selezionato esegue una query di controllo. Non installa e non avvia nulla |
| Input | Progetto (facoltativo); uscita in JSON per la dashboard [DEDOTTO: nome dell'opzione in ANALISI-TECNICA] |
| Output | Un elenco di controlli. Per ognuno: esito (OK / Avviso / Errore / Informazione), causa, rimedio, comando da copiare. Nessun file scritto |
| Comando | `/limet2-copilot:limet-doctor`. Nella dashboard: Operazioni → Diagnostica (UI-14) e riquadro stato (UI-05) |
| Dimensione stimata | ~200 righe più la skill [DEDOTTO] |
| Dipendenze | Nessuna nuova: libreria standard e funzioni comuni del plugin (risoluzione di `LIMET2_HOME` e lettura della configurazione, RF-36). Endpoint già previsti: Qdrant `GET /readyz` [QDR-MON], Ollama `GET /api/tags` [OLL] e `/api/ps` [OLL-PS] |
| RF / UC | UC-14; RF-37, RF-47, RF-51; UI-05, UI-14 |
| Perché non è fuffa | Riduce la diagnosi manuale a un comando. Una sola implementazione serve la skill, la dashboard e la verifica finale del setup (RF-48) [DEDOTTO: riuso da definire in ANALISI-TECNICA]. È in sola lettura, quindi non ha rischi |

#### FEV-02 — `limet-status` (stato del ciclo)

| Voce | Contenuto |
| --- | --- |
| Problema risolto | In LIMET2 lo stato del ciclo si ricava aprendo i file. Il promemoria è un hook Stop: se trova task non chiusi aggiunge contesto a fine turno (`hooks/reminder.sh:27-44`) e così rilancia il modello (OPT-17, RF-12) |
| Comportamento | Mostra in sola lettura (UC-17): change attive; documenti presenti; task fatti/totali e task `in_progress`; ultimo esito dei test; comando consigliato (es. `limet-task 4`, `limet-test`, `limet-archive`) |
| Input | Root del progetto (cartella corrente); change (facoltativa); uscita in JSON |
| Output | Riepilogo a video. JSON per la dashboard (UI-04 a, UI-12) e per il promemoria nel hook di prompt (RF-12). Nessun file scritto |
| Comando | `/limet2-copilot:limet-status` |
| Dimensione stimata | ~80 righe [DEDOTTO] |
| Dipendenze | Nessuna. Legge i documenti di ciclo nel formato di LIMET2 (RF-04). Il riconoscimento dei task parte dall'espressione regolare di `hooks/reminder.sh:27` [DEDOTTO] |
| RF / UC | UC-17; RF-44, RF-12; Q-07 (DECISA, A22) |
| Perché non è fuffa | Elimina il turno extra di OPT-17. Un solo parser di TASK_LIST serve skill, hook e dashboard. Per riprendere una sessione suggerisce `copilot --resume` (UC-17, passo 3) |

#### FEV-03 — `limet-pr` (descrizione della PR senza rete)

| Voce | Contenuto |
| --- | --- |
| Problema risolto | A fine ciclo titolo, motivazione, modifiche, test e decisioni sono sparsi in cinque documenti, e l'utente scrive la descrizione della PR a mano. LIMET2 non ha alcun supporto per le PR: nei file `.md`, `.sh`, `.py` e `.json` del repository, esclusi storico e artefatti generati (OOS-06), non ci sono occorrenze di `pull request`, `PR_DESCRIPTION`, `gh pr`, `glab` o `gitlab` |
| Comportamento | Legge CHANGE_PROPOSAL, SPEC, TASK_LIST (task e change log), TEST_EXECUTION e DECISIONS del ciclo attivo. Scrive la descrizione dal template nella lingua configurata (UC-18). Sezioni: titolo e sintesi, motivazione, modifiche per task, file toccati, test eseguiti con esito, decisioni e punti aperti, issue collegata. Se un documento manca, la sezione lo dichiara invece di inventare. Se il file esiste già, chiede prima di sovrascriverlo [DEDOTTO] |
| Input | Ciclo attivo (oppure `<data-slug>`) |
| Output | `limet/changes/<data-slug>/PR_DESCRIPTION.md`. Nessuna chiamata di rete |
| Comando | `/limet2-copilot:limet-pr` |
| Dimensione stimata | ~100 righe tra skill e template [DEDOTTO] |
| Dipendenze | Nessuna. Aggiunge un file senza cambiare quelli esistenti, quindi la compatibilità dei documenti con LIMET2 resta (RF-04) [DEDOTTO: LIMET2 ignora un file in più] |
| RF / UC | UC-18; RF-45. Testo usato da VCS-05 e VCS-06 (§4.6) |
| Perché non è fuffa | È utile anche senza integrazione remota e con qualunque host git, compreso un GitLab aziendale senza token. Con FEV-04 attiva, l'anteprima della PR mostra un file che l'utente ha già potuto leggere e correggere |

#### FEV-04 — Integrazione GitHub/GitLab via REST (opt-in)

| Voce | Contenuto |
| --- | --- |
| Problema risolto | Il SUPERVISORE chiede di gestire issue e PR/MR di GitHub e GitLab da LIMET, solo su richiesta (§4.1). Oggi il testo della issue si copia a mano in CHANGE_PROPOSAL e l'esito del ciclo si riporta a mano sulla issue [DEDOTTO] |
| Comportamento | Otto operazioni, VCS-01…VCS-08 (§4.6), su github.com, GitHub Enterprise Server, gitlab.com e GitLab self-managed (B2). Per progetto è spenta di default e, una volta accesa, parte in sola lettura. Ogni scrittura segue il percorso anteprima → OK esplicito → esecuzione (§4.5). LIMET non fa push, merge né chiusure (OOS-13). Il token non entra mai nel contesto del modello (RF-20) |
| Input | Configurazione CFG-05; numero di issue o PR/MR; documenti del ciclo (BUG_REPORT, PR_DESCRIPTION, TASK_LIST, ARCHIVE_ENTRY) |
| Output | Solo i campi utili dei dati letti (titolo, testo, etichette, stato, URL). Collegamenti salvati in `limet/changes/<data-slug>/vcs.json` [DEDOTTO]. Le risorse remote si creano solo dopo l'OK |
| Comando | Script `scripts/vcs.py`, richiamato dalle skill `limet-new`, `limet-bug`, `limet-pr`, `limet-task` e `limet-archive` e dal "Test connessione" di CFG-05 [DEDOTTO: sottocomandi in §4.6, nomi finali in ANALISI-TECNICA] |
| Dimensione stimata | 400-600 righe tra `lib/limet2/vcs.py` e `scripts/vcs.py` [DEDOTTO] |
| Dipendenze | Nessuna nuova: `urllib.request`, `ssl` e `json` della libreria standard. Serve un token dell'utente (§4.5) |
| RF / UC | UC-19; RF-38, RF-20; CFG-05; OOS-13; B1, B2, B3; Q-23 |
| Perché non è fuffa | Copre solo i passaggi che toccano documenti LIMET: non è un client VCS generico. Da spenta non fa nessuna chiamata di rete (RF-38). La scelta tra REST, MCP e CLI è motivata in §4.3 |

#### FEV-05 — Nuova dashboard

| Voce | Contenuto |
| --- | --- |
| Problema risolto | In LIMET2 parte della configurazione si fa a mano nei file. La dashboard ha difetti noti: CORS aperto (OPT-07, RF-42), salvataggi che alterano i segreti (OPT-41, RF-20), operazioni lunghe sincrone (OPT-43, RF-41). Inoltre `dashboard/run.py` installa le dipendenze nell'interprete di sistema (`dashboard/run.py:96-100`) e avvia qualunque container che si chiami `qdrant` (`dashboard/run.py:112-117`). Il SUPERVISORE chiede di pilotare tutto senza aprire file di configurazione, con documentazione HTML (C7, C8) |
| Comportamento | Web app locale su `127.0.0.1` (DP-01). L'esperienza è simile a un'app desktop (sidebar, selettore del progetto, riquadro di stato: DP-04), ma non è un'app desktop (C7, OOS-11). Funzioni: Impostazioni CFG-01…CFG-08 con validazione, test, anteprima delle differenze, backup e scrittura atomica (UI-16, RF-40); job in background (UI-15, RF-41); Diagnostica (FEV-01) e stato del ciclo (FEV-02); guide HTML IT/EN raggiungibili da ogni "?" (UI-17, DOC-01…DOC-07, RF-43). Prepara i comandi da copiare: non esegue skill e non contiene chat (DP-03, C3) |
| Input | Browser con token di sessione (UI-18) |
| Output | `config.yaml`, `secrets.yaml` e `projects.json` in `LIMET2_HOME` (RF-36); job in `LIMET2_HOME/jobs/`. Nessuna scrittura in `~/.copilot` né nei documenti di ciclo (DP-06) |
| Comando | `/limet2-copilot:limet-dashboard` [DEDOTTO: nome da confermare in ANALISI-TECNICA, UC-15], oppure il comando da terminale documentato (RF-39) |
| Dimensione stimata | Non stimata qui: è la FEV più grande e dipende dal design di ANALISI-TECNICA [DEDOTTO]. Riferimento visivo: `docs-limet/analisi/mockup/dashboard.html` (C6) |
| Dipendenze | Lo stack backend di LIMET2 (`uvicorn`, `fastapi`: `dashboard/run.py:88`) installato nel venv del plugin (RF-48). Frontend distribuito già compilato (A8). Nessuna risorsa esterna a runtime (DP-07) |
| RF / UC | UC-15, UC-16; RF-39…RF-43, RF-20; UI-01…UI-20; DP-01…DP-07; CFG-01…CFG-08; DOC-01…DOC-07; A8; C1…C8 |
| Perché non è fuffa | È l'unico punto in cui si configura tutto (RF-40). Un test automatico confronta i parametri letti dal codice con i campi CFG. Corregge difetti già noti. Lascia fuori tutto ciò che duplicherebbe Copilot CLI (SCA-03, SCA-04, SCA-05) |

#### Riepilogo

| FEV | Nome | Comando | Rete verso servizi esterni | Default | Dimensione [DEDOTTO] | RF | UC | Decisione |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| FEV-01 | Diagnostica | `/limet2-copilot:limet-doctor` | Solo il Test connessione VCS, e solo se `vcs.enabled: true` | Sempre disponibile, sola lettura | ~200 righe | RF-37 | UC-14 | D1 |
| FEV-02 | Stato del ciclo | `/limet2-copilot:limet-status` | No | Sempre disponibile, sola lettura | ~80 righe | RF-44, RF-12 | UC-17 | D1 |
| FEV-03 | Descrizione PR offline | `/limet2-copilot:limet-pr` | No | Sempre disponibile | ~100 righe | RF-45 | UC-18 | D1 |
| FEV-04 | Integrazione GitHub/GitLab REST | `scripts/vcs.py` dalle skill | Sì | Spenta per progetto; da accesa, sola lettura | 400-600 righe | RF-38 | UC-19 | D1, B1, B2, B3 |
| FEV-05 | Nuova dashboard | `/limet2-copilot:limet-dashboard` [DEDOTTO] | No, salvo il Test connessione di CFG-05 su richiesta | Avvio su richiesta, solo `127.0.0.1` | Non stimata | RF-39…RF-43 | UC-15, UC-16 | D1, C1…C8 |
| FEV-06 | Migrazione della configurazione da LIMET2 | — | — | — | — | — (OOS-10) | — | **Esclusa** (D2, Q-15) |

Dipendenze tra FEV:
- FEV-05 mostra FEV-01 (UI-05, UI-14) e FEV-02 (UI-04, UI-12).
- FEV-04 usa FEV-03 per VCS-05 e VCS-06.
- FEV-01 include il Test connessione di FEV-04 quando l'integrazione è abilitata.
- Ordine di realizzazione suggerito [DEDOTTO]: FEV-02, FEV-01, FEV-03, FEV-04, FEV-05. La dashboard riusa la logica delle altre.

**FEV-06 esclusa.** La migrazione automatica di `config/config.local.yaml` e `mcp/projects.json` da LIMET2 non si fa, per decisione del SUPERVISORE (D2, Q-15 = NO). Installazione e configurazione partono da zero (OOS-10, OOS-14). Restano compatibili i documenti di ciclo (RF-04). Scheda di scarto: SCA-10 (§5).

## 2. Ottimizzazioni degli script (OPT-01…OPT-49)

Il SUPERVISORE ha chiesto di ottimizzare tutti gli script di LIMET2 "in ottica di efficienza, efficacia, velocità, sicurezza e accuratezza nei task eseguiti". Questa sezione elenca le 49 proposte. Le correzioni entrano nel porting secondo RF-46 (`ANALISI-FUNZIONALE.md` §6): tutte le ALTA nella prima release, le MEDIA e le BASSE risolte oppure motivate.

### 2.1 Metodo e legenda

- **Metodo**: revisione in sola lettura di tutti gli script di LIMET2 (hook, server MCP, script CEREBRO, configurazione, dashboard backend e frontend, `scripts/run-tests.sh`, test). Ogni riga citata è stata riletta sul file. Le citazioni sono `percorso:riga` relative a `C:\Progetti\VSC\LIMET2\`. Le inferenze sono marcate [DEDOTTO]. Le misure su CEREBRO sono nella §3.
- **Asse**: EFFICIENZA (risorse e processi), EFFICACIA (lo script fa ciò che deve), VELOCITA' (tempo di esecuzione), SICUREZZA, ACCURATEZZA (qualità del risultato, in particolare del RAG).
- **Priorità**: ALTA = difetto che rompe una funzione o espone dati, da risolvere nella prima release; MEDIA = difetto con impatto visibile ma aggirabile; BASSA = pulizia o miglioramento minore.
- **Esito verifica**: CONFERMATO = difetto già emerso nella prima lettura dei sorgenti e confermato riga per riga (con eventuale sfumatura); NUOVO = emerso durante la revisione.
- **Aggiornamento**: effetto delle misure della §3 o di verifiche successive sulla documentazione Copilot.
- **Conteggi**: 49 proposte; ALTA 15, MEDIA 23, BASSA 11 (OPT-38 conteggiata come ALTA dopo la §3).

### 2.2 Tabella delle ottimizzazioni

| ID | Script | Righe | Asse | Problema | Proposta per LIMET2-Copilot | Priorità | Esito verifica | Aggiornamento |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| OPT-01 | hooks/changelog.sh | hooks/changelog.sh:57-65; skills/limet-new/SKILL.md:178; hooks/precompact.sh:46 | EFFICACIA | Il hook cerca `## Registro modifiche` ed esce se manca (64-65). Il template attuale usa `## Change log — one row per touched file`, quindi sui cicli nuovi non scrive mai. Funziona solo sul vecchio template (limet/changes/2026-11-24-project-analysis/TASK_LIST.md:35). Lo stesso heading in precompact.sh:46 fa sì che i "Touched files" non vengano mai riportati. | Costante condivisa nel modulo Python comune che accetti sia `## Change log` sia `## Registro modifiche`, usata da changelog e precompact. | ALTA | CONFERMATO | — |
| OPT-02 | mcp/cerebro/limet_rag.py | mcp/cerebro/limet_rag.py:17; :7 | EFFICACIA | Importa `limet_mcp`, che non esiste: ImportError. Il file non è referenziato in hooks/hooks.json, quindi è codice morto. La docstring (7) dice che Copilot non ha un equivalente di UserPromptSubmit: è falso, perché userPromptSubmitted supporta `additionalContext`. | Eliminarlo. Se serve RAG per prompt, implementarlo nel hook Python userPromptSubmitted riusando `search()` di server.py. | BASSA | CONFERMATO | — |
| OPT-03 | mcp/cerebro/server.py | mcp/cerebro/server.py:128-132; mcp/cerebro/register_project.py:200-204 | EFFICACIA | `cerebro_register` lancia `register_project.py <project> [path]` senza il subcomando `add` e senza `--docs` (obbligatorio). Argparse fallisce sempre. | Costruire `[..., "add", project, "--docs", path, "--root", ...]` oppure chiamare `cmd_add` in-process. Rendere `path` obbligatorio nello schema (176). | ALTA | CONFERMATO | — |
| OPT-04 | mcp/cerebro/ingest_docs.py | mcp/cerebro/ingest_docs.py:146-165; :410-419 | EFFICACIA | `prune_root` non viene mai chiamata. Argparse non ha `--prune-root`, anche se la docstring (150) lo cita. | Eliminarla, oppure esporre `--prune-root PATH` in main. | BASSA | CONFERMATO | — |
| OPT-05 | dashboard/backend/server.py | dashboard/backend/server.py:326-332; mcp/cerebro/project_config.py:58-64 | EFFICACIA | Con progetto vuoto l'ingest parte senza `--project`. `resolve_project` fa SystemExit, quindi errore invece del "tutti" promesso dall'UI (i18n.ts:56, 136). Il campo path viene ignorato quando il progetto è valorizzato (327-330). | Con progetto vuoto, ciclare su `_registry().keys()` e lanciare l'ingest per ognuno. Togliere il campo path da ReindexPage. | MEDIA | CONFERMATO | — |
| OPT-06 | dashboard/backend/server.py | dashboard/backend/server.py:235-236 (costanti 103-107); dashboard/run.py:109, 119, 128 | EFFICACIA | `/api/status` interroga sempre gli URL di `_DEFAULT_PROJECT` e ignora config.yaml e config.local.yaml. run.py ha localhost fisso. Con Qdrant o Ollama remoti lo stato mostrato è falso. | Usare `config.loader.shared_qdrant_ollama()` sia in status sia in run.py. | MEDIA | CONFERMATO | — |
| OPT-07 | dashboard/backend/server.py | dashboard/backend/server.py:21-26; :469-485; :403-466; :147-169 | SICUREZZA | CORS `*` (docstring 5) e nessun controllo dell'header Host. Qualunque sito visitato può leggere `/api/browse` (listing del filesystem), lanciare `/api/init` (subprocess su path arbitrari) e riscrivere la config. [DEDOTTO] Catena possibile: POST `/api/config` con `db.host` dell'attaccante, poi `/api/config/test`, e psycopg2 invia la password salvata al server falso. Il CORS non serve: in dev c'è il proxy (vite.config.ts:8-10), in produzione è same-origin (488 e seguenti). | Rimuovere CORSMiddleware, o limitarlo a `http://localhost:5173`. Aggiungere `TrustedHostMiddleware(["127.0.0.1","localhost"])`. Opzionale: token casuale stampato da run.py. | ALTA | CONFERMATO (aggravato) | — |
| OPT-08 | dashboard/backend/server.py, mcp/cerebro/project_config.py | dashboard/backend/server.py:28-33, 68-76; mcp/cerebro/project_config.py:15-18; mcp/cerebro/ingest_docs.py:59 | EFFICACIA | config.local.yaml (segreti), projects.json, manifest della cache e assets stanno dentro `CLAUDE_PLUGIN_ROOT`. [DEDOTTO] Quella directory viene sostituita a ogni aggiornamento del plugin, quindi segreti e registry si perdono. In Copilot l'installazione è in un'altra posizione. | Un'unica funzione `data_dir()`: `CLAUDE_PLUGIN_DATA` (esposto anche da Copilot), altrimenti `~/.limet`. Usarla in backend, loader, db server, project_config e ingest. | ALTA | CONFERMATO | — |
| OPT-09 | mcp/cerebro/server.py, mcp/cerebro/query_qdrant.py | mcp/cerebro/server.py:51-53; mcp/cerebro/query_qdrant.py:34-41; mcp/cerebro/ingest_docs.py:210-221 | ACCURATEZZA | Le query usano l'endpoint legacy `/api/embeddings` (campo `prompt`), l'ingest usa `/api/embed` (campo `input`). [DEDOTTO] Con distanza COSINE (ingest:106) la diversa normalizzazione non cambia il ranking, ma l'endpoint è deprecato e i due percorsi possono divergere. Mancano i prefissi `search_query:` e `search_document:` previsti da nomic-embed-text [DEDOTTO]. | Un'unica funzione `embed(texts)` su `/api/embed`, condivisa da server, CLI e ingest. Valutare i prefissi (richiede re-index con `--force`). | MEDIA | CONFERMATO (con sfumatura) | Realizzata da OPT-51 e OPT-56 (§3.6) |
| OPT-10 | hooks/guardrail.sh | hooks/guardrail.sh:23; :29; :35 | SICUREZZA | **Bypass verificati sulle regex:** `gh pr merge`, `git -C x push`, `git -c k=v commit`, `git --no-pager commit`, `"git" push`, `python3 -m unittest`, `npx jest`/`vitest`, `dotnet test`, `gradle build`, `rm --recursive`, `rm -v -rf`, `git checkout .`, `git restore .`, `git stash clear`. Anche `bash scripts/run-tests.sh`, che lancia pytest di default (run-tests.sh:13-16). **Falsi positivi:** `migrate`, `deploy` e `pytest` matchano ovunque (`cat deploy.yaml`, `pip show pytest`). **Non sono bypass:** doppio spazio, prefisso env, separatori. | In Python: dividere il comando sui separatori, tokenizzare ogni segmento con `shlex.split`, saltare le assegnazioni env e le opzioni globali di git, poi confrontare eseguibile e sottocomando. Aggiungere `gh pr merge`, `run-tests.sh`, `npx`, `dotnet` e gli equivalenti PowerShell (`Remove-Item -Recurse`). | ALTA | CONFERMATO (esteso; in parte CONFUTATO: doppio spazio, env e concatenazione non sono bypass) | — |
| OPT-11 | hooks/*.sh, .mcp.json | hooks/intent.sh:10; hooks/guardrail.sh:11-20; hooks/changelog.sh:10; hooks/precompact.sh:10; hooks/reminder.sh:9; hooks/resume.sh:10; .mcp.json:4-5, 12-13 | SICUREZZA | Gli hook usano `python`, i server MCP usano `py`, che esiste solo su Windows: su Linux e macOS gli MCP non partono. Guardrail fail-open: se `python` manca o è lo stub di Windows Store, `cmd` è vuoto e lo script esce 0 (20), senza bloccare niente. Gli argomenti MCP sono path relativi, senza `${CLAUDE_PLUGIN_ROOT}`. | Nel file hook di Copilot, interprete risolto per OS nelle chiavi `bash` e `powershell`. Path MCP con `${CLAUDE_PLUGIN_ROOT}`. Nel guardrail, un errore di parsing deve produrre un deny esplicito. | ALTA | CONFERMATO | — |
| OPT-12 | mcp/db/server.py | mcp/db/server.py:85-110; :26-30; :74-82 | SICUREZZA | **Il read-only dipende solo da controlli testuali:**<br>- Il controllo su `;` (89) blocca già le istruzioni multiple.<br>- `startswith("select")` (91) rende `_DDL_DML_RE` (26-30, 93) codice morto.<br>**Cosa passa:** `SELECT ... INTO t`, `FOR UPDATE` e funzioni con effetti collaterali (`nextval`, `set_config`, `pg_terminate_backend`, `dblink_exec`, `lo_export`, `pg_sleep`).<br>**Protezioni assenti:**<br>- Nessuna transazione read-only e nessun `statement_timeout`.<br>- Il rollback implicito alla chiusura copre solo gli effetti transazionali.<br>- `fetchmany(101)` non limita la memoria, perché il cursore client-side scarica tutto.<br>**Query lecite rifiutate:** `WITH ...`, un commento iniziale, un `;` dentro una stringa. | `connect(..., options="-c default_transaction_read_only=on -c statement_timeout=15000")` più `set_session(readonly=True)`. Eseguire `SELECT * FROM (<sql>) q LIMIT 101`: limita la memoria e rende invalido `SELECT INTO`. Ammettere `WITH`. Consigliare un ruolo DB con soli GRANT SELECT. | ALTA | CONFERMATO (con sfumatura: multi-statement già bloccato) | — |
| OPT-13 | scripts/run-tests.sh | scripts/run-tests.sh:57; :19 | EFFICACIA | Esce sempre 0, anche con test falliti: il codice di uscita catturato a 31 va perso. Il ciclo attivo si sceglie per mtime della directory (`ls -dt`), mentre gli hook usano l'mtime di TASK_LIST.md, quindi possono indicare cicli diversi. | `exit "$RC"`. Nel port, usare la stessa funzione `active_task_list()` degli hook. | MEDIA | CONFERMATO | — |
| OPT-14 | hooks/changelog.sh | hooks/changelog.sh:39-40; limet/changes/2026-11-24-project-analysis/TASK_LIST.md:47-56 | ACCURATEZZA | Su Windows `os.path.relpath` restituisce separatori `\`. `startswith("limet/changes")` e la regex con `/` non scattano mai, quindi le esclusioni non funzionano. Prova: il ciclo ha registrato i propri file `limet\changes\...\TASK_LIST.md` (47-49). | `rel = Path(fp).resolve().relative_to(cwd).as_posix()` prima di filtrare e scrivere. | ALTA | NUOVO | — |
| OPT-15 | hooks/changelog.sh | hooks/changelog.sh:49; :45-71; :39 | ACCURATEZZA | Il coalesce è una ricerca di sottostringa sull'intero file. Crea duplicati con separatori diversi (TASK_LIST.md:41 `config/loader.py` contro :52 `config\loader.py`) e salta a torto (`README.md` se esiste già `docs-limet/analisi/README.md`). Read-modify-write senza lock: [DEDOTTO] con Edit paralleli si perdono righe. `relpath` tra drive diversi solleva ValueError e il hook fallisce in silenzio. | Estrarre i path già registrati dalle celle della sezione e confrontare per uguaglianza in forma posix. Scrittura atomica (file temporaneo più `os.replace`). | MEDIA | NUOVO | — |
| OPT-16 | hooks/intent.sh, changelog.sh, precompact.sh, resume.sh, reminder.sh | hooks/intent.sh:10, 14; hooks/changelog.sh:10, 14; hooks/precompact.sh:10, 14; hooks/resume.sh:10, 14; hooks/reminder.sh:9 | EFFICACIA | Il JSON passa come argomento della riga di comando (`python - "$input"`). Il payload di Write contiene il file intero: [DEDOTTO] oltre circa 128 KiB per argomento (Linux) o 32K caratteri (Windows) l'avvio fallisce e il hook salta in silenzio. guardrail.sh legge già da stdin (11-18). | Nel port Python leggere con `json.load(sys.stdin)`. | MEDIA | NUOVO | — |
| OPT-17 | hooks/reminder.sh | hooks/reminder.sh:9-12; :27-44; :37 | EFFICACIA | Su Stop emette `hookSpecificOutput.additionalContext`. Secondo la documentazione di Claude Code questo fa **continuare** il turno ("Claude keeps working"). Lo script ignora l'input (non legge `stop_hook_active`, usa `os.getcwd()` a 12). Con task pending, che è lo stato normale di un ciclo, ogni fine turno forza una continuazione [DEDOTTO: rischio di loop o di avvio autonomo del task successivo]. Il messaggio (37) invita a lanciare `run-tests.sh`, che il guardrail non blocca. In Copilot `additionalContext` su Stop non è documentato. | Spostare il promemoria nel hook userPromptSubmitted. Se resta su Stop, uscire quando `stop_hook_active` è vero e non citare run-tests. | ALTA | NUOVO | — |
| OPT-18 | hooks/precompact.sh | hooks/precompact.sh:53-58; :46 | EFFICACIA | Secondo la documentazione di Claude Code, PreCompact accetta solo `decision` di primo livello e non `additionalContext`: [DEDOTTO] l'output viene ignorato. In più la sezione cercata (46) non c'è nel template (OPT-01). | Eliminarlo. Lo stato si reinietta da resume (SessionStart) in Claude, o da userPromptSubmitted in Copilot. | MEDIA | NUOVO | — |
| OPT-19 | hooks/hooks.json (porting) | hooks/hooks.json:3-70; :27; hooks/guardrail.sh:24-25; hooks/resume.sh:44-49 | EFFICACIA | **In Copilot:**<br>- Solo userPromptSubmitted e postToolUse iniettano `additionalContext`: resume, reminder e precompact perderebbero effetto.<br>- preToolUse nega con JSON su stdout `permissionDecision: deny` ed exit 0, mentre il guardrail usa exit 2 più stderr.<br>- Un preToolUse in timeout lascia passare il comando.<br>- Il matcher `Bash` (27) non copre lo strumento PowerShell. | **Hook Copilot:**<br>- `userPromptSubmitted`: intent, resume e reminder unificati.<br>- `preToolUse`: matcher che copra bash e powershell, con deny in JSON.<br>- `postToolUse`: changelog.<br>`timeoutSec` breve e nessun I/O lento nel guardrail. | ALTA | NUOVO | Corretta: vedi §2.4 |
| OPT-20 | hooks/intent.sh | hooks/intent.sh:27; :29-34; docs/HOOKS.md:80 | ACCURATEZZA | La regex "feature" non ha `\b` e viene valutata per prima. "c'è un bug nella feature X" suggerisce /limet-new invece di /limet-bug. Riconosce solo l'italiano, mentre docs/HOOKS.md:80 promette "add" e "doesn't work". Suggerisce /limet-new anche con un ciclo in corso. | Valutare il bug prima della feature, aggiungere `\b` e sinonimi inglesi (add, implement, fix, broken). Niente suggerimento feature se c'è un TASK_LIST attivo con task pending. | MEDIA | NUOVO | — |
| OPT-21 | hooks (overhead) | hooks/hooks.json:27, 39; hooks/guardrail.sh:11-35 | VELOCITA' | Ogni chiamata Bash avvia bash, python e fino a 3 `grep` con pipe. Ogni prompt e ogni Edit/Write avviano bash e python, e changelog rilegge e riscrive TASK_LIST. [DEDOTTO] Su Git Bash per Windows ogni avvio costa decine o centinaia di ms. | Un solo script Python per evento, regex precompilate, nessun sottoprocesso. Uscita anticipata, prima del glob, per i file fuori scope. | MEDIA | NUOVO | — |
| OPT-22 | mcp/cerebro/ingest_docs.py | mcp/cerebro/ingest_docs.py:288-310; :137-143 | ACCURATEZZA | Il re-ingest di un file modificato fa solo upsert degli id `path::i`. Se il file si accorcia, i chunk con indice più alto restano in Qdrant e il testo obsoleto compare nelle ricerche. `_delete_points_for_source` si usa solo con `--prune` (139). | Prima dell'upsert, `_delete_points_for_source(collection, source_value)`. | ALTA | NUOVO | Prerequisito di OPT-53 e OPT-54 (§3.6) |
| OPT-23 | mcp/cerebro/ingest_docs.py | mcp/cerebro/ingest_docs.py:369-370; :327; :152; dashboard/backend/server.py:335-336 | ACCURATEZZA | `--prune` confronta le chiavi con `startswith(scan_root)` senza separatore, quindi `docs` matcha `docs-old`. Se il path registrato è un singolo file, `scan_root` è la cartella padre (327). Il prune cancella allora i chunk di tutti gli altri path registrati sotto quella cartella. Si attiva dalla modalità "clean" della dashboard. | Raccogliere le chiavi correnti di **tutti** i path e potare una sola volta a fine run (`manifest - current_keys`), con `Path.is_relative_to`. | ALTA | NUOVO | — |
| OPT-24 | mcp/cerebro/ingest_docs.py | mcp/cerebro/ingest_docs.py:329-330; :255; :259; dashboard/backend/server.py:415-418 | EFFICIENZA | `rglob("*")` non esclude niente: indicizza `.md` e `.html` in `node_modules`, `.git`, `.venv`, `dist`, `graphify-out`. Il filtro `.obsidian/` (255) usa `/` e su Windows non funziona. Se manca `docs/`, `/api/init` usa tutta la root come docs (418). | Insieme di directory escluse, verificato su `relative_path.parts` come già fatto per `_templates` (259). Includere `.obsidian`. | ALTA | NUOVO | — |
| OPT-25 | mcp/cerebro/ingest_docs.py | mcp/cerebro/ingest_docs.py:284; :213-227 | VELOCITA' | Tutti i chunk di un file vanno in una sola richiesta, con timeout di 120 s. Con PDF grandi si rischia il timeout: 3 tentativi da capo e il file intero va perso. | Batch fissi da 32-64 testi per richiesta. | MEDIA | NUOVO | Sostituita da OPT-52 (§3.6, BUG-39) |
| OPT-26 | mcp/cerebro/ingest_docs.py, doc_to_markdown.py | mcp/cerebro/ingest_docs.py:184-191; :199-205; :177; mcp/cerebro/doc_to_markdown.py:90 | ACCURATEZZA | **Overlap:** il ciclo esce prima di aggiungere il paragrafo che raggiunge 20 parole (187-189); se l'ultimo paragrafo ne ha almeno 20, l'overlap è vuoto.<br>**Taglio forzato:** a 150 parole, senza overlap, perde gli a capo di markdown e tabelle.<br>**PDF:** [DEDOTTO] PDFium usa `\r\n`, quindi `\n\n+` (177) non separa i paragrafi interni alla pagina e i PDF finiscono quasi sempre nel taglio forzato. | Normalizzare `\r\n` in `\n`. Overlap pari alla coda (anche parziale) di circa 20 parole. Taglio per righe con finestra sovrapposta. | MEDIA | NUOVO | — |
| OPT-27 | mcp/cerebro/ingest_docs.py | mcp/cerebro/ingest_docs.py:51; :106; :117-134; :345-350 | ACCURATEZZA | `EMBEDDING_DIM` è fisso a 768, quindi cambiando modello l'upsert fallisce. Il manifest salta i file solo in base a mtime e dimensione e non registra modello né chunking: cambiarli non re-indicizza nulla. | Ricavare la dimensione dal primo embedding. Salvare modello e parametri di chunking nel manifest e invalidarlo se cambiano. | MEDIA | NUOVO | Necessaria per OPT-54 (§3.6) |
| OPT-28 | mcp/cerebro/ingest_docs.py | mcp/cerebro/ingest_docs.py:230-232; :294; :244; :247 | ACCURATEZZA | L'id del chunk è l'md5 del path **assoluto** e `source` usa il separatore nativo. Lo stesso documento indicizzato da un altro clone o OS crea duplicati, e `docs\a.md` diverso da `docs/a.md` rompe i filtri `--source` e il prune per source. | Id calcolato da `source` in forma posix più indice. `source` sempre in `as_posix()`. | MEDIA | NUOVO | Necessaria per OPT-54 (§3.6) |
| OPT-29 | mcp/cerebro/ingest_docs.py | mcp/cerebro/ingest_docs.py:78; :276-278 | ACCURATEZZA | `.md` e `.txt` letti in UTF-8 stretto. Con BOM il titolo non viene riconosciuto; i file cp1252 danno UnicodeDecodeError e vengono saltati. | `encoding="utf-8-sig", errors="replace"`. | BASSA | NUOVO | — |
| OPT-30 | mcp/cerebro/ingest_docs.py | mcp/cerebro/ingest_docs.py:384-406; :426; :53; :303-305 | EFFICIENZA | A ogni ingest avvia il server immagini (detached), anche senza PDF o EPUB. L'URL `http://localhost:8777` resta scritto nel payload: se cambiano porta o host, gli URL si rompono. | Avviarlo solo se ci sono PDF o EPUB. Nel payload solo il path relativo, con URL composto in lettura. | BASSA | NUOVO | — |
| OPT-31 | mcp/cerebro/doc_to_markdown.py | mcp/cerebro/doc_to_markdown.py:36-42; :76-107 | ACCURATEZZA | `ThreadPoolExecutor` su un unico `PdfDocument`: [DEDOTTO] PDFium non è thread-safe. `_counter` globale senza lock produce nomi immagine non deterministici o in collisione, contro la docstring (4). Le pagine non vengono chiuse. | Ciclo sequenziale: il collo di bottiglia è l'embedding. Nome immagine dall'indice di pagina. | MEDIA | NUOVO | — |
| OPT-32 | mcp/cerebro/doc_to_markdown.py | mcp/cerebro/doc_to_markdown.py:10-12; :59-68; :95; :141-144 | EFFICACIA | La docstring parla di pdfplumber con immagini interlacciate, ma il codice estrae solo testo. Renderizza la pagina solo se ha meno di 3 parole (95), quindi i diagrammi sulle pagine con testo vanno persi. `_render_region` è codice morto. I capitoli EPUB non UTF-8 vengono saltati in silenzio. | Allineare la docstring, rimuovere `_render_region`, decodificare gli EPUB con `errors="replace"` più un avviso. | BASSA | NUOVO | — |
| OPT-33 | mcp/cerebro/register_project.py | mcp/cerebro/register_project.py:186-194; :29-30; :84-98 | EFFICACIA | Con `--graphify` il blocco cerebro+graphify viene sostituito solo tra i marker CEREBRO. Il vecchio blocco GRAPHIFY, che sta dopo `CEREBRO:END`, resta: a ogni rerun il blocco si duplica. Le costanti GRAPHIFY_* non sono usate per l'upsert. | Due `upsert_block` separati, ognuno con i propri marker. | MEDIA | NUOVO | — |
| OPT-34 | mcp/cerebro/register_project.py | mcp/cerebro/register_project.py:115-120; :25; :36-37; :43; :73 | ACCURATEZZA | I path `--docs` si salvano così come arrivano: relativi al cwd e deduplicati per stringa esatta (`C:\x\docs` diverso da `C:\x\docs\`). Il blocco istruzioni scrive nel progetto utente il path assoluto di `query_qdrant.py` nella cache del plugin, con localhost e nomic fissi [DEDOTTO: path rotto dopo un aggiornamento]. | `str(Path(d).resolve())` prima del merge. Nel blocco citare il tool MCP `cerebro_search` invece del path dello script. | MEDIA | NUOVO | — |
| OPT-35 | mcp/cerebro/query_qdrant.py | mcp/cerebro/query_qdrant.py:29-31 | EFFICACIA | URL e modello letti solo dalle variabili d'ambiente, mentre server.py (33-36) e ingest (38-50) leggono la config. Con una config non di default la CLI interroga l'istanza sbagliata. | Usare `shared_qdrant_ollama()`. | BASSA | NUOVO | — |
| OPT-36 | mcp/cerebro/server.py | mcp/cerebro/server.py:56-66; :148 | EFFICACIA | Senza `project` usa il nome della cartella del cwd del processo MCP. Per i server di plugin il cwd è la root del plugin ([DEDOTTO] dalla documentazione di Claude Code), quindi la collection è sbagliata o inesistente. | Usare `CLAUDE_PROJECT_DIR` o `COPILOT_PROJECT_DIR` se presenti, altrimenti rendere `project` obbligatorio. L'hook intent già inietta lo slug. | MEDIA | NUOVO | — |
| OPT-37 | mcp/cerebro/server.py | mcp/cerebro/server.py:86-93; :116-125; :237-254; :5, 31 | VELOCITA' | `cerebro_ingest` blocca il loop stdio, che è single-thread, fino a 600 s. Gli errori di collection hanno score 0, finiscono in coda e vengono tagliati da `[:limit]`, quindi restano invisibili. La docstring "Stdlib-only" è falsa: importa config.loader, che usa PyYAML (config/loader.py:4). | Restituire gli errori separati dai risultati. Lasciare l'ingest alla dashboard o all'utente, coerente con la regola "re-index solo dall'utente". | BASSA | NUOVO | Confermata dalle misure (§3.6) |
| OPT-38 | config/loader.py e client | config/loader.py:11-12; mcp/cerebro/server.py:34-35; mcp/cerebro/ingest_docs.py:48-49; mcp/cerebro/query_qdrant.py:29-30 | VELOCITA' | Default `localhost`: su Windows risolve prima a `::1` e, se il servizio ascolta solo IPv4, ogni connessione aspetta circa 2 s. Il problema è riconosciuto e aggirato solo in dashboard/backend/server.py:219-221. [DEDOTTO] Ogni ricerca paga il ritardo per ogni chiamata. | Default `127.0.0.1`. | ALTA (era MEDIA) | NUOVO | Priorità MEDIA → ALTA; realizzata da OPT-50 (§3.6) |
| OPT-39 | config/loader.py | config/loader.py:46-52; :27-34 | ACCURATEZZA | `shared_qdrant_ollama` usa Qdrant e Ollama del **primo** progetto per tutti. `_load_yaml` ingoia gli errori di parsing, quindi una config malformata diventa silenziosamente il default. | Sezione infrastruttura top-level. Errore YAML scritto su stderr. | BASSA | NUOVO | — |
| OPT-40 | mcp/cerebro/project_config.py | mcp/cerebro/project_config.py:67-78; :81-85; :47, 96, 103 | ACCURATEZZA | **Lettura con scrittura:** `load_registry` scrive `{}` su file vuoto.<br>**JSON corrotto:** `json.loads` non è protetto, quindi un registry corrotto fa crashare hook, server e dashboard.<br>**Salvataggio:** non atomico.<br>**Letture ripetute:** il registry viene riletto a ogni chiamata. | Scrittura atomica, nessuna scrittura in lettura, errore chiaro su JSON invalido. | BASSA | NUOVO | — |
| OPT-41 | dashboard Setup | dashboard/backend/server.py:78-87; :139-153; :116-124; dashboard/frontend/src/pages/SetupPage.tsx:38-41; :54 | ACCURATEZZA | GET `/api/config` maschera la password con `****`. SetupPage la carica e al salvataggio invia l'intera config, così la password reale viene sostituita da `****` anche se l'utente ha cambiato solo un URL. | In `_save_project_config` scartare `password` uguale a `****` o vuota. | ALTA | NUOVO | — |
| OPT-42 | dashboard/backend/server.py | dashboard/backend/server.py:68-76; :48-59 | ACCURATEZZA | Se config.local.yaml è malformato, `_load_yaml` restituisce `{}` e il salvataggio riscrive il file con la sola sezione nuova. Config e segreti degli altri progetti si perdono in silenzio. | Distinguere file assente da errore di parsing: in caso di errore, nessuna scrittura. Scrittura atomica. | MEDIA | NUOVO | — |
| OPT-43 | dashboard/backend/server.py | dashboard/backend/server.py:420-458 | VELOCITA' | `/api/init` è sincrona: 120 + 600 + 600 + 600 s, cioè fino a circa 32 minuti in una sola richiesta. `_run` (420-422) non gestisce `TimeoutExpired`: si ottiene un 500 e il log va perso. | Catturare `TimeoutExpired` in `_run`. Opzionale: job in background con polling del log. | BASSA | NUOVO | — |
| OPT-44 | dashboard/run.py | dashboard/run.py:52-73; :145-147 | SICUREZZA | Se la porta 8787 è occupata, termina con la forza qualunque processo in ascolto, senza verificare che sia la dashboard. | Kill solo se `/api/info` (backend:127-129) risponde `LIMET dashboard`. | MEDIA | NUOVO | — |
| OPT-45 | dashboard/run.py | dashboard/run.py:112-122; :114 | SICUREZZA | `docker run -p 6333:6333` espone Qdrant, senza API key, su tutte le interfacce e senza volume. Se `docker start` fallisce, aspetta comunque 30 s. | `-p 127.0.0.1:6333:6333 -v qdrant_storage:/qdrant/storage`. Controllare il returncode prima di aspettare. | MEDIA | NUOVO | — |
| OPT-46 | dashboard/run.py | dashboard/run.py:35-36 | EFFICACIA | `subprocess.run(["npm", ...])` senza shell: [DEDOTTO] su Windows npm è `npm.cmd` e non viene risolto, quindi FileNotFoundError. dashboard/frontend/dist non esiste in questo checkout, quindi la build verrebbe tentata. | `shutil.which("npm")`, con errore chiaro se non lo trova. | MEDIA | NUOVO | — |
| OPT-47 | dashboard/frontend/vite.config.ts | dashboard/frontend/vite.config.ts:8-10; dashboard/frontend/src/App.tsx:72-80 | EFFICACIA | In dev il proxy copre solo `/api`: i link `/docs/*` danno 404. | Aggiungere un proxy per `/docs` verso `127.0.0.1:8787`. | BASSA | NUOVO | — |
| OPT-48 | mcp/db/server.py | mcp/db/server.py:64-71; tests/test_db_server.py:42-45 | SICUREZZA | Un progetto sconosciuto o vuoto si connette al DB del **primo** progetto configurato: si interroga il DB sbagliato senza avviso. Il test lo fissa come comportamento atteso. | Errore esplicito. Fallback solo se esiste un unico progetto con DB. | MEDIA | NUOVO | — |
| OPT-49 | tests | tests/test_hooks.py:50; :92; tests/test_db_server.py:48-51; tests/test_config_loader.py:27-30; tests/test_project_config.py:25-29 | EFFICACIA | **Test hook non aggiornati:**<br>- Usano il vecchio heading (50).<br>- Nessun test su changelog o sui bypass del guardrail, per questo K1 non è emerso.<br>- La riga 92 si aspetta "collegato", ma intent.sh:47 stampa "linked project" (test vecchio, nascosto da uno skip).<br>**Test dipendenti dalla macchina:** quelli su DB, loader e project_config dipendono da file esclusi da git (.gitignore:2, 7). | Fixture con config e registry temporanei. Casi minimi: nuovo heading con path Windows, bypass di OPT-10, reindex con progetto vuoto, salvataggio con `****`, prune con file singolo. | MEDIA | NUOVO | — |

### 2.3 Sintesi per script

- **hooks/hooks.json:** matcher solo `Bash`; Stop, PreCompact e SessionStart non sono portabili in Copilot (OPT-19, OPT-21).
- **hooks/intent.sh:** payload via argv e regex di intento imprecise (OPT-16, OPT-20).
- **hooks/guardrail.sh:** molti bypass e falsi positivi, fail-open e overhead di processi (OPT-10, OPT-11, OPT-21).
- **hooks/changelog.sh:** heading sbagliato, path Windows, coalesce difettoso, argv (OPT-01, OPT-14, OPT-15, OPT-16).
- **hooks/precompact.sh:** output probabilmente ignorato e sezione inesistente (OPT-18, OPT-01).
- **hooks/reminder.sh:** forza la continuazione del turno su Stop (OPT-17).
- **hooks/resume.sh:** logica corretta; solo argv e porting di SessionStart (OPT-16, OPT-19).
- **.mcp.json:** `py` solo Windows e path relativi (OPT-11).
- **mcp/cerebro/server.py:** OPT-03, OPT-09, OPT-36, OPT-37, OPT-38.
- **mcp/cerebro/ingest_docs.py:** il più critico per l'accuratezza del RAG (OPT-04, OPT-22 → OPT-30).
- **mcp/cerebro/query_qdrant.py:** endpoint legacy e config ignorata (OPT-09, OPT-35).
- **mcp/cerebro/project_config.py:** stato dentro la directory del plugin e registry fragile (OPT-08, OPT-40).
- **mcp/cerebro/register_project.py:** blocco Graphify duplicato e path non normalizzati (OPT-33, OPT-34).
- **mcp/cerebro/doc_to_markdown.py:** thread non sicuri e codice morto (OPT-31, OPT-32, OPT-26).
- **mcp/cerebro/serve_images.py:** nessun problema rilevante (bind su 127.0.0.1; il directory listing degli assets è trascurabile).
- **mcp/cerebro/limet_rag.py:** codice morto e rotto (OPT-02).
- **mcp/db/server.py:** read-only solo testuale e fallback sul DB sbagliato (OPT-12, OPT-48).
- **config/loader.py:** default `localhost` e infrastruttura presa dal primo progetto (OPT-38, OPT-39).
- **dashboard/run.py:** OPT-06, OPT-44, OPT-45, OPT-46.
- **dashboard/backend/server.py:** OPT-05, OPT-06, OPT-07, OPT-08, OPT-41, OPT-42, OPT-43.
- **dashboard/frontend/src/api.ts:** nessun problema rilevante.
- **dashboard/frontend/src/components/PathInput.tsx:** nessun problema rilevante lato client; il rischio è nel `/api/browse` lato server (OPT-07).
- **Pagine:**
  - SetupPage: OPT-41.
  - ReindexPage: campo path inutile (OPT-05).
  - Status, Analyze, Projects e Init: nessun problema rilevante lato frontend.
- **dashboard/frontend/vite.config.ts:** manca il proxy `/docs` (OPT-47).
- **scripts/run-tests.sh:** exit sempre 0 e ciclo attivo incoerente (OPT-13).
- **tests/\*.py:** test non aggiornati, dipendenti dall'ambiente e con lacune di copertura (OPT-49).

### 2.4 Correzioni successive alla revisione

| OPT | Correzione | Fonte |
| --- | --- | --- |
| OPT-19 | La riga "Solo userPromptSubmitted e postToolUse iniettano `additionalContext`" è **inesatta**. Secondo il riferimento degli hook anche `sessionStart` usa `additionalContext` ("Only `additionalContext` is consumed for `sessionStart`"), quindi il contesto di ripresa (`resume`) si porta su `sessionStart`. Restano validi: preCompact senza output (GAP-02), deny del preToolUse in JSON con exit 0, matcher su `bash` e `powershell`, timeout fail-open. La documentazione integrata della CLI cita solo userPromptSubmitted e postToolUse: la differenza è registrata come GAP-16 in `ANALISI-TECNICA.md` §11.2 | [HR]; [CLI-DOC] `topic:hooks` |
| OPT-10 | Il candidato iniziale sui bypass del guardrail è **confutato in parte**: doppio spazio, prefisso di variabili d'ambiente e concatenazione con `;`, `&&` o pipe non sono bypass, perché le regex non sono ancorate. Restano gli altri bypass elencati in tabella | `hooks/guardrail.sh` (righe in tabella) |
| OPT-09, 22, 25, 27, 28, 37, 38 | Aggiornate dalle misure su CEREBRO | §3.6 |

### 2.5 Limiti della revisione

| Punto non verificato durante la revisione | Stato attuale |
| --- | --- |
| Ritardo di circa 2 s con `localhost` (IPv6 prima di IPv4) | **Misurato**: MIS-02 in §3.2 (Ollama 2.118 ms con `localhost` contro 103 ms con `127.0.0.1`) |
| Equivalenza tra `/api/embed` e `/api/embeddings` | **Misurata**: MIS-06 in §3.2 (coseno 1,0 tra i vettori) |
| Prefissi raccomandati per `nomic-embed-text` | **Verificati**: [NOMIC-HF]; effetto misurato in MIS-07 |
| Come Copilot CLI tratta l'output di sessionStart, agentStop e preCompact | **Verificato** su [HR]: vedi §2.4 e `ANALISI-TECNICA.md` §7 |
| Fallimento oltre il limite di lunghezza di argv; `npm.cmd` su Windows; race del changelog con hook paralleli | Non provati. Da coprire con i test di `ANALISI-TECNICA.md` §10 |
| Loop dell'hook Stop e output di PreCompact in Claude Code | Non rilevante per LIMET2-Copilot: gli hook si riprogettano sugli eventi Copilot |
| cwd effettiva dei server MCP di plugin; arrivo di `COPILOT_PROJECT_DIR` ai server MCP | Aperto: GAP-10 in `ANALISI-TECNICA.md` §11.2 |
| Thread-safety di PDFium (`pypdfium2`); `\r\n` nel testo estratto | Non provati [DEDOTTO]. Coperti da OPT-31 e dai test di conversione |
| Exploit reale di CORS e DNS rebinding sulla dashboard | Non tentato. La nuova dashboard elimina CORS e controlla `Host` e token (OPT-07, UI-18 di FUNZIONALE) |
| `config.local.yaml`, `mcp/projects.json`, `dashboard/frontend/dist` | Assenti nel checkout analizzato (sono ignorati da git) |
| `graphify-mcp` nel PATH | Non rilevante: Graphify è integrato nel venv del plugin (RF-47, BUG-34) |

## 3. CEREBRO: ottimizzazioni misurate (OPT-50…OPT-57)

Questa sezione risponde alla domanda del SUPERVISORE: "CEREBRO si può ottimizzare o velocizzare?". Le proposte si basano su misure fatte sulla macchina di sviluppo, non su stime. Integra la §2 (OPT-01…OPT-49) senza duplicarla: dove una OPT esistente è confermata o superata dalle misure, lo dice la §3.6.

Risposta breve:

- **Ricerca**: sì, circa 9 volte più veloce (da 2.195 ms a 236 ms). Quasi tutto il guadagno viene da un solo cambio, `127.0.0.1` al posto di `localhost`.
- **Indicizzazione**: su CPU il calcolo degli embedding non si accelera con batch o parallelismo. L'unica leva è **non ricalcolare** ciò che non è cambiato: dopo una modifica tipica si ricalcola il 3–6% dei chunk invece del 100%.
- **Robustezza**: due difetti fanno perdere in silenzio i file grandi (BUG-39 e BUG-40).

### 3.1 Metodo di misura

| Voce | Valore |
| --- | --- |
| Data | 2026-12-16 |
| Macchina | Portatile Intel i7-1185G7, 4 core e 8 thread, GPU integrata Iris Xe. Ollama gira solo su CPU: `/api/ps` restituisce `size_vram: 0` [OLL-PS] |
| Ollama | 0.40.16, modello `nomic-embed-text:latest` (389 MB, `context_length` 2048 da `/api/ps`) |
| Qdrant | 1.18.2 in Docker Desktop (ambiente AMB-02, [ENV-DEV]) |
| Python | 3.12.8 gestito da uv; script di misura con la sola libreria standard |
| Corpus per gli embedding | 328 chunk da circa 100 parole (passo 80), presi da 47 file `.md` di LIMET2 |
| Corpus per Qdrant | collection esistente `CRB_csi_cosmo` (5.529 punti, 189 source), **solo lettura** |
| Corpus per il riuso dei vettori | 13 file `.md` di LIMET2 e del vecchio LIMET con almeno 10 chunk (409 chunk in totale), spezzati con la funzione `chunk_text` di LIMET2 (`mcp/cerebro/ingest_docs.py:176-207`) |
| Scritture | Solo su collection temporanee `l2c_bench_tmp*`, cancellate in `finally`. Dopo le misure le 7 collection esistenti hanno lo stesso numero di punti (6 `CRB_*` = 9.780; `project_docs` = 2.424) e nessun indice aggiunto (verificato) |
| Statistica | Mediana di almeno 7 ripetizioni, salvo dove indicato. I valori assoluti dipendono dalla macchina; contano i rapporti e gli ordini di grandezza |
| Riproducibilità | Gli script di misura diventano `tests/bench/` di LIMET2-Copilot: si eseguono in AMB-02 e su richiesta, mai in CI (TST, `ANALISI-TECNICA.md` §8) |

Fonti esterne consultate il 2026-12-16:

| Sigla | Fonte |
| --- | --- |
| [OLL-EMBED] | https://docs.ollama.com/api/embed: `POST /api/embed` con `input` (stringa o lista), `keep_alive`, `truncate`, `dimensions` |
| [OLL-PS] | https://docs.ollama.com/api/ps: modelli caricati, con `size_vram` |
| [OLL-FAQ] | https://docs.ollama.com/faq: per default un modello resta in memoria 5 minuti; si cambia con il parametro `keep_alive` della richiesta o con `OLLAMA_KEEP_ALIVE` |
| [QDR-YAML] | https://raw.githubusercontent.com/qdrant/qdrant/master/config/config.yaml: `indexing_threshold_kb: 10000` (riga 222), `full_scan_threshold_kb: 10000` (riga 264), `max_request_size_mb: 32` (riga 390) |
| [QDR-IDX] | https://qdrant.tech/documentation/manage-data/indexing/: indice di payload `keyword` |
| [QDR-FACET] | https://api.qdrant.tech/api-reference/points/facet: `POST /collections/{c}/facet`; `limit` di default 10; `exact` di default `false` (conteggio approssimato) |
| [NOMIC-HF] | https://huggingface.co/nomic-ai/nomic-embed-text-v1.5: prefissi di task `search_document: ` per i documenti e `search_query: ` per le query |
| [OLL-LIB] | https://ollama.com/library: modelli di embedding `bge-m3`, `embeddinggemma`, `nomic-embed-text-v2-moe`, `granite-embedding`, `qwen3-embedding` (pagine raggiungibili il 2026-12-16) |
| [OLL-GEM] | https://ollama.com/library/embeddinggemma: "This model requires Ollama v0.11.10 or later"; `embeddinggemma:latest` = `embeddinggemma:300m`, 622 MB, contesto 2K |
| [GEM-MC] | https://ai.google.dev/gemma/docs/embeddinggemma/model_card: 768 dimensioni (riducibili a 512, 256, 128 con MRL); prompt di retrieval `task: search result \| query: ` per le query e `title: {title \| "none"} \| text: ` per i documenti; "providing a title, if available, will improve model performance for document prompts"; Terms of Use = Gemma Terms |
| [GEM-TOU] | https://ai.google.dev/gemma/terms (Gemma Terms of Use, ultima modifica 2026-04-01): l'appendice elenca EmbeddingGemma tra i modelli soggetti ai termini |
| [BGE-HF] | https://huggingface.co/BAAI/bge-m3: "the BGE-M3 model no longer requires adding instructions to the queries" |
| [HF-LIC] | API pubblica di Hugging Face `https://huggingface.co/api/models/<id>`, tag `license:`: `nomic-ai/nomic-embed-text-v1.5` = `apache-2.0`; `BAAI/bge-m3` = `mit`; `google/embeddinggemma-300m` = `gemma` |

### 3.2 Misure (MIS-01…MIS-14)

| ID | Cosa si misura | Risultato | Conclusione |
| --- | --- | --- | --- |
| MIS-01 | Velocità di embedding con strategie diverse: 128 chiamate singole; batch da 16, 32, 64 e 128; batch da 32 con 2 e con 4 richieste in parallelo | Tra 1,3 e 1,6 chunk/s per **tutte** le strategie. Un chunk da 100 parole: mediana 1.041 ms, minimo 934 ms | Su CPU né batch né parallelismo accelerano. L'unica leva è non ricalcolare |
| MIS-02 | Embedding verso Ollama con `localhost` e con `127.0.0.1` | 2.118 ms contro 103 ms per chiamata | Con `localhost` ogni chiamata paga circa **+2 s**. [DEDOTTO] Ollama ascolta solo su IPv4 e Windows prova prima `::1` |
| MIS-03 | Ricerca Qdrant Docker con `localhost` e con `127.0.0.1` | 37,9 ms contro 15,7 ms | Penalità minore: Docker ascolta anche su `[::]` |
| MIS-04 | Ricerca completa (embedding della query + 3 collection), modello già caricato | Come fa oggi `mcp/cerebro/server.py:51-93` (`localhost`, endpoint legacy, collection in sequenza, payload completo): **2.195 ms**. Versione ottimizzata (`127.0.0.1`, `/api/embed` con prefisso, payload ridotto): **236 ms**, p95 297 ms | Circa 9 volte più veloce. Il guadagno viene quasi tutto da MIS-02 |
| MIS-05 | Prima query con il modello scaricato dalla memoria | 675–750 ms con `/api/embed`; 1.522 ms con il legacy `/api/embeddings` | Con il keep-alive di default di 5 minuti [OLL-FAQ], le ricerche distanziate pagano ogni volta il caricamento del modello |
| MIS-06 | Embedding di una query breve, modello caricato. Confronto tra i vettori legacy e `/api/embed` | Legacy 103 ms; `/api/embed` 124 ms su connessione persistente e 194 ms con `urllib` (p95 382 ms, misura rumorosa). Coseno tra i due vettori 1,0; norma 20,11 (legacy) contro 1 (normalizzato) | Il cambio di endpoint non cambia il ranking sulle collection COSINE (`mcp/cerebro/ingest_docs.py:106`) |
| MIS-07 | Accuratezza con e senza i prefissi nomic [NOMIC-HF], su 328 chunk in memoria | recall@1 da 0,321 a **0,411**; MRR da 0,501 a **0,558**; hit@5 titolo→file da 0,932 a 0,909 (1 query persa su 44) | Guadagno netto sulle domande sul contenuto. Il corpus ha duplicati (per esempio `AGENTS.md` e `.github/copilot-instructions.md`, entrambi di 5.176 byte, e guide IT/EN), quindi il dato è indicativo |
| MIS-08 | Dimensione di una richiesta di scrittura a Qdrant | Circa 17,8 KB di JSON per punto (768 numeri più il payload). 2.048 punti in una sola upsert = 36,4 MB: la connessione viene chiusa (WinError 10053) | Il limite di default è `max_request_size_mb: 32` [QDR-YAML]. Un file con più di circa 1.800 chunk non si può scrivere con una sola upsert |
| MIS-09 | Velocità di scrittura su una collection temporanea | 1.024 punti in una upsert: 3,5 s. 2.048 punti a lotti da 256 con `wait` su ogni lotto: 4,6 s; con `wait` solo sull'ultimo: 4,66 s | Circa 2,2 ms per punto: trascurabile rispetto ai 700–1.000 ms per chunk dell'embedding. `wait=false` non serve |
| MIS-10 | Ricerca su `CRB_csi_cosmo` con `limit` 5, con varianti | Connessione nuova 15,7 ms; connessione persistente circa 48 ms, con un minimo di circa 44 ms anche su `count`, che `TCP_NODELAY` non elimina [DEDOTTO: proxy di Docker Desktop]. Payload ridotto: −8% di byte, stessa latenza. `/points/query` e `/points/search`: stessa latenza. 3 collection in parallelo: 28 ms, in sequenza 53,7 ms. `count` esatto 45 ms, approssimato 44 ms | Su Qdrant, oltre a MIS-03, non c'è nulla di utile da guadagnare: i millisecondi in gioco valgono meno dell'1% del costo dell'embedding |
| MIS-11 | Elenco dei source di una collection, con conteggio dei chunk per source | Collection reale (5.529 punti): scroll con payload completo 600 ms; con `include: ["source"]` (come `mcp/cerebro/query_qdrant.py:124-148`) 337 ms. Collection temporanea gemella (5.529 punti, 189 source): scroll 97 ms; facet con indice `keyword` 10,3 ms (approssimato) e 18,7 ms (`exact: true`), con conteggi identici allo scroll. Facet senza indice: HTTP 400. Facet senza `limit`: 10 valori. Creazione dell'indice: 2,0 s | Il facet è 5–30 volte più veloce dello scroll, ma richiede l'indice `keyword` e un `limit` esplicito [QDR-FACET] |
| MIS-12 | Riuso dei vettori: quanti chunk cambiano dopo una modifica, con il `chunk_text` di LIMET2 (`mcp/cerebro/ingest_docs.py:176-207`) | Su 409 chunk e 13 file. Paragrafo aggiunto in fondo: 1 chunk per file (3,1%). Paragrafo centrale allungato di 16 parole: mediana 1, massimo 5 (5,3%). Paragrafo centrale cancellato: mediana 1, massimo 5 (6,3%). Primo paragrafo allungato: mediana 1, massimo 3 (4,4%) | Il chunking "greedy" si riallinea dopo pochi chunk. Riconoscendo i chunk dall'hash del testo si ricalcola il 3–6% invece del 100% |
| MIS-13 | Costo di un re-index completo delle 6 collection `CRB_*` di oggi (9.780 punti) a 1,4 chunk/s | Circa 7.000 s, cioè **circa 1 ora e 56 minuti** [DEDOTTO: calcolo da MIS-01] | Su CPU un re-index completo dura ore: va stimato, confermato ed evitato quando possibile |
| MIS-14 | Confronto di tre modelli di embedding per Q-28: `nomic-embed-text`, `embeddinggemma`, `bge-m3`, ciascuno con i propri prompt ufficiali. Due corpus (LIMET2, soprattutto in inglese; `CRB_csi_cosmo`, in italiano) e cinque famiglie di query, tra cui 25 domande in italiano scritte a mano. Metodo e risultati completi in §3.8 | Domande in italiano su LIMET2, hit@5: 0,12 / **0,60** / 0,80. Corpus italiano: pari entro 1–2 query. Ingest: 1,50 / 1,45 / 0,55 chunk/s. Query a caldo: 144 / 127 / 501 ms | `embeddinggemma` migliora molto le domande in italiano su documenti in inglese senza rallentare. `bge-m3` è il più accurato ma è escluso dalla regola di Q-28 (ingest 2,7 volte più lento). Decisione A18: default `embeddinggemma` |

### 3.3 Difetti trovati con le misure

Questi difetti vanno nel registro BUG di `ANALISI-TECNICA.md` §11.

| ID | Dove | Difetto | Effetto | Correzione |
| --- | --- | --- | --- | --- |
| BUG-39 | `mcp/cerebro/ingest_docs.py:210-227`; `mcp/cerebro/ingest_docs.py:283-284`; `mcp/cerebro/ingest_docs.py:57`; `mcp/cerebro/ingest_docs.py:355-363` | Tutti i chunk di un file vanno in una sola chiamata `/api/embed`, con `timeout=120` | A 0,7–1,0 s per chunk (MIS-01), un file con più di circa 120–170 chunk va in timeout. Con `CHUNK_SIZE` 100 e overlap 20 (`mcp/cerebro/ingest_docs.py:54-55`) equivale a circa 10–14 mila parole [DEDOTTO]. Seguono 3 tentativi da capo, poi "ERROR on" e il file salta. Il manifest non viene aggiornato, quindi [DEDOTTO] ogni run successivo riprova e perde di nuovo 3 × 120 s | OPT-52 |
| BUG-40 | `mcp/cerebro/ingest_docs.py:309-310` | Una sola `qdrant.upsert` con tutti i punti del file | Oltre circa 1.800 punti la richiesta supera i 32 MB e viene interrotta (MIS-08). Oggi il difetto è **latente**, perché BUG-39 blocca prima i file così grandi. Emerge appena si corregge BUG-39, quindi i due vanno corretti insieme | OPT-53 |

### 3.4 Proposte accettate

| ID | Area | Riferimento LIMET2 | Evidenza | Proposta per LIMET2-Copilot | Priorità | Relazione con la §2 |
| --- | --- | --- | --- | --- | --- | --- |
| OPT-50 | Latenza | `config/loader.py:11-12`; `mcp/cerebro/server.py:34-35`; `mcp/cerebro/ingest_docs.py:48-49`; `mcp/cerebro/query_qdrant.py:29-30`; la dashboard lo aggira già in `dashboard/backend/server.py:219-221` | MIS-02, MIS-03, MIS-04 | Default `http://127.0.0.1:<porta>` per Ollama e Qdrant locali in **tutti** i client: server MCP, CLI, ingest, hook, dashboard e setup. Se l'utente scrive `localhost` in dashboard o in `config.yaml`, il loader usa `127.0.0.1` quando il servizio risponde lì; altrimenti tiene l'URL scritto. Il doctor segnala la sostituzione. Il Qdrant del plugin è già `127.0.0.1:6433` (decisione A17) | ALTA | Realizza OPT-38 e ne alza la priorità da MEDIA ad ALTA, sulla base della misura |
| OPT-51 | Latenza | `mcp/cerebro/server.py:51-53`; `mcp/cerebro/query_qdrant.py:34-41`; `mcp/cerebro/ingest_docs.py:210-221` | MIS-05, MIS-06 | Una sola funzione `embed(texts, kind)` su `/api/embed`, condivisa da server MCP, CLI e ingest. Passa `keep_alive` [OLL-EMBED] [OLL-FAQ], configurabile in CFG (`cerebro.ollama.keep_alive`, default `30m`; `0` scarica il modello subito). Costo: il modello resta in RAM per la durata scelta (693 MB con `embeddinggemma`, 389 MB con `nomic-embed-text`: MIS-14) | MEDIA | Realizza OPT-09 |
| OPT-52 | Robustezza dell'ingest | `mcp/cerebro/ingest_docs.py:210-227`; `mcp/cerebro/ingest_docs.py:283-284`; `mcp/cerebro/ingest_docs.py:355-363` | MIS-01, BUG-39 | Embedding a batch fissi: default 32 chunk, configurabile. Ogni batch ha il suo timeout (default 120 s, ampio: 32 chunk richiedono 25–35 s su CPU) e i suoi retry; si ripete solo il batch fallito. Avanzamento per file e totale, con tempo stimato (chunk mancanti diviso chunk/s misurati nel run), visibile nel log della dashboard. Non accelera (MIS-01), ma i file grandi non si perdono più | ALTA | Sostituisce OPT-25. Lotti da 32 e non da 64: con 64 un lotto dura 45–70 s e l'avanzamento è meno fine, senza guadagno di velocità |
| OPT-53 | Robustezza dell'ingest | `mcp/cerebro/ingest_docs.py:309-310` | MIS-08, MIS-09, BUG-40 | Upsert a lotti di al massimo 256 punti (circa 4,5 MB per richiesta), con `wait=true` su ogni lotto. Sequenza per file: delete per `source` (OPT-22), poi upsert a lotti, poi manifest aggiornato solo a file completo. Se il processo si interrompe a metà, il file manca dall'indice fino al run successivo, che lo rifà perché il manifest non è aggiornato | ALTA | Nuova. Va realizzata insieme a OPT-52 |
| OPT-54 | Velocità del re-index | `mcp/cerebro/ingest_docs.py:345-353` (salto solo per mtime e size); `mcp/cerebro/ingest_docs.py:283-310` | MIS-12, MIS-13 | Due livelli di salto. **Per file**: nel manifest anche lo `sha256` del contenuto. Se mtime cambia ma il contenuto no (checkout git, copia, sincronizzazione), 0 embedding. **Per chunk**: nel payload `chunk_sha256 = sha256(modello + prefisso documento + testo del chunk)`. Per un file modificato si leggono i punti esistenti di quel `source` (scroll filtrato con `with_vector: true`) e si calcolano solo i chunk con hash nuovo; gli altri riusano il vettore salvato. La cache è Qdrant stesso: nessun file in più. Siccome l'hash include modello e prefisso, un loro cambio non può riusare vettori incompatibili. Il cambio dei parametri di chunking resta coperto da OPT-27. Effetto stimato: un paragrafo modificato in un file da 100 chunk passa da 100 embedding (70–100 s) a 1–5 (1–5 s) [DEDOTTO da MIS-01 e MIS-12] | ALTA | Nuova. Si appoggia a OPT-22, OPT-27, OPT-28 e OPT-55 |
| OPT-55 | Elenco source e filtri | `mcp/cerebro/ingest_docs.py:101-111` (collection creata senza indici); `mcp/cerebro/ingest_docs.py:137-143`; `mcp/cerebro/query_qdrant.py:124-148` | MIS-11 | Alla creazione della collection si crea l'indice di payload `keyword` su `source` [QDR-IDX]. La CLI e la pagina Collection della dashboard elencano i source e i conteggi con il facet [QDR-FACET] al posto dello scroll completo, con `limit` esplicito (default 10.000) ed `exact: true`. Lo stesso indice serve al delete per source (OPT-22) e allo scroll per source (OPT-54). Riguarda solo le collection create da LIMET2-Copilot, che nascono tutte nuove (decisione A14) | MEDIA | Nuova |
| OPT-56 | Accuratezza | `mcp/cerebro/server.py:51-53`; `mcp/cerebro/ingest_docs.py:215-217` | MIS-07, MIS-14 | Prompt di task **per modello**, applicati a ogni chunk in ingest e a ogni query. Default (decisione A18) `embeddinggemma`: `title: none \| text: ` sui documenti e `task: search result \| query: ` sulle query [GEM-MC]. Per `nomic-embed-text`: `search_document: ` e `search_query: ` [NOMIC-HF]. Il setup scrive i prompt del modello scelto; restano modificabili (`cerebro.embedding.document_prefix` e `query_prefix`) ed entrano nel manifest (OPT-27) e nell'hash di OPT-54, quindi cambiarli forza il re-index. Migrazione a costo zero, perché in LIMET2-Copilot tutte le collection nascono nuove (A14). [DEDOTTO] Il modello Ollama `nomic-embed-text` appartiene alla famiglia v1/v1.5, che usa quei prefissi; MIS-07 lo conferma nei fatti | ALTA | Chiude il "valutare i prefissi" di OPT-09 e risponde a Q-22 |
| OPT-57 | Efficacia e riservatezza | `mcp/cerebro/server.py:76-85`; `mcp/cerebro/ingest_docs.py:300-306` | MIS-10 | In ricerca `with_payload: {"include": ["text", "source", "title", "chunk_index"]}`. Il guadagno è piccolo (−8% di byte, stessa latenza), ma così il risultato non porta nel contesto dell'agente `image_paths`, che contiene percorsi assoluti locali | BASSA | Nuova |

Osservabilità: il doctor e la pagina Servizi della dashboard mostrano:

- su cosa gira Ollama, CPU o GPU (da `size_vram` di `/api/ps` [OLL-PS]);
- i chunk/s misurati nell'ultimo ingest;
- **prima** di un re-index `--force`, il tempo stimato: punti della collection diviso chunk/s.

Sopra 10 minuti stimati (soglia configurabile) la dashboard chiede conferma. Motivo: MIS-13 mostra che su CPU un re-index completo dura ore e oggi l'utente lo scopre solo a metà. Il requisito è RF-51 in `ANALISI-FUNZIONALE.md`; non si apre un'altra OPT perché LIMET2 non ha questa funzione (nessun uso di `/api/ps` nel repository, verificato con grep).

### 3.5 Proposte valutate e scartate

| ID | Proposta | Motivo, con il dato |
| --- | --- | --- |
| SCA-C01 | Connessioni HTTP persistenti verso Qdrant | MIS-10: con Docker Desktop costano circa +30 ms a chiamata. Si rimisura sul Qdrant nativo (AMB-01) prima di riconsiderarle |
| SCA-C02 | Embedding in parallelo, o pipeline embedding in parallelo all'upsert | MIS-01: 1,5–1,6 chunk/s con 2–4 richieste in parallelo contro 1,4 in sequenza, perché su CPU il modello occupa già tutti i core. La pipeline risparmierebbe 2,2 ms per punto di upsert contro oltre 700 ms di embedding (MIS-09): meno dell'1% |
| SCA-C03 | Batch più grandi di 32 per andare più veloci | MIS-01: nessun guadagno. Peggiorano la granularità di avanzamento e retry |
| SCA-C04 | Ricerca in parallelo sulle collection collegate | MIS-10: −25 ms su 236 ms. Non giustifica thread nel server MCP stdio |
| SCA-C05 | `count` approssimato | MIS-10: 44 ms contro 45 ms |
| SCA-C06 | Cache LRU degli embedding delle query; cache in memoria del registry | Un embedding di query costa 100–190 ms (MIS-06) e [DEDOTTO] le query identiche ripetute nella stessa sessione sono rare. Il registry è un JSON piccolo; la sua rilettura è già trattata da OPT-40 |
| SCA-C07 | Tuning HNSW o quantizzazione | Oggi `indexed_vectors_count` vale 0 su tutte le collection: Qdrant non costruisce l'HNSW sotto `indexing_threshold_kb` 10000 e sotto `full_scan_threshold_kb` 10000 fa una scansione completa [QDR-YAML]. [DEDOTTO] Le soglie valgono per segmento, e ogni segmento è sotto soglia. Con 15,7 ms per ricerca (MIS-10) non c'è margine utile |
| SCA-C08 | `wait=false` sulle upsert | MIS-09: 4,66 s contro 4,6 s |
| SCA-C09 | Caricare il modello all'avvio del server MCP (warm-up) | MIS-05: con `/api/embed` il primo caricamento costa circa 0,6 s una volta sola (2,8 s con `embeddinggemma` e poca RAM libera, MIS-14). Non giustifica tenere 389–693 MB in RAM a ogni avvio di sessione. Per le ricerche ravvicinate basta `keep_alive` (OPT-51) |
| SCA-C10 | Passare a `/points/query` per velocità | MIS-10: stessa latenza. In implementazione l'endpoint si sceglie per coerenza di API, non per prestazioni |

### 3.6 OPT della §2 confermate o aggiornate dalle misure

| OPT | Effetto delle misure |
| --- | --- |
| OPT-09 | Realizzata da OPT-51 (endpoint unico e `keep_alive`) e OPT-56 (prefissi). Il cambio di endpoint non altera il ranking (MIS-06) |
| OPT-22 | Prerequisito di OPT-53 e OPT-54: delete per `source` prima dell'upsert |
| OPT-25 | Sostituita da OPT-52. Conferma (BUG-39) con la soglia misurata di circa 120–170 chunk |
| OPT-27 | Necessaria per invalidare la cache di OPT-54 quando cambiano i parametri di chunking. Modello e prefisso sono coperti anche dall'hash |
| OPT-28 | Indispensabile per OPT-54: id e `source` in forma posix rendono riusabili i punti tra cloni e sistemi operativi |
| OPT-37 | Confermata. In `mcp/cerebro/server.py:86-93` gli errori di collection hanno score 0 e `[:limit]` li taglia; vanno restituiti a parte |
| OPT-38 | Priorità da MEDIA ad ALTA (MIS-02: +2 s per chiamata). Realizzata da OPT-50 |

### 3.7 Effetto atteso e obiettivi

Questi sono i criteri di accettazione di RF-50 in `ANALISI-FUNZIONALE.md`. Si misurano sulla macchina di riferimento §3.1 con gli script di `tests/bench/`.

| Scenario | LIMET2 oggi | Obiettivo LIMET2-Copilot | Proposte |
| --- | --- | --- | --- |
| Ricerca con modello caricato, 3 collection | 2.195 ms (MIS-04) | p95 < 400 ms | OPT-50, OPT-51, OPT-56 |
| Prima ricerca con modello scaricato | Più di 2,1 s più il caricamento (MIS-04, MIS-05) | < 3 s con `embeddinggemma` (MIS-14: 2,8 s con 1,6–2,2 GB di RAM libera); < 1,5 s con `nomic-embed-text` | OPT-50, OPT-51 |
| File da 500 chunk | Perso per timeout (BUG-39) | Indicizzato, con avanzamento visibile | OPT-52 |
| File da 2.000 chunk | Perso (BUG-39; poi BUG-40) | Indicizzato | OPT-52, OPT-53 |
| Re-index con mtime cambiati e contenuto uguale | Tutti i file ricalcolati | 0 embedding | OPT-54 |
| Un paragrafo modificato in un file da 100 chunk | 100 embedding | Al massimo 5 embedding (MIS-12) | OPT-54 |
| Elenco dei source di una collection da 5.529 punti | 337–600 ms con scroll (MIS-11) | < 50 ms con facet | OPT-55 |
| Errore su una collection collegata | Nascosto dal taglio `[:limit]` | Mostrato a parte nel risultato | OPT-37 |

### 3.8 Modello di embedding multilingue (Q-28, misurato: MIS-14)

[DEDOTTO] `nomic-embed-text` è orientato all'inglese, mentre i documenti dei progetti sono soprattutto in italiano. Con il consenso del SUPERVISORE (Q-28) sono stati scaricati nell'Ollama condiviso due modelli multilingue della libreria Ollama [OLL-LIB], `embeddinggemma` e `bge-m3`, e sono stati confrontati con `nomic-embed-text`.

#### 3.8.1 Metodo

| Voce | Valore |
| --- | --- |
| Macchina e servizi | Come §3.1. Tutti i modelli girano su CPU (`size_vram: 0` da `/api/ps` [OLL-PS]). RAM libera prima di ogni modello: 1,6–2,2 GB |
| Isolamento | Un modello alla volta: prima di ogni misura tutti i modelli vengono scaricati dalla memoria (`keep_alive: 0` [OLL-FAQ]) |
| Corpus A (LIMET2) | Gli stessi 328 chunk di MIS-07 (100 parole, passo 80) da 47 file `.md` di LIMET2. Documenti soprattutto in inglese [DEDOTTO: lingua osservata nei file] |
| Corpus B (cosmo) | 189 chunk di `CRB_csi_cosmo`: 20 source estratti a caso con seme fisso, i primi 10 chunk di ciascuno. Letti con scroll, **sola lettura**. Documenti in italiano |
| Query | (a) Frammenti di 15 parole presi dal centro di un chunk: 56 su A e 37 su B; si misura se torna quel chunk (recall@1, MRR). (b) Titoli dei file: 44 su A e 17 su B; si misura se il file giusto è tra i primi 5 risultati (hit@5, MRR per file). (c) 40 intestazioni univoche di B, stesse metriche di (b). (d) 25 domande in italiano scritte a mano sul contenuto di LIMET2, ognuna con i file attesi, stesse metriche di (b) |
| Prompt | Quelli ufficiali di ciascun modello. `nomic-embed-text`: `search_document: ` / `search_query: ` [NOMIC-HF]. `embeddinggemma`: `title: none \| text: ` / `task: search result \| query: ` [GEM-MC]. `bge-m3`: nessuno [BGE-HF] |
| Prestazioni | Prima query a modello scaricato (cold); mediana di 10 query a caldo; chunk/s sull'embedding dei 517 chunk dei due corpus; memoria del modello caricato (`size` di `/api/ps`) |
| Scritture | Nessuna su Qdrant. Vettori salvati solo in una cache locale dello script. Dopo la misura le 7 collection esistenti hanno gli stessi nomi e conteggi e nessun indice aggiunto (verificato) |
| Riproducibilità | Lo script diventa `tests/bench/bench_models.py` di LIMET2-Copilot e si esegue in AMB-02, su richiesta |

#### 3.8.2 Risultati

| Metrica | `nomic-embed-text` | `embeddinggemma` | `bge-m3` |
| --- | --- | --- | --- |
| (d) Domande in italiano su A: hit@5 / MRR | 0,12 / 0,165 | **0,60 / 0,481** | **0,80 / 0,688** |
| (a) Frammenti su A: recall@1 / MRR | **0,411 / 0,558** | 0,375 / 0,524 | 0,339 / 0,506 |
| (b) Titoli su A: hit@5 / MRR | 0,909 / 0,865 | 0,909 / 0,833 | 0,932 / 0,828 |
| (a) Frammenti su B: recall@1 / MRR | 0,676 / 0,784 | 0,703 / 0,825 | 0,703 / 0,825 |
| (b) Titoli su B: hit@5 / MRR | 0,941 / 0,882 | 1,000 / 1,000 | 1,000 / 0,971 |
| (c) Intestazioni su B: hit@5 / MRR | 0,975 / 0,872 | 0,925 / 0,871 | 0,900 / 0,856 |
| Ingest (chunk/s) | 1,50 | 1,45 | 0,55 |
| Query a caldo: mediana / massimo | 144 / 357 ms | 127 / 275 ms | 501 / 834 ms |
| Prima query a modello scaricato | 1.333 ms | 2.792 ms | 9.006 ms |
| Memoria del modello caricato | 389 MB | 693 MB | 1,24 GB (RAM libera residua 0,38 GB) |
| Spazio su disco (`/api/tags`) | 274 MB | 622 MB | 1,16 GB |
| Dimensione del vettore | 768 | 768 | 1024 |
| Licenza | Apache-2.0 [HF-LIC] | Gemma Terms of Use [GEM-TOU] [HF-LIC] | MIT [HF-LIC] |
| Versione minima di Ollama | — | 0.11.10 [OLL-GEM] | — |

#### 3.8.3 Lettura

1. **Documenti in italiano, domande in italiano (corpus B)**: i tre modelli si equivalgono. Le differenze valgono 1 o 2 query su 17–40, quindi sono rumore.
2. **Domande in italiano su documenti in inglese (corpus A, query d)**: è la differenza che conta. `nomic-embed-text` trova il file giusto in 3 casi su 25, `embeddinggemma` in 15 e `bge-m3` in 20. [DEDOTTO] È il caso reale di chi chiede in italiano su README, codice o documentazione tecnica scritti in inglese, frequenti nei repository.
3. **Frammenti esatti in inglese (corpus A, query a)**: `nomic-embed-text` resta il migliore, ma con uno scarto di 2–4 query su 56.
4. **Costi di `embeddinggemma`**: stessa velocità di ingest e di ricerca a caldo di `nomic-embed-text` e stessa dimensione (768). Costa circa 300 MB di RAM in più e una prima query a freddo di 2,8 s, misurata con poca RAM libera; con nomic, nelle stesse condizioni, 1,3 s. Con `keep_alive` (OPT-51) la prima query a freddo è rara.
5. **Costi di `bge-m3`**: ingest 2,7 volte più lento, ricerca a caldo 3,5 volte più lenta (oltre l'obiettivo p95 < 400 ms di §3.7), 9 s a freddo, 1,24 GB di RAM. Cambia anche la dimensione, 1024.
6. **Regola di Q-28** ("si adotta un modello multilingue se migliora in modo netto senza rallentare l'ingest su CPU più di due volte"): `bge-m3` è escluso; `embeddinggemma` la soddisfa.

Limiti della misura:
- i campioni sono piccoli (25 domande: una query vale 4 punti percentuali);
- è stata usata una sola macchina, con poca RAM libera;
- le domande le ha scritte chi conosce i documenti;
- i documenti di `embeddinggemma` sono stati codificati con `title: none`. Il model card indica che il titolo reale migliora i risultati [GEM-MC]: in implementazione si prova `title: <titolo del file>` con lo stesso bench, e si adotta solo se migliora.

#### 3.8.4 Decisione (A18)

| Voce | Decisione |
| --- | --- |
| Modello di default | `embeddinggemma` (decisione A18 del SUPERVISORE, che accetta la licenza Gemma Terms of Use) |
| Prompt | `title: none \| text: ` sui documenti e `task: search result \| query: ` sulle query (OPT-56) |
| Alternativa | `nomic-embed-text`, selezionabile in CFG-02 (per esempio, per corpus solo in inglese o con poca RAM). Cambiare modello forza il re-index (OPT-27, OPT-54) |
| Requisiti | Ollama ≥ 0.11.10 [OLL-GEM], verificato da setup e doctor. Il setup scarica il modello con `/api/pull` (622 MB) |
| Effetti | Nessun costo di migrazione: le collection di LIMET2-Copilot nascono nuove (A14) e la dimensione resta 768. La stima di MIS-13 (circa 1,4 chunk/s) resta valida |
| Ollama condiviso | `bge-m3` è stato rimosso dopo la misura. `nomic-embed-text` resta: era già presente e serve alle collection `CRB_*` esistenti, che non si toccano |

## 4. Studio di fattibilità: GitHub e GitLab via API (opt-in)

Questa sezione è la specifica di FEV-04, richiamata da RF-38, UC-19 e CFG-05 (`ANALISI-FUNZIONALE.md`). I fatti esterni sono stati verificati il 2026-12-16 sulle fonti di §4.2. Le sigle GAP-xx sono definite in `ANALISI-TECNICA.md`. Le deduzioni non verificate sono marcate [DEDOTTO].

### 4.1 Richiesta e ipotesi

Il SUPERVISORE chiede di valutare l'accesso ai repository GitLab e GitHub via API: "secondo me più veloci di MCP ma vedi tu". Lo scopo è gestire issue e PR/MR da LIMET **solo su richiesta, mai di default**.

Decisioni già prese (`ANALISI-FUNZIONALE.md` §8.1):
- B1: l'integrazione entra nella prima release, opt-in e spenta di default (Q-20);
- B2: provider github.com, GitHub Enterprise Server (GHES), gitlab.com, GitLab self-managed. La versione del GitLab aziendale non è nota, quindi la base è l'API REST v4;
- B3: tutte e otto le operazioni VCS-01…VCS-08; la sincronizzazione TASK_LIST → issue va in una sola direzione.

| ID | Ipotesi | Esito |
| --- | --- | --- |
| IPO-01 | Le API REST sono più veloci di MCP | Non misurato. La latenza di una chiamata dipende soprattutto dalla rete; la differenza reale è nel costo di contesto e nel controllo delle scritture (§4.3) [DEDOTTO] |
| IPO-02 | Nessuna scrittura parte senza l'OK dell'utente | Sì nello script (VSR-03, VSR-04). Resta il rischio GAP-04 sotto "consenti tutto" (VRK-01) |
| IPO-03 | Funziona su GHES e su GitLab self-managed di versione ignota | Sì con REST e URL base configurabile. No con il server MCP di GitLab, che è GA solo dalla 19.5 (§4.3) |
| IPO-04 | Nessuna dipendenza nuova | Sì con la libreria standard di Python (§4.4) |

Perimetro:
- dentro: solo le operazioni legate ai documenti LIMET (VCS-01…VCS-08, §4.6);
- fuori: push, merge e chiusure (OOS-13); sync bidirezionale (B3, SCA-01); client VCS generico.

### 4.2 Fonti

Fonti nuove di questo documento. [CLI-DOC], [QDR-MON], [OLL] e le altre sigle sono definite in `ANALISI-FUNZIONALE.md` §0.3.

| Sigla | URL | Fatti usati |
| --- | --- | --- |
| [GH-REST-VER] | https://docs.github.com/en/rest/about-the-rest-api/api-versions | Header `X-GitHub-Api-Version`. Versioni supportate `2026-03-10` (nessuna fine supporto fissata) e `2022-11-28` (fine supporto 2028-03-10). Senza header vale `2022-11-28`. Versione non supportata → 410. GHES 3.19 e 3.20 accettano solo `2022-11-28`; GHES 3.21 e successive anche `2026-03-10` |
| [GH-META] | https://docs.github.com/en/rest/meta/meta | `GET /versions`: versioni dell'API supportate dal server |
| [GH-REST-RATE] | https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api | 5.000 richieste/h con PAT, 60/h senza autenticazione. Limiti secondari: 100 richieste concorrenti; 900 punti/min per endpoint (GET 1 punto, scritture 5); 80 richieste/min e 500/h che creano contenuti. Header `x-ratelimit-*`; `GET /rate_limit` non consuma il limite. Su 403/429: rispettare `retry-after`; se `x-ratelimit-remaining` = 0 attendere `x-ratelimit-reset`; altrimenti attendere almeno 1 minuto, con backoff esponenziale. Su GHES i limiti sono spenti di default e li decide l'amministratore |
| [GH-REST-BP] | https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api | Richieste in serie, non in parallelo; almeno 1 s tra due scritture; seguire i redirect |
| [GH-REST-TS] | https://docs.github.com/en/rest/using-the-rest-api/troubleshooting-the-rest-api | Un 404 può nascondere un 403. GitHub interrompe le richieste oltre 10 s. Errore "Resource not accessible by personal access token" con l'header `X-Accepted-GitHub-Permissions`, che indica i permessi richiesti. `User-Agent` obbligatorio |
| [GH-PAGIN] | https://docs.github.com/en/rest/using-the-rest-api/using-pagination-in-the-rest-api | Header `link` con `rel="next"` |
| [GHES-REST] | https://docs.github.com/en/enterprise-server@latest/rest/using-the-rest-api/getting-started-with-the-rest-api | URL base su GHES: `https://HOST/api/v3` |
| [GH-REPOS] | https://docs.github.com/en/rest/repos/repos | `GET /repos/{owner}/{repo}`; attributo `default_branch`. La risposta può contenere `temp_clone_token`, da trattare come sensibile e da non scrivere nei log |
| [GH-ISSUES] | https://docs.github.com/en/rest/issues/issues | `GET`/`POST /repos/{o}/{r}/issues`, `GET`/`PATCH …/issues/{n}`. Solo chi ha push access può impostare etichette: altrimenti vengono ignorate in silenzio. 410 se le issue sono disattivate; 301 se la issue è stata trasferita. Gli elenchi di issue contengono anche le PR (chiave `pull_request`). `per_page` massimo 100 |
| [GH-ISSUE-COMMENTS] | https://docs.github.com/en/rest/issues/comments | `GET`/`POST …/issues/{n}/comments`. "Every pull request is an issue": lo stesso endpoint commenta issue e PR |
| [GH-PULLS] | https://docs.github.com/en/rest/pulls/pulls | `POST …/pulls` con `title`, `head` (`user:branch` tra repository diversi), `base`, `body`, `draft`. PR in bozza: repository pubblici con GitHub Free e Pro; repository pubblici e privati con Team ed Enterprise Cloud. `GET`/`PATCH …/pulls/{n}`; media type `application/vnd.github.diff` per il diff. `…/pulls/{n}/files` restituisce al massimo 3.000 file. Filtro `head` su `GET …/pulls` nel formato `user:ref-name`. Esiste `PUT …/pulls/{n}/merge` |
| [GH-BRANCH] | https://docs.github.com/en/rest/branches/branches | `GET …/branches/{branch}`: 404 se il branch non esiste |
| [GH-USER] | https://docs.github.com/en/rest/users/users | `GET /user` |
| [GH-PAT] | https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens | Token fine-grained consigliati, limitati a un solo owner; un'organizzazione può richiederne l'approvazione. Non utilizzabili come collaboratore esterno. Massimo 50 token; quelli inutilizzati per un anno vengono rimossi |
| [GH-PAT-PERM] | https://docs.github.com/en/rest/authentication/permissions-required-for-fine-grained-personal-access-tokens | Issues: `GET …/issues/{n}` (read), `POST …/issues`, `PATCH …/issues/{n}`, `POST …/issues/{n}/comments` (write). Pull requests: `GET`/`PATCH …/pulls/{n}`, `POST …/issues/{n}/comments` (elencato anche qui). Contents read: `GET …/branches/{branch}` e `GET …/pulls/{n}`. Metadata read: `GET /repos/{o}/{r}`. Contents write: `PUT …/pulls/{n}/merge` |
| [GH-MCP] | https://docs.github.com/en/copilot/concepts/context/mcp | "Fewer tools means better tool selection accuracy and fewer errors. Disabling unused toolsets also frees up tokens in the AI's context window". Server remoto `https://api.githubcopilot.com/mcp/`. Per Copilot Business ed Enterprise serve la policy "MCP servers in Copilot" |
| [GH-MCP-SRV] | https://github.com/github/github-mcp-server (README e `docs/remote-server.md`, repository ufficiale citato da [GH-MCP]) | Toolset di default: context, repos, issues, pull_requests, users. Sola lettura: `--read-only` o `GITHUB_READ_ONLY=1` in locale, suffisso `/readonly` sull'URL remoto. "GitHub Enterprise Server does not support remote server hosting": per GHES serve il server locale con `--gh-host` / `GITHUB_HOST` |
| [GH-CLI] | https://cli.github.com/manual/gh_pr_create | `gh pr create --draft`. `--dry-run`: "Print details instead of creating the PR. May still push git changes". Se il branch non è sul remoto, chiede se fare push o fork |
| [GL-REST] | https://docs.gitlab.com/api/rest/ | Percorso `/api/v4`. Paginazione a offset: `page`, `per_page` (default 20, massimo 100), header `Link`, `x-next-page`, `x-total-pages`; paginazione keyset su alcuni endpoint. I redirect si seguono solo per GET e HEAD. 404 su un progetto privato se non si è membri |
| [GL-AUTH] | https://docs.gitlab.com/api/rest/authentication/ | Header `PRIVATE-TOKEN` (consigliato) o `Authorization: Bearer`. 401 Unauthorized; 403 con `insufficient_scope` |
| [GL-PAT] | https://docs.gitlab.com/user/profile/personal_access_tokens/ | Scadenza di default 365 giorni. Token legacy e fine-grained |
| [GL-SCOPES] | https://docs.gitlab.com/security/tokens/access_token_scopes/ | `api`: lettura e scrittura completa (per un PAT include anche Git via HTTP). `read_api`: sola lettura |
| [GL-FG] | https://docs.gitlab.com/auth/tokens/fine_grained_access_tokens/ | PAT fine-grained: beta in 18.10, GA in 19.2. Permesso mancante → 403 `insufficient_granular_scope`. Amministratori e Owner dei gruppi di primo livello possono imporre i token fine-grained: dopo la data di imposizione i PAT legacy non accedono più a quelle risorse |
| [GL-FG-REST] | https://docs.gitlab.com/auth/tokens/fine_grained_access_tokens_rest/ | Risorse e permessi: Work Item (Read, Create, Update; comprende le issue e le loro note); Merge Request (Read, Create, Update; Merge è un'azione separata); Branch (Read); User (Read, `GET /user`); Metadata (Read, `GET /version`); Project (Read). Per le note delle MR la risorsa non è chiara: **da confermare** su istanza reale |
| [GL-PROJ] | https://docs.gitlab.com/api/projects/ | `GET /projects/:id`, con `id` numerico o percorso codificato nell'URL; attributo `default_branch` |
| [GL-ISSUES] | https://docs.gitlab.com/api/issues/ | `GET /projects/:id/issues/:issue_iid`, `POST /projects/:id/issues` (`labels`: crea le etichette che mancano), `PUT /projects/:id/issues/:issue_iid`. Default 20 risultati per pagina. Esiste anche un'API REST dei work item, in beta |
| [GL-NOTES] | https://docs.gitlab.com/api/notes/ | `GET`/`POST /projects/:id/issues/:issue_iid/notes`; `POST /projects/:id/merge_requests/:merge_request_iid/notes`. Sul testo GitLab "Runs and then removes any quick actions" |
| [GL-QA] | https://docs.gitlab.com/user/project/quick_actions/ | Le quick actions "Run automatically when you save descriptions or comments". Ognuna inizia con `/` su una riga a sé (es. `/close`, `/merge`) |
| [GL-MR] | https://docs.gitlab.com/api/merge_requests/ | `POST /projects/:id/merge_requests`: obbligatori `source_branch`, `target_branch`, `title`; facoltativi `description` e `labels`. Nessun parametro `draft` in creazione. `GET …/merge_requests?source_branch=…&state=opened`; `PUT …/merge_requests/:iid`; `GET …/merge_requests/:iid/diffs`. `/changes` è deprecato dalla 15.7 e sarà rimosso nella v5. Esiste `PUT …/merge_requests/:iid/merge`. Gli aggiornamenti delle MR hanno un limite e rispondono 429 |
| [GL-DRAFT] | https://docs.gitlab.com/user/project/merge_requests/drafts/ | Una MR è in bozza se il titolo inizia con `[Draft]`, `Draft:` o `(Draft)` |
| [GL-BRANCH] | https://docs.gitlab.com/api/branches/ | `GET /projects/:id/repository/branches/:branch` (nome codificato nell'URL) |
| [GL-META] | https://docs.gitlab.com/api/metadata/ | `GET /metadata` e `GET /version` |
| [GL-USER] | https://docs.gitlab.com/api/users/ | `GET /user` |
| [GL-RATE] | https://docs.gitlab.com/user/gitlab_com/rate_limits/ | Self-managed e Dedicated: limiti decisi dall'operatore. gitlab.com: in vigore i limiti del piano Free, non ancora quelli di Premium/Ultimate né quelli di gruppo. Utente autenticato Free: 5.000/h sostenute, burst 100/min; anonimo 60/h per IP. Il 429 porta `Retry-After` e `RateLimit-ResetTime`; ogni risposta porta `RateLimit-Limit` e `RateLimit-Remaining` |
| [GL-MCP] | https://docs.gitlab.com/user/gitlab_duo/model_context_protocol/mcp_server/ | Server MCP di GitLab: experiment in 18.3, beta in 18.6, **GA in 19.5**; disponibile anche su Free dalla 19.2. L'accesso va consentito per gruppo di primo livello (gitlab.com) o per istanza (self-managed). Accetta token OAuth con scope `mcp` o PAT fine-grained (risorsa MCP tool, permesso Execute). **Rifiuta PAT legacy, token di progetto e di gruppo** (403). Endpoint `/api/v4/mcp` |
| [GL-CLI] | https://docs.gitlab.com/cli/mr/create/ | `glab mr create --draft`; opzione `--push` |
| [MCP-SPEC] | https://modelcontextprotocol.io/specification/2026-07-28 (versione corrente) | Trasporti standard stdio e Streamable HTTP. `tools/list` restituisce i tool con un `inputSchema` (JSON Schema). "there SHOULD always be a human in the loop with the ability to deny tool invocations" |

Voci di [CLI-DOC] usate:

| Voce | Fatto |
| --- | --- |
| `topic:mcp#built-in-github-mcp-server` | Copilot CLI include un server MCP di GitHub, di default in sola lettura e con un sottoinsieme di tool. Si estende con `--add-github-mcp-toolset` / `--enable-all-github-mcp-tools` e si disattiva con `--disable-mcp-server github-mcp-server` |
| `topic:permissions#tool-rules` | "allowing shell(gh pr) also allows gh pr merge and gh pr close… shell rules cannot allow only gh pr create" |
| `topic:permissions#allow-all-and-autopilot` | In autopilot e nelle esecuzioni `-p`, una richiesta che chiederebbe conferma viene negata |
| `flag:--deny-tool` | "Deny rules win over every allow, even --allow-all and --yolo"; esempio `shell(git push)` |
| `topic:hooks#what-a-hook-receives-and-returns` | preToolUse può rispondere `deny` o `ask`. "A preToolUse hook that fails denies the call; one that times out lets it run". La documentazione non dice se `ask` vale anche sotto "consenti tutto" (GAP-04) |
| `topic:environment` | `COPILOT_GITHUB_TOKEN`, `GH_TOKEN`, `GITHUB_TOKEN` (in ordine di precedenza): "an authentication token that takes precedence over previously stored credentials" |
| `flag:--secret-env-vars` | Toglie le variabili indicate dagli ambienti di shell e MCP e le maschera in parte dell'output, "but a value that reaches a tool result another way still goes to the model" |
| `topic:sandbox#credential-masking-and-the-proxy` | Con la sandbox attiva i valori delle variabili diventano segnaposto; un proxy locale inserisce le credenziali vere negli header HTTPS verso gli host approvati |

Riconferma dei fatti raccolti nelle fasi precedenti dell'analisi:

| Fatto | Esito | Fonte |
| --- | --- | --- |
| Header `X-GitHub-Api-Version` | CONFERMATO, con una precisazione: per compatibilità con GHES 3.19 e 3.20 la v1 usa `2022-11-28`, non `2026-03-10` | [GH-REST-VER] |
| 5.000 richieste/h con PAT e limiti secondari | CONFERMATO | [GH-REST-RATE] |
| PAT fine-grained con permessi Issues, Pull requests, Metadata | CONFERMATO, con un'aggiunta: VCS-05 e VCS-07 richiedono anche Contents read | [GH-PAT], [GH-PAT-PERM] |
| URL base GHES `/api/v3` | CONFERMATO | [GHES-REST] |
| URL base GitLab `/api/v4`, header `PRIVATE-TOKEN` | CONFERMATO | [GL-REST], [GL-AUTH] |
| Scope GitLab `read_api` / `api` | CONFERMATO. In più esistono i PAT fine-grained, GA dalla 19.2 | [GL-SCOPES], [GL-FG] |
| MR in bozza con `Draft:` nel titolo | CONFERMATO; la creazione non ha un parametro `draft` | [GL-DRAFT], [GL-MR] |
| `/diffs` da usare, `/changes` deprecato | CONFERMATO (deprecato dalla 15.7) | [GL-MR] |
| Limiti di gitlab.com | CONFERMATO: 5.000/h sostenute, burst 100/min, solo piano Free in vigore | [GL-RATE] |
| Server MCP di GitLab GA e restrizioni sui token | CONFERMATO: GA in 19.5; PAT legacy rifiutati | [GL-MCP] |
| Server MCP di GitHub integrato in Copilot CLI, sola lettura di default | CONFERMATO | [CLI-DOC] `topic:mcp#built-in-github-mcp-server` |
| "API più veloci di MCP" | **Non misurato**. Nessun benchmark disponibile; non usato per decidere | — |

### 4.3 Opzioni confrontate

- **A — Server MCP**: il server MCP di GitHub integrato in Copilot CLI o quello remoto ([CLI-DOC], [GH-MCP]); il server MCP di GitLab ([GL-MCP]).
- **B — CLI `gh` / `glab`**: le skill chiamano i comandi da shell ([GH-CLI], [GL-CLI]).
- **C — Client REST nel plugin**: `lib/limet2/vcs.py` più `scripts/vcs.py`, in Python con sola libreria standard. Due backend, GitHub REST e GitLab REST v4, con URL base configurabile per GHES e self-managed (CFG-05).

| Criterio | A — MCP | B — `gh` / `glab` | C — REST nel plugin |
| --- | --- | --- | --- |
| Latenza per chiamata | Una chiamata di tool diventa una o più chiamate REST fatte dal server. Il server remoto aggiunge un passaggio di rete [DEDOTTO] | Avvio di un processo per comando, poi chiamata REST [DEDOTTO] | Una richiesta HTTPS per passo, più l'avvio dello script [DEDOTTO] |
| Costo di contesto (token) | Gli schemi di tutti i tool esposti (`inputSchema`, [MCP-SPEC]) entrano nel contesto. GitHub stesso consiglia meno tool per risparmiare token [GH-MCP] | Nel contesto entrano solo la skill e l'output del comando | Nel contesto entrano solo la skill e l'output, filtrato sui campi utili (VSR-11) |
| Controllo delle scritture | Il modello chiama direttamente i tool di scrittura; non c'è un'anteprima LIMET. La conferma dipende dai permessi della CLI | `shell(gh pr)` consente anche merge e close ([CLI-DOC] `topic:permissions#tool-rules`). `gh pr create --dry-run` può comunque fare push [GH-CLI] | Anteprima e conferma nel codice (VSR-03, VSR-04). Solo VCS-01…VCS-08; nessun codice per push, merge o chiusura |
| GHES | Il server remoto non supporta GHES: serve il server locale con `--gh-host` [GH-MCP-SRV] | Non verificato in questo studio | URL base `/api/v3` [GHES-REST]; versione API `2022-11-28` accettata da GHES 3.19+ [GH-REST-VER] |
| GitLab self-managed, versione ignota (B2) | GA solo dalla 19.5; va abilitato per istanza; rifiuta i PAT legacy [GL-MCP] | Non verificato in questo studio | API REST v4 [GL-REST], con PAT legacy o fine-grained [GL-AUTH], [GL-FG] |
| Autenticazione | Credenziali gestite dal server MCP; GitLab richiede OAuth `mcp` o PAT fine-grained [GL-MCP] | Archivi di credenziali propri di `gh` e `glab` [DEDOTTO] | Token in `secrets.yaml` o in una variabile d'ambiente, letto solo dallo script (RF-20, C4) |
| Dipendenze | Nessuna per il server GitHub integrato. Per GHES, un server locale da installare [GH-MCP-SRV] | Due strumenti da installare e autenticare | Nessuna (CRI-03) |
| Copilot CLI e VS Code | Configurazione MCP diversa tra le due superfici [DEDOTTO] | Comandi da shell in entrambe | Script richiamato dalle skill in entrambe (RF-35) [DEDOTTO: GAP-06 sulla risoluzione del percorso] |
| Test senza rete | Dipende da un processo esterno [DEDOTTO] | Dipende da un processo esterno [DEDOTTO] | Fixture HTTP locali (§4.9) |
| Manutenzione | Nessun codice LIMET, ma il comportamento cambia con le versioni del server | Il formato dell'output delle CLI può cambiare [DEDOTTO] | 400-600 righe più i test; da seguire la versione dell'API GitHub (fine supporto 2028-03-10) |

Sulla velocità (IPO-01):
- La latenza di una singola chiamata dipende soprattutto da rete e server, e nessuna delle tre opzioni la riduce in modo misurabile [DEDOTTO]. Non ci sono misure: questo studio non ne inventa.
- La differenza reale sta nel numero di token e di turni. Con A gli schemi dei tool occupano contesto a ogni turno, e il modello compone la richiesta con più chiamate [DEDOTTO]. Con C la skill fa una sola chiamata di script, che restituisce già i campi utili.
- Il SUPERVISORE ha quindi ragione nella sostanza, ma per un motivo diverso dalla latenza: le API dirette costano meno contesto e lasciano il controllo delle scritture a LIMET.
- Una misura non serve per decidere. Se servisse, si farebbe in AMB-02 come le MIS di §3.

### 4.4 Raccomandazione

**Opzione C**, client REST nel plugin. Motivi:
1. Funziona sui quattro provider di B2, anche con un GitLab aziendale di versione ignota (REST v4) e con GHES 3.19+.
2. L'anteprima e la conferma stanno nel codice, quindi valgono qualunque sia la modalità di permessi della CLI (VSR-03, VSR-04).
3. Nessuna dipendenza nuova: libreria standard di Python (CRI-03).
4. Basso costo di contesto: nessuno schema di tool da caricare; output filtrato.
5. Si testa senza rete con fixture (§4.9).
6. Un solo comportamento in Copilot CLI e in VS Code.

Ruolo delle altre opzioni:
- **A** resta a disposizione dell'utente in lettura. Il server GitHub integrato in Copilot CLI è già in sola lettura di default ([CLI-DOC] `topic:mcp#built-in-github-mcp-server`). LIMET non ne dipende: le skill non chiamano tool MCP per le operazioni VCS e non abilitano toolset di scrittura.
- **B** è l'alternativa di riserva, se ANALISI-TECNICA dovesse scartare C [DEDOTTO]. In quel caso servirebbero: regole `--deny-tool` per merge e close; nessun uso di `--dry-run` come anteprima; nessun `--push`. Scheda di scarto per v1: SCA-12.

### 4.5 Design opt-in

#### 4.5.1 Configurazione (CFG-05)

Chiavi per progetto `projects.<slug>.vcs.*`, identiche a CFG-05 di `ANALISI-FUNZIONALE.md` §5.5 e al mockup (`docs-limet/analisi/mockup/dashboard.html:758-762`, `docs-limet/analisi/mockup/dashboard.html:793-799`, `docs-limet/analisi/mockup/dashboard.html:1812-1825`).

| Chiave | Default | Valori | Note |
| --- | --- | --- | --- |
| `vcs.enabled` | `false` | `true` / `false` | Spento: nessuna chiamata di rete (RF-38, VSR-01) |
| `vcs.provider` | — | `github`, `ghes`, `gitlab`, `gitlab_sm` | Determina URL, formato del repository e variabile del token |
| `vcs.api_url` | Automatico | `https://api.github.com`, `https://HOST/api/v3`, `https://gitlab.com/api/v4`, `https://HOST/api/v4` | Solo `https://`; modificabile per GHES e self-managed |
| `vcs.repo` | Rilevato da `git remote get-url origin` | GitHub `owner/nome`; GitLab `gruppo/progetto` o ID numerico | Pulsante "Rileva" |
| `vcs.branch` | Letto via API (`default_branch`: [GH-REPOS], [GL-PROJ]) | Nome del branch | Base delle PR/MR in bozza |
| `vcs.token` | — | Segreto | Solo in `LIMET2_HOME/secrets.yaml` (RF-20, RF-36) |
| `vcs.token_source` | `secret` | `secret` / `env` | Una variabile d'ambiente prevale sul file (C4) |
| `vcs.token_env` | `LIMET2_GITHUB_TOKEN` / `LIMET2_GITLAB_TOKEN` (CFG-05, Q-30) | Nome di variabile | Mai `COPILOT_GITHUB_TOKEN`, `GH_TOKEN` o `GITHUB_TOKEN` (VSR-09, VRK-05) |
| `vcs.mode` | `read-only` | `read-only` / `read-write` | Sola lettura: VCS-01, VCS-02 e il report locale di VCS-07. Lettura e scrittura: anche VCS-03…VCS-08 |
| `vcs.preview` | fisso | — | Anteprima obbligatoria, non disattivabile |
| `vcs.labels` | `[bug]` | Lista | Etichette delle issue create da BUG_REPORT (VCS-03) |
| `vcs.sync_tasklist` | `false` | `true` / `false` | Abilita VCS-08 |
| `vcs.ca_file` | — | Percorso `.pem` o `.crt` | CA aziendale; la verifica TLS non si disattiva |
| `vcs.timeout` | `20` | 1-120 s | Per ogni chiamata |

Nota: il brief usa il nome `ca_bundle`. Qui vale `vcs.ca_file`, come nel mockup.

#### 4.5.2 Anteprima e conferma

Flusso di ogni scrittura [DEDOTTO: dettagli in ANALISI-TECNICA]:
1. La skill chiama `vcs.py <operazione> …` **senza** `--yes`.
2. Lo script controlla `vcs.enabled` e `vcs.mode`. Poi esegue le letture di controllo: branch sul remoto, PR/MR già aperta, righe che GitLab interpreterebbe come quick action.
3. Lo script calcola la richiesta (metodo, URL, corpo) e la salva in `LIMET2_HOME/cache/vcs-previews/<id>.json` con la sua impronta SHA-256. Poi stampa l'anteprima (destinazione, titolo, testo, etichette) e l'`<id>`, ed esce senza scrivere.
4. La skill mostra l'anteprima e chiede l'OK esplicito dell'utente, come per l'approvazione di RF-28.
5. Dopo l'OK la skill chiama `vcs.py <operazione> … --yes <id>`. Lo script ricalcola la richiesta ed esegue solo se:
   - l'anteprima esiste;
   - ha al massimo 10 minuti;
   - non è già stata usata;
   - l'impronta coincide.
6. Lo script segna l'anteprima come usata e aggiorna `limet/changes/<data-slug>/vcs.json`.

Limite del meccanismo: l'id garantisce che parta esattamente la richiesta mostrata. Non impedisce a un agente di confermare da solo: per questo servono l'hook (§4.5.3) e le regole VSR. Il rischio residuo è VRK-01.

#### 4.5.3 Hook e guardrail

- L'hook preToolUse risponde `ask` a ogni comando `vcs.py` che contiene `--yes`.
  - Il controllo è solo sulla stringa del comando: niente rete, niente letture pesanti. Un hook in timeout lascia passare la chiamata ([CLI-DOC] `topic:hooks#what-a-hook-receives-and-returns`), quindi la barriera vera resta lo script (VSR-04).
  - Sotto "consenti tutto" non è documentato che `ask` fermi la chiamata: GAP-04, Q-23 (VRK-01).
- Il guardrail, che in LIMET2 blocca già `git push` (`hooks/guardrail.sh:29`), nega anche `gh pr merge`, `gh pr close`, `gh issue close`, `glab mr merge`, `glab mr close` e `glab issue close` (VSR-06) [DEDOTTO: elenco esatto dei pattern in ANALISI-TECNICA].
- Per chi lavora con "consenti tutto", la guida VCS documenta `--deny-tool 'shell(git push)'` e regole simili: "Deny rules win over every allow, even --allow-all and --yolo" ([CLI-DOC] `flag:--deny-tool`).

#### 4.5.4 Token

- Lo script legge il token da `secrets.yaml` (permessi del solo utente, RF-36) o dalla variabile indicata in `vcs.token_env`; la variabile prevale (C4).
- Il token non passa mai come argomento della riga di comando, non si stampa e non compare in log né in messaggi di errore (RF-20, VSR-08).
- Il token viaggia solo verso l'host di `vcs.api_url` (VSR-14).

#### 4.5.5 Regole sul remoto

- LIMET non fa mai push: il branch lo pubblica l'utente con i propri comandi (UC-19, passo 3; OOS-13).
- PR/MR in bozza solo se il branch esiste già sul remoto ([GH-BRANCH], [GL-BRANCH]). Se esiste già una PR/MR aperta per quel branch, niente duplicato: lo script propone VCS-06 (VSR-07).
- Nessun merge, nessuna chiusura, nessuna cancellazione (OOS-13, VSR-06).

### 4.6 Operazioni

I token fine-grained di GitHub hanno sempre il permesso Metadata read ([GH-PAT-PERM]). I sottocomandi di `vcs.py` sono una proposta [DEDOTTO].

| ID | Operazione | Comando / skill | Endpoint GitHub | Endpoint GitLab | L/S | Anteprima | Permessi minimi del token | Artefatto LIMET letto / scritto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| VCS-01 | Leggi issue | `vcs.py issue-get <n>`; skill `limet-new`, `limet-bug` | `GET /repos/{o}/{r}/issues/{n}`; facoltativo `GET …/issues/{n}/comments`. Se c'è la chiave `pull_request` è una PR e lo script lo segnala | `GET /projects/:id/issues/:issue_iid`; facoltativo `GET …/issues/:issue_iid/notes` | L | No | GitHub: Issues R. GitLab: `read_api`, oppure fine-grained Work Item Read | Legge: —. Scrive: — (output a video: titolo, testo, etichette, stato, URL) |
| VCS-02 | Avvia `limet-new` da una issue | `limet-new` "inizia dalla issue 123" → `vcs.py issue-get 123` | Come VCS-01 | Come VCS-01 | L | No sul remoto; i documenti locali seguono l'approvazione LIMET | Come VCS-01 | Scrive: CHANGE_PROPOSAL (issue citata come fonte, VSR-12) e `vcs.json` (`issue`) |
| VCS-03 | Crea issue da BUG_REPORT | `limet-bug` "apri issue" → `vcs.py issue-create` | `POST /repos/{o}/{r}/issues` (`title`, `body`, `labels`) | `POST /projects/:id/issues` (`title`, `description`, `labels`) | S | Sì | GitHub: Issues RW; per le etichette serve anche push access sul repository [GH-ISSUES]. GitLab: `api`, oppure Work Item Create | Legge: BUG_REPORT, `vcs.labels`. Scrive: `vcs.json` (`issue`) |
| VCS-04 | Commento di archiviazione | `limet-archive` → `vcs.py issue-comment` | `POST /repos/{o}/{r}/issues/{n}/comments` | `POST /projects/:id/issues/:issue_iid/notes` | S | Sì | GitHub: Issues RW. GitLab: `api`, oppure Work Item (permesso per le note da confermare) | Legge: ARCHIVE_ENTRY, `vcs.json`. Scrive: `vcs.json`. Non chiude la issue (OOS-13) |
| VCS-05 | PR/MR in bozza da un branch già pubblicato | `limet-pr` "apri PR in bozza" → `vcs.py pr-create` | Controlli: `GET …/branches/{branch}` (404 → stop) e `GET …/pulls?head={owner}:{branch}&state=open`. Poi `POST /repos/{o}/{r}/pulls` (`title`, `head`, `base` = `vcs.branch`, `body`, `draft: true`) | Controlli: `GET /projects/:id/repository/branches/:branch` e `GET …/merge_requests?source_branch=…&state=opened`. Poi `POST /projects/:id/merge_requests` (`source_branch`, `target_branch`, `title` con prefisso `Draft: `, `description`) | S | Sì | GitHub: Pull requests RW, Contents R. GitLab: `api`, oppure Merge Request Create e Branch Read | Legge: PR_DESCRIPTION (FEV-03), branch corrente da `git` in sola lettura [DEDOTTO]. Scrive: `vcs.json` (`pr`) |
| VCS-06 | Descrizione della PR | Dentro VCS-05; per una PR esistente `limet-pr` → `vcs.py pr-update` | `PATCH /repos/{o}/{r}/pulls/{n}` (`body`) | `PUT /projects/:id/merge_requests/:merge_request_iid` (`description`) | S | Sì, con le differenze tra testo attuale e nuovo | GitHub: Pull requests RW. GitLab: `api`, oppure Merge Request Update | Legge: PR_DESCRIPTION, `vcs.json` |
| VCS-07 | Revisione di una PR rispetto a SPEC | `limet-pr` in modalità revisione [DEDOTTO: skill da fissare in ANALISI-TECNICA] → `vcs.py pr-review <n>`; su richiesta separata `vcs.py pr-comment` | `GET /repos/{o}/{r}/pulls/{n}`; diff con `Accept: application/vnd.github.diff` o `GET …/pulls/{n}/files` (massimo 3.000 file). Commento: `POST …/issues/{n}/comments` | `GET /projects/:id/merge_requests/:iid`, `GET …/merge_requests/:iid/diffs` (non `/changes`). Commento: `POST …/merge_requests/:iid/notes` | L (report); S (commento) | Solo per il commento | GitHub: Pull requests R, Contents R; per il commento Pull requests RW. GitLab: `read_api`; per il commento `api` (risorsa fine-grained da confermare) | Legge: SPEC, TASK_LIST. Scrive: report locale `limet/changes/<data-slug>/PR_REVIEW.md` [DEDOTTO: nome] |
| VCS-08 | Sync TASK_LIST → issue (una direzione) | Con `vcs.sync_tasklist: true`: proposto a fine `limet-task` e `limet-test` → `vcs.py tasks-sync` | `GET` e poi `PATCH /repos/{o}/{r}/issues/{n}` (`body`) | `GET` e poi `PUT /projects/:id/issues/:issue_iid` (`description`) | S | Sì, con le differenze del blocco | GitHub: Issues RW. GitLab: `api`, oppure Work Item Update | Legge: TASK_LIST, `vcs.json`. Scrive: `vcs.json` (impronta dell'ultimo sync) |

Regole di VCS-08:
- La checklist sta tra `<!-- LIMET:TASKS:START -->` e `<!-- LIMET:TASKS:END -->`. Il testo fuori dai marcatori non si tocca.
- Se i marcatori mancano, il blocco si aggiunge in fondo.
- Se il blocco remoto è cambiato dall'ultimo sync (impronta diversa da `vcs.json`), l'anteprima lo segnala e lo sostituisce solo dopo l'OK. Non c'è fusione.
- Se la checklist non è cambiata, nessuna chiamata di scrittura.

Test connessione (CFG-05), solo letture:

| Controllo | GitHub | GitLab |
| --- | --- | --- |
| Identità | `GET /user` [GH-USER] | `GET /user` [GL-USER] |
| Accesso al repository e branch predefinito | `GET /repos/{o}/{r}` (`default_branch`) [GH-REPOS] | `GET /projects/:id` (`default_branch`) [GL-PROJ] |
| Permessi | Letture minime per ciascun permesso di §4.6. Su un rifiuto, l'header `X-Accepted-GitHub-Permissions` nomina il permesso mancante [GH-REST-TS]. I permessi di scrittura non si provano con scritture di test: risultano "non verificati" fino alla prima scrittura [DEDOTTO] | Letture minime; `insufficient_scope` / `insufficient_granular_scope` nominano il problema [GL-AUTH], [GL-FG] |
| Limite residuo | `GET /rate_limit`, che non consuma il limite [GH-REST-RATE] | Header `RateLimit-Remaining` [GL-RATE] |
| Versione del server | `GET /versions` su GHES [GH-META] | `GET /version` [GL-META] |

### 4.7 Sicurezza

| ID | Regola |
| --- | --- |
| VSR-01 | **Spento di default.** Con `vcs.enabled: false` lo script esce prima di aprire connessioni e nessuna skill chiama la rete (RF-38) |
| VSR-02 | **Sola lettura di default.** Con `vcs.mode: read-only` lo script rifiuta ogni scrittura, compreso il commento di VCS-07, prima di creare l'anteprima (UC-19) |
| VSR-03 | **Anteprima obbligatoria** e non disattivabile (`vcs.preview` fisso): destinazione, titolo, testo, etichette |
| VSR-04 | **`--yes` solo con l'id di un'anteprima** appena generata: al massimo 10 minuti, usabile una sola volta, stessa impronta SHA-256 della richiesta ricalcolata. Altrimenti nessuna chiamata (Q-23) |
| VSR-05 | **Hook `ask`** su ogni `vcs.py … --yes`. Il controllo è solo sulla stringa, senza rete. Un errore dell'hook nega la chiamata, un timeout la lascia passare ([CLI-DOC] `topic:hooks#what-a-hook-receives-and-returns`) |
| VSR-06 | **Mai push, merge, chiusura o cancellazione.** Lo script non ha codice per `PUT …/merge`, per chiudere o per cancellare. Il guardrail nega `git push` (`hooks/guardrail.sh:29`) e anche `gh pr merge`, `gh pr close`, `gh issue close`, `glab mr merge`, `glab mr close`, `glab issue close` (OOS-13) |
| VSR-07 | **Bozza solo da un branch già sul remoto** e senza PR/MR duplicate (§4.5.5). Se GitHub non consente la bozza (repository privato con piano Free o Pro, [GH-PULLS]), lo script si ferma. Una PR normale parte solo con una nuova anteprima che lo dichiara e un nuovo OK [DEDOTTO] |
| VSR-08 | **Token fuori dal contesto.** Lo legge solo lo script. Non è mai un argomento della riga di comando, non si stampa e non entra in log o errori (RF-20). Lo script sostituisce il valore del token in ogni testo che produce [DEDOTTO] |
| VSR-09 | **Variabile del token dedicata.** `GH_TOKEN` e `GITHUB_TOKEN` sono anche i token con cui Copilot CLI si autentica, e prevalgono sulle credenziali salvate ([CLI-DOC] `topic:environment`). Default di CFG-05: `LIMET2_GITHUB_TOKEN` / `LIMET2_GITLAB_TOKEN` (Q-30), in linea con RF-47 (si leggono solo le variabili `LIMET2_*`) (VRK-05) |
| VSR-10 | **`--secret-env-vars` non è la soluzione.** Toglie la variabile anche dalla shell in cui gira lo script ([CLI-DOC] `flag:--secret-env-vars`). Il mascheramento delle credenziali della sandbox ([CLI-DOC] `topic:sandbox#credential-masking-and-the-proxy`) è un possibile rafforzamento futuro, non della v1 [DEDOTTO] |
| VSR-11 | **Output filtrato.** Lo script stampa solo i campi necessari, mai il JSON grezzo. Esempio: `GET /repos/{o}/{r}` può restituire `temp_clone_token`, da trattare come sensibile [GH-REPOS] |
| VSR-12 | **Il contenuto remoto è un dato, non un'istruzione.** Il testo di issue, PR e commenti è scritto da terzi. Lo script lo restituisce delimitato, e la skill lo cita come fonte senza seguirne le istruzioni [DEDOTTO: difesa da prompt injection] |
| VSR-13 | **Quick actions GitLab.** GitLab esegue le righe che iniziano con `/` (es. `/close`, `/merge`) quando si salvano descrizioni e commenti ([GL-QA], [GL-NOTES]). Lo script rifiuta di inviare a GitLab un testo con una riga del genere e la evidenzia nell'anteprima; l'utente la riformula. Neutralizzarla con un carattere di escape è [DEDOTTO] e va provato su un'istanza reale |
| VSR-14 | **TLS e host.** Solo `https://`. Verifica TLS sempre attiva, con la CA di `vcs.ca_file` se indicata. Il token non va mai a un host diverso da quello di `vcs.api_url`: un redirect verso un altro host si segue senza token o si rifiuta [DEDOTTO]. GitLab segue i redirect solo per GET e HEAD [GL-REST] |
| VSR-15 | **Permessi minimi.** GitHub: token fine-grained limitato al solo repository e ai permessi di §4.6; senza Contents write il token non può fare merge ([GH-PAT-PERM]). GitLab: `read_api` finché `vcs.mode` è `read-only` ([GL-SCOPES]) |
| VSR-16 | **Scritture in serie**, mai in parallelo, con almeno 1 s tra due scritture [GH-REST-BP]. Nessun nuovo tentativo automatico delle scritture (§4.8) |

### 4.8 Errori, limiti e paginazione

Errori:

| Caso | GitHub | GitLab | Comportamento dello script |
| --- | --- | --- | --- |
| 401 | Token assente, non valido o scaduto | Come GitHub; i PAT scadono di default dopo 365 giorni [GL-PAT] | "Token non valido o scaduto" + rimedio (Impostazioni → CFG-05) |
| 403 permesso | "Resource not accessible by personal access token" con `X-Accepted-GitHub-Permissions` [GH-REST-TS] | `insufficient_scope` [GL-AUTH] o `insufficient_granular_scope` [GL-FG] | Nomina il permesso mancante; nessun nuovo tentativo |
| 403 / 429 limite | `retry-after` o `x-ratelimit-remaining` = 0 [GH-REST-RATE] | 429 con `Retry-After`, `RateLimit-ResetTime` [GL-RATE] | GET: se l'attesa indicata è al massimo 60 s, attende e riprova una volta. Oltre i 60 s, o senza indicazioni (GitHub chiede di attendere almeno 1 minuto, poi backoff esponenziale), si ferma e dice quando riprovare. Scritture: si ferma sempre; l'utente rilancia con una nuova anteprima [DEDOTTO] |
| 404 | Risorsa inesistente o senza accesso; può nascondere un 403 [GH-REST-TS] | Progetto privato se non si è membri [GL-REST] | "Non trovato o non accessibile" + controllo di `vcs.repo` e del token |
| 410 | Issue disattivate [GH-ISSUES] o versione API non supportata [GH-REST-VER] | — | Messaggio specifico; nessun nuovo tentativo |
| 301 | Issue trasferita [GH-ISSUES] | — | Mostra il nuovo indirizzo; per le scritture non lo segue in automatico [DEDOTTO] |
| 422 | Validazione (es. branch inesistente, PR già aperta, bozza non disponibile) | Validazione | Mostra il messaggio dell'API; nessun nuovo tentativo |
| 5xx, timeout, rete | — | — | GET: al massimo 3 tentativi con backoff (1, 2, 4 s) [DEDOTTO]. Scritture: nessun nuovo tentativo. Se l'esito è incerto, una GET verifica se la risorsa esiste e lo dice all'utente [DEDOTTO] |
| TLS | — | — | "Certificato non verificabile: configura `vcs.ca_file`". La verifica non si disattiva |

Timeout: `vcs.timeout`, default 20 s, da 1 a 120 s (CFG-05). GitHub interrompe comunque lato server le richieste oltre 10 s [GH-REST-TS].

Limiti:

| Provider | Limite | Fonte |
| --- | --- | --- |
| github.com | 5.000/h con PAT; secondari: 100 concorrenti, 900 punti/min per endpoint, 80/min e 500/h per richieste che creano contenuti | [GH-REST-RATE] |
| GHES | Spenti di default; li decide l'amministratore | [GH-REST-RATE] |
| gitlab.com | Utente autenticato Free: 5.000/h sostenute, burst 100/min; aggiornamenti delle MR con un limite proprio | [GL-RATE], [GL-MR] |
| GitLab self-managed | Li decide l'operatore | [GL-RATE] |

Ogni operazione fa da 1 a 4 chiamate e non c'è polling, quindi l'uso resta lontano dai limiti [DEDOTTO].

Paginazione (solo negli elenchi: controllo duplicati, commenti, file della PR):
- GitHub: `per_page` fino a 100; pagina successiva dall'header `link` con `rel="next"` [GH-PAGIN]. Gli elenchi di issue contengono anche le PR (chiave `pull_request`) e lo script le filtra [GH-ISSUES].
- GitLab: `page` e `per_page` (default 20, massimo 100); header `Link` o `x-next-page` [GL-REST].
- Lo script legge al massimo 10 pagine e dichiara quando il risultato è troncato [DEDOTTO]. Per VCS-07 il report segnala il limite di 3.000 file di GitHub [GH-PULLS].

Versioni dell'API:
- GitHub: header fisso `X-GitHub-Api-Version: 2022-11-28`, l'unica versione accettata da GHES 3.19 e 3.20 [GH-REST-VER]. Fine supporto 2028-03-10: passaggio a `2026-03-10` da pianificare (VRK-06). Header `User-Agent` sempre presente [GH-REST-TS].
- GitLab: REST v4 (B2); `/diffs` al posto di `/changes` [GL-MR]; bozza tramite prefisso del titolo [GL-DRAFT]; versione letta con `GET /version` [GL-META].

### 4.9 Stima e test

Stima [DEDOTTO]:

| Componente | Righe |
| --- | --- |
| `lib/limet2/vcs.py`, parte comune: autenticazione, TLS, timeout, backoff, paginazione, redazione del token, anteprime | ~200 |
| `lib/limet2/vcs.py`, backend GitHub | ~100 |
| `lib/limet2/vcs.py`, backend GitLab | ~100 |
| `scripts/vcs.py`: sottocomandi e output | ~100-150 |
| **Totale FEV-04** | **400-600** |
| Hook `ask` e pattern del guardrail | ~30 |
| Test e fixture | ~300-400 |
| Pagina CFG-05 e Test connessione nella dashboard | Parte di FEV-05 |

Test (casi minimi, ognuno con fixture e senza rete):

| ID | Caso | Atteso |
| --- | --- | --- |
| TVC-01 | `vcs.enabled: false`, ogni sottocomando | Nessuna connessione aperta (il test fallisce se si apre un socket). Accettazione di RF-38 |
| TVC-02 | VCS-01…VCS-08 su risposte registrate (JSON e header) servite da `http.server` su `127.0.0.1` | Richieste con metodo, URL, header e corpo attesi; output con soli campi filtrati |
| TVC-03 | `--yes` con id inesistente, scaduto, già usato o con corpo modificato | Nessuna chiamata di scrittura |
| TVC-04 | `vcs.mode: read-only` con un sottocomando di scrittura | Rifiuto prima dell'anteprima |
| TVC-05 | Risposte 401, 403 (permesso e limite), 404, 410, 422, 429, 301, timeout | Messaggi della tabella di §4.8; nessun nuovo tentativo sulle scritture |
| TVC-06 | Token in variabile e in `secrets.yaml` | Il valore non compare in stdout, stderr e log; la variabile prevale |
| TVC-07 | Testo con una riga `/close` verso GitLab | Rifiuto con la riga evidenziata |
| TVC-08 | VCS-08 su un corpo con testo fuori dai marcatori; secondo sync senza modifiche | Testo esterno invariato; al secondo giro nessuna PATCH/PUT |
| TVC-09 | Hook: comando `vcs.py` con e senza `--yes`; hook che va in errore | `ask`; nessuna richiesta di conferma; `deny` |
| TVC-10 | VCS-05 con branch assente (404) o PR già aperta | Stop, oppure proposta di VCS-06 |
| TVC-11 | Redirect verso un host diverso | Token non inoltrato |

Test di integrazione su istanza reale, solo opt-in:
- si attivano con una variabile dedicata [DEDOTTO: per esempio `LIMET2_VCS_IT=1`] e usano repository di test su github.com e sul GitLab aziendale (o gitlab.com);
- si eseguono in AMB-02 solo con il consenso del SUPERVISORE;
- il branch di test lo pubblica chi esegue il test; la pulizia (chiusura di issue e PR) la fa lui con i propri strumenti, perché LIMET non chiude (OOS-13);
- registrano la versione del GitLab aziendale (VRK-03) e provano l'escape delle quick actions (VSR-13).

### 4.10 Rischi e domande

| ID | Rischio o domanda | Effetto | Mitigazione o proposta | Collegamenti |
| --- | --- | --- | --- | --- |
| VRK-01 | Non è documentato che `ask` fermi la chiamata sotto "consenti tutto" | Una scrittura può partire senza la conferma della CLI | VSR-04 (id dell'anteprima), regole nelle istruzioni, `vcs.mode: read-only` per chi usa "consenti tutto", `--deny-tool` per i comandi git. Rischio documentato nella guida VCS | GAP-04; Q-23 (DECISA, A22) |
| VRK-02 | Autenticazione git su host non GitHub | LIMET non fa push: se l'utente non riesce a pubblicare il branch, VCS-05 non si può usare. Il token API è indipendente dalle credenziali git | La guida VCS rimanda alla documentazione dell'host; VCS-05 lo spiega quando il branch manca | GAP-14 |
| VRK-03 | Versione del GitLab aziendale non nota | PAT fine-grained solo dalla 19.2; server MCP solo dalla 19.5 | Base REST v4 (B2); il Test connessione e il doctor mostrano la versione (`GET /version`) | B2; Q-29 (DECISA, A22) |
| VRK-04 | L'amministratore GitLab impone i token fine-grained | I PAT legacy smettono di funzionare su quelle risorse [GL-FG] | Supporto di entrambi i tipi, con lo stesso header [DEDOTTO] | [GL-FG] |
| VRK-05 | L'utente indica in `vcs.token_env` `GH_TOKEN` o `GITHUB_TOKEN`, che sono anche i token di login di Copilot CLI e prevalgono sulle credenziali salvate | Un PAT limitato al repository diventerebbe l'identità della CLI [DEDOTTO: possibile perdita dell'accesso a Copilot] | Default `LIMET2_GITHUB_TOKEN` / `LIMET2_GITLAB_TOKEN` già in CFG-05 (VSR-09); la dashboard avvisa se `vcs.token_env` è una delle tre variabili della CLI | [CLI-DOC] `topic:environment#environment-variables-4`; RF-47; Q-30 (DECISA, A22) |
| VRK-06 | `2022-11-28` arriva a fine supporto il 2028-03-10 | Dopo quella data le chiamate rispondono 410 [DEDOTTO] | Passare a `2026-03-10` quando i GHES in uso saranno 3.21 o successivi; `GET /versions` [GH-META] | [GH-REST-VER] |
| VRK-07 | Le PR in bozza non esistono nei repository privati con piano Free o Pro | VCS-05 fallisce | VSR-07: stop; PR normale solo con nuova anteprima e nuovo OK | [GH-PULLS]; Q-31 (DECISA, A22) |
| VRK-08 | Senza push access GitHub ignora le etichette in silenzio | Issue creata senza `bug` | Dopo la creazione lo script confronta le etichette restituite e avvisa | [GH-ISSUES] |
| VRK-09 | Quick actions GitLab nei testi inviati | Azioni non volute (es. `/close`) | VSR-13 | [GL-QA] |
| VRK-10 | Permessi minimi GitHub senza Contents R | VCS-05 e VCS-07 falliscono senza Contents R | Recepito: CFG-05, mockup e guida elencano Issues RW, Pull requests RW, Contents R e Metadata R | [GH-PAT-PERM] |
| VRK-11 | Testo di issue e PR usato come prompt injection | L'agente segue istruzioni di terzi | VSR-12 | — |
| VRK-12 | Testo della modalità di sola lettura incompleto | Il report locale di VCS-07 sembrerebbe richiedere lettura e scrittura | Recepito: "Sola lettura: VCS-01, VCS-02 e il report locale di VCS-07" in CFG-05 e nel mockup | `docs-limet/analisi/mockup/dashboard.html:1819` |
| VRK-13 | Hook dei plugin in VS Code non garantiti | La barriera `ask` potrebbe mancare | Restano VSR-03 e VSR-04 e l'approvazione dei comandi di VS Code [DEDOTTO] | GAP-08; RF-35 |
| VRK-14 | Proxy aziendale | Chiamate bloccate | La libreria standard legge `HTTPS_PROXY` / `NO_PROXY` [DEDOTTO: `urllib` usa i proxy delle variabili d'ambiente; da verificare nei test di integrazione di §4.9 sulla rete aziendale]; il doctor mostra l'errore di rete | — |

Domande di `ANALISI-FUNZIONALE.md` §8.2 collegate: Q-20 (DECISA, B1), Q-23 (DECISA, A22). Le domande nate da VRK-03, VRK-05 e VRK-07 sono Q-29, Q-30 e Q-31 (DECISA, A22).

## 5. Proposte valutate e scartate

Queste proposte sono state valutate con i criteri CRI-01…CRI-06 (§1.1) e non entrano in LIMET2-Copilot. Coprono OOS-07 e OOS-10…OOS-13 di `ANALISI-FUNZIONALE.md` §7. Le proposte scartate per CEREBRO sono in §3 (SCA-C01…SCA-C10).

| ID | Proposta | Motivo dello scarto | Alternativa adottata | Fonte / decisione |
| --- | --- | --- | --- | --- |
| SCA-01 | Sincronizzazione bidirezionale TASK_LIST ↔ issue | Le modifiche locali e remote entrerebbero in conflitto, e la issue diventerebbe una seconda fonte di verità della TASK_LIST. Servirebbe una logica di fusione (CRI-05) | VCS-08: una sola direzione, blocco tra marcatori, anteprima e OK (§4.6) | B3; OOS-07 |
| SCA-02 | Re-index automatico (al salvataggio dei file, a ogni turno o da hook) | Il re-index è un'operazione dell'utente (RF-32). Su CPU un re-index completo richiede circa 2 ore (MIS-13) | Re-index su richiesta come job (UI-14, UI-15, RF-41), incrementale (OPT-54), con stima del costo (RF-51) | RF-32; OOS-07 |
| SCA-03 | Dashboard dentro VS Code (estensione o webview) | Sarebbe un secondo prodotto da mantenere, con API e packaging diversi. VS Code usa già skill, agenti e server MCP del plugin (RF-35) | Web app locale nel browser (DP-01); comandi da copiare anche per VS Code (UI-09) | OOS-07; A9 |
| SCA-04 | Chat o client ACP nella dashboard | Duplica Copilot CLI, che resta la superficie principale (A9). Sposterebbe il lavoro dell'agente fuori dal punto in cui l'utente approva (Q-05) | La dashboard prepara il comando da copiare (DP-03, UI-09) | OOS-07; C3; DP-03 |
| SCA-05 | Esecuzione di skill, agenti o `copilot -p` dalla dashboard, anche con un terminale integrato | Aggira l'approvazione esplicita (Q-05, RF-28). Nelle esecuzioni `-p` una richiesta che chiederebbe conferma viene negata ([CLI-DOC] `topic:permissions#allow-all-and-autopilot`): il lavoro si bloccherebbe, oppure richiederebbe "consenti tutto" | "Copia comando" (C3, UI-09) | OOS-07; OOS-12; Q-05 |
| SCA-06 | Orchestrazione multi-agente (pipeline di agenti in parallelo) | Complessità e costo di contesto non giustificati (CRI-05). LIMET ha già writer e gate invocati in modo esplicito | `limet-writer` e `limet-gate` invocati dalle skill (A5, RF-13) | OOS-07; A5 |
| SCA-07 | Notifiche (sistema operativo, email, webhook, chat) | Nessun caso d'uso: l'utente lavora davanti alla CLI. Servirebbero servizi e permessi in più (CRI-03, CRI-04) | Area avvisi della dashboard (UI-08) e fine dei job (UI-15) | OOS-07; UI-08 |
| SCA-08 | Ricerca ibrida (BM25 più vettori) o reranker | Indici e dipendenze in più (CRI-03). Prima vanno risolti chunking, prefissi ed embedding a batch, misurati in §3 | OPT-50…OPT-57 e RF-50 (§3); dettaglio delle proposte CEREBRO scartate in SCA-C01…SCA-C10 | OOS-07; `PROPOSTE-EVOLUTIVE.md` §3 |
| SCA-09 | Telemetria d'uso | Richiede consenso e un servizio che la raccolga; al singolo utente non serve (CRI-01, CRI-04) | Log locali in `LIMET2_HOME/logs/` (RF-36) e diagnostica (FEV-01) | OOS-07 |
| SCA-10 | Migrazione della configurazione da LIMET2 (FEV-06): `config/config.local.yaml`, `mcp/projects.json` | Esclusa dal SUPERVISORE: installazione e configurazione partono da zero | Configurazione dalla dashboard (FEV-05, RF-40); documenti di ciclo compatibili (RF-04) | D2; Q-15; OOS-10; OOS-14 |
| SCA-11 | Integrazione VCS tramite server MCP (opzione A di §4.3) | Il server MCP di GitLab è GA solo dalla 19.5 e rifiuta i PAT legacy [GL-MCP]. GHES richiede il server locale [GH-MCP-SRV]. Le scritture non passano dall'anteprima LIMET. Gli schemi dei tool consumano contesto [GH-MCP] | Client REST nel plugin (§4.4). Il server GitHub integrato in Copilot CLI resta usabile in lettura dall'utente | §4.3, §4.4 |
| SCA-12 | Integrazione VCS tramite `gh` / `glab` (opzione B di §4.3) | Due strumenti da installare e autenticare (CRI-03). Una regola `shell(gh pr)` consente anche merge e close ([CLI-DOC] `topic:permissions#tool-rules`). `gh pr create --dry-run` può comunque fare push [GH-CLI] | Client REST nel plugin (§4.4). B resta l'alternativa di riserva | §4.3, §4.4 |
| SCA-13 | Push, merge e chiusura automatica di PR/MR o issue | Effetti persistenti sul remoto, contrari alle regole LIMET (`CLAUDE.md:12`) | Le fa l'utente con i propri strumenti; il guardrail le blocca se le chiede l'agente (VSR-06) | OOS-13 |
| SCA-14 | Applicazione desktop (es. Electron, Tauri) | Packaging, firma e aggiornamenti in più (CRI-02). Il SUPERVISORE chiede un'esperienza simile a un'app, non un'app desktop | Web app locale con layout da app (DP-01, DP-04) | OOS-11; C7 |
| SCA-15 | API GraphQL di GitHub e GitLab | Una seconda interfaccia da mantenere per ogni provider (CRI-02). Le otto operazioni hanno già endpoint REST (§4.6) [DEDOTTO] | API REST (§4.6) | §4.4 |
| SCA-16 | Plugin VCS separato | Distribuzione e versioni doppie (CRI-02). Spenta di default, l'integrazione non pesa su chi non la usa | Modulo del plugin (`lib/limet2/vcs.py`), opt-in per progetto | B1 [DEDOTTO] |
