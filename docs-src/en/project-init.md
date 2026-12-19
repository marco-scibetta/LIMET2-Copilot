# Project init

Registering a project means telling the plugin where the code and the documents are, so CEREBRO can index them.

## From the dashboard {#da-dashboard}

**New** › **New project**, five steps:

1. **Name**: a short identifier; the *slug* (lowercase, no spaces) comes from it.
2. **Root**: the project folder.
3. **Documents**: the folders to index (usually `docs`).
4. **Options**: index changes and archive, enable Graphify, linked projects.
5. **Summary**: check and confirm.

Then run the first Re-index (see [First run](primo-avvio.md#primo-reindex)).

## From the command line {#da-cli}

```text
/limet2-copilot:limet-setup
```

The skill guides the registration of a new project. Alternatively the `init` command of the CLI (see [Command reference](riferimento-comandi.md#cli)).

## Instructions for the agent {#istruzioni}

The plugin writes into the project an instruction block (with rules R1…R9) between markers it recognises: you can add other text outside the block, which stays untouched. There are two formats: `copilot` (`.github/copilot-instructions.md`) and `agents` (`AGENTS.md`). They are regenerated with the `instructions` command.

## Analyse an existing project {#analisi}

For a project you do not know use `/limet2-copilot:limet-analyze`: the `limet-analyzer` agent produces the module map, the architecture and the glossary, with file and line citations. The project's `analyze` option ([`projects.<slug>.analyze`](impostazioni.md#projects-analyze)) controls whether it may work without asking for confirmation.
