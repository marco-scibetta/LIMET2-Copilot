# Hook e guardrail

## Eventi hook {#cap-07-eventi}

Gli hook ricevono eventi Copilot e producono contesto o promemoria:

| Evento | Effetto |
| --- | --- |
| `sessionStart` | carica progetto, ciclo e reminder; prova l'avvio Qdrant |
| `userPromptSubmitted` | suggerisce l'intento e ricorda il task aperto |
| `preToolUse` | applica le guardrail prima del comando/tool |
| `postToolUse` | registra modifiche e aggiorna la coda di change log |
| `preCompact` | salva un checkpoint leggibile dopo compattazione |

La configurazione consente di disattivare reminder, intent e change log; la
guardrail resta attiva.

## Guardrail {#cap-07-guardrail}

Il guardrail blocca:

- build o test non autorizzati;
- commit, push, migrazioni, deploy senza consenso;
- cancellazioni distruttive o comandi ricorsivi pericolosi;
- scritture VCS senza preview/apply;
- fughe da `LIMET2_HOME` o dal progetto.

Il blocco è esplicito: indica quale regola e perché. Un errore interno dell'hook
non deve diventare un errore della sessione.

## Change log {#cap-07-changelog}

Ogni edit o create va registrato nella TASK_LIST attiva con task, percorso, tipo,
cosa è cambiato e verifica collegata. Il hook accoda la riga se il file è
temporaneamente non scrivibile; il task successivo la applica.

Il registro resta una funzione di tracciabilità, non sostituisce il diff o il
controllo umano.

## Coesistenza {#cap-07-coesistenza}

Il doctor rileva una precedente installazione LIMET2 o configurazioni esterne.
Gli hook non devono applicare due volte lo stesso effetto. Un progetto può quindi
ricevere un avviso senza essere modificato automaticamente.

La [guida Risoluzione problemi](../risoluzione-problemi.md#frequenti) contiene i
rimedi per hook mancanti.

## Testare gli hook {#cap-07-verifica}

1. Controlla il log hook in `LIMET2_HOME/logs` o nella cache.
2. Esegui un nuovo prompt e un edit su un file usa-e-getta.
3. Conferma che la stessa azione produca una sola riga.
4. Prova un comando vietato e verifica la causa.
5. Compatta solo in un test apposito; verifica che il contesto ritorni.

::: tip
Se il plugin segnala che un comando è bloccato, non riformularlo in modo da
aggirare la barriera. Chiedi l'autorizzazione o correggi la causa.
:::
