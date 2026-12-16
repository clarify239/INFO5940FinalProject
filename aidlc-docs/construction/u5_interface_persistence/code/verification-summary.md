# U5 verification summary

## Deterministic suite

The full suite passed three times with `--hypothesis-seed=5940`:

- Run 1: 660 passed, 2 skipped, 18 deselected
- Run 2: 660 passed, 2 skipped, 18 deselected
- Run 3: 660 passed, 2 skipped, 18 deselected

Formatting and static unused-import checks passed. `git diff --check` passed.

## Not run

- Live Ollama model checks were not run.
- The manual browser upload and progress check was not run.
- Full two-paper and third-paper route end-to-end processing was not run.
- Windows CI was configured but was not executed in this workspace.
