# MCP database

## Purpose {#cap-06-scopo}

The `db` MCP server runs read-only SQL queries against a project database.
It answers data questions without turning Copilot into an
administrative client.

## Configuration {#cap-06-configurazione}

Set per project:

- `db.enabled`;
- PostgreSQL engine, host, and port;
- database and user;
- password as a secret;
- `sslmode`;
- row limit and timeout.

Non-secret values are managed in Settings; the password is in
`secrets.yaml` or a dedicated variable and is returned only as a “set” status.

The [Settings guide](../impostazioni.md#database) is the field reference.

## Read-only session {#cap-06-read-only}

The connection opens a read-only transaction. SQL outside `SELECT`/`WITH`,
unexpected multiple comments, or concatenated statements are rejected before
execution. The row limit and timeout protect the database and session.

The doctor tests the connection and `SELECT 1` without changing the schema.

## Secure procedure {#cap-06-procedura}

1. Enable DB only for the correct project.
2. Set the host, port, database, and user.
3. Write the secret from the dashboard.
4. Run the connection test.
5. Formulate the query with limits and minimal columns.
6. For schema or data changes, use the DBA channel, not this tool.

## Common errors {#cap-06-errori}

| Symptom | Cause | Remedy |
| --- | --- | --- |
| DB disabled | `db.enabled` is false | enable it only for the correct project |
| Missing password | secret not set | update the secret in Settings |
| Timeout | network or expensive query | reduce columns/rows and check the server |
| Write rejected | the session is read-only | do not adapt the query; use the DBA process |
| Wrong host | different project or environment | compare CFG-04 with the active root |

::: danger
Do not add convenience fields or tables to the database. The MCP tool is for
observing and documenting, not for bypassing constraints or permissions.
:::
