# Project init

Registrare un progetto significa dire al plugin dove sono il codice e i documenti, così CEREBRO può indicizzarli.

## Da dashboard {#da-dashboard}

**Nuovo** › **Nuovo progetto**, cinque passi:

1. **Nome**: identificativo breve; da esso nasce lo *slug* (minuscolo, senza spazi).
2. **Radice**: la cartella del progetto.
3. **Documenti**: le cartelle da indicizzare (di solito `docs`).
4. **Opzioni**: indicizzare changes e archivio, abilitare Graphify, progetti collegati.
5. **Riepilogo**: controlla e conferma.

Poi lancia il primo Re-index (vedi [Primo avvio](primo-avvio.md#primo-reindex)).

## Da riga di comando {#da-cli}

```text
/limet2-copilot:limet-setup
```

La skill guida la registrazione di un progetto nuovo. In alternativa il comando `init` della CLI (vedi [Riferimento comandi](riferimento-comandi.md#cli)).

## Istruzioni per l'agente {#istruzioni}

Il plugin scrive nel progetto un blocco di istruzioni (con le regole R1…R9) tra marcatori che riconosce: puoi aggiungere altro testo fuori dal blocco, che resta intatto. I formati sono due: `copilot` (`.github/copilot-instructions.md`) e `agents` (`AGENTS.md`). Si rigenerano con il comando `instructions`.

## Analizzare un progetto esistente {#analisi}

Per un progetto che non conosci usa `/limet2-copilot:limet-analyze`: l'agente `limet-analyzer` produce la mappa dei moduli, l'architettura e il glossario, con citazioni di file e riga. L'opzione `analyze` del progetto ([`projects.<slug>.analyze`](impostazioni.md#projects-analyze)) regola se può lavorare senza chiedere conferma.
