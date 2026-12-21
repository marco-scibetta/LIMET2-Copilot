# Scenari e copertura

## Metodo {#scenari-metodo}

Ogni scenario ha tipo:

- **N** normale;
- **E** errore o rifiuto di input/permesso;
- **R** ripristino di servizio, job o stato;
- **T** trasversale: installazione, aggiornamento, multi-progetto o integrazione.

La matrice deriva dalle fonti approvate, dai test e dalle operazioni VCS. Una riga
può raggruppare più requisiti quando descrive un'unica procedura osservabile.

## Matrice di copertura {#scenari-matrice}

| SCN | tipo | UC | RF | TST | PG | stato |
| --- | --- | --- | --- | --- | --- | --- |
| SCN-001 | N | UC-22 | RF-52 | TST-27, TST-28 | PG-01 | implementato nel Playground |
| SCN-002 | N | UC-10, UC-22 | RF-50, RF-52 | TST-21, TST-27 | PG-02 | implementato nel Playground |
| SCN-003 | T | UC-10, UC-11, UC-22 | RF-27, RF-50, RF-52 | TST-02, TST-21 | PG-03 | implementato nel Playground |
| SCN-004 | R | UC-22 | RF-52 | TST-27, TST-28 | PG-04 | reset ripetibile |
| SCN-005 | E | UC-09, UC-22 | RF-47, RF-52 | TST-27 | PG-05 | redirect rifiutato |
| SCN-006 | R | UC-22 | RF-52 | TST-28 | PG-06 | remove/tombstone |
| SCN-007 | N | UC-13, UC-20 | RF-01, RF-30, RF-33, RF-34, RF-36, RF-47, RF-48 | TST-12, TST-13, TST-18 | — | installazione verificata |
| SCN-008 | E | UC-13, UC-20 | RF-02, RF-30, RF-36, RF-37, RF-48 | TST-11, TST-12 | — | prerequisito/configurazione rifiutati |
| SCN-009 | R | UC-13, UC-20 | RF-02, RF-16, RF-34, RF-36, RF-48 | TST-12, TST-18 | — | sync/repair/uninstall |
| SCN-010 | N | UC-02, UC-03, UC-04, UC-06, UC-17, UC-18 | RF-03, RF-04, RF-13, RF-14, RF-17, RF-19, RF-21, RF-23, RF-28, RF-44, RF-45 | TST-17, TST-19 | — | ciclo normale |
| SCN-011 | E | UC-02, UC-03, UC-05 | RF-05, RF-06, RF-07, RF-12, RF-25, RF-28 | TST-03, TST-17 | — | guardia/approvazione |
| SCN-012 | R | UC-04, UC-05, UC-06, UC-07, UC-17, UC-18 | RF-08, RF-09, RF-10, RF-11, RF-12, RF-23, RF-44, RF-45 | TST-17, TST-19 | — | ripresa dopo errore o pausa |
| SCN-013 | N | UC-08, UC-09, UC-12, UC-15, UC-16 | RF-18, RF-19, RF-20, RF-39, RF-40, RF-41, RF-42, RF-43 | TST-09, TST-17 | — | UI-01…UI-20; CFG-01…CFG-08 |
| SCN-014 | E | UC-08, UC-09, UC-12, UC-15, UC-16 | RF-18, RF-20, RF-39, RF-40, RF-42, RF-43 | TST-09, TST-17 | — | input/token/path non validi |
| SCN-015 | R | UC-08, UC-15 | RF-16, RF-18, RF-39, RF-41, RF-42 | TST-09, TST-17 | — | job interrotto, stato recuperato |
| SCN-016 | N | UC-10, UC-11, UC-12, UC-15 | RF-15, RF-22, RF-27, RF-31, RF-32, RF-50, RF-51 | TST-02, TST-08, TST-21 | — | ingest, ricerca, linked |
| SCN-017 | E | UC-10, UC-11, UC-12, UC-15 | RF-15, RF-27, RF-47, RF-50 | TST-02, TST-08 | — | collection/servizio/modello errato |
| SCN-018 | R | UC-10, UC-15 | RF-16, RF-31, RF-32, RF-36, RF-50, RF-51 | TST-08, TST-21 | — | re-index e stale manifest |
| SCN-019 | N | UC-16 | RF-15, RF-20, RF-40 | TST-06, TST-17 | — | connessione DB read-only |
| SCN-020 | E | UC-16 | RF-20, RF-27, RF-40, RF-42 | TST-06, TST-17 | — | SQL/secret/timeout rifiutato |
| SCN-021 | R | UC-16 | RF-16, RF-20, RF-36, RF-40 | TST-06 | — | password o database ripristinato |
| SCN-022 | N | UC-19 | RF-38 | TST-24 | — | VCS-01, VCS-02, VCS-07 |
| SCN-023 | E | UC-19 | RF-38 | TST-24 | — | VCS spento/token/permessi/piano |
| SCN-024 | R | UC-19 | RF-38 | TST-24 | — | preview VCS-03…VCS-06, VCS-08 |
| SCN-025 | N | UC-14 | RF-37, RF-50, RF-51 | TST-17, TST-21 | — | doctor: uv/data-dir/venv/config/qdrant/ollama/graphify/plugin/project/db/vcs/search/instructions |
| SCN-026 | R | UC-14 | RF-37, RF-50, RF-51 | TST-17, TST-21 | — | doctor: coexistence/foreign-graphify/foreign-qdrant/foreign-dotenv/foreign-env-qdrant_url/foreign-env-ollama_url/foreign-env-embedding_model/foreign-env-project/home |
| SCN-027 | N | UC-12 | RF-05, RF-06, RF-07, RF-08, RF-09, RF-10, RF-11, RF-12, RF-24, RF-25, RF-29 | TST-03, TST-17 | — | hook e guardrail corretti |
| SCN-028 | E | UC-12 | RF-05, RF-06, RF-07, RF-24, RF-25 | TST-03 | — | input malformato/duplice edit |
| SCN-029 | R | UC-12 | RF-08, RF-11, RF-12, RF-25, RF-29 | TST-03, TST-17 | — | coda change log/compattazione |
| SCN-030 | N | UC-13 | RF-05, RF-15, RF-35, RF-44 | TST-23 | — | UI-19, UI-20; VS Code agent mode |
| SCN-031 | E | UC-13 | RF-05, RF-24, RF-35 | TST-23 | — | hook o MCP mancanti in VS Code |
| SCN-032 | T | UC-09, UC-10, UC-11, UC-13, UC-15 | RF-26, RF-27, RF-30, RF-31, RF-32, RF-35 | TST-19, TST-23 | — | multi-progetto/workspace/target |
| SCN-033 | T | UC-13, UC-20 | RF-16, RF-20, RF-33, RF-34, RF-36, RF-47 | TST-13, TST-18 | — | update, home, componenti integrati |
| SCN-034 | T | UC-08, UC-15 | RF-18, RF-39, RF-40, RF-41, RF-42, RF-43 | TST-09, TST-15 | — | documenti/jobs/UI e sicurezza |
| SCN-035 | N | UC-14 | RF-37, RF-44, RF-45 | TST-17 | — | status/doctor/PR offline |
| SCN-036 | T | UC-10, UC-15 | RF-50, RF-51 | TST-02, TST-21 | — | prestazioni e stima Re-index |
| SCN-037 | T | UC-19 | RF-38 | TST-24 | — | GHES/GitLab self-managed: non riproducibile localmente, rimane documentato |
| SCN-038 | T | UC-13, UC-20 | RF-01, RF-02, RF-30, RF-48 | TST-12, TST-18 | — | installazione reale/macchina pulita: eseguito in CI |

