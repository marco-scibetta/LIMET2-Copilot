# Impostazioni

Tutta la configurazione si modifica dalla vista **Impostazioni** della dashboard (con anteprima delle differenze, backup automatico e ripristino) oppure a mano in `config.yaml` nella cartella dati. Le variabili d'ambiente prevalgono sul file e la dashboard le segnala. Accanto a ogni campo c'è un «?» che porta alla voce qui sotto.

::: note
I segreti (`db.password`, `vcs.token`) si scrivono ma non si rileggono: non compaiono mai in risposte, log o esportazioni.
:::

## Generale {#generale}

### `general.display_name` {#general-display-name}
Nome mostrato nella dashboard. Predefinito: l'utente del sistema operativo.

### `general.language` {#general-language}
Lingua dell'interfaccia e delle guide: `it` o `en`.

### `general.command_target` {#general-command-target}
Destinazione predefinita dei comandi preparati: `copilot-cli` o `vscode`.

### `general.shell` {#general-shell}
Shell per i comandi copiati: `auto`, `powershell` o `bash`.

### `general.dashboard.port` {#general-dashboard-port}
Porta della dashboard locale. Predefinita 8787, valori da 1024 a 65535.

### `general.dashboard.open_browser` {#general-dashboard-open-browser}
Se `true` (predefinito) il browser si apre all'avvio della dashboard.

### `general.playground` {#general-playground}
Modalità prova. Predefinita `false`.

## Infrastruttura {#infrastruttura}

### `infra.qdrant.managed` {#infra-qdrant-managed}
Se `true` il plugin gestisce un proprio Qdrant; se `false` usi uno tuo e la dashboard non lo controlla.

### `infra.qdrant.port` {#infra-qdrant-port}
Porta del Qdrant gestito. Predefinita 6433.

### `infra.qdrant.autostart` {#infra-qdrant-autostart}
Avvia il Qdrant gestito quando serve.

### `infra.qdrant.url` {#infra-qdrant-url}
Indirizzo di un Qdrant esterno, usato quando `managed` è `false`.

### `infra.ollama.url` {#infra-ollama-url}
Indirizzo di Ollama.

### `infra.ollama.model` {#infra-ollama-model}
Modello di embedding. Predefinito `embeddinggemma`.

::: warning
Cambiare modello o prefissi cambia i vettori: serve un Re-index **Forzato**.
:::

### `infra.ollama.dim` {#infra-ollama-dim}
Dimensione dei vettori. Predefinita 768, deve corrispondere al modello.

### `cerebro.embedding.document_prefix` {#cerebro-embedding-document-prefix}
Prefisso aggiunto ai documenti prima dell'embedding. Se lo cambi serve un Re-index forzato.

### `cerebro.embedding.query_prefix` {#cerebro-embedding-query-prefix}
Prefisso aggiunto alle domande di ricerca. Se lo cambi serve un Re-index forzato.

### `cerebro.ollama.keep_alive` {#cerebro-ollama-keep-alive}
Per quanto Ollama tiene il modello in memoria. Predefinito `30m`.

### `cerebro.reindex.confirm_minutes` {#cerebro-reindex-confirm-minutes}
Soglia in minuti oltre la quale il Re-index chiede conferma. Predefinita 10.

## Hook {#hook}

### `hooks.reminder` {#hooks-reminder}
Interruttore del promemoria delle regole a inizio sessione e dopo la compattazione.

### `hooks.intent` {#hooks-intent}
Interruttore dell'instradamento dell'intento a ogni messaggio.

### `hooks.changelog` {#hooks-changelog}
Interruttore dell'annotazione delle modifiche ai file.

Gli hook scrivono in `logs/hooks.log` nella cartella dati.

## Progetto {#progetto}

### `projects.<slug>.name` {#projects-name}
Nome del progetto.

### `projects.<slug>.root` {#projects-root}
Cartella radice del progetto.

### `projects.<slug>.docs` {#projects-docs}
Cartelle dei documenti da indicizzare.

### `projects.<slug>.include_changes` {#projects-include-changes}
Indicizza anche `limet/changes`.

### `projects.<slug>.include_archive` {#projects-include-archive}
Indicizza anche `limet/archive`.

### `projects.<slug>.modules` {#projects-modules}
Sottoprogetti o moduli del progetto.

