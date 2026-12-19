# Dashboard

La dashboard è una pagina web locale che mostra il lavoro in corso e lo stato dei servizi. Non avvia Copilot: prepara i comandi e li incolli tu.

## Navigazione {#navigazione}

La barra laterale a sinistra (si comprime con il pulsante in alto) porta alle viste. In alto trovi il selettore del **progetto attivo**, gli indicatori di Qdrant, Ollama e dei job in corso, il pulsante che copia il comando del contesto, il cambio lingua IT/EN, il «?» che apre la guida della vista corrente e l'icona di spegnimento. **Ctrl+K** apre la ricerca rapida di pagine, progetti e azioni.

| Vista | A cosa serve |
| --- | --- |
| [Home](#home) | Stato del progetto e casella dei comandi. |
| [Nuovo](#nuovo) | Registrare un progetto o preparare una nuova modifica. |
| [Cerca](#cerca) | Interrogare la knowledge base. |
| [Artefatti](#artefatti) | Leggere i documenti dei cicli LIMET. |
| [Integrazioni](#integrazioni) | Stato e comandi di Qdrant, Ollama e Graphify. |
| [Documentazione](#documentazione) | Queste guide. |
| [Operazioni](#operazioni) | Re-index, analisi, diagnostica, setup, job, informazioni. |
| [Impostazioni](impostazioni.md#generale) | Tutta la configurazione. |

## Home {#home}

Mostra le tessere di stato: frammenti indicizzati, ultimo Re-index, Qdrant, Ollama, job in corso e ciclo attivo. Ogni tessera si degrada da sola: se un servizio non risponde, le altre restano valide. Sotto c'è la casella **Prepara un comando**:

1. scrivi cosa vuoi fare (per **Task** scrivi il numero, per esempio `3`);
2. scegli l'**azione** (Nuova feature, Bug, Task, Test, Archivia, Analizza, Cerca) e la **destinazione** (Copilot CLI o VS Code);
3. premi **Prepara** (Invio; Maiusc+Invio va a capo): compare il comando da copiare con **Copia**.

::: note
I ritorni a capo del testo vengono uniti in un solo comando. Senza numero, l'azione Task non produce nessun comando.
:::

## Nuovo {#nuovo}

- **Nuovo progetto**: procedura in cinque passi (nome, radice, cartelle docs, opzioni, riepilogo). Vedi [Project init](project-init.md#da-dashboard).
- **Nuova change**: prepara il comando `limet-new` per aprire una modifica.

## Cerca {#cerca}

Scrivi una domanda o una parola chiave. L'ambito può essere la **Knowledge base** o gli **Artefatti LIMET**. Puoi limitare i risultati (1-20) e includere i progetti collegati. A destra c'è l'anteprima del risultato scelto, con il punteggio.

## Artefatti {#artefatti}

Elenca i cicli del progetto con filtri **Tutte / Attive / Archiviate**, l'avanzamento dei task (per esempio 24/26) e i documenti mancanti. Un documento si apre in un visualizzatore in **sola lettura**; da qui puoi copiare i comandi `limet-task`, `limet-test` e `limet-archive`.

## Integrazioni {#integrazioni}

Per Qdrant, Ollama e Graphify mostra lo stato e i pulsanti **Avvia / Ferma / Riavvia** (per il Qdrant gestito dal plugin), **Scarica il modello di embedding** e **Costruisci il grafo del codice**. Le operazioni lunghe partono come job.

::: tip
Se la porta di Qdrant è occupata da un altro programma, la dashboard lo segnala e non lo tocca. Un Qdrant esterno non viene controllato.
:::

## Documentazione {#documentazione}

Apre queste guide, nella lingua dell'interfaccia. Il «?» in alto porta alla guida della vista corrente, e ogni campo delle Impostazioni ha il suo «?». Le guide funzionano anche aprendo i file HTML da disco.

## Operazioni {#operazioni}

Sei schede:

| Scheda | Cosa fa |
| --- | --- |
| Re-index | Modalità **Incrementale** (solo documenti nuovi o cambiati), **Forzato** (rilegge tutto) o **Pulizia completa** (svuota la collection e la ricostruisce). Se l'operazione è lunga chiede conferma. |
| Analizza | Mostra se l'analisi senza conferma è abilitata per il progetto (`analyze`) e prepara il comando `limet-analyze`. L'analisi la esegue Copilot CLI. |
| Diagnostica | Elenco dei controlli con esito, causa, rimedio e comando da copiare, con **Ripeti**. Vedi [Risoluzione problemi](risoluzione-problemi.md#diagnostica). |
| Setup | Stato di ogni passo dell'ultimo setup e comandi `--check`, `--sync`, `--repair`, `--uninstall` da copiare. |
| Job | Job recenti con il log; si possono annullare. |
| Informazioni | Versione, cartella dati e cartella del plugin. |

::: note
Il Re-index lo avvii tu dalla dashboard: l'agente non lo fa mai (regola R3).
:::

## Sicurezza della dashboard locale {#sicurezza-locale}

- Risponde solo su `127.0.0.1` e `localhost`; altri nomi host ricevono un errore.
- Ogni chiamata all'API richiede un token casuale generato a ogni avvio; non c'è CORS.
- I segreti (password del database, token del repository) si scrivono ma non si rileggono.
- Le guide sotto `/guide` sono pubbliche in lettura ma servono solo i file della guida, mai altri percorsi.
