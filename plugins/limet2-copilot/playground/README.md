# Playground package

This folder is installed with the plugin. It contains only deterministic,
offline sample data for the `0009` playground:

- `pg-shop/` and `pg-lib/` are copied to the isolated workspace;
- `exercises.json` is the canonical machine-readable source for PG exercises;
- `exercises.schema.json` validates the exercise catalog;
- `report.schema.json` validates the T138 acceptance report.

The Markdown files below are intentionally small and non-executable. The sample
registry enables `docs/`, disables VCS, and links `pg_shop` to `pg_lib`.

`exercises.json` is authoritative. The Italian manual must render these records
instead of maintaining an independent copy.
