# Note di rilascio

## 1.0.0 {#v1-0-0}

- Prima release stabile del plugin: ciclo LIMET, dashboard, MCP CEREBRO/Graphify/DB, hook e guardrail.
- Manuale e guide completi in italiano e inglese, con Playground isolato e sei esercizi PG.
- Packaging, installazione/aggiornamento/disinstallazione, integrazione VS Code e CI Windows/Ubuntu verificati.
- Configurazione e formati dei documenti di ciclo congelati per la linea 1.x; le scritture GitHub/GitLab restano opt-in e confermate.

## 0.3.0 {#v0-3-0}

- Dashboard locale con Home, Nuovo, Cerca, Artefatti, Integrazioni, Operazioni e Impostazioni (vedi [Dashboard](dashboard.md#navigazione)).
- Job in background per Init, Re-index, Graphify e download del modello, con log e annullamento.
- Integrazione opzionale con GitHub e GitLab, con anteprima delle scritture (vedi [Repository remoti](repository-remoti.md#configurazione)).
- Queste guide in HTML, in italiano e in inglese, collegate dalla dashboard.

## 0.2.0 {#v0-2-0}

Il flusso di lavoro LIMET: riga di comando (`status`, `run-tests`, `pr`, `doctor`), blocco di istruzioni con le regole R1…R9, tre agenti e dodici skill. Vedi [Workflow](workflow.md#ciclo) e [Riferimento comandi](riferimento-comandi.md#skill).

## 0.1.0 {#v0-1-0}

Le fondamenta: installazione e setup (Python privato, Qdrant, Ollama), server MCP `cerebro`, `db` e `graphify`, e hook. Vedi [Installazione](installazione.md#setup).

::: note
Le versioni 0.x restano pre-release storiche. Dalla 1.0.0 il ciclo, i formati dei documenti e la configurazione seguono la compatibilità stabile della linea 1.x. L'elenco completo è nel file `CHANGELOG.md` del repository.
:::
