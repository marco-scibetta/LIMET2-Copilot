# Manuale d'uso

Questo manuale descrive il plugin LIMET2-Copilot nella versione costruita dal
repository. Per i dettagli visuali delle guide, usa i link interni invece di
duplicare procedure e tabelle.

## Come usare il manuale {#indice-uso}

1. Parti da [Concetti](01-concetti.md#cap-01-glossario) se non hai mai usato il ciclo LIMET.
2. Segui [Installazione](02-installazione.md#cap-02-installazione) e verifica con `limet-doctor`.
3. Consulta [Dashboard](03-dashboard.md#cap-03-home) per configurazione e job.
4. Usa [Ciclo LIMET](04-ciclo-limet.md#cap-04-flusso) e [CEREBRO/Graphify](05-cerebro-graphify.md#cap-05-cerebro) durante il lavoro.
5. Apri [Scenari](scenari.md#scenari-matrice) per i casi normali, errore, ripristino e trasversali.
6. Usa [Playground](playground.md#cap-pg-introduzione) per esercitarti senza toccare l'ambiente principale.

## Percorso rapido per una modifica {#indice-workflow}

1. Apri [`limet-new`](04-ciclo-limet.md#cap-04-flusso) e approva il piano.
2. Esegui una sola task con [`limet-task`](04-ciclo-limet.md#cap-04-flusso).
3. Chiedi a [`limet-test`](04-ciclo-limet.md#cap-04-test) il comando di prova; eseguilo tu e restituisci l'output.
4. Richiedi il gate; una task è `done` solo con `VERDICT: pass`.
5. Chiudi con [`limet-archive`](04-ciclo-limet.md#cap-04-flusso) e fai tu re-index e Graphify.

La [guida Workflow](../workflow.md#ciclo) mostra il quadro completo; questo Manuale aggiunge i passaggi, i documenti, gli stop point e gli esiti da registrare.

## Capitoli {#indice-capitoli}

- [Concetti e glossario](01-concetti.md)
- [Installazione e setup](02-installazione.md)
- [Dashboard](03-dashboard.md)
- [Ciclo LIMET](04-ciclo-limet.md)
- [CEREBRO e Graphify](05-cerebro-graphify.md)
- [Database MCP](06-db-mcp.md)
- [Hook e guardrail](07-hook-guardrail.md)
- [Repository remoti](08-repository-remoti.md)
- [Uso da VS Code](09-vscode.md)
- [Risoluzione problemi](10-risoluzione-problemi.md)
- [Riferimento rapido comandi](11-comandi.md)
- [Catalogo scenari](scenari.md)
- [Playground](playground.md)

## Regole da ricordare {#indice-regole}

- Il re-index è un'operazione dell'utente.
- I comandi persistenti richiedono l'approvazione prevista dalle skill.
- Le collection, il Qdrant e la cartella dati principali non vengono usate dal playground.
- I comandi mostrati dalla dashboard sono da copiare o eseguire nel contesto corretto.
- Le funzioni GitHub/GitLab sono opt-in e spente per default.

::: warning
Questo manuale non sostituisce le guide contestuali. Quando una pagina contiene
un link “Guida”, quella destinazione è il riferimento dettagliato per
impostazioni, installazione o diagnostica.
:::
