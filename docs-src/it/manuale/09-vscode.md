# Uso da Visual Studio Code

## Agent mode {#cap-09-agent-mode}

Un plugin installato da Copilot CLI può essere rilevato da VS Code. Skill, agenti
e server MCP restano parte del plugin; la chat mostra le voci disponibili nella
sessione.

Apri il progetto dalla root registrata e verifica con `/env`, `/skills list`,
`/agent` e `/mcp`.

La [guida VS Code](../vscode.md#oggi) mantiene gli esiti specifici per evento
hook e differenze fra i due client.

## Eredità dell'ambiente {#cap-09-ambiente}

I componenti devono usare la stessa `LIMET2_HOME`. Se una sessione non riceve la
variabile del Playground, il comando lifecycle rifiuta la sessione e gli hook non
possono usare la home isolata.

Per il Playground, il canale consigliato e verificabile è il launcher generato
dal CLI, non una configurazione manuale copiata nella chat.

## Hook supportati {#cap-09-hook}

Gli hook esposti dall'host possono avere nome o semantica diversa. Il plugin
adatta l'evento solo se conserva l'effetto del ciclo previsto:

- contesto di sessione;
- guardrail pre-tool;
- tracciamento post-edit;
- snapshot prima della compattazione.

Un evento non supportato deve risultare chiaramente non verificato, mai dato per
funzionante.

## Flusso consigliato {#cap-09-flusso}

1. Apri il repository dalla root corretta.
2. Verifica progetto, skill e MCP con il doctor.
3. Avvia la skill adatta all'intento.
4. Approva il piano.
5. Lascia che l'agente lavori sui tool consentiti.
6. Esegui le prove e conferma i passaggi persistenti.

## Limiti {#cap-09-limiti}

- VS Code remoto/GitHub cloud non è parte del collaudo Playground.
- La CLI resta la fonte autorevole per il comando installato.
- Il manuale usa percorsi shell verificati, non comandi dipendenti dalla GUI.

::: note
Se una funzione è verificata in CLI ma non in VS Code, è documentata come limite
e non come garanzia.
:::
