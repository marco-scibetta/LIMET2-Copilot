# Repository remoti

Integrazione opzionale con GitHub o GitLab per leggere issue e pull request e, se lo permetti, scriverne. È spenta di default e **non** si connette a nulla finché non la abiliti.

## Configurazione {#configurazione}

In **Impostazioni** › **Repository** (o in `projects.<slug>.vcs` nel file):

1. Attiva [`vcs.enabled`](impostazioni.md#vcs-enabled).
2. Scegli il [provider](impostazioni.md#vcs-provider): `github`, `github-enterprise`, `gitlab` o `gitlab-self-managed`. Per le ultime due indica [`vcs.api_url`](impostazioni.md#vcs-api-url).
3. Indica il [repository](impostazioni.md#vcs-repo). Il pulsante **Rileva dal repository locale** precompila i campi dal remote git, senza salvare.
4. Imposta il token con una variabile d'ambiente dedicata ([`vcs.token_env`](impostazioni.md#vcs-token-env), predefinita `LIMET2_GITHUB_TOKEN`) o come segreto.
5. Scegli la [modalità](impostazioni.md#vcs-mode): `read` o `write`.
6. **Prova la connessione**.

::: warning
Non riusare la variabile con cui Copilot CLI o `gh` fanno il login: usane una dedicata, con i permessi minimi. Non scrivere mai il token in file, URL o comandi.
:::

## Comandi {#comandi}

Il comando è `vcs <operazione>` della [CLI](riferimento-comandi.md#cli); il numero di issue o PR è posizionale.

| Operazione | Tipo | Cosa fa |
| --- | --- | --- |
| `detect` | lettura | Ricava provider e repository dal remote git. |
| `test` | lettura | Prova la connessione. |
| `issue-get` | lettura | Legge una issue. |
| `pr-review` | lettura | Legge una pull request e i suoi commenti. |
| `issue-create` | scrittura | Crea una issue. |
| `issue-comment` | scrittura | Commenta una issue. |
| `pr-create` | scrittura | Crea una pull request. |
| `pr-update` | scrittura | Aggiorna una pull request. |
| `pr-comment` | scrittura | Commenta una pull request. |
| `tasks-sync` | scrittura | Allinea i task con le issue. |

## Anteprima e conferma {#anteprima}

Ogni scrittura **non** viene eseguita subito: salva un'anteprima con un identificativo. La applichi tu con:

```text
vcs apply --yes <id>
```

L'agente non pubblica mai da solo (R8): niente push, merge o chiusure.

::: tip
Con la modalità `read` le operazioni di scrittura sono rifiutate.
:::

## Dove usarle {#skill}

`limet-new`, `limet-bug`, `limet-task`, `limet-pr` e `limet-archive` hanno passi VCS opzionali: partono solo se l'integrazione è abilitata. Vedi [Workflow](workflow.md#ciclo).
