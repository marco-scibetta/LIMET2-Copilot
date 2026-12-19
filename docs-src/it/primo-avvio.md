# Primo avvio

## Verifica dell'installazione {#verifica}

```text
copilot plugin list
```

Il plugin `limet2-copilot` deve risultare abilitato. Poi, in una sessione di Copilot CLI, esegui `/limet2-copilot:limet-doctor`: controlla l'ambiente e per ogni problema indica causa, rimedio e comando. Le cause più frequenti sono in [Risoluzione problemi](risoluzione-problemi.md#diagnostica).

## Aprire la dashboard {#dashboard}

In una sessione di Copilot CLI lancia `/limet2-copilot:limet-dashboard`. Si apre il browser sulla pagina locale (porta 8787 di default, `general.dashboard.port`). La dashboard risponde solo su `127.0.0.1` e `localhost`. Per spegnerla usa l'icona di spegnimento nella barra in alto; per riaprirla rilancia lo stesso comando.

## Registrare un progetto {#registrare-progetto}

Dalla dashboard: **Nuovo** › **Nuovo progetto**. Cinque passi: nome, cartella radice, cartelle dei documenti, opzioni, riepilogo. Il dettaglio è in [Project init](project-init.md#da-dashboard).

## Primo Re-index {#primo-reindex}

La knowledge base si riempie con il Re-index: **Operazioni** › **Re-index** › **Incrementale**. È un job: puoi seguirne il log e annullarlo. Se l'operazione è lunga la dashboard chiede conferma e mostra una stima.

::: tip
Su una CPU senza GPU l'indicizzazione fa circa 0,8 frammenti al secondo. Un file da 2.000 frammenti richiede circa 44 minuti. La modalità Incrementale rilegge solo i documenti nuovi o cambiati.
:::

## Primi comandi {#primi-comandi}

Dalla Home scrivi cosa vuoi fare, scegli azione e destinazione e premi **Prepara**: appare il comando da incollare in Copilot CLI. Esempio per una nuova modifica:

```text
/limet2-copilot:limet-new aggiungere l'export CSV
```

Da qui continua con il [Workflow](workflow.md#ciclo).
