# Installazione

## Prerequisiti {#prerequisiti}

- [GitHub Copilot CLI](https://github.com/github/copilot-cli), con un abbonamento GitHub Copilot.
- Git.
- [uv](https://docs.astral.sh/uv/). Python 3.12 lo gestisce uv: non serve un Python di sistema.
- Windows (x86_64) o Linux (x86_64 o aarch64). macOS non è supportato.
- Solo su Linux, e solo se Ollama non è ancora installato: `zstd` (Ubuntu/Debian: `sudo apt-get install zstd`). L'installer di Ollama chiede anche la password di sudo.

## Percorso A: marketplace git (consigliato) {#percorso-a}

```text
copilot plugin marketplace add marco-scibetta/LIMET2-Copilot
copilot plugin install limet2-copilot@limet2-marketplace
```

## Percorso B: clone locale {#percorso-b}

```text
git clone https://github.com/marco-scibetta/LIMET2-Copilot.git LIMET2-Copilot
copilot plugin marketplace add <cartella del clone>
copilot plugin install limet2-copilot@limet2-marketplace
```

Per aggiornare: `git pull`, poi `/restart` in Copilot CLI.

## Verifica dell'installazione {#verifica}

Apri Copilot CLI nel progetto e controlla, nell'ordine:

| Comando | Esito atteso |
| --- | --- |
| `copilot plugin list` (da terminale) | `limet2-copilot` compare, abilitato, con la versione che hai installato |
| `/env` | il plugin è tra quelli caricati |
| `/skills list` | le skill `limet2-copilot:...` (per esempio `limet-new`) |
| `/agent` | gli agenti del plugin |
| `/mcp` | i server `cerebro` e `db` (e `graphify` se lo hai installato) |

Se manca qualcosa, esegui `/restart` e riprova; poi guarda la [Diagnostica](risoluzione-problemi.md#diagnostica).

## Setup {#setup}

Dopo aver installato il plugin, prepara l'ambiente una volta sola. uv scarica Python 3.12, se manca, e lo usa per lanciare il setup, che:

1. controlla uv, git e che le porte necessarie siano libere;
2. crea la cartella dati `~/.limet2-copilot` con il suo log;
3. crea un ambiente Python privato con le librerie del plugin, Graphify compreso, nelle versioni esatte del file di lock;
4. scarica Qdrant dalla release ufficiale, ne verifica l'impronta SHA-256 e lo avvia solo su `127.0.0.1` (porta 6433 di default), senza telemetria;
5. controlla Ollama (0.11.10 o successiva), scarica il modello `embeddinggemma` se manca (circa 600 MB) e prova un embedding. Se Ollama non è installato lo installa solo dopo la tua conferma;
6. scrive `config.yaml` e `projects.json` se non esistono;
7. chiude con un riepilogo: esito di ogni passo e, se serve, causa e rimedio, più il controllo completo dell'ambiente (doctor).

::: tabs
=== Windows
```powershell
uv run --no-project --no-config --managed-python --python 3.12 "$HOME\.copilot\installed-plugins\limet2-marketplace\limet2-copilot\scripts\setup.py"
```
=== Linux
```bash
uv run --no-project --no-config --managed-python --python 3.12 ~/.copilot/installed-plugins/limet2-marketplace/limet2-copilot/scripts/setup.py
```
=== macOS
macOS non è supportato.
:::

Se hai installato da un clone locale (percorso B), lo script è in `<cartella del clone>/plugins/limet2-copilot/scripts/setup.py`.

::: note
La prima volta servono alcuni minuti e circa 1,3 GB di disco (Python, librerie, Qdrant, modello). Se il setup installa anche Ollama, aggiungi il suo peso: su Linux circa 2,6 GB.
:::

## Opzioni del setup {#opzioni-setup}

Si aggiungono in fondo al comando.

| Opzione | Cosa fa |
| --- | --- |
| `--check` | Mostra cosa farebbe, senza cambiare nulla. |
| `--sync` | Riallinea l'ambiente dopo un aggiornamento del plugin. Qdrant si aggiorna con uno snapshot e torna alla versione precedente se l'aggiornamento non riesce. |
| `--repair` | Ricrea l'ambiente Python e reinstalla un binario di Qdrant danneggiato. |
| `--uninstall` | Ferma Qdrant e rimuove l'ambiente Python e i binari di Qdrant. Dati e configurazione restano. |
| `--uninstall --purge` | Cancella anche la cartella dati, dopo una doppia conferma. |
| `--yes` | Non chiede conferme. Non vale mai per l'installazione di Ollama né per `--purge`. |
| `--qdrant-port N` | Usa la porta `N` per Qdrant. |

Codici di uscita: `0` tutti i passi OK; `1` almeno un passo è fallito; `2` opzioni o ambiente non validi; `3` è già in corso un altro setup.

## Server MCP {#server-mcp}

Il plugin dichiara tre server MCP, che Copilot CLI avvia da solo con l'ambiente creato dal setup. Dentro Copilot CLI, `/mcp` ne mostra lo stato.

| Server | Cosa fa |
| --- | --- |
| `cerebro` | Cerca nei documenti indicizzati del progetto e dei progetti collegati. Avvia il Qdrant del plugin se è fermo. |
| `db` | Esegue una `SELECT` sul PostgreSQL del progetto, in sola lettura, solo se `db.enabled` è attivo. |
| `graphify` | Espone il grafo di conoscenza del progetto, se esiste. |

::: warning
Per ogni database collegato usa un ruolo che può solo leggere. I controlli del plugin fermano `INSERT`, `UPDATE` e `DELETE`, ma PostgreSQL ha funzioni con effetti collaterali (per esempio `dblink`) che non coprono. Non dare al ruolo `SUPERUSER`, né `pg_write_server_files` o `pg_execute_server_program`. La password è un segreto: non compare mai nelle risposte né nei log.
:::

## Aggiornamento {#aggiornamento}

1. `git pull` (percorso B) o aggiorna il marketplace (percorso A), poi `/restart` in Copilot CLI.
2. Lancia il setup con `--sync`.

## Versione fissata {#versione-fissata}

Per restare su una versione precisa, aggiungi il marketplace con il tag (`#vX.Y.Z`):

```text
copilot plugin marketplace add marco-scibetta/LIMET2-Copilot#v1.0.0
copilot plugin install limet2-copilot@limet2-marketplace
```

Con la versione fissata `copilot plugin update` non la cambia. Per passare a un'altra versione togli e riaggiungi il marketplace con il nuovo tag:

```text
copilot plugin uninstall limet2-copilot@limet2-marketplace
copilot plugin marketplace remove limet2-marketplace
copilot plugin marketplace add marco-scibetta/LIMET2-Copilot#v0.3.1
copilot plugin install limet2-copilot@limet2-marketplace
```

Poi `/restart` e il setup con `--sync`. La configurazione, i segreti e il registro dei progetti nella cartella dati non vengono toccati.
## Coesistenza con LIMET2 (versione precedente) {#coesistenza}

Copilot legge anche i file di progetto della versione precedente di LIMET2 (impostazioni, `.mcp.json`, file di istruzioni). Se nello stesso progetto sono attivi entrambi i plugin:

- le istruzioni e gli hook possono essere applicati due volte; il change log però non duplica le righe: lo stesso file con lo stesso task resta una riga sola;
- i server MCP con lo stesso nome (`cerebro`, `db`, `graphify`) si sovrappongono: prevale quello del plugin;
- Qdrant usa porte diverse (6433 per questo plugin, 6333 per la versione precedente).

La [Diagnostica](risoluzione-problemi.md#check-coexistence) avvisa quando trova la versione precedente nel progetto. Se lavori con Copilot, disattivala in quel progetto: il controllo non modifica nulla.

## Disinstallazione {#disinstallazione}

1. Lancia il setup con `--uninstall` (aggiungi `--purge` per cancellare anche i dati).
2. `copilot plugin uninstall limet2-copilot@limet2-marketplace`.

Il setup toglie solo ciò che sta nella sua cartella dati. Restano, perché possono servire ad altri programmi:

| Cosa | Come toglierlo |
| --- | --- |
| Il modello `embeddinggemma` (circa 600 MB) | `ollama rm embeddinggemma` |
| Ollama | Come ogni altro programma. Su Linux segui la [guida ufficiale](https://docs.ollama.com/linux#uninstall). |
| Il Python 3.12 scaricato da uv (circa 100 MB) | `uv python uninstall 3.12` |
| La cache di uv (circa 500 MB) | `uv cache clean` (vale per tutti i progetti) |
