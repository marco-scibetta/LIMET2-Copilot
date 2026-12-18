# Changelog

Versioni SemVer `X.Y.Z`. Il tag `vX.Y.Z` coincide con la versione di `plugin.json`, del catalogo e di `pyproject.toml` (TECN §9.25).

## [Non rilasciato]

### Aggiunto

- Hook multipiattaforma (bash e PowerShell) in `com.github.copilot/hooks/hooks.json`: guardrail, registro modifiche automatico, contesto di sessione, snapshot prima della compattazione, riconoscimento dell'intento e avvio di Qdrant; caricamento pigro dei moduli e bench di latenza (modifica 0003-hook-guardrail, T31…T40).
- Scheletro del repository: cartelle, `.gitignore` e documenti minimi (modifica 0001-fondamenta, T01).
- Catalogo del marketplace `limet2-marketplace` e manifest del plugin `limet2-copilot` 0.1.0 (modifica 0001-fondamenta, T02).
- `pyproject.toml` con Python 3.12 e dipendenze bloccate, `pytest.ini` con i marcatori (modifica 0001-fondamenta, T03).
- `qdrant.lock` con Qdrant 1.20.4 e le impronte SHA-256, più `tools/update_qdrant_lock.py` per aggiornarlo (modifica 0001-fondamenta, T04).
- Libreria `limet2.home`: risoluzione di `LIMET2_HOME` (variabile o `~/.limet2-copilot`, solo percorsi assoluti e fuori dal plugin) e layout dei percorsi (modifica 0001-fondamenta, T05).
- Configurazione e registry dei progetti: schema unico delle chiavi, precedenza default < `config.yaml` < `LIMET2_*`, salvataggio validato e atomico con gli ultimi 10 backup, `projects.json` (modifica 0001-fondamenta, T06).
- Segreti: `secrets.yaml` con permessi del solo utente (POSIX `0600`, Windows ACL), variabile `LIMET2_*` prioritaria, valori mai mostrati né registrati (modifica 0001-fondamenta, T07).
- Controllo di Qdrant: `status`, `start` e `stop` del Qdrant del plugin; non termina né riusa mai un processo che non ha avviato (modifica 0001-fondamenta, T08).
- Setup: base: `plugins/limet2-copilot/scripts/setup.py` con opzioni, ambiente ripulito per i processi figli, prerequisiti (S1), cartella dati con blocco e log (S2) e `--check` che non scrive nulla; corretta la verifica delle porte di `qdrant_ctl` su Linux e macOS (modifica 0001-fondamenta, T09).
- Setup: ambiente Python: S3 crea il venv con `uv sync` da `uv.lock`; S4 verifica Graphify 0.9.32 e `graphify-mcp` nel venv e scrive il marcatore `.limet2-env.json` (modifica 0001-fondamenta, T10).
- Setup: Qdrant: S5 scarica Qdrant con `curl` dalla release ufficiale, verifica lo SHA-256 di `qdrant.lock`, lo estrae in modo sicuro, scrive `qdrant/config.yaml` (solo 127.0.0.1, senza telemetria) e lo avvia; S1 legge `config.yaml` con un lettore minimo e controlla le porte di Qdrant e della dashboard (modifica 0001-fondamenta, T11).
- Setup: Ollama, configurazione e riepilogo: S6 controlla Ollama (versione ≥ 0.11.10), scarica il modello `embeddinggemma` se manca e prova un embedding da 768 dimensioni; installa Ollama solo dopo una conferma interattiva (`--yes` non basta); S7 scrive `config.yaml` e `projects.json` solo se mancano; S8 riepiloga esito, causa e rimedio di ogni passo (modifica 0001-fondamenta, T12).
- Setup: modalità: `--sync` (aggiorna Qdrant con snapshot e ritorno al vecchio se fallisce), `--repair` (ricrea il venv e reinstalla il binario guasto), `--uninstall` (toglie venv e binari, conserva i dati) e `--purge` (cancella la cartella dati con doppia conferma, mai con `--yes`) (modifica 0001-fondamenta, T13).
- Ambiente di test AMB-02: `tests/conftest.py` con le fixture (`run_id`, `limet2_home_tmp`, `albero_plugin_invariato`, `snapshot_collection`, `qdrant_test_client`, `fake_ollama`), client Qdrant che accetta solo `CRB_l2c_test_<run>_*`, controllo delle collection esistenti, salto dei servizi assenti (errore con `LIMET2_CI=1`) e Ollama finto `tests/fixtures/fake_ollama.py` (modifica 0001-fondamenta, T14).
- Integrazione continua: `.github/workflows/ci.yml` esegue unit, packaging, segreti e setup completo su Windows e Ubuntu, carica i log del setup come artefatto e controlla il tag sui rilasci `v*`; azioni fissate con lo SHA. Nel test del setup completo, in CI un prerequisito mancante è un errore e `copilot` non è più richiesto (modifica 0001-fondamenta, T15).
- Segreti su Windows: oltre alla voce dell'utente, si tolgono dal file le voci lasciate da un token elevato (`SYSTEM`, `Administrators`, `OWNER RIGHTS`); l'errore sui permessi ora riporta le voci trovate (modifica 0001-fondamenta, T15, DC-30).
- macOS non è più supportato: tolto dalla CI, da `qdrant.lock` (restano Windows x86_64 e Linux x86_64/aarch64) e dalla mappa delle piattaforme del setup; su macOS il setup si ferma con il rimedio `infra.qdrant.managed: no` (modifica 0001-fondamenta, T15, DC-31).
- Test di packaging: nessuna traccia di Claude nel plugin, tag coerente con la versione, nessuno stato nel plugin e comandi di `CONTRIBUTING.md` presenti alla lettera. `CONTRIBUTING.md` ora ha `uv sync … --frozen` e `copilot plugin enable limet2-copilot` (modifica 0001-fondamenta, T16).
- Test di packaging: il repository non deve avere un `CLAUDE.md` nella radice (modifica 0001-fondamenta, T16, DC-32). Gli script `limet/scripts/limet-index.*` e `limet_related.py` non lo scrivono più (DC-35).
- Documentazione: README e guida di installazione in inglese (`INSTALL-EN.md`), slide inglesi pubblicate su GitHub Pages (`.github/workflows/pages.yml`). `INSTALL.md` ora descrive setup, opzioni e disinstallazione, con i prerequisiti di Ollama su Linux (`zstd`, sudo) e ciò che resta fuori dalla cartella dati, emersi da una prova completa del setup su Ubuntu 24.04.
- Server MCP `cerebro`, `db` e `graphify` (modifica 0002-cerebro-mcp, T17–T30):
  - sonda con Copilot CLI vero: il server MCP riceve `COPILOT_SESSION_CWD` e parte nella cartella del plugin; il progetto si sceglie dalla prima cartella impostata, senza ripiego (T17, T18);
  - `mcp.json` e launcher che avviano i tre server dal venv del plugin, con messaggi chiari se il setup manca; protocollo JSON-RPC in libreria standard (T19, T20);
  - client Qdrant (REST, avvio del Qdrant del plugin se fermo) e client Ollama con un solo modello (`embeddinggemma`) (T21, T22);
  - conversione di PDF, EPUB, Office e HTML in Markdown con le immagini, e ingest incrementale: si rifanno gli embedding solo dei chunk cambiati (T23, T24);
  - `cerebro`: `cerebro_search`, `cerebro_count` e `cerebro_list` sul progetto corrente e sui collegati, con errori chiari per ogni progetto (T25);
  - `db`: `db_query` di sola lettura su PostgreSQL, con password mai mostrata e raccomandazione di un ruolo in sola lettura (T26, DC-15);
  - `graphify`: server minimo sul grafo del progetto, con controllo della versione (T27);
  - `scripts/cerebro.py`: indicizzare, cercare e gestire i progetti dal terminale in attesa della dashboard (T28);
  - prove di integrazione su stdio, Qdrant e PostgreSQL veri (T29) e prova di prestazioni `tests/bench/test_bench_cerebro.py`, solo sulla macchina di riferimento (T30);
  - `cerebro` riusa il client Qdrant tra le chiamate: la ricerca non lo ricrea più (circa 80–200 ms in meno per chiamata su Windows) (T30).
- `INSTALL.md` e `INSTALL-EN.md`: sezione sui server MCP, sull'uso di `scripts/cerebro.py`, sui tempi su CPU e sul ruolo PostgreSQL in sola lettura (modifica 0002-cerebro-mcp, T30).
