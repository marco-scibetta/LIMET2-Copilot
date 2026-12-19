# Installazione

> English: [INSTALL-EN.md](INSTALL-EN.md)

> Versione minima (modifica 0001). La guida completa, con aggiornamento e disinstallazione collaudati, arriva con la modifica 0008.
> Le guide HTML (italiano e inglese) si aprono dalla dashboard, voce Documentazione, oppure da plugins/limet2-copilot/docs/html/it/installazione.html.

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
7. chiude con un riepilogo: l'esito di ogni passo e, se qualcosa è andato storto, la causa e il rimedio. Il riepilogo lancia anche il controllo completo dell'ambiente (doctor) e ne riporta sommario, problemi, rimedi e comandi: un doctor con errori viene segnalato, ma non annulla un setup riuscito né cambia il codice di uscita.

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

## Server MCP

Il plugin dichiara tre server MCP, che Copilot CLI avvia da solo con l'ambiente creato dal setup:

| Server | Cosa fa |
| --- | --- |
| `cerebro` | Cerca nei documenti indicizzati del progetto corrente e dei progetti collegati (`cerebro_search`, `cerebro_count`, `cerebro_list`). Avvia il Qdrant del plugin se è fermo. |
| `db` | Esegue una `SELECT` sul PostgreSQL del progetto (`db_query`), in sola lettura. Funziona solo per i progetti con il database abilitato (`db.enabled`). |
| `graphify` | Espone il grafo di conoscenza del progetto, se esiste. |

Se il setup non è stato fatto, i server escono con un messaggio che dice di lanciarlo. Dentro Copilot CLI, `/mcp` mostra lo stato dei server.

### Indicizzare i documenti dal terminale

In attesa della dashboard, i documenti si indicizzano con `scripts/cerebro.py`, lanciato come il setup (stesso `uv run … --managed-python --python 3.12`, con `cerebro.py` al posto di `setup.py`). Sottocomandi: `projects add|list|remove`, `ingest`, `search`, `count`, `sources`. Il comando controlla Ollama prima di indicizzare o cercare, e chiede conferma prima di `--force`, che rifà tutti gli embedding.

**Tempi su CPU.** Il plugin non richiede una GPU. Su una CPU come quella di riferimento l'indicizzazione fa circa 0,8 chunk al secondo: un file da 2.000 chunk richiede circa 44 minuti. La prima ricerca dopo che Ollama ha scaricato il modello richiede alcuni secondi (obiettivo: meno di 5 s); le successive circa 0,2–0,5 s (p95 sotto 600 ms). Con `--force`, prima di rifare tutti gli embedding, `ingest` mostra la stima dei tempi e chiede conferma se è lunga. Una GPU rende tutto più veloce, ma non serve.

### Database collegato: usa un ruolo in sola lettura

Il server `db` apre la transazione in sola lettura, imposta un tempo massimo per ogni query e ferma gli `INSERT`, `UPDATE` e `DELETE`. Ma PostgreSQL ha funzioni con effetti collaterali (per esempio `dblink`) che questi controlli non coprono. La difesa completa è collegare il progetto con un utente che *può solo leggere*. Per ogni database collegato crea un ruolo così, con un tuo utente amministratore:

```sql
CREATE ROLE limet2_ro LOGIN PASSWORD '<password>';
GRANT CONNECT ON DATABASE <database> TO limet2_ro;
GRANT USAGE ON SCHEMA <schema> TO limet2_ro;
GRANT SELECT ON ALL TABLES IN SCHEMA <schema> TO limet2_ro;
ALTER DEFAULT PRIVILEGES IN SCHEMA <schema> GRANT SELECT ON TABLES TO limet2_ro;
ALTER ROLE limet2_ro SET default_transaction_read_only = on;
```

Non dare al ruolo `SUPERUSER`, né i ruoli `pg_write_server_files` e `pg_execute_server_program`, né `EXECUTE` su funzioni come `dblink`. Come utente e password del database del progetto usa questo ruolo, mai il proprietario del database. La password è un segreto: non compare nelle risposte, nei messaggi né nei log.

## Hook (automatismi)

Il plugin registra cinque hook (`sessionStart`, `userPromptSubmitted`, `preToolUse`, `postToolUse`, `preCompact`) con varianti bash e PowerShell. Servono Python 3.12 e `uv` nel PATH: se `uv` manca, gli hook escono in silenzio e non bloccano mai la sessione.

- **Guardrail**: nega `git commit`/`git push` e i comandi con effetti persistenti non autorizzati.
- **Registro modifiche**: ogni file creato o modificato viene annotato nel `TASK_LIST.md` del ciclo attivo.
- **Contesto di sessione**: all'avvio l'agente riceve ciclo, task e progetti collegati; lo snapshot sopravvive alla compattazione.
- **Intento**: riconosce se la richiesta è analisi, bug o feature (`hooks.intent`).
- **Qdrant**: all'apertura della sessione avvia Qdrant se è gestito dal plugin e l'URL è locale.

Gli interruttori sono `hooks.reminder`, `hooks.intent` e `hooks.changelog` (`config.yaml`, default `true`). Ogni esecuzione scrive una riga in `logs/hooks.log` dentro `LIMET2_HOME`.

Latenza misurata (`tests/bench/test_bench_hooks.py`, processo Python, avvio dell'interprete incluso, Windows): p95 sotto i 500 ms per `userPromptSubmitted`, `preCompact`, `postToolUse` e `preToolUse`; sotto i 1500 ms per `sessionStart`, che avvia anche il processo staccato di Qdrant. L'avvio della shell di Copilot CLI (~1,5–3 s) è escluso.

## Skill, agenti e regole

Il plugin porta skill, agenti e le regole R1…R9. Le skill si lanciano come `/limet2-copilot:<skill>`:

| Skill | Cosa fa |
| --- | --- |
| `limet-new`, `limet-task`, `limet-test`, `limet-bug`, `limet-archive` | Il ciclo LIMET: nuova modifica, task, test, bug, archiviazione. Un task diventa `done` solo dopo l'esito `pass` di `limet-gate`; i test li lanci tu. |
| `limet-analyze`, `limet-cerebro`, `limet-doctor`, `limet-status` | Analisi del codice in `docs-limet/`, ricerca nei documenti, controllo dell'ambiente, stato del ciclo. |
| `limet-pr`, `limet-setup`, `limet-dashboard` | Solo su richiesta esplicita. La dashboard arriva con la modifica 0005. |

Gli agenti (`limet-writer`, `limet-gate`, `limet-analyzer`) si chiamano con il nome qualificato `limet2-copilot:<agente>`. Copilot CLI non carica la cartella `rules/`: le regole arrivano all'agente con il blocco di istruzioni, che si scrive nel progetto con `limet.py instructions --project <slug> --target copilot|agents` (lo stesso comando `uv run …` del setup, con `scripts/limet.py`). I template dei documenti sono dentro le skill che li usano, in italiano e inglese.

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
