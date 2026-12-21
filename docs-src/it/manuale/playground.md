# Playground

## Ambiente isolato {#cap-pg-introduzione}

Il Playground crea una home separata, un Qdrant su porta 6434, una dashboard su
8788 e due progetti documentali `pg_shop`/`pg_lib`. VCS resta spento. I launcher
sanificano gli override e avviano Copilot nella root `workspace/pg-shop`.

Esegui gli esercizi nell'ordine PG-01…PG-06. Il catalogo qui sotto è generato
dal file canonico `plugins/limet2-copilot/playground/exercises.json`; il manuale
non mantiene una seconda copia dei passi.

## Sicurezza e ripristino {#cap-pg-sicurezza}

- Reset/remove richiedono il manifest del Playground.
- Nessuna porta viene aperta durante reset/remove.
- I servizi vengono fermati con identità processo verificata.
- Reset ricrea config, registry e sample dalla baseline.
- Remove richiede consenso e completa il tombstone in modo riprendibile.
- Qdrant principale e collection esterne restano fuori dal target.

<!-- PLAYGROUND_EXERCISES -->
