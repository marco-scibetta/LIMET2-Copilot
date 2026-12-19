# Note di rilascio

## In arrivo (0.3.0) {#in-arrivo}

- Dashboard locale con Home, Nuovo, Cerca, Artefatti, Integrazioni, Operazioni e Impostazioni (vedi [Dashboard](dashboard.md#navigazione)).
- Job in background per Init, Re-index, Graphify e download del modello, con log e annullamento.
- Integrazione opzionale con GitHub e GitLab, con anteprima delle scritture (vedi [Repository remoti](repository-remoti.md#configurazione)).
- Queste guide in HTML, in italiano e in inglese, collegate dalla dashboard.

## 0.2.0 {#v0-2-0}

Il flusso di lavoro LIMET: riga di comando (`status`, `run-tests`, `pr`, `doctor`), blocco di istruzioni con le regole R1…R9, tre agenti e dodici skill. Vedi [Workflow](workflow.md#ciclo) e [Riferimento comandi](riferimento-comandi.md#skill).

## 0.1.0 {#v0-1-0}

Le fondamenta: installazione e setup (Python privato, Qdrant, Ollama), server MCP `cerebro`, `db` e `graphify`, e hook. Vedi [Installazione](installazione.md#setup).

::: note
Le versioni 0.x sono pre-release: formati e configurazione possono ancora cambiare. La 1.0.0 arriverà quando saranno stabili. L'elenco completo è nel file `CHANGELOG.md` del repository.
:::
