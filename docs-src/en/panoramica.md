# Overview

LIMET2-Copilot is a plugin for [GitHub Copilot CLI](https://github.com/github/copilot-cli). It does not replace Copilot: it gives it three things it lacks, a **method**, a **memory** and **rules**.

## What it does {#cosa-fa}

| Idea | What it means for you |
| --- | --- |
| Method | Every change follows the same path: propose, build one task at a time, verify, test, archive. Each step leaves a document. |
| Memory | **CEREBRO** indexes the project documents and makes them searchable by meaning. Every answer cites its source. |
| Code map | **Graphify** draws who calls what, so before touching something you know what else may break. |
| Rules | The agent proposes, you approve. Hooks enforce the rules even when the model "forgets". |

## The parts of the plugin {#parti}

| Part | What it is |
| --- | --- |
| Skills | Commands such as `/limet2-copilot:limet-new`, one for each moment of the cycle. See [Command reference](riferimento-comandi.md#skill). |
| Agents | `limet-writer` writes the documents, `limet-gate` checks them read-only, `limet-analyzer` documents an unknown project. |
| Hooks | Programs that Copilot CLI runs at specific moments: they bring context into the session, block risky commands and note changes. |
| Rules R1…R9 | The text the agent reads in the project's instruction block. See [Command reference](riferimento-comandi.md#regole). |
| MCP servers | `cerebro` searches the documents, `graphify` queries the graph, `db` reads the database read-only. |
| Dashboard | A local web page with the state of the work and of the services. See [Dashboard](dashboard.md#navigazione). |

## The LIMET cycle {#ciclo}

1. **Propose** with `limet-new`: the proposal, specification and plan are born.
2. **Build** one task at a time with `limet-task`.
3. **Verify** with `limet-gate`: an agent different from the one that wrote the work checks it.
4. **Test** with `limet-test`: you run the tests.
5. **Archive** with `limet-archive`.

For a defect there is `limet-bug`, which opens a dedicated cycle. If you get lost, `limet-status` tells you where you are. The details are in [Workflow](workflow.md#ciclo).

## What it deliberately does not do {#limiti}

::: note
The plugin never runs builds, tests or destructive commands for you, does not run `git commit` or `git push`, and does not start Copilot from the dashboard: the dashboard prepares the command and you paste it.
:::

- It does not index the documents on its own: you start the [Re-index](dashboard.md#operazioni).
- It does not write to the remote repository without a preview and confirmation. See [Remote repositories](repository-remoti.md#anteprima).
- It does not work on macOS: Windows (x86_64) and Linux (x86_64 or aarch64) are supported.
