# CEREBRO and Graphify

## Register a project {#cap-05-progetti}

The `root` folder and `docs` sources are registered in `projects.json`. The slug
is derived from the name; it is not changed as a free-form path. Linked projects
are searched together only when the relationship is present.

The [Project init guide](../project-init.md#da-dashboard) shows Init from the dashboard
and from the CLI.

## Indexing {#cap-05-cerebro}

CEREBRO converts files, splits text into chunks, creates embeddings with Ollama, and
writes to the project collection. The `cache/manifests/<slug>.json` file
stores hashes and counts for incremental reuse.

```text
uv run --no-project --quiet --python 3.12 "<plugin>/scripts/cerebro.py" ingest <slug>
```

Re-index belongs to the user. The available modes are:

- `incremental`: calculates only what changed;
- `force`: recalculates the project after estimation/confirmation;
- `clean`: also removes sources that are no longer present.

The dashboard exposes the same operations as jobs, with progress and logs.

## Search {#cap-05-ricerca}

The CLI and MCP server search the configured collections and return the project,
source, and chunk. For linked projects, a result can include multiple collections;
errors from one collection remain separate instead of cancelling the others.

```text
uv run --no-project --quiet --python 3.12 "<plugin>/scripts/cerebro.py" search <slug> "domanda" --limit 5
```

## Graphify {#cap-05-graphify}

Graphify builds a graph of symbols and is used to answer “where”,
“who uses,” and “how does it flow” questions. In the development flow, a graph query precedes
targeted confirmation with text search.

Updating the graph remains with the user:

```text
uv run --no-project --quiet --python 3.12 "<plugin>/scripts/limet.py" graphify --project <slug>
```

## Errors and limits {#cap-05-limiti}

| Symptom | Cause | Remedy |
| --- | --- | --- |
| No index | The project has not been indexed | run Re-index |
| Different model | The manifest uses a non-comparable embedding | full/force Re-index |
| Linked collection missing | The slug is not indexed | report the error separately or index the linked project |
| External Qdrant changed | Configuration differs from the Playground manifest | restore the baseline and use the dedicated instance |
| Many chunks | A large document or noisy conversion | use minimal sources and inspect conversion output |

::: note
The Playground always uses its own Qdrant on `127.0.0.1:6434`. An external URL
cannot override the manifest.
:::
