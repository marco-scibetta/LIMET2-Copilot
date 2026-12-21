# Remote GitHub and GitLab repositories

## Opt-in activation {#cap-08-opt-in}

VCS integration is off for every project. It is enabled only after choosing
the provider, repository, branch, and minimum permissions. The token never enters
the model context.

Supported providers:

- GitHub.com and GitHub Enterprise Server;
- GitLab.com and self-managed GitLab with API v4.

The [Remote repositories guide](../repository-remoti.md#configurazione) describes
fields, tokens, and tests.

## Modes {#cap-08-modalita}

**Read-only** exposes VCS-01, VCS-02, and the local VCS-07 report. The
read/write mode adds operations VCS-03…VCS-08, but every write uses
preview, confirmation, and `vcs apply --yes`.

`limet-task` and `limet-archive` do not make a remote call merely because the
project is enabled: they must reach an explicit proposal.

## Operations {#cap-08-operazioni}

| ID | Operation | R/W |
| --- | --- | --- |
| VCS-01 | Read issue | R |
| VCS-02 | Start the cycle from an issue | local R, no remote write |
| VCS-03 | Create an issue from BUG_REPORT | W |
| VCS-04 | Comment on archiving | W |
| VCS-05 | Create draft PR/MR | W |
| VCS-06 | Update PR/MR description | W |
| VCS-07 | Review PR/MR; optional comment | R report, W comment |
| VCS-08 | Sync TASK_LIST → issue | W, one direction |

Push, merge, issue closure, and MR merge are not part of the integration.

## Preview and apply {#cap-08-anteprima}

Every write saves a preview with a fingerprint, project, expiry, endpoint, and
differences. Applying it is single-use and recalculates the fingerprint; an altered
or expired preview is not applied.

## Common errors {#cap-08-errori}

- **VCS off:** no network request; enable the project only if it is really needed.
- **Insufficient token:** use the minimum permissions indicated by the dashboard.
- **Non-remote branch:** publish the branch separately; a PR does not force a push.
- **Draft PR unavailable:** on a GitHub plan that rejects it, choose a normal PR with a new preview.
- **GHES/self-managed GitLab:** verify API URL, TLS, and CA; do not disable TLS verification.

::: warning
Do not put tokens in `projects.json`, logs, documents, or copied commands. Use
dedicated secrets and variables.
:::
