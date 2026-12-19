# Risoluzione problemi

## Diagnostica {#diagnostica}

**Operazioni** › **Diagnostica** (o `/limet2-copilot:limet-doctor`) esegue i controlli qui sotto. Per ognuno dà esito, causa, rimedio e un comando da copiare; **Ripeti** rilancia il controllo.

### Data folder {#check-data-folder}
La cartella dati `~/.limet2-copilot` manca o non è scrivibile. Lancia il setup (vedi [Installazione](installazione.md#setup)) e controlla i permessi della cartella.

### Python environment {#check-python-environment}
L'ambiente Python privato manca o è danneggiato. Rimedio: setup con `--repair`.

### Configuration {#check-configuration}
`config.yaml` ha un valore non valido. Correggilo in [Impostazioni](impostazioni.md#generale); un backup precedente si ripristina dalla scheda Esporta, importa, backup.

### Project {#check-project}
Nessun progetto attivo o registrato. Registrane uno (vedi [Project init](project-init.md#da-dashboard)).

### Remote repository {#check-remote-repository}
L'integrazione con il repository non risponde o il token non è valido. Vedi [Repository remoti](repository-remoti.md#configurazione) e usa **Prova la connessione**.

### CEREBRO search {#check-cerebro-search}
La ricerca non restituisce risultati: Qdrant o Ollama fermi, oppure la collection è vuota. Controlla [Integrazioni](dashboard.md#integrazioni) e lancia un Re-index.

### Agent instructions {#check-agent-instructions}
Il blocco di istruzioni nel progetto manca o è vecchio. Rigeneralo con il comando `instructions` (vedi [Project init](project-init.md#istruzioni)).

### Foreign Graphify {#check-foreign-graphify}
Il grafo del progetto è stato creato da un altro strumento. Il plugin non lo sovrascrive: rigeneralo dalla vista Integrazioni se vuoi usare il suo.

### Foreign Qdrant {#check-foreign-qdrant}
La porta di Qdrant è occupata da un altro programma. Non viene toccato: cambia [`infra.qdrant.port`](impostazioni.md#infra-qdrant-port) o usa un Qdrant tuo con [`infra.qdrant.managed`](impostazioni.md#infra-qdrant-managed) a `false`.

### Database {#check-database}
Il collegamento al database non riesce. Controlla [host, porta e utente](impostazioni.md#database) e che il ruolo sia di sola lettura.

### Foreign installations {#check-foreign-installations}
Esistono altre installazioni dello stesso plugin che possono confondere gli strumenti. Rimuovi quella che non usi.

### Coexistence {#check-coexistence}
Nel progetto è attivo anche LIMET2 (versione precedente): il plugin abilitato nelle impostazioni di progetto della versione precedente, server MCP con gli stessi nomi (`cerebro`, `db`, `graphify`) in `.mcp.json`, o un suo blocco nei file di istruzioni della versione precedente. Copilot legge quei file e potrebbe applicare le regole dei due plugin. Disattiva LIMET2 (versione precedente) in questo progetto; il controllo non modifica nulla.

### File .env {#check-file-env}
Un file `.env` contiene valori che prevalgono sulla configurazione. Controllalo e togli ciò che non serve.

## Problemi frequenti {#frequenti}

### Il setup si ferma {#setup-fermo}
Rileggi il riepilogo: ogni passo fallito riporta causa e rimedio. Dopo averlo risolto rilancia lo stesso comando: i passi già fatti vengono saltati. Con codice di uscita `3` è già in corso un altro setup.

### La dashboard non si apre {#dashboard-non-si-apre}
Controlla che la porta ([`general.dashboard.port`](impostazioni.md#general-dashboard-port)) sia libera e rilancia `limet-dashboard`. Con Host diversi da `127.0.0.1` e `localhost` la dashboard risponde con un errore.

### Il Re-index è lentissimo {#reindex-lento}
È normale su CPU senza GPU (circa 0,8 frammenti al secondo). Usa la modalità Incrementale e lascia lavorare il job.

### Le guide non si aprono {#guide}
Se `/guide/...` risponde «Guida non trovata», la guida non è inclusa nell'installazione: aggiorna il plugin e rilancia il setup con `--sync`.
