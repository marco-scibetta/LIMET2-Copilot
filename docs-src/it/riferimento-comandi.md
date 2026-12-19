# Riferimento comandi

## Skill {#skill}

Si lanciano in Copilot CLI come `/limet2-copilot:<skill>`.

| Skill | Quando usarla |
| --- | --- |
| `limet-new` | Aprire una nuova modifica (proposta, specifica, piano). |
| `limet-task` | Eseguire un task del piano, uno alla volta. |
| `limet-test` | Preparare i test di un task o di una modifica. |
| `limet-bug` | Aprire un ciclo per correggere un difetto. |
| `limet-archive` | Chiudere e archiviare una modifica. |
| `limet-analyze` | Documentare un progetto che non conosci. |
| `limet-cerebro` | Cercare nei documenti indicizzati. |
| `limet-doctor` | Diagnosticare l'ambiente. |
| `limet-status` | Sapere a che punto è il ciclo attivo. |
| `limet-pr` | Preparare una pull request. |
| `limet-setup` | Registrare un progetto o rivedere la configurazione. |
| `limet-dashboard` | Aprire la dashboard. |

## Agenti {#agenti}

| Agente | Ruolo |
| --- | --- |
| `limet-writer` | Scrive i documenti del ciclo. |
| `limet-gate` | Verifica il lavoro in sola lettura: non può modificare file. |
| `limet-analyzer` | Analizza e documenta un progetto esistente. |

## Regole R1…R9 {#regole}

| Regola | In breve |
| --- | --- |
| R1 | Approvazione prima di modificare file. |
| R2 | Mai lanciare build, test o comandi distruttivi: te li dà l'agente. |
| R3 | Il Re-index lo avvii tu. |
| R4 | La ricerca nei documenti usa `cerebro_search` con `project=<slug>`. |
| R5 | L'intento del messaggio viene instradato alla skill giusta. |
| R6 | Un task è `done` solo dopo `limet-gate`. |
| R7 | Dopo una compattazione si riparte da `limet-status`. |
| R8 | Le scritture sul repository remoto passano da anteprima e conferma esplicita; mai push, merge o chiusure. |
| R9 | I documenti sono nella lingua del progetto. |

## Hook {#hook}

| Evento | Cosa fa |
| --- | --- |
| `sessionStart` | Porta nella sessione il progetto attivo e le regole. |
| `userPromptSubmitted` | Instrada l'intento del messaggio. |
| `preToolUse` | Blocca i comandi che violano le regole. |
| `postToolUse` | Annota le modifiche ai file. |
| `preCompact` | Salva il contesto prima della compattazione. |

Si spengono singolarmente (vedi [Impostazioni](impostazioni.md#hook)).

## CLI `limet.py` {#cli}

Si lancia con uv:

```text
uv run --no-project --quiet --python 3.12 "<cartella del plugin>/scripts/limet.py" <comando>
```

| Comando | Cosa fa |
| --- | --- |
| `run-tests` | Lancia i test del progetto. |
| `status` | Stato del ciclo. |
| `pr` | Prepara la descrizione di una pull request. |
| `instructions` | Rigenera il blocco di istruzioni: `--project <slug> --target copilot\|agents`. |
| `doctor` | Diagnostica dell'ambiente. |
| `init` | Registra un progetto. |
| `reindex` | Re-index: `--mode incremental\|force\|clean`. |
| `graphify` | Costruisce il grafo del codice. |
| `ollama-pull` | Scarica il modello di embedding. |
| `dashboard` | Avvia la dashboard. |
| `vcs` | Integrazione con il repository remoto. Vedi [Repository remoti](repository-remoti.md#comandi). |

`cerebro.py` ha i sottocomandi `projects add|list|remove`, `ingest`, `search`, `count`, `sources`.
