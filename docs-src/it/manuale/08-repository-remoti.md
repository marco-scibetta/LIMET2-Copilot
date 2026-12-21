# Repository remoti GitHub e GitLab

## Attivazione opt-in {#cap-08-opt-in}

L'integrazione VCS è spenta per ogni progetto. Si abilita solo dopo avere scelto
provider, repository, branch e permessi minimi. Il token non entra mai nel
contesto del modello.

Provider supportati:

- GitHub.com e GitHub Enterprise Server;
- GitLab.com e GitLab self-managed con API v4.

La [guida Repository remoti](../repository-remoti.md#configurazione) descrive
campi, token e test.

## Modalità {#cap-08-modalita}

**Sola lettura** espone VCS-01, VCS-02 e il report locale di VCS-07. La modalità
lettura/scrittura aggiunge le operazioni VCS-03…VCS-08, ma ogni scrittura usa
anteprima, conferma e `vcs apply --yes`.

`limet-task` e `limet-archive` non eseguono una chiamata remota solo perché il
progetto è abilitato: devono arrivare a una proposta esplicita.

## Operazioni {#cap-08-operazioni}

| ID | Operazione | S/L |
| --- | --- | --- |
| VCS-01 | Leggi issue | L |
| VCS-02 | Avvia il ciclo da issue | L locale, nessuna scrittura remota |
| VCS-03 | Crea issue da BUG_REPORT | S |
| VCS-04 | Commenta l'archiviazione | S |
| VCS-05 | Crea PR/MR bozza | S |
| VCS-06 | Aggiorna descrizione PR/MR | S |
| VCS-07 | Revisiona PR/MR; commento opzionale | L report, S commento |
| VCS-08 | Sincronizza TASK_LIST → issue | S, una direzione |

Push, merge, close issue e merge MR non fanno parte dell'integrazione.

## Anteprima e applicazione {#cap-08-anteprima}

Ogni scrittura salva una preview con impronta, progetto, scadenza, endpoint e
differenze. L'applicazione è single-use e ricalcola l'impronta; una preview
modificata o scaduta non viene applicata.

## Errori comuni {#cap-08-errori}

- **VCS spento:** nessuna richiesta di rete, abilita il progetto se davvero serve.
- **Token insufficiente:** usa i permessi minimi indicati dalla dashboard.
- **Branch non remoto:** pubblica il branch separatamente; la PR non forza un push.
- **PR bozza non disponibile:** su un piano GitHub che la nega, scegli una PR normale con nuova anteprima.
- **GHES/GitLab self-managed:** verifica URL API, TLS e CA; non disabilitare la verifica TLS.

::: warning
Non mettere token in `projects.json`, log, documenti o comandi copiati. Usa
segreti e variabili dedicate.
:::
