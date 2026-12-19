---
name: limet-analyze
description: Analyze an existing codebase and write the seven analysis documents in docs-limet/. Use when the user asks to analyze, map or document the project.
---

Produce the project analysis. Documents are written in the language configured for the project (R9).

Templates are bundled in `<plugin>/skills/limet-analyze/templates/<language>/` (`it` or `en`, the project language): `CODEBASE_ANALYSIS` (the procedure to follow), `MODULE_MAP`, `ARCHITECTURE`, `CONVENTIONS`, `GLOSSARY` and `NON_TECHNICAL_SUMMARY`, each as `<NAME>_TEMPLATE.md`.

1. Check that the project entry has `analyze: true` (`cerebro.py projects list --json`, field `analyze`). If the flag is false or absent, ask the user to confirm the analysis and wait for the answer before going on.
2. Ground yourself with `cerebro_search` and `project=<slug>` (R4) so existing documents are updated, never duplicated.
3. Start the agent `limet2-copilot:limet-analyzer` with the project root and the language. It follows `CODEBASE_ANALYSIS_TEMPLATE.md` and writes these seven documents in `docs-limet/`: `module-map.md`, `architecture.md`, `decisions.md`, `dependencies.md`, `conventions.md`, `glossary.md` and `NON_TECHNICAL_SUMMARY.md`. Each claim carries a `file:line` citation; architecture carries a Mermaid diagram.
4. Write only inside `docs-limet/`. Update an existing document instead of replacing it.
5. Report the documents written or updated, and remind the user that the re-index is theirs, never the agent's: Dashboard → Operazioni → Re-index.
