# Workflow

## Il ciclo {#ciclo}

Ogni modifica vive in una cartella `limet/changes/NNNN-nome/` con questi documenti: proposta, specifica, progetto, piano di test e lista dei task. A modifica conclusa la cartella passa in `limet/archive/`.

| Passo | Comando | Cosa succede |
| --- | --- | --- |
| Proporre | `limet-new` | Nascono i documenti; l'agente ti chiede l'approvazione prima di toccare altro. |
| Costruire | `limet-task <n>` | Un task alla volta, con le modifiche registrate. |
| Verificare | `limet-gate` | Un agente in sola lettura controlla il lavoro; senza il suo esito il task non è `done`. |
| Testare | `limet-test` | Prepara i test; li lanci tu. |
| Archiviare | `limet-archive` | Chiude il ciclo e lo sposta in archivio. |

::: note
Un task è `done` solo dopo la verifica di `limet-gate` (R6) e con una strategia di test. Le ambiguità diventano domande scritte nel documento, con risposta e data.
:::

## Correggere un difetto {#bug}

`limet-bug` apre un ciclo dedicato: causa, correzione, test che falliva prima e passa dopo. Per un difetto piccolo il ciclo è più corto, ma i passi di approvazione e verifica restano.

## Dopo una pausa {#stato}

`limet-status` ricostruisce a che punto sei, anche dopo una compattazione della conversazione (R7): ciclo attivo, task fatti e prossimo passo.

## Pull request {#pr}

`limet-pr` prepara la descrizione dal ciclo e dai task. Vedi [Repository remoti](repository-remoti.md#anteprima).

## Le regole R1…R9 {#regole-sintesi}

L'elenco completo è in [Riferimento comandi](riferimento-comandi.md#regole). In sintesi: l'agente propone e tu approvi, non lancia test né build, non fa il Re-index, non scrive sul remoto senza anteprima.