## Dettagli osservabili {#scenari-dettagli}

### SCN-001 — Playground isolato {#scn-001}
N. Precondizione: porte e setup pronti. Verifica: manifest ready, 6434/8788, due progetti.

### SCN-002 — Indicizzazione PG Shop {#scn-002}
N. Precondizione: PG-01. Verifica: tre sorgenti e tre chunk nel baseline.

### SCN-003 — Ricerca collegata {#scn-003}
T. Precondizione: `pg_shop` e `pg_lib` indicizzati. Verifica: almeno un risultato per progetto.

### SCN-004 — Reset dopo modifica {#scn-004}
R. Precondizione: file PG modificato. Verifica: albero, registry e launcher tornano al baseline.

### SCN-005 — Config protetta {#scn-005}
E. Precondizione: dashboard Playground. Verifica: `infra.qdrant.url` resta 6434 e il campo è read-only.

### SCN-006 — Remove {#scn-006}
R. Precondizione: servizi fermi. Verifica: target, lock e marker rimossi senza cambiare la home principale.

### SCN-007 — Installazione {#scn-007}
N. Precondizione: Copilot, Git e uv. Verifica: plugin elencato, setup completato, doctor coerente.

### SCN-008 — Prerequisito errato {#scn-008}
E. Precondizione: tool/porta/config non valido. Verifica: causa, rimedio e nessuna scrittura.

### SCN-009 — Aggiornamento/riparazione {#scn-009}
R. Precondizione: marker ambiente non allineato. Verifica: sync/repair ripristina il componente e conserva i dati.

### SCN-010 — Ciclo normale {#scn-010}
N. Precondizione: modifica approvata. Verifica: task, diff, prove e registro coerenti.

### SCN-011 — Guardrail {#scn-011}
E. Precondizione: comando persistente/distruttivo. Verifica: deny o stop esplicito senza side effect.

### SCN-012 — Ripresa ciclo {#scn-012}
R. Precondizione: task in corso o compattazione. Verifica: stato, decisioni e prossimo passo ricostruiti.

### SCN-013 — Dashboard {#scn-013}
N. Precondizione: home valida. Verifica: UI-01…UI-20 e CFG-01…CFG-08 accessibili e coerenti.

### SCN-014 — Input dashboard {#scn-014}
E. Precondizione: token/path/campo non valido. Verifica: 400/401/422 senza scrittura.

