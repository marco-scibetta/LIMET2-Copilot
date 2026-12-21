# Ciclo LIMET

## Flusso completo {#cap-04-flusso}

Il ciclo usa una sola modifica attiva in `limet/changes/`; l'ultima passa in `limet/archive/`. Ogni fase ha un artefatto e un punto di arresto esplicito.

1. **Proponi — `limet-new`**: apri una modifica descrivendo il problema. Ottieni `CHANGE_PROPOSAL.md`, `SPEC.md`, `DESIGN.md`, `TEST_PLAN.md` e `TASK_LIST.md`. L'agente si ferma e chiede l'approvazione.
2. **Implementa — `limet-task <id>`**: l'agente presenta il brief con requisito, file e prova, attende l'OK e lavora su una sola task. Dopo ogni file aggiorna il registro modifiche.
3. **Prepara il collaudo — `limet-test`**: ricevi piano, attesi, comando e criterio di arresto. L'agente non lancia il test; tu esegui il comando e restituisci l'output.
4. **Passa il gate — `limet-gate`**: un agente separato, in sola lettura, confronta brief, SPEC, TEST_PLAN, file modificati e prova. Solo `VERDICT: pass` consente il passaggio a `done`.
5. **Archivia — `limet-archive`**: dopo l'ultima prova, compila esito e `ARCHIVE_ENTRY.md`, poi sposta la cartella. Tu esegui il re-index e, se richiesto, i comandi Git.

### Esempio operativo {#cap-04-esempio}

Per il task T138 di questa modifica:

- il requisito è `RF-52` con `DOC-08`/`DOC-10`/`DOC-11`;
- il brief nomina Dashboard Manuale, Workflow e Playground;
- i test U987/U988 intercettano l'assenza delle due entry point e della lista esercizi;
- l'esito E2E richiede un clic reale su Manuale e la selezione di `PG-01…PG-06`;
- solo dopo il gate e il collaudo la task può avere data e ora `done`.

Questo esempio mostra il contratto: una descrizione generica non basta; task, file, assert e prova manuale devono puntare allo stesso risultato.

## Regole operative {#cap-04-regole}

Le regole R1…R9 hanno priorità sul desiderio di “finire in fretta”:

- R1: specifica e approvazione prima di implementare;
- R2: ogni file toccato entra nel registro;
- R3: nessun task `done` senza test o procedura E2E;
- R4: la lingua dei documenti segue la configurazione;
- R5: intenti e skill corretti, senza scorciatoie;
- R6: re-index e aggiornamenti Graphify restano all'utente;
- R7: commit/push/effetti persistenti solo con autorizzazione;
- R8: le scritture VCS richiedono anteprima e OK;
- R9: nessuna risposta success-shaped su errore o guardia.

### Comandi che fermano il ciclo {#cap-04-stop}

| Situazione | Azione corretta |
| --- | --- |
| requisito ambiguo | domanda nel documento, task `blocked`, nessuna implementazione inventata |
| test rosso | correggere o documentare il nuovo blocker; non dichiarare `done` |
| gate `fail` | applicare i rilievi e ripetere il gate |
| comando persistente | mostrare il comando e attendere autorizzazione |
| re-index/Graphify | consegnare il promemoria all'utente |

## Stato e ripresa {#cap-04-stato}

`limet-status` mostra ciclo, task, dipendenze e prossimo passo. Dopo una pausa controlla:

1. documenti attivi e task `in_progress`;
2. registro TEST_EXECUTION e ultimo esito;
3. file modificati ma non ancora verificati;
4. processi, plugin installati, Qdrant e dashboard rimasti;
5. domande contestuali senza risposta.

`limet-analyze` serve quando la base di codice non è ancora documentata; `limet-doctor` verifica l'ambiente senza correggere i dati. Nessuno dei due sostituisce il gate della modifica.

## Test e gate {#cap-04-test}

Ogni task ha unit test mirati oppure una guida E2E con passi verificabili. Il valore atteso deve essere indipendente dal codice sotto test.

Il gate finale considera:

- file modificati coerenti col piano;
- registro completo;
- test con esito e motivazione degli skip;
- nessun errore nascosto o fallback silenzioso;
- documentazione e package aggiornati;
- CI dei commit coinvolti.

::: note
Una singola alterazione plausibile del codice non deve passare inosservata. Se esiste un sabotaggio sensato che non fa fallire alcun test, la prova è incompleta.
:::

## Bug e recupero {#cap-04-bug}

Per un bug, `limet-bug` prima classifica il problema, poi riproduce il difetto e individua la causa. La fix minima include:

- un test RED sul comportamento originale;
- la correzione più piccola;
- il test GREEN;
- una prova manuale con rollback e cleanup;
- il registro e il reviewer finale.

Non chiudere un difetto solo perché “funziona qui”: il report deve mostrare cosa è cambiato e quale regressione è ora intercettata.

::: warning
Se manca una risposta essenziale o una guardia segnala un rischio, fermati. `blocked` è uno stato valido e onesto; non è un sinonimo di fallimento del progetto.
:::

## Pull request e comunicazione {#cap-04-pr}

`limet-pr` costruisce la descrizione dalla proposta, dai task e dalle prove. Deve riportare:

- scopo, requisito e decisioni;
- file principali, cosa è cambiato e perché;
- esito dei test e delle prove manuali;
- limiti residui, senza nasconderli;
- comandi Git che l'utente decide se eseguire;
- promemoria re-index e verifica delle GitHub Actions.

La skill prepara l'anteprima: non esegue commit, push o PR al posto dell'utente senza autorizzazione. Dopo un push, controlla l'esito della CI; una pipeline fallita riapre il lavoro.
