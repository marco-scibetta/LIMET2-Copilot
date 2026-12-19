<p align="center">
  <a href="https://marco-scibetta.github.io/LIMET2-Copilot/">
    <img src="docs-limet/presentazione/assets/img/limet-hero-EN.svg" alt="LIMET2-Copilot, a plugin for GitHub Copilot CLI: the method, the memory and the guardrails that turn your AI assistant into a reliable team. Click to take the animated tour." width="100%">
  </a>
</p>

<p align="center">
  <a href="https://marco-scibetta.github.io/LIMET2-Copilot/"><b>Take the animated tour &rarr;</b></a><br>
  <sub>30 slides, right in your browser. Built for developers and managers alike.</sub>
</p>

> **Pre-release 0.3.0.** Available: setup, hooks and guardrails, the CEREBRO, Graphify and DB MCP servers, the LIMET workflow (skills, agents, rules, `status` and `run-tests`), the local dashboard, optional GitHub/GitLab integration and the HTML guides in Italian and English (open them from the dashboard, or from `plugins/limet2-copilot/docs/html/it/panoramica.html`). See the [changelog](CHANGELOG.md) for the exact contents and known limitations.

## Your AI assistant is brilliant. Is it reliable?

AI assistants write great code, but they work like a brilliant consultant on day one: they don't know the history of your project and they don't follow a process. The risk is not that the AI is slow. The risk is that it is fast in the wrong direction.

**LIMET2-Copilot** is a plugin for [GitHub Copilot CLI](https://github.com/github/copilot-cli). It does not replace Copilot: it gives it the three things it lacks, a **method**, a **memory** and **rules**.

## Four ideas to remember

| | What it means for you |
| --- | --- |
| **Method** | Every change follows the same path: propose, build one task at a time, verify, test, archive. Each step leaves a document, so decisions are never lost. |
| **Memory** | **CEREBRO** turns your project documents into a memory the AI can search *by meaning*. Ask "how do I sign in with my company account?" and it finds the paragraph about "SSO login", even without a single word in common. Every answer cites its source. |
| **Code map** | **Graphify** draws a map of your code: what calls what, what depends on what. Before touching something, the AI knows what else could break. |
| **Guardrails** | The AI proposes, you approve. Risky commands stay in your hands, and the rules are enforced by hooks, so they hold even when the model "forgets". |

<p align="center">
  <a href="https://marco-scibetta.github.io/LIMET2-Copilot/">
    <img src="docs-limet/presentazione/assets/img/limet-tour-EN.png" alt="A preview of six slides from the animated tour. Click to open it." width="100%">
  </a>
</p>

## How it works: a hive

Like a beehive: many small specialists, one goal. Each one has a single job, and none of them works alone.

| In the hive | In LIMET2-Copilot | What it does |
| --- | --- | --- |
| Workers | **12 skills** | One slash command for every moment: `/limet-new`, `/limet-task`, `/limet-test`, `/limet-bug`, `/limet-archive`, `/limet-status` and more. Or just describe what you want: the plugin suggests the right one. |
| Specialists | **3 agents** | `limet-writer` writes the documents. `limet-gate` reviews them with fresh eyes and cannot change anything. `limet-analyzer` explains an unfamiliar project in 7 documents. None of them can run terminal commands. |
| Sentinels | **5 hooks** | Small programs that Copilot CLI runs automatically at key moments: they bring the project context into each session, stop risky commands, log every change and save the state before a long conversation is compacted. |
| The law | **9 rules** | Your OK comes first. Builds, tests and destructive commands are yours to run. Git writes only after a preview, never a push or a merge. |
| Honeycombs | **3 MCP servers** | `cerebro` searches the documents, `graphify` queries the code map, `db` reads the project database, read-only. MCP is the open standard that lets an AI assistant use external tools: think of it as a universal plug. |
| The hive at a glance | **Dashboard** | A local web page that shows the work in progress and the health of every service, and prepares the right command for Copilot. |
| The honey cell | **You** | You decide and you approve. |

## The LIMET cycle

<p align="center">
  <a href="https://marco-scibetta.github.io/LIMET2-Copilot/#5">
    <img src="docs-limet/presentazione/assets/img/limet-cycle-EN.svg" alt="The LIMET cycle: 1 Propose with /limet-new, 2 Build with /limet-task, 3 Verify with the limet-gate agent, 4 Test with /limet-test, 5 Archive with /limet-archive." width="100%">
  </a>
</p>

The check in step 3 is done by a different agent from the one that wrote the work, just like a code review. Found a bug? `/limet-bug` opens a dedicated cycle. Lost? `/limet-status` tells you where you are and what comes next.

## What it does not do, by design

- **It does not run commands for you.** The agents have no terminal tool, and the dashboard prepares the prompt: you paste it.
- **It does not change your database.** The `db` server is read-only, returns at most 100 rows and never shows the password.
- **It does not confuse "similar" with "certain".** Search results come with a score and a source you can check.
- **It does not talk to the outside world on its own.** GitHub and GitLab integrations are off until you turn them on.
- **It keeps your knowledge at home.** Document indexing, embeddings and the code map run on your machine. Only what Copilot needs for the conversation goes to its model, as usual.

You always have the final say.

## Get started

> **Status:** in active development. The features shown in the tour are being released stage by stage.

You need [GitHub Copilot CLI](https://github.com/github/copilot-cli), git and [uv](https://docs.astral.sh/uv/). Windows and Linux are supported.

```text
copilot plugin marketplace add marco-scibetta/LIMET2-Copilot
copilot plugin install limet2-copilot@limet2-marketplace
```

Then prepare the environment once. uv downloads Python 3.12 if needed; the setup checks the prerequisites, creates a private Python environment with Graphify and the other libraries, installs Qdrant locally and connects Ollama, which it installs only if you confirm.

```powershell
# Windows (PowerShell)
uv run --no-project --no-config --managed-python --python 3.12 "$HOME\.copilot\installed-plugins\limet2-marketplace\limet2-copilot\scripts\setup.py"
```

```bash
# Linux
uv run --no-project --no-config --managed-python --python 3.12 ~/.copilot/installed-plugins/limet2-marketplace/limet2-copilot/scripts/setup.py
```

On Linux, if you don't have Ollama yet, install `zstd` first (`sudo apt-get install zstd`): Ollama's installer needs it.

To check that everything is in place without changing anything, run the same setup command with `--check`.

To remove it, run the setup with `--uninstall` first, then `copilot plugin uninstall limet2-copilot@limet2-marketplace`.

The full guide, with every setup option, is in [INSTALL-EN.md](INSTALL-EN.md). In italiano: [INSTALL.md](INSTALL.md).

## More

- **Slides:** [take the animated tour](https://marco-scibetta.github.io/LIMET2-Copilot/), 30 slides right in your browser.
- **Slide in italiano:** [docs-limet/presentazione](docs-limet/presentazione/README.md). Scarica il repository e apri `index.html`.
- **Installation:** [INSTALL-EN.md](INSTALL-EN.md). In italiano: [INSTALL.md](INSTALL.md).
- **Contributing:** [CONTRIBUTING.md](CONTRIBUTING.md) and [CHANGELOG.md](CHANGELOG.md) (in Italian).
- **License:** MIT, see [LICENCE](LICENCE).
