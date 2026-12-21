# Risoluzione dei problemi

## Metodo {#cap-10-metodo}

1. Esegui `limet-doctor`.
2. Leggi causa e rimedio, non solo lo stato.
3. Controlla il log del componente nominato.
4. Riproduci su una root e home note.
5. Non cambiare più componenti insieme.

La [guida Risoluzione problemi](../risoluzione-problemi.md#frequenti) conserva il
catalogo approfondito dei guasti.

## Servizi locali {#cap-10-servizi}

| Sintomo | Causa probabile | Rimedio |
| --- | --- | --- |
| Dashboard `Failed to fetch` | backend fermo, porta diversa o token scaduto | avvia `limet-dashboard` e usa la URL stampata |
| Qdrant non risponde | processo fermo o porta estranea | doctor, `qdrant.log`, libera il processo estraneo |
| Ollama non risponde | servizio o modello assente | avvia Ollama, poi scarica il modello con consenso |
| MCP mancante | venv allineato ma server non avviato | controlla launcher e `mcp.json` |
| Ricerca vuota | indice non creato o progetto errato | count/sources, poi Re-index utente |

## Configurazione {#cap-10-config}

Una variabile `LIMET2_*` prevale sul file. Nel Playground i launcher eliminano gli
override prima di impostare `LIMET2_HOME`. Un errore di configurazione non viene
corretto con un default silenzioso.

Se il config è malformato, correggi il file indicato o ripristina un backup valido.
Se una chiave è protetta dal Playground, usa reset invece di un import forzato.

## Processi e file {#cap-10-processi}

Il lifecycle non termina un PID basandosi solo sul numero. Verifica eseguibile,
istante di avvio e cartella di lavoro. Se una porta resta occupata:

1. non cancellare state o storage;
2. identifica il processo;
3. ferma il processo proprio;
4. verifica il rilascio della porta;
5. riprova l'operazione.

## Documentazione {#cap-10-documentazione}

Se la SPA documenti resta vuota, controlla prima il backend. I fragment serviti
sono JSON generati; un 404 può indicare una pagina fuori allow-list o output non
costruito.

Se appare la guida vecchia, verifica che il fragment e la route SPA siano coerenti
con la build e con `tools/build_docs.py --check`.

## Escalation {#cap-10-escalation}

Conserva:

- messaggio completo;
- versione plugin e Copilot CLI;
- home e progetto (senza segreti);
- comando, exit code e log;
- passaggi di riproduzione.

Non allegare token, password, path privati non necessari o output completi di DB.
