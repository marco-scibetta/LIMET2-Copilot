# Workflow

## Il ciclo {#ciclo}

Ogni modifica vive in una sola cartella attiva, `limet/changes/NNNN-nome/`. Il ciclo non avanza per intuizione: ogni fase produce un artefatto leggibile, un punto di approvazione e un criterio osservabile per proseguire. A lavoro concluso la cartella passa in `limet/archive/`.

| Fase | Comando | Chi decide | Artefatto | Stop point |
| --- | --- | --- | --- | --- |
| Proporre | `limet-new` | SUPERVISORE | proposta, SPEC, DESIGN, TEST_PLAN, TASK_LIST | nessun codice prima dell'OK |
| Costruire | `limet-task <id>` | SUPERVISORE approva il brief, agente implementa | file modificati e registro aggiornato | una task sola alla volta |
| Collaudare | `limet-test` | agente prepara; utente esegue | comando, output, esito e autorevisione | nessuna task `done` senza prova |
| Verificare | `limet-gate` | agente read-only indipendente | `VERDICT: pass` o motivi di fail | fail obbliga alla correzione |
| Archiviare | `limet-archive` | SUPERVISORE conferma la chiusura | esito, entry di archivio, cartella spostata | non archiviare task aperte |

::: note
`limet-gate` arriva **dopo** i test: un controllo della logica non sostituisce l'esecuzione della prova. Viceversa, test verdi non autorizzano il passaggio a `done` senza il gate.
:::

### Prima di iniziare {#ciclo-preparazione}

1. Verifica con `limet-status` quale cartella è attiva e quale task è `pending` o `in_progress`.
2. Leggi `TASK_LIST.md`: dipendenze, requisito, prova richiesta e file da toccare.
3. Cerca le informazioni mancanti in CEREBRO; per il codice usa Graphify e poi conferma nel file.
4. Se una scelta ha più interpretazioni valide, registrala nel documento come domanda con risposta, autore e data. Non assumerla.

**Output atteso:** sai esattamente quale task eseguire, quale requisito copre, quali file toccherai e quale prova potrà dimostrare il risultato.

### 1 — Proporre {#ciclo-proporre}

Apri `limet-new` descrivendo il problema, non una soluzione già decisa. Il piano deve indicare:

- i documenti `CHANGE_PROPOSAL.md`, `SPEC.md`, `DESIGN.md`, `TEST_PLAN.md` e `TASK_LIST.md`;
- perché la modifica serve e cosa resta fuori perimetro;
- capability, moduli, contratti e dipendenze coinvolti;
- domande contestuali e decisioni;
- task, dipendenze e strategia di verifica;
- rischio, rollback o pulizia necessaria.

Il punto di arresto è deliberato: l'agente mostra il piano e attende un **OK esplicito**. La presenza di un task nella roadmap non autorizza modifiche al codice.

### 2 — Costruire {#ciclo-costruire}

`limet-task <id>` parte dal brief, non dal desiderio generico di "finire la feature". Prima dell'implementazione controlla:

1. task e dipendenze;
2. file previsti e convenzioni esistenti;
3. test che fallirebbe senza la modifica;
4. effetti persistenti o remoti da lasciare all'utente.

Ogni file entra subito nel **Registro modifiche** di `TASK_LIST.md`: task, percorso, tipo, cosa è cambiato, perché e verifica collegata. Se emerge una deviazione dal piano, il documento viene aggiornato prima di continuare.

### 3 — Collaudare {#ciclo-testare}

`limet-test` definisce il comando, gli attesi e il perché ogni assert fallirebbe su una regressione plausibile. L'agente non lancia build o test: mostra il comando e attende il tuo output.

Registra almeno:

- data, ambiente e comando esatto;
- esito con conteggi e durata;
- skip e motivazione;
- osservazione RED/GREEN o sabotaggio;
- problemi residui, senza trasformarli in avvisi invisibili.

### 4 — Verificare {#ciclo-gate}

Il gate confronta il diff reale con brief, SPEC, TEST_PLAN e registro. Controlla in particolare:

- file inattesi o mancanti;
- errori silenziati, fallback success-shaped o guardie aggirate;
- test che verificano davvero il contratto;
- documentazione e packaging;
- cleanup di processi, plugin, risorse o dati temporanei.

Solo `VERDICT: pass` permette `done YYYY-MM-DD HH:MM`. Un fail torna al task come lista concreta di correzioni; non è un suggerimento facoltativo.

### 5 — Archiviare {#ciclo-archiviare}

`limet-archive` è l'ultima task. Compila l'esito della proposta, crea `ARCHIVE_ENTRY.md`, mantiene i collegamenti ai documenti e sposta la cartella da `changes/` ad `archive/`. Dopo il lavoro:

1. re-index incrementale: **Dashboard → Operazioni → Re-index**;
2. aggiorna Graphify come previsto dalla tua procedura;
3. esegui tu add/commit/push;
4. controlla tu le GitHub Actions; una modifica non è pronta se la CI fallisce.

## Correggere un difetto {#bug}

`limet-bug` usa lo stesso ciclo con una prova più stretta.

### Classificazione e causa {#bug-classifica}

1. Raccogli sintomo, passo riproducibile, atteso e osservato.
2. Classifica bug, uso errato o misunderstanding.
3. Se è un bug, identifica la causa nel codice o nel contratto prima di scegliere il fix.

### Fix e prova RED/GREEN {#bug-riproduci}

Scrivi una prova che fallisce sul difetto originario, applica la correzione minima e registra il verde. La prova manuale deve includere precondizioni, passi, stato atteso, cleanup e rollback.

## Dopo una pausa {#stato}

`limet-status` ricostruisce ciclo, task fatti, task attiva e prossimo passo. Se il contesto è stato compattato, ricomincia dai documenti persistenti, non dalla memoria della chat.

### Ripresa sicura {#stato-ripresa}

Controlla in questo ordine:

1. `TASK_LIST.md` e TEST_EXECUTION;
2. processi o dashboard lasciati attivi;
3. file registrati ma non ancora verificati;
4. output dell'ultimo test/gate;
5. dipendenze bloccanti o domande senza risposta.

Se il criterio di accettazione è cambiato, aggiorna SPEC e piano prima di riprendere.

## Pull request {#pr}

`limet-pr` prepara il riassunto da proposta, task e prove. Non pubblica nulla senza autorizzazione.

### Contenuto della PR {#pr-passaggi}

- scopo e requisito;
- file principali e motivo;
- test eseguiti con esito;
- limiti o prove manuali;
- comandi Git che l'utente deve lanciare;
- nota CI e re-index.

Vedi [Repository remoti](repository-remoti.md#anteprima).

## Le regole R1…R9 {#regole-sintesi}

L'elenco completo è in [Riferimento comandi](riferimento-comandi.md#regole). In breve: proposta e brief richiedono approvazione, i file sono registrati subito, build/test/re-index/resti remoti non vengono eseguiti dall'agente senza l'autorizzazione prevista e nessun errore viene nascosto.

### Regola di arresto {#regole-gate}

Se manca una risposta, una prova obbligatoria o una guardia fallisce, lo stato corretto è `blocked` o `pending`, non `done`. La pressione di tempo non sostituisce il criterio di accettazione.
