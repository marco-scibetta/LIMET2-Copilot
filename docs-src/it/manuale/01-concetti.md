# Concetti e glossario

## Che cos'è LIMET2-Copilot {#cap-01-prodotto}

LIMET2-Copilot porta il ciclo LIMET, la knowledge base CEREBRO, Graphify, il tool
database e la dashboard dentro GitHub Copilot CLI. Il plugin non è una copia di
LIMET: tutto il codice, lo stato e le dipendenze runtime restano nel perimetro del
plugin e della cartella `LIMET2_HOME`.

Il punto di partenza è una cartella progetto registrata. Da quella root il plugin
legge documenti, costruisce indici e rende disponibili i tool MCP alla sessione
Copilot.

## Glossario essenziale {#cap-01-glossario}

| Termine | Significato |
| --- | --- |
| `LIMET2_HOME` | Cartella dati del plugin, separata dalla copia installata. |
| Progetto | Nome, slug, root e cartelle docs registrate in `projects.json`. |
| Knowledge base | Chunk e embedding salvati da CEREBRO in Qdrant. |
| Graphify | Grafo dei simboli e delle relazioni del codice. |
| Skill | Comando guidato `/limet2-copilot:<nome>` richiamabile nella sessione. |
| Agente | Ruolo specializzato, per esempio writer o gate. |
| Hook | Evento Copilot che aggiunge contesto, guardie e promemoria. |
| Job | Processo dashboard tracciato con stato, log e progresso. |
| Playground | Home usa-e-getta con Qdrant, dashboard e progetti `pg_*`. |

## Flusso di una richiesta {#cap-01-flusso}

1. Copilot carica skill, regole, hook e server MCP del plugin.
2. La sessione identifica progetto e cartella dati.
3. L'utente approva il piano quando la skill o la regola lo richiede.
4. L'agente modifica i file e aggiorna la TASK_LIST del ciclo.
5. L'utente esegue le verifiche richieste, oppure autorizza l'esecuzione dove previsto.
6. Il gate controlla prove, diff e criteri prima di completare il task.

## Fonti di verità {#cap-01-fonti}

- Il codice del plugin definisce il comportamento reale.
- `config.yaml`, `projects.json` e `secrets.yaml` definiscono lo stato runtime.
- I documenti LIMET definiscono piano, task, test e archiviazione.
- Il catalogo `playground/exercises.json` definisce gli esercizi PG.
- Le guide HTML spiegano le singole pagine; questo manuale le collega.

::: note
Se documento e comportamento differiscono, il comportamento implementato è
verificato dai test prima di correggere il manuale. Non si descrive una funzione
come disponibile soltanto perché è pianificata.
:::

Approfondisci nella [guida Panoramica](../panoramica.md#cosa-fa) e nella
[guida Workflow](../workflow.md#ciclo).
