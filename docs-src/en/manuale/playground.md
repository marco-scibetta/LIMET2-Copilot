# Playground

## Isolated environment {#cap-pg-introduzione}

The Playground creates a separate home, Qdrant on port 6434, a dashboard on
8788, and two documentation projects, `pg_shop`/`pg_lib`. VCS remains off. The launchers
sanitize overrides and start Copilot from the `workspace/pg-shop` root.

Run the exercises in order, PG-01…PG-06. The catalog below is generated
from the canonical `plugins/limet2-copilot/playground/exercises.json` file; the manual
does not maintain a second copy of the steps.

## Safety and recovery {#cap-pg-sicurezza}

- Reset/remove require the Playground manifest.
- No ports are opened during reset/remove.
- Services are stopped with a verified process identity.
- Reset recreates config, the registry, and samples from the baseline.
- Remove requires consent and completes the tombstone in a resumable way.
- The main Qdrant and external collections remain outside the target.

<!-- PLAYGROUND_EXERCISES -->
