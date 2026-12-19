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
| Plugins, agents and skills installed from the CLI | verified: VS Code discovers them in agent mode |
| MCP server names in the VS Code chat | verified: `cerebro`, `db`, `graphify`, without a prefix; the uninstalled environment prevents listing individual tools |
| Hooks and `COPILOT_PLUGIN_ROOT` in VS Code | verified: a new chat adds `sessionStart` and `userPromptSubmitted` to `hooks.log`; a write adds `postToolUse` |
| Skill command name in the VS Code chat | verified: `/limet2-copilot:<skill>`, for example `/limet2-copilot:limet-new` |
| Cycle creation with `limet-new` | verified: the skill creates the folder, `PLAN.md` and `TASK_LIST.md`; the test was removed after verification |

Individual MCP tools remain to be checked after [setup](installazione.md#percorso-a): without the venv and Qdrant, all three servers deliberately stop with the prescribed remedy. All other verified flows are available in both Copilot CLI and VS Code; see [Workflow](workflow.md#ciclo).
