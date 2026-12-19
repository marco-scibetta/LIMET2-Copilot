# FAQ

## Do I need internet? {#internet}
To install, yes (plugin, Python, Qdrant, model). Afterwards, search, the dashboard and the guides work locally. Only Copilot CLI and the remote repository integration use the network.

## Do my documents leave my computer? {#privacy}
Indexing and search happen on your computer, with local Qdrant and Ollama, without telemetry. What reaches Copilot is decided by Copilot CLI.

## Why does the agent not run the tests? {#test}
It is a rule (R2): the test output fills the context. The agent gives you the command and waits for the outcome.

## Why do I run the Re-index? {#reindex}
Rule R3: it is a long operation and it changes the knowledge base, so you decide it, from the dashboard.

## Can I use more than one project? {#progetti}
Yes. Each has its own collection; the selector at the top chooses the active one and [linked projects](impostazioni.md#projects-linked) are included in the search.

## Can I use my own Qdrant? {#qdrant}
Yes: set [`infra.qdrant.managed`](impostazioni.md#infra-qdrant-managed) to `false` and give [`infra.qdrant.url`](impostazioni.md#infra-qdrant-url).

## Does it work on macOS? {#macos}
No: Windows (x86_64) and Linux are supported.

## Can I have it together with the previous version of LIMET2? {#coesistenza}
Yes, but in the same project it is better to have only one active with Copilot. See [Coexistence](installazione.md#coesistenza).

## Where is my data? {#dati}
In `~/.limet2-copilot` (configuration, logs, Qdrant data). With `--uninstall --purge` it is deleted.

## How do I change language? {#lingua}
With the IT/EN switch at the top: it applies to the interface and to the guides ([`general.language`](impostazioni.md#general-language)).
