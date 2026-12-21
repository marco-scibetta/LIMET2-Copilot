# Troubleshooting

## Method {#cap-10-metodo}

1. Run `limet-doctor`.
2. Read the cause and remedy, not just the status.
3. Check the log for the named component.
4. Reproduce on known root and home folders.
5. Do not change multiple components at once.

The [Troubleshooting guide](../risoluzione-problemi.md#frequenti) retains the
in-depth failure catalog.

## Local services {#cap-10-servizi}

| Symptom | Likely cause | Remedy |
| --- | --- | --- |
| Dashboard `Failed to fetch` | backend stopped, different port, or expired token | start `limet-dashboard` and use the printed URL |
| Qdrant does not respond | stopped process or foreign port | doctor, `qdrant.log`, release the unrelated process |
| Ollama does not respond | missing service or model | start Ollama, then download the model with consent |
| MCP missing | aligned venv but server not started | check launcher and `mcp.json` |
| Empty search | index not created or wrong project | count/sources, then user Re-index |

## Configuration {#cap-10-config}

A `LIMET2_*` variable takes precedence over the file. In the Playground, launchers remove
overrides before setting `LIMET2_HOME`. A configuration error is not
fixed with a silent default.

If the config is malformed, correct the indicated file or restore a valid backup.
If a key is protected by the Playground, use reset instead of a forced import.

## Processes and files {#cap-10-processi}

The lifecycle does not terminate a PID based on the number alone. Verify the executable,
start time, and working folder. If a port remains occupied:

1. do not delete state or storage;
2. identify the process;
3. stop your own process;
4. verify that the port is released;
5. retry the operation.

## Documentation {#cap-10-documentazione}

If the documents SPA remains empty, check the backend first. The served fragments
are generated JSON; a 404 can indicate a page outside the allow-list or output that was
not built.

If the old guide appears, verify that the fragment and SPA route are consistent
with the build and with `tools/build_docs.py --check`.

## Escalation {#cap-10-escalation}

Keep:

- the complete message;
- plugin and Copilot CLI versions;
- home and project (without secrets);
- command, exit code, and log;
- reproduction steps.

Do not attach tokens, passwords, unnecessary private paths, or complete DB output.
