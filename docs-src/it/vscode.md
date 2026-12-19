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
| Nome dei tool MCP nella chat di VS Code | non verificato |
| Hook e variabile con la cartella del plugin in VS Code | non verificato |
| Nome del comando delle skill nella chat di VS Code | non verificato |

Finché un punto è «non verificato», il lavoro principale resta in Copilot CLI: vedi [Workflow](workflow.md#ciclo).
