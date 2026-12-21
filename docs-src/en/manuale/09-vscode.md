# Using Visual Studio Code

## Agent mode {#cap-09-agent-mode}

A plugin installed through Copilot CLI can be detected by VS Code. Skills, agents,
and MCP servers remain part of the plugin; the chat shows the entries available in
the session.

Open the project from the registered root and verify it with `/env`, `/skills list`,
`/agent`, and `/mcp`.

The [VS Code guide](../vscode.md#oggi) keeps the outcomes specific to hook events
and differences between the two clients.

## Environment inheritance {#cap-09-ambiente}

Components must use the same `LIMET2_HOME`. If a session does not receive the
Playground variable, the lifecycle command rejects the session and the hooks cannot
use the isolated home.

For the Playground, the recommended and verifiable channel is the launcher generated
by the CLI, not a manual configuration copied into the chat.

## Supported hooks {#cap-09-hook}

Hooks exposed by the host can have different names or semantics. The plugin
adapts an event only when it preserves the expected cycle effect:

- session context;
- pre-tool guardrail;
- post-edit tracking;
- snapshot before compaction.

An unsupported event must be clearly reported as unverified, never assumed to
work.

## Recommended flow {#cap-09-flusso}

1. Open the repository from the correct root.
2. Verify the project, skills, and MCP with the doctor.
3. Start the skill suited to the intent.
4. Approve the plan.
5. Let the agent work with the allowed tools.
6. Run the checks and confirm persistent steps.

## Limits {#cap-09-limiti}

- Remote VS Code/GitHub cloud is outside the Playground verification scope.
- The CLI remains the authoritative source for the installed command.
- The manual uses verified shell paths, not GUI-dependent commands.

::: note
If a feature is verified in the CLI but not in VS Code, it is documented as a limit
and not as a guarantee.
:::
