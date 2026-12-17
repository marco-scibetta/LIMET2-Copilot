# Installazione

> English: [INSTALL-EN.md](INSTALL-EN.md)

> Versione minima (modifica 0001). La guida completa, con aggiornamento e disinstallazione collaudati, arriva con la modifica 0008.

## Prerequisiti

- [GitHub Copilot CLI](https://github.com/github/copilot-cli), con un abbonamento GitHub Copilot.
- Git.
- [uv](https://docs.astral.sh/uv/). Python 3.12 lo gestisce uv: non serve un Python di sistema.
- Windows (x86_64) o Linux (x86_64 o aarch64). macOS non è supportato.
- Solo su Linux, e solo se Ollama non è ancora installato: `zstd`, che serve all'installer ufficiale di Ollama (Ubuntu/Debian: `sudo apt-get install zstd`). L'installer chiede anche la password di sudo.

Se vuoi sviluppare il plugin, e non solo usarlo, leggi [CONTRIBUTING.md](CONTRIBUTING.md): spiega come preparare l'ambiente di sviluppo e perché `UV_PROJECT_ENVIRONMENT` deve essere un percorso assoluto.

## Percorso A — marketplace git (consigliato)

```text
copilot plugin marketplace add marco-scibetta/LIMET2-Copilot
copilot plugin install limet2-copilot@limet2-marketplace
```

## Percorso B — clone locale

```text
git clone https://github.com/marco-scibetta/LIMET2-Copilot.git LIMET2-Copilot
copilot plugin marketplace add <cartella del clone>
copilot plugin install limet2-copilot@limet2-marketplace
```

Per aggiornare: `git pull`, poi `/restart` in Copilot CLI.

## Setup

Dopo aver installato il plugin, prepara l'ambiente una volta sola con il comando qui sotto. uv scarica Python 3.12, se manca, e lo usa per lanciare il setup, che:

1. controlla i prerequisiti (uv e git) e che le porte che gli servono siano libere;
2. crea la cartella dati `~/.limet2-copilot`, con il suo log;
3. crea un ambiente Python privato e ci installa le librerie del plugin, Graphify compreso, nelle versioni esatte del file di lock; poi verifica la versione di Graphify;
4. scarica Qdrant dalla release ufficiale, ne verifica l'impronta SHA-256 e lo avvia solo su `127.0.0.1` (porta 6433 di default), senza telemetria;
5. controlla Ollama (versione 0.11.10 o successiva), scarica il modello `embeddinggemma` se manca (circa 600 MB) e prova un embedding. Se Ollama non è installato, lo installa solo dopo la tua conferma;
6. scrive `config.yaml` e `projects.json` se non esistono ancora;
7. chiude con un riepilogo: l'esito di ogni passo e, se qualcosa è andato storto, la causa e il rimedio.

Windows (PowerShell):

```powershell
uv run --no-project --no-config --managed-python --python 3.12 "$HOME\.copilot\installed-plugins\limet2-marketplace\limet2-copilot\scripts\setup.py"
```

Linux:

```bash
uv run --no-project --no-config --managed-python --python 3.12 ~/.copilot/installed-plugins/limet2-marketplace/limet2-copilot/scripts/setup.py
```

Se hai installato da un clone locale (percorso B), lo script è in `<cartella del clone>/plugins/limet2-copilot/scripts/setup.py`.

La prima volta servono alcuni minuti e circa 1,3 GB di disco: Python, librerie, Qdrant e il modello `embeddinggemma`. Se il setup installa anche Ollama, aggiungi il suo peso: su Linux circa 2,6 GB. Sono le misure di una prova su Ubuntu 24.04.

### Opzioni

Si aggiungono in fondo al comando.

| Opzione | Cosa fa |
| --- | --- |
| `--check` | Mostra cosa farebbe il setup, senza cambiare nulla. |
| `--sync` | Riallinea l'ambiente dopo un aggiornamento del plugin. Qdrant si aggiorna con uno snapshot e torna alla versione precedente se l'aggiornamento non riesce. |
| `--repair` | Ricrea l'ambiente Python e reinstalla un binario di Qdrant danneggiato. |
| `--uninstall` | Ferma Qdrant e rimuove l'ambiente Python e i binari di Qdrant. Dati e configurazione restano. |
| `--uninstall --purge` | Cancella anche la cartella dati, dopo una doppia conferma. |
| `--yes` | Non chiede conferme. Non vale mai per l'installazione di Ollama né per `--purge`: lì la conferma è sempre richiesta. |
| `--qdrant-port N` | Usa la porta `N` per Qdrant. |

Codici di uscita: `0` tutti i passi OK; `1` almeno un passo è fallito; `2` opzioni o ambiente non validi; `3` è già in corso un altro setup.

## Verifica

```text
copilot plugin list
```

Il plugin `limet2-copilot` deve risultare abilitato.

## Disinstallazione

Prima togli l'ambiente con il setup, poi il plugin:

1. lancia il setup con `--uninstall` (aggiungi `--purge` se vuoi cancellare anche i dati);
2. `copilot plugin uninstall limet2-copilot@limet2-marketplace`.

Il setup toglie solo ciò che sta nella sua cartella dati. Restano, perché possono servire ad altri programmi:

| Cosa | Come toglierlo |
| --- | --- |
| Il modello `embeddinggemma` (circa 600 MB) | `ollama rm embeddinggemma` |
| Ollama | Come ogni altro programma. Su Linux segui la [guida ufficiale](https://docs.ollama.com/linux#uninstall). |
| Il Python 3.12 scaricato da uv (circa 100 MB) | `uv python uninstall 3.12` |
| La cache di uv (circa 500 MB) | `uv cache clean`. Svuota la cache di uv per tutti i progetti. |
