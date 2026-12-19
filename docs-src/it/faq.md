# FAQ

## Devo avere internet? {#internet}
Per installare sì (plugin, Python, Qdrant, modello). Dopo, la ricerca, la dashboard e le guide lavorano in locale. Solo Copilot CLI e l'integrazione col repository remoto usano la rete.

## I miei documenti escono dal computer? {#privacy}
Indicizzazione e ricerca avvengono sul tuo computer, con Qdrant e Ollama locali, senza telemetria. Cosa arriva a Copilot è deciso da Copilot CLI.

## Perché l'agente non lancia i test? {#test}
È una regola (R2): l'output dei test riempie il contesto. L'agente ti dà il comando e aspetta l'esito.

## Perché il Re-index lo faccio io? {#reindex}
Regola R3: è un'operazione lunga e modifica la knowledge base, quindi la decidi tu, dalla dashboard.

## Posso usare più progetti? {#progetti}
Sì. Ognuno ha la sua collection; il selettore in alto sceglie quello attivo e i [progetti collegati](impostazioni.md#projects-linked) si includono nella ricerca.

## Posso usare un mio Qdrant? {#qdrant}
Sì: imposta [`infra.qdrant.managed`](impostazioni.md#infra-qdrant-managed) a `false` e indica [`infra.qdrant.url`](impostazioni.md#infra-qdrant-url).

## Funziona su macOS? {#macos}
No: sono supportati Windows (x86_64) e Linux.

## Posso averlo insieme alla versione precedente di LIMET2? {#coesistenza}
Sì, ma nello stesso progetto conviene averne uno solo attivo con Copilot. Vedi [Coesistenza](installazione.md#coesistenza).

## Dove sono i miei dati? {#dati}
In `~/.limet2-copilot` (configurazione, log, dati di Qdrant). Con `--uninstall --purge` vengono cancellati.

## Come cambio lingua? {#lingua}
Con il cambio IT/EN in alto: vale per l'interfaccia e per le guide ([`general.language`](impostazioni.md#general-language)).
