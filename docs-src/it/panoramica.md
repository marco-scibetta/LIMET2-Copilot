# Panoramica

LIMET2-Copilot è un plugin per [GitHub Copilot CLI](https://github.com/github/copilot-cli). Non sostituisce Copilot: gli dà tre cose che gli mancano, un **metodo**, una **memoria** e delle **regole**.

## Cosa fa {#cosa-fa}

| Idea | Cosa significa per te |
| --- | --- |
| Metodo | Ogni modifica segue lo stesso percorso: proporre, costruire un task alla volta, verificare, testare, archiviare. Ogni passo lascia un documento. |
| Memoria | **CEREBRO** indicizza i documenti del progetto e li rende ricercabili per significato. Ogni risposta cita la fonte. |
| Mappa del codice | **Graphify** disegna chi chiama cosa, così prima di toccare qualcosa si sa che cos'altro può rompersi. |
| Regole | L'agente propone, tu approvi. Gli hook fanno rispettare le regole anche quando il modello "dimentica". |

## Le parti del plugin {#parti}

| Parte | Cosa è |
| --- | --- |
| Skill | Comandi come `/limet2-copilot:limet-new`, uno per ogni momento del ciclo. Vedi [Riferimento comandi](riferimento-comandi.md#skill). |
| Agenti | `limet-writer` scrive i documenti, `limet-gate` li verifica in sola lettura, `limet-analyzer` documenta un progetto sconosciuto. |
| Hook | Programmi che Copilot CLI lancia in momenti precisi: portano il contesto nella sessione, bloccano i comandi rischiosi, annotano le modifiche. |
| Regole R1…R9 | Il testo che l'agente legge nel blocco di istruzioni del progetto. Vedi [Riferimento comandi](riferimento-comandi.md#regole). |
| Server MCP | `cerebro` cerca nei documenti, `graphify` interroga il grafo, `db` legge il database in sola lettura. |
| Dashboard | Una pagina web locale con lo stato del lavoro e dei servizi. Vedi [Dashboard](dashboard.md#navigazione). |

## Il ciclo LIMET {#ciclo}

1. **Proponi** con `limet-new`: nasce la proposta, la specifica e il piano.
2. **Costruisci** un task alla volta con `limet-task`.
3. **Verifica** con `limet-gate`: un agente diverso da quello che ha scritto controlla il lavoro.
4. **Testa** con `limet-test`: i test li lanci tu.
5. **Archivia** con `limet-archive`.

Per un difetto c'è `limet-bug`, che apre un ciclo dedicato. Se ti perdi, `limet-status` dice dove sei. Il dettaglio è in [Workflow](workflow.md#ciclo).

## Cosa non fa, per scelta {#limiti}

::: note
Il plugin non lancia mai build, test o comandi distruttivi al posto tuo, non fa `git commit` né `git push`, e non avvia Copilot dalla dashboard: la dashboard prepara il comando e lo incolli tu.
:::

- Non indicizza da solo i documenti: il [Re-index](dashboard.md#operazioni) lo avvii tu.
- Non scrive sul repository remoto senza anteprima e conferma. Vedi [Repository remoti](repository-remoti.md#anteprima).
- Non funziona su macOS: sono supportati Windows (x86_64) e Linux (x86_64 o aarch64).
