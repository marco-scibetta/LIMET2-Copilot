# Remote repositories

Optional integration with GitHub or GitLab to read issues and pull requests and, if you allow it, write them. It is off by default and does **not** connect to anything until you enable it.

## Configuration {#configurazione}

In **Settings** › **Repository** (or in `projects.<slug>.vcs` in the file):

1. Turn on [`vcs.enabled`](impostazioni.md#vcs-enabled).
2. Choose the [provider](impostazioni.md#vcs-provider): `github`, `github-enterprise`, `gitlab` or `gitlab-self-managed`. For the last two give [`vcs.api_url`](impostazioni.md#vcs-api-url).
3. Give the [repository](impostazioni.md#vcs-repo). The **Detect from the local repository** button prefills the fields from the git remote, without saving.
4. Set the token with a dedicated environment variable ([`vcs.token_env`](impostazioni.md#vcs-token-env), default `LIMET2_GITHUB_TOKEN`) or as a secret.
5. Choose the [mode](impostazioni.md#vcs-mode): `read` or `write`.
6. **Test the connection**.

::: warning
Do not reuse the variable you log in to Copilot CLI or `gh` with: use a dedicated one, with minimal permissions. Never write the token in files, URLs or commands.
:::

## Commands {#comandi}

The command is `vcs <operation>` of the [CLI](riferimento-comandi.md#cli); the issue or PR number is positional.

| Operation | Type | What it does |
| --- | --- | --- |
| `detect` | read | Derives provider and repository from the git remote. |
| `test` | read | Tests the connection. |
| `issue-get` | read | Reads an issue. |
| `pr-review` | read | Reads a pull request and its comments. |
| `issue-create` | write | Creates an issue. |
| `issue-comment` | write | Comments on an issue. |
| `pr-create` | write | Creates a pull request. |
| `pr-update` | write | Updates a pull request. |
| `pr-comment` | write | Comments on a pull request. |
| `tasks-sync` | write | Aligns the tasks with the issues. |

## Preview and confirmation {#anteprima}

Every write is **not** executed immediately: it saves a preview with an identifier. You apply it with:

```text
vcs apply --yes <id>
```

The agent never publishes on its own (R8): no push, merge or closing.

::: tip
In `read` mode, write operations are refused.
:::

## Where to use them {#skill}

`limet-new`, `limet-bug`, `limet-task`, `limet-pr` and `limet-archive` have optional VCS steps: they only run if the integration is enabled. See [Workflow](workflow.md#ciclo).
