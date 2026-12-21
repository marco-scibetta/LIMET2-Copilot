# Hooks and guardrails

## Hook events {#cap-07-eventi}

Hooks receive Copilot events and produce context or reminders:

| Event | Effect |
| --- | --- |
| `sessionStart` | loads the project, cycle, and reminders; probes Qdrant startup |
| `userPromptSubmitted` | suggests the intent and recalls the open task |
| `preToolUse` | applies guardrails before a command/tool |
| `postToolUse` | records changes and updates the change-log queue |
| `preCompact` | saves a readable checkpoint after compaction |

Configuration allows reminders, intent, and the change log to be disabled; the
guardrail remains active.

## Guardrail {#cap-07-guardrail}

The guardrail blocks:

- unauthorized builds or tests;
- commits, pushes, migrations, and deployments without consent;
- destructive deletions or dangerous recursive commands;
- VCS writes without preview/apply;
- escapes from `LIMET2_HOME` or the project.

The block is explicit: it identifies the rule and the reason. An internal hook error
must not become a session error.

## Change log {#cap-07-changelog}

Every edit or create is recorded in the active TASK_LIST with task, path, type,
what changed, and the linked verification. The hook queues the row if the file is
temporarily unwritable; the next task applies it.

The registry remains a traceability function; it does not replace the diff or
human review.

## Coexistence {#cap-07-coesistenza}

The doctor detects a previous LIMET2 installation or external configurations.
Hooks must not apply the same effect twice. A project can therefore
receive a warning without being changed automatically.

The [Troubleshooting guide](../risoluzione-problemi.md#frequenti) contains
remedies for missing hooks.

## Testing hooks {#cap-07-verifica}

1. Check the hook log in `LIMET2_HOME/logs` or in the cache.
2. Submit a new prompt and edit a disposable file.
3. Confirm that the same action produces only one row.
4. Try a prohibited command and verify the reason.
5. Compact only in a dedicated test; verify that context returns.

::: tip
If the plugin reports that a command is blocked, do not rephrase it to
bypass the barrier. Request authorization or correct the cause.
:::
