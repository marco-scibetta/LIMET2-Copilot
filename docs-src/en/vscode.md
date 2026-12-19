# VS Code

## What exists today {#oggi}

The dashboard can prepare the command for the **VS Code chat**: choose the **VS Code (chat)** destination in the command box (or set [`general.command_target`](impostazioni.md#general-command-target) to `vscode`), press **Prepare**, copy and paste into the chat. The command has the same form `/limet2-copilot:<skill> ...`.

::: note
The dashboard does not start or drive VS Code: it only prepares the text to paste.
:::

## What is verified and what is not {#manca}

The VS Code plugin is the same as for Copilot CLI: you install it from a terminal (see [Installation](installazione.md#percorso-a)) and VS Code uses it in agent mode.

| Point | Result |
| --- | --- |
| Command preparation from the dashboard | verified |
| Name of the MCP tools in the VS Code chat | not verified |
| Hooks and the plugin folder variable in VS Code | not verified |
| Name of the skill command in the VS Code chat | not verified |

While a point is "not verified", the main work stays in Copilot CLI: see [Workflow](workflow.md#ciclo).
