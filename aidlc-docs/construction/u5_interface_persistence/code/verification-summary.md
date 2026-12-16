# U5 verification summary

## Completed checks

- Route-to-store end-to-end: generated PDFs were uploaded through the web routes with a scripted fake model and real SQLite/Chroma persistence; restart, export, PDF viewing, interrupted-job recovery/dismissal and a third upload passed.
- Focused U5 end-to-end and U4 evaluation tests: 19 passed.
- Full suite with `--hypothesis-seed=5940`: 664 passed, 2 skipped, 18 deselected on each of three runs.
- `uvx ruff format` completed for changed Python files.
- `uvx ruff check --select F` passed on changed Python files.
- `uv run python -m compileall -q research_tracker tests` and `git diff --check` passed.

The full-workspace `ruff check --select F` reports 10 findings in unchanged files under U0/U4 tests; it does not report findings in the changed Python files.

## Not run

- Live Ollama model checks.
- Manual browser upload and progress check on a laptop.
- Windows CI execution; the Windows job is configured but was not run here.
- Real evaluation papers, thinking-off/on comparison and independent manual quote checklist. The required papers and labels are not present in this checkout.
