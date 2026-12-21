# Dashboard

## Avvio e sessione {#cap-03-avvio}

Avvia la dashboard dalla skill:

```text
/limet2-copilot:limet-dashboard
```

La dashboard ascolta solo su loopback e usa un token di sessione. Il comando stampa
la URL completa; non eseguire un secondo server diverso.

La [guida Dashboard](../dashboard.md#navigazione) contiene ogni vista e screenshot
contestuale.

## Home, nuovo, cerca e artefatti {#cap-03-home}

- **Home** mostra progetto attivo, servizi e prossimo passo.
- **Nuovo** registra una root e le cartelle docs, poi prepara il job Init.
- **Cerca** interroga la knowledge base e presenta risultato, progetto e source.
- **Artefatti** naviga il ciclo LIMET, documenti e sessioni senza uscire dal progetto.

## Integrazioni e operazioni {#cap-03-integrazioni}

Integrazioni controlla Qdrant, Ollama, Graphify, database, Copilot, MCP e repository
remoti. Le operazioni che cambiano stato usano job e log osservabili; un job attivo
non viene cancellato per errore nascosto.

Per il re-index e Analyze la dashboard richiede conferma quando il costo stimato
supera la soglia configurata.

## Impostazioni {#cap-03-impostazioni}

La pagina espone CFG-01…CFG-08 con origine, validazione, anteprima delle differenze
e backup. I segreti restano in sola scrittura: la dashboard restituisce solo lo
stato “impostato”.

Nel Playground le chiavi Qdrant e dashboard del manifest sono in sola lettura per
impedire il redirect verso l'istanza principale.

## Diagnostica {#cap-03-doctor}

Il doctor verifica almeno:

- `uv`, cartella dati, venv e config;
- Qdrant e Ollama;
- Graphify e plugin Copilot;
- progetto, DB e VCS quando abilitati;
- ricerca CEREBRO e istruzioni target;
- coesistenza, installazioni esterne ignorate e file `.env`.

Ogni check dà stato, causa, rimedio e talvolta comando copiabile. Consulta la
[guida Risoluzione problemi](../risoluzione-problemi.md#diagnostica).

## Sicurezza {#cap-03-sicurezza}

Una richiesta senza token riceve 401; un `Host` diverso dal loopback riceve 400.
I percorsi file sono confinati e la dashboard non usa CORS permissivi.

::: tip
Se la SPA resta visibile ma mostra “Dashboard non raggiungibile”, controlla
prima il processo sul loopback: il browser può conservare la pagina anche dopo
lo stop del backend.
:::
