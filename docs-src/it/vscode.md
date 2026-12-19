# VS Code

## Cosa c'è oggi {#oggi}

La dashboard può preparare il comando per la **chat di VS Code**: scegli la destinazione **VS Code (chat)** nella casella dei comandi (o imposta [`general.command_target`](impostazioni.md#general-command-target) a `vscode`), premi **Prepara**, copia e incolla nella chat. Il comando ha la stessa forma `/limet2-copilot:<skill> ...`.

::: note
La dashboard non avvia né comanda VS Code: prepara solo il testo da incollare.
:::

## Cosa è verificato e cosa no {#manca}

Il plugin per VS Code è lo stesso di Copilot CLI: si installa da terminale (vedi [Installazione](installazione.md#percorso-a)) e VS Code lo usa in modalità agente.

| Punto | Esito |
| --- | --- |
| Preparazione del comando dalla dashboard | verificato |
| Plugin, agenti e skill installati dalla CLI | verificato: VS Code li rileva nella modalità agente |
| Nomi dei server MCP nella chat di VS Code | verificato: `cerebro`, `db`, `graphify`, senza prefisso; l'ambiente non installato impedisce di elencare i singoli tool |
| Hook e `COPILOT_PLUGIN_ROOT` in VS Code | verificato: una nuova chat aggiunge `sessionStart` e `userPromptSubmitted` a `hooks.log`; una scrittura aggiunge `postToolUse` |
| Nome del comando delle skill nella chat di VS Code | verificato: `/limet2-copilot:<skill>`, per esempio `/limet2-copilot:limet-new` |
| Creazione di un ciclo con `limet-new` | verificato: la skill crea la cartella, `PLAN.md` e `TASK_LIST.md`; la prova è stata rimossa dopo il controllo |

I singoli tool MCP restano da controllare dopo il [setup](installazione.md#percorso-a): senza venv e Qdrant i tre server si fermano deliberatamente con il rimedio da eseguire. Per il resto, i flussi verificati sono disponibili sia in Copilot CLI sia in VS Code; vedi [Workflow](workflow.md#ciclo).
