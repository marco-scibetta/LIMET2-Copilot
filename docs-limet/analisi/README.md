# LIMET2-Copilot — Documentazione di analisi

> Punto d'ingresso dei documenti di analisi per il porting di **LIMET2** (plugin per Claude Code,
> `C:\Progetti\VSC\LIMET2\`, commit `7e66ac5c769bfc74fb0ff848ba13e1253de8b44e`) a **LIMET2-Copilot**:
> un plugin per **GitHub Copilot CLI** (usabile anche in VS Code agent mode), installabile da un
> **repository git**, con CEREBRO e Graphify **integrati** e **nessuna dipendenza da Claude Code**.
> I documenti servono al **SUPERVISORE** per approvare e al **vecchio LIMET** (`C:\Progetti\VSC\LIMET\`)
> come input per generare i documenti LIMET del nuovo progetto. In questa fase **non si implementa**
> nulla: LIMET2 è stato letto in sola lettura e la cartella `LIMET2-Copilot\` contiene solo `docs\`.

## Indice

| § | Sezione |
| --- | --- |
| 1 | [Documenti](#1-documenti) |
| 2 | [Ordine di lettura](#2-ordine-di-lettura) |
| 3 | [Dove trovare cosa](#3-dove-trovare-cosa) |
| 4 | [Prefissi degli identificativi](#4-prefissi-degli-identificativi) |
| 5 | [Uso da parte del vecchio LIMET](#5-uso-da-parte-del-vecchio-limet) |
| 6 | [Convenzioni comuni](#6-convenzioni-comuni) |
| 7 | [Stato e decisioni](#7-stato-e-decisioni) |

---

## 1. Documenti

| File | Contenuto | Destinatari |
| --- | --- | --- |
| [`ANALISI-FUNZIONALE.md`](ANALISI-FUNZIONALE.md) | Scopo, glossario, catalogo delle funzionalità di LIMET2 (FUN), casi d'uso (UC), dashboard attuale e nuova (DSH, DP, UI, CFG, DOC), requisiti funzionali (RF), fuori ambito (OOS), decisioni e domande (Q) | SUPERVISORE, vecchio LIMET (SPEC) |
| [`ANALISI-TECNICA.md`](ANALISI-TECNICA.md) | Architettura attuale, inventario dei 110 file (CMP), dipendenze (DEP), dettaglio di agenti, skill, hook, MCP, CEREBRO, dashboard, capacità di Copilot verificate (CAP), mappatura Claude Code → Copilot (MAP), architettura proposta (TB, HKC, API), test (TST), difetti, gap, rischi e decisioni (BUG, GAP, RSK, DEC) | Vecchio LIMET (DESIGN, TASK_LIST, TEST_PLAN), sviluppatori |
| [`PROPOSTE-EVOLUTIVE.md`](PROPOSTE-EVOLUTIVE.md) | Nuove funzionalità accettate (FEV-01…05), ottimizzazioni degli script (OPT-01…57), CEREBRO misurato (MIS, BUG-39/40), studio GitHub/GitLab via API REST (VCS-01…08), proposte scartate (SCA) | SUPERVISORE, vecchio LIMET |
| [`mockup/dashboard.html`](mockup/dashboard.html) | Mockup statico e navigabile della nuova dashboard (palette grafite + smeraldo, layout ispirato all'app desktop di Claude): Home, Nuovo, Cerca, Artefatti, Integrazioni, Documentazione, Impostazioni (generale e repository remoti), Altro (job, re-index, diagnostica, info). Dati finti, nessuna chiamata di rete | SUPERVISORE (approvazione UI), sviluppatori |
| [`mockup/guida-esempio.html`](mockup/guida-esempio.html) | Esempio di guida utente HTML (repository remoti GitHub/GitLab), modello per tutta la documentazione HTML (DOC-01…) | SUPERVISORE, autori della documentazione |

Il mockup si apre con doppio clic nel browser: non serve un server.

## 2. Ordine di lettura

| Chi | Percorso consigliato |
| --- | --- |
| SUPERVISORE (approvazione) | 1. FUNZIONALE [§1 Scopo](ANALISI-FUNZIONALE.md#1-scopo-e-destinatari) → 2. FUNZIONALE [§8 Decisioni e domande](ANALISI-FUNZIONALE.md#8-decisioni-e-domande-aperte-per-il-supervisore) → 3. [mockup/dashboard.html](mockup/dashboard.html) → 4. PROPOSTE §1 (FEV) e §4 (VCS) → 5. TECNICA §8 (mappatura) e §11 (gap e rischi) |
| Vecchio LIMET (generazione dei documenti) | FUNZIONALE §2, §3, §6, §7 → TECNICA §2, §8, §9, §10, §11 → PROPOSTE §2, §3, §4. Vedi [§5](#5-uso-da-parte-del-vecchio-limet) |
| Sviluppatore di LIMET2-Copilot | TECNICA §1 e §4 (com'è LIMET2) → TECNICA §9 (com'è LIMET2-Copilot) → TECNICA §10 (test) → PROPOSTE §2 e §3 (correzioni e prestazioni) → FUNZIONALE UC-20 e UC-21 (setup e ambiente di sviluppo) |

## 3. Dove trovare cosa

| Domanda | Dove |
| --- | --- |
| Cosa fa LIMET2 oggi, funzionalità per funzionalità | FUNZIONALE §3 (FUN-01…34) |
| Cosa c'è di nuovo rispetto a LIMET 1.0 | FUNZIONALE §3 (colonna "Novità") e §3.1 |
| Come si installa LIMET2-Copilot da git | FUNZIONALE UC-13; TECNICA §9 (installazione da git, marketplace) |
| Setup ex novo con uv, Qdrant nativo, Ollama condiviso | FUNZIONALE UC-20, RF-48; TECNICA §9 (`scripts/setup.py` S1–S9) |
| Sviluppo con il vecchio LIMET (Qdrant Docker su `localhost:6333`) | FUNZIONALE UC-21, RF-49; TECNICA §9 (AMB-02) |
| Cosa si porta 1:1, cosa si adatta, cosa non si replica | TECNICA §8 (MAP-01…43 per componente, MAP-F01…34 per funzionalità) |
| Cosa supporta davvero Copilot CLI (con fonte ufficiale) | TECNICA §7 (CAP); fonti in FUNZIONALE §0.3 e TECNICA §0.4 |
| Dashboard: funzioni attuali e nuove, impostazioni senza file | FUNZIONALE §5 (DSH → UI/CFG, §5.6); mockup |
| Documentazione utente HTML | FUNZIONALE §5.7 (DOC); [guida-esempio.html](mockup/guida-esempio.html) |
| Issue e PR/MR su GitHub/GitLab (opt-in, spento di default) | PROPOSTE §4 (VCS-01…08); FUNZIONALE UC-19, RF-38, CFG-05 |
| Difetti di LIMET2 da correggere nel porting | TECNICA §11.1 (BUG-01…40); PROPOSTE §2 (OPT) |
| CEREBRO più veloce: misure e interventi | PROPOSTE §3 (MIS, OPT-50…57) |
| Punti che la documentazione Copilot non chiarisce | TECNICA §11.2 (GAP-01…16) |
| Domande ancora aperte per il SUPERVISORE | FUNZIONALE §8.2 (tutte decise: default confermati con A22, 2026-12-16); TECNICA §11.4 (DEC) |

## 4. Prefissi degli identificativi

Ogni ID è definito in un solo documento; gli altri lo citano.

| Prefisso | Significato | Definito in |
| --- | --- | --- |
| GLO | Voce di glossario | FUNZIONALE §2 |
| FUN | Funzionalità di LIMET2 (stato attuale) | FUNZIONALE §3 |
| UC | Caso d'uso | FUNZIONALE §4 |
| DSH, DP, UI, CFG | Dashboard attuale, principi, elementi e impostazioni della nuova dashboard | FUNZIONALE §5 |
| DOC | Requisito della documentazione utente HTML | FUNZIONALE §5.7 |
| RF | Requisito funzionale (priorità MoSCoW) | FUNZIONALE §6 |
| OOS | Fuori ambito | FUNZIONALE §7 |
| A, B, C, D (con numero) | Decisione del SUPERVISORE | FUNZIONALE §8.1 |
| Q | Domanda per il SUPERVISORE | FUNZIONALE §8.2 |
| ARC, CMP, DEP | Architettura, componente (file), dipendenza | TECNICA §1, §2, §3 |
| CAP | Capacità di Copilot verificata | TECNICA §7 |
| MAP, MAP-F | Mappatura per componente e per funzionalità | TECNICA §8 |
| TB, HKC, API | Architettura proposta, contratto degli hook, API della dashboard | TECNICA §9 |
| TST | Caso o livello di test | TECNICA §10 |
| BUG, GAP, RSK, DEC | Difetto di LIMET2, gap della documentazione Copilot, rischio, decisione tecnica | TECNICA §11 |
| FEV | Nuova funzionalità | PROPOSTE §1 |
| OPT | Ottimizzazione di uno script | PROPOSTE §2 e §3 |
| MIS | Misura eseguita su CEREBRO | PROPOSTE §3 |
| VCS, VSR | Operazione GitHub/GitLab, regola di sicurezza | PROPOSTE §4 |
| SCA, SCA-C | Proposta scartata (generale, CEREBRO) | PROPOSTE §5, §3 |
| AMB | Ambiente (AMB-01 plugin installato, AMB-02 sviluppo) | FUNZIONALE §2 (GLO-29), UC-20, UC-21 |

## 5. Uso da parte del vecchio LIMET

Corrispondenza suggerita tra le sezioni di questi documenti e i template del vecchio LIMET
(`LIMET:it/templates/`). È una proposta di uso, non un vincolo [DEDOTTO].

| Template del vecchio LIMET | Fonte principale | Fonti di supporto |
| --- | --- | --- |
| `CHANGE_PROPOSAL_TEMPLATE.md` | FUNZIONALE §1 | PROPOSTE §1 (FEV) |
| `GLOSSARY_TEMPLATE.md` | FUNZIONALE §2 (GLO) | — |
| `SPEC_TEMPLATE.md` | FUNZIONALE §6 (RF, MoSCoW) | FUNZIONALE §4 (UC), §5 (UI, CFG, DOC), §7 (OOS) |
| `ARCHITECTURE_TEMPLATE.md` | TECNICA §9 (TB) | TECNICA §1 (stato attuale), §7 (CAP) |
| `DESIGN_TEMPLATE.md` | TECNICA §9 (TB, HKC, API) | TECNICA §8 (MAP), PROPOSTE §3 e §4 |
| `MODULE_MAP_TEMPLATE.md` | TECNICA §2 (CMP) e §9 (albero delle cartelle) | TECNICA §8 |
| `CODEBASE_ANALYSIS_TEMPLATE.md` | TECNICA §1–§4 | FUNZIONALE §3 |
| `PLAN_TEMPLATE.md`, `TASK_LIST_TEMPLATE.md` | FUNZIONALE §6 (priorità RF) | TECNICA §8 (classe MAP), §11.1 (BUG), PROPOSTE §2 (priorità OPT) |
| `TEST_PLAN_TEMPLATE.md` | TECNICA §10 (TST) | FUNZIONALE §6 (criteri dei RF) |
| `CONVENTIONS_TEMPLATE.md` | TECNICA §9 (versionamento, struttura) | FUNZIONALE §0 |
| `NON_TECHNICAL_SUMMARY_TEMPLATE.md` | FUNZIONALE §1 e §4 | Mockup |

Regole per la generazione:
- le domande con stato **DEFAULT PROPOSTO** (FUNZIONALE §8.2) si applicano finché il SUPERVISORE non
  le cambia: i documenti generati devono riportarle come assunzioni;
- ogni elemento generato conserva l'ID d'origine (RF, MAP, BUG, OPT…) per la tracciabilità;
- lo sviluppo usa l'ambiente AMB-02: Qdrant locale in **Docker** su `localhost:6333`. Le collection
  già presenti su quel Qdrant **non si modificano né si cancellano**; quelle di sviluppo hanno nomi
  propri (FUNZIONALE UC-21, RF-49).

## 6. Convenzioni comuni

- Citazioni `percorso:riga` o `percorso:riga-riga`, relative alla radice di LIMET2; `LIMET:percorso`
  per il vecchio LIMET.
- **[DEDOTTO]**: inferenza non scritta nelle fonti. **[GAP]**: punto non chiarito dalla
  documentazione ufficiale di Copilot, da verificare in modo empirico (TECNICA §11.2).
- I fatti su GitHub Copilot citano solo fonti ufficiali, con sigla (FUNZIONALE §0.3, TECNICA §0.4).
- Le parti che descrivono LIMET2 "com'è" citano Claude Code: sono **stato attuale da sostituire**, non
  istruzioni per LIMET2-Copilot.
- Lingua: italiano. Date nel formato `AAAA-MM-GG`.

## 7. Stato e decisioni

| Voce | Valore |
| --- | --- |
| Data | 2026-12-16 |
| Stato | DRAFT: da approvare dal SUPERVISORE |
| Sorgente | LIMET2 commit `7e66ac5c769bfc74fb0ff848ba13e1253de8b44e`, working tree pulito, 110 file tracciati |
| Piattaforma | GitHub Copilot CLI 1.0.126 (documentazione integrata + docs.github.com, consultati il 2026-12-16) |
| Decisioni prese | FUNZIONALE §8.1 (A1…A17, B1…B3, C1…C8, D1…D2) |
| Domande aperte | FUNZIONALE §8.2 (tutte decise: default confermati con A22, 2026-12-16) e TECNICA §11.4 |