### SCN-015 — Job recuperabile {#scn-015}
R. Precondizione: job interrotto. Verifica: reconcile o cancel e stato non ambiguo.

### SCN-016 — Ricerca collegata {#scn-016}
N. Precondizione: più progetti indicizzati. Verifica: progetto e source in ogni risultato.

### SCN-017 — CEREBRO degradato {#scn-017}
E. Precondizione: collection, Ollama o Qdrant errato. Verifica: errore separato e nessun fallback esterno.

### SCN-018 — Re-index ripreso {#scn-018}
R. Precondizione: file cambiato. Verifica: riuso dei chunk invariati e manifest aggiornato.

### SCN-019 — DB read-only {#scn-019}
N. Precondizione: DB attivo e segreto valido. Verifica: `SELECT 1` e limite righe.

### SCN-020 — DB rifiutato {#scn-020}
E. Precondizione: DDL/DML o secret assente. Verifica: rifiuto prima dell'esecuzione.

### SCN-021 — DB ripristino {#scn-021}
R. Precondizione: credenziale o host corretto. Verifica: test torna OK senza cambiare schema.

### SCN-022 — VCS sola lettura {#scn-022}
N. Precondizione: VCS attivo con token R. Verifica: VCS-01/02/07 restituiscono dati.

### SCN-023 — VCS rifiuta permessi {#scn-023}
E. Precondizione: VCS spento, token scarso o branch assente. Verifica: nessuna rete/scrittura.

### SCN-024 — Preview VCS {#scn-024}
R. Precondizione: preview valida. Verifica: single-use, impronta e apply esplicito per VCS-03…08.

### SCN-025 — Doctor completo {#scn-025}
N. Precondizione: servizi raggiungibili. Verifica: i check attesi riportano causa o OK.

### SCN-026 — Doctor degradato {#scn-026}
R. Precondizione: un servizio fermo. Verifica: rimedio corretto e nessuna modifica.

### SCN-027 — Hook normale {#scn-027}
N. Precondizione: progetto attivo. Verifica: contesto, reminder e una sola riga change log.

### SCN-028 — Hook payload errato {#scn-028}
E. Precondizione: JSON o comando non valido. Verifica: fail-safe per errore, deny solo per regola.

### SCN-029 — Hook recovery {#scn-029}
R. Precondizione: edit accodato o compact. Verifica: coda applicata e checkpoint leggibile.

### SCN-030 — VS Code {#scn-030}
N. Precondizione: plugin rilevato. Verifica: skill, agenti, MCP e root attiva.

### SCN-031 — VS Code degradato {#scn-031}
E. Precondizione: evento non supportato. Verifica: limite dichiarato, nessuna falsa conferma.

### SCN-032 — Multi-progetto {#scn-032}
T. Precondizione: progetti collegati/workspace. Verifica: slug e root corretti, nessun percorso relativo ambiguo.

### SCN-033 — Home e update {#scn-033}
T. Precondizione: plugin aggiornato e `LIMET2_HOME` impostato. Verifica: stato integro e componenti integrati.

### SCN-034 — Dashboard sicura {#scn-034}
T. Precondizione: richiesta locale/ostile. Verifica: token, Host, CORS e path confinement.

### SCN-035 — Status e PR offline {#scn-035}
N. Precondizione: ciclo completo. Verifica: percentuale, prossimo task e PR_DESCRIPTION senza rete.

### SCN-036 — Costo Re-index {#scn-036}
T. Precondizione: stima nota. Verifica: conferma sopra soglia e nessuna conferma sotto.

### SCN-037 — Provider non riproducibile {#scn-037}
T. GHES e GitLab self-managed reali richiedono istanze/token aziendali; si conserva il caso, non si inventa il collaudo.

### SCN-038 — Macchina pulita {#scn-038}
T. Il setup completo si verifica su una macchina pulita CI; Ollama reale o installazione plugin completa resta nel report TST-28.

## Esclusioni motivate {#scenari-esclusioni}

- **UC-01**: installazione della versione precedente, non applicabile a LIMET2-Copilot.
- **UC-21**: sviluppo del progetto, non scenario utente del plugin.
- **RF-46**: optimizzazioni interne non formano un requisito visibile distinto; sono coperte da test tecnici TST-01…TST-26.
- **RF-49**: ambiente di sviluppo AMB-02; non è un flusso dell'installazione utente.

Gli scenari reali GHES, GitLab self-managed, download Ollama, login Copilot e
plugin installato sono registrati in TST-28 quando eseguiti; fino ad allora lo
stato resta “documentato”, non “superato”.

## Casi d'uso collegati al Playground {#scenari-casi-uso}

### UC-09 — Collegare due progetti {#uc-09}

Il progetto attivo può includere un progetto collegato e usare i risultati della
ricerca con origine esplicita.

### UC-10 — Re-index documentazione {#uc-10}

L'utente avvia Re-index e controlla stato, sorgenti, chunk e cambiamenti del
manifest.

### UC-22 — Esercitarsi nel Playground {#uc-22}

Il launcher apre una sessione isolata; init/reset/remove e gli esercizi PG-xx
operano soltanto nella cartella dedicata.