### `projects.<slug>.linked` {#projects-linked}
Progetti collegati, inclusi nella ricerca su richiesta.

### `projects.<slug>.graphify` {#projects-graphify}
Abilita il grafo del codice per il progetto.

### `projects.<slug>.analyze` {#projects-analyze}
Se `true`, `limet-analyze` può lavorare senza chiedere conferma a ogni documento. Predefinito `false`, valore booleano.

### `projects.<slug>.infra.qdrant.managed` {#projects-infra-qdrant-managed}
Sostituisce `infra.qdrant.managed` solo per questo progetto.

### `projects.<slug>.infra.qdrant.port` {#projects-infra-qdrant-port}
Sostituisce `infra.qdrant.port` solo per questo progetto.

### `projects.<slug>.infra.qdrant.autostart` {#projects-infra-qdrant-autostart}
Sostituisce `infra.qdrant.autostart` solo per questo progetto.

### `projects.<slug>.infra.qdrant.url` {#projects-infra-qdrant-url}
Sostituisce `infra.qdrant.url` solo per questo progetto.

### `projects.<slug>.infra.ollama.url` {#projects-infra-ollama-url}
Sostituisce `infra.ollama.url` solo per questo progetto.

### `projects.<slug>.infra.ollama.model` {#projects-infra-ollama-model}
Sostituisce `infra.ollama.model` solo per questo progetto.

### `projects.<slug>.infra.ollama.dim` {#projects-infra-ollama-dim}
Sostituisce `infra.ollama.dim` solo per questo progetto.

## Database {#database}

Collegamento in sola lettura a un PostgreSQL. Usa un ruolo che può solo leggere (vedi [Installazione](installazione.md#server-mcp)).

### `db.enabled` {#db-enabled}
Abilita il server `db` per il progetto.

### `db.engine` {#db-engine}
Motore. Oggi solo `postgres`.

### `db.host` {#db-host}
Host del database.

### `db.port` {#db-port}
Porta del database.

### `db.database` {#db-database}
Nome del database.

### `db.user` {#db-user}
Utente, preferibilmente con soli permessi di lettura.

### `db.password` {#db-password}
Password. Segreto: solo scrittura.

### `db.sslmode` {#db-sslmode}
Modalità SSL della connessione.

### `db.row_limit` {#db-row-limit}
Numero massimo di righe restituite. Predefinito 100.

### `db.timeout_seconds` {#db-timeout-seconds}
Tempo massimo per una query. Predefinito 30.

## Repository {#repository}

Opzionale, spento di default. Vedi [Repository remoti](repository-remoti.md#configurazione).

### `vcs.enabled` {#vcs-enabled}
Abilita l'integrazione con il repository remoto.

### `vcs.provider` {#vcs-provider}
`github`, `github-enterprise`, `gitlab` o `gitlab-self-managed`.

### `vcs.api_url` {#vcs-api-url}
Indirizzo dell'API, necessario per le installazioni aziendali o self-managed.

### `vcs.repo` {#vcs-repo}
Il repository, nella forma `owner/nome` o il percorso del progetto GitLab.

### `vcs.default_branch` {#vcs-default-branch}
Ramo predefinito per le pull request.

### `vcs.token` {#vcs-token}
Token di accesso. Segreto: solo scrittura.

### `vcs.token_env` {#vcs-token-env}
Nome della variabile d'ambiente che contiene il token. Predefinita `LIMET2_GITHUB_TOKEN`. Non usare la variabile con cui fai il login a Copilot CLI o a `gh`.

### `vcs.mode` {#vcs-mode}
`read` (solo letture) o `write` (anche scritture, sempre con anteprima).

### `vcs.labels` {#vcs-labels}
Etichette applicate agli elementi creati.

### `vcs.sync_tasks` {#vcs-sync-tasks}
Allinea i task del ciclo con le issue del repository.

### `vcs.ca_file` {#vcs-ca-file}
File di certificati per server con una CA aziendale.

### `vcs.timeout_seconds` {#vcs-timeout-seconds}
Tempo massimo di una chiamata al repository.

## Esporta, importa, backup {#configurazione}

La scheda **Esporta, importa, backup** mostra la configurazione senza segreti, importa un file dopo conferma e ripristina uno dei backup creati a ogni salvataggio.
