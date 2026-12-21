# Installazione e setup

## Percorso supportato {#cap-02-installazione}

Il plugin si installa dal marketplace git del repository. La procedura completa,
con verifica e aggiornamento, resta nella
[guida Installazione](../installazione.md#percorso-a).

Per installazione manuale e setup usa la stessa root della copia installata:

```text
uv run --no-project --no-config --managed-python --python 3.12 "<plugin>/scripts/setup.py"
```

La root è data dalla sessione o dal percorso installato; non derivarla dalla
directory corrente del progetto.

## Prerequisiti {#cap-02-prerequisiti}

- Windows o Ubuntu supportati per il ciclo 0009;
- GitHub Copilot CLI autenticata;
- Git e `uv`;
- Ollama solo quando si usano embedding e ricerca;
- accesso al marketplace configurato.

macOS non fa parte del perimetro supportato/testato di questo ciclo.

## Setup e ripetibilità {#cap-02-setup}

Il setup crea il venv Python 3.12, verifica Graphify, installa Qdrant nativo e
scrive la configurazione iniziale. È ripetibile: un secondo avvio senza modifiche
deve terminare senza installare o riscrivere tutto.

Modalità:

| Modalità | Effetto |
| --- | --- |
| default | completa i passi mancanti |
| `--check` | sola lettura |
| `--sync` | riallinea l'ambiente |
| `--repair` | ricrea componenti non validi |
| `--uninstall` | conserva dati e rimuove componenti installati |
| `--uninstall --purge` | doppia conferma, poi rimuove anche la home |

Il download del modello Ollama richiede un consenso distinto nel Playground.

## Aggiornamento e stato {#cap-02-aggiornamento}

`copilot plugin update` aggiorna la copia del plugin; lo stato resta in
`LIMET2_HOME`. Prima di aggiornare salva il versionamento se richiesto dal tuo
processo, poi usa `/limet2-copilot:limet-doctor` per verificare venv, Qdrant e
configurazione.

Non copiare il vecchio `LIMET2_HOME` nella cartella plugin e non collocare stato
dentro la repository installata.

## Verifica {#cap-02-verifica}

1. Esegui il doctor.
2. Apri la dashboard.
3. Controlla versione plugin e Copilot CLI.
4. Verifica Qdrant, Ollama e venv.
5. Registra un progetto con almeno una cartella docs.

::: danger
Il comando `--purge` è distruttivo. Usalo solo con conferma esplicita e dopo aver
verificato `LIMET2_HOME`.
:::
