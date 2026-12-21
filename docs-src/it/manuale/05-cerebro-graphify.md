# CEREBRO e Graphify

## Registrare un progetto {#cap-05-progetti}

La cartella `root` e le sorgenti `docs` si registrano in `projects.json`. Lo slug
deriva dal nome; non si modifica come percorso libero. I progetti collegati
vengono cercati insieme soltanto quando la relazione è presente.

La [guida Project init](../project-init.md#da-dashboard) mostra Init dalla dashboard
e da CLI.

## Indicizzazione {#cap-05-cerebro}

CEREBRO converte i file, divide il testo in chunk, crea embedding con Ollama e
scrive nella collection del progetto. Il file `cache/manifests/<slug>.json`
conserva hash e conteggi per il riuso incrementale.

```text
uv run --no-project --quiet --python 3.12 "<plugin>/scripts/cerebro.py" ingest <slug>
```

Il Re-index appartiene all'utente. Le modalità previste sono:

- `incremental`: calcola soltanto ciò che è cambiato;
- `force`: ricalcola il progetto dopo stima/conferma;
- `clean`: rimuove anche le sorgenti non più presenti.

La dashboard espone le stesse operazioni come job, con progresso e log.

## Ricerca {#cap-05-ricerca}

La CLI e il server MCP cercano nelle collection configurate, riportano progetto,
source e chunk. Per progetti collegati il risultato può includere più collection;
gli errori di una collection restano separati invece di cancellare le altre.

```text
uv run --no-project --quiet --python 3.12 "<plugin>/scripts/cerebro.py" search <slug> "domanda" --limit 5
```

## Graphify {#cap-05-graphify}

Graphify costruisce un grafo dei simboli e serve a rispondere alle domande “dove”,
“chi usa” e “come fluisce”. Nel flusso di sviluppo, la query del grafo precede una
conferma puntuale con ricerca testuale.

L'aggiornamento del grafo resta dell'utente:

```text
uv run --no-project --quiet --python 3.12 "<plugin>/scripts/limet.py" graphify --project <slug>
```

## Errori e limiti {#cap-05-limiti}

| Sintomo | Causa | Rimedio |
| --- | --- | --- |
| Nessun indice | Il progetto non è stato indicizzato | esegui il Re-index |
| Modello diverso | Il manifest usa un embedding non confrontabile | re-index completo/force |
| Collection collegata assente | Slug non indicizzato | indica l'errore separatamente o indicizza il collegato |
| Qdrant esterno modificato | Configurazione diversa dal manifest playground | ripristina il baseline e usa l'istanza propria |
| Molti chunk | Documento grande o conversione rumorosa | usa sorgenti minime e controlla l'output della conversione |

::: note
Il playground usa sempre il proprio Qdrant su `127.0.0.1:6434`. Un URL esterno
non può essere sovrapposto al manifest.
:::
