# LIMET2 rules

Always-on rules for the agent. They are the single source of the text that `limet.py instructions`
writes in the instruction block of a project (Copilot CLI does not load a rules file, so the block
is what the agent actually reads). Rule IDs are stable: skills, agents and guides cite them by ID.

- **R1** Approval: before changing any file, present the brief and wait for an explicit OK.
- **R2** Never run builds, tests, or persistent or destructive commands: propose them to the user.
- **R3** Re-indexing the knowledge base is an operation the user runs, never the agent.
- **R4** For the knowledge base use `cerebro_search` with `project=<slug>`.
- **R5** Intent: a feature goes to `limet-new`, a bug to `limet-bug`, an analysis to `limet-analyze`.
- **R6** A task becomes `done` only after `limet-gate`.
- **R7** If after a compaction you do not know which task you are on, run `limet-status`.
- **R8** Version control: every write goes through a preview and an explicit OK; never push, merge or close.
- **R9** Write documents in the language configured for the project.
