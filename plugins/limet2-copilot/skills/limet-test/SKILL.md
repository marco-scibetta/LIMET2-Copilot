---
name: limet-test
description: Write the test plan and the test execution record of the active LIMET cycle and hand the user the command to run the tests. Use when tasks need their verification planned or recorded.
---

Plan and record tests. Documents are written in the language configured for the project (R9).

Templates are bundled in `<plugin>/skills/limet-test/templates/<language>/` (`it` or `en`, the project language): `TEST_PLAN`, `TEST_EXECUTION` and `E2E_VERIFICATION`, each as `<NAME>_TEMPLATE.md`. Keep their headings and fields.

Run commands only in the form `uv run --no-project --quiet --python 3.12 "<plugin>/scripts/limet.py" <command>`, where `<plugin>` is the plugin root given in the session context. Never use a path relative to the current folder, and never change directory: the command runs in the user's project folder.

1. Write or update `TEST_PLAN.md` (from `TEST_PLAN_TEMPLATE.md`) with, for each task, the cases that verify it, including missing, empty and invalid inputs and not only the happy path.
2. Review each test before declaring it complete: which single plausible alteration of the production code would make no test fail? If one exists, a test is missing. Check that every assert can fail for its stated reason and that no expected value is derived from the object under test. Report the outcome of this review.
3. You never run tests (R2). Give the user the command to run with the `!` prefix, for example:
   `! uv run --no-project --quiet --python 3.12 "<plugin>/scripts/limet.py" run-tests -- <test command and arguments>`
   Then stop and wait for the user to report the outcome.
4. Record the outcome in `TEST_EXECUTION.md` (from `TEST_EXECUTION_TEMPLATE.md`) with a line in this exact form, so the status command can read it:
   `Test outcome: OK` or `Test outcome: FAIL`
   followed by the counts and the failing tests, if any.
5. A task is not `done` until its verification is recorded; the gate checks it (`/limet2-copilot:limet-task`).
