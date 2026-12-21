# Database MCP

## Scopo {#cap-06-scopo}

Il server MCP `db` esegue query SQL in sola lettura sul database di un progetto.
Serve per rispondere a domande sui dati senza trasformare Copilot in un client
amministrativo.

## Configurazione {#cap-06-configurazione}

Imposta per progetto:

- `db.enabled`;
- motore PostgreSQL, host e porta;
- database e utente;
- password come segreto;
- `sslmode`;
- limite righe e timeout.

I valori non segreti si gestiscono in Impostazioni; la password è in
`secrets.yaml` o variabile dedicata ed è restituita solo come stato “impostato”.

La [guida Impostazioni](../impostazioni.md#database) è il riferimento dei campi.

## Sessione read-only {#cap-06-read-only}

La connessione apre una transazione read-only. SQL fuori da `SELECT`/`WITH`,
commenti multipli inattesi o statement concatenati sono rifiutati prima
dell'esecuzione. Il limite righe e il timeout proteggono il database e la sessione.

Il doctor prova connessione e `SELECT 1` senza modificare lo schema.

## Procedura sicura {#cap-06-procedura}

1. Abilita DB solo sul progetto corretto.
2. Imposta host, porta, database e utente.
3. Scrivi il segreto dalla dashboard.
4. Esegui il test connessione.
5. Formula la query con limiti e colonne minime.
6. Per alterazioni di schema o dati usa il canale DBA, non questo tool.

## Errori comuni {#cap-06-errori}

| Sintomo | Causa | Rimedio |
| --- | --- | --- |
| DB disabilitato | `db.enabled` falso | abilitalo solo per il progetto corretto |
| Password mancante | segreto non impostato | aggiorna il segreto in Impostazioni |
| Timeout | rete o query costosa | riduci colonne/righe e verifica il server |
| Scrittura rifiutata | la sessione è read-only | non adattare la query; usa il processo DBA |
| Host errato | progetto o ambiente diverso | confronta CFG-04 e la root attiva |

::: danger
Non aggiungere campi o tabelle “di comodo” al database. Il tool MCP serve per
osservare e documentare, non per aggirare vincoli o autorizzazioni.
:::
