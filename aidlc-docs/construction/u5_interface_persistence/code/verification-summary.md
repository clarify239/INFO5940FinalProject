# U5 verification summary

## Completed checks

- Route-to-store end-to-end: generated PDFs were uploaded through the web routes with a scripted fake model and real SQLite/Chroma persistence. Restart, export, PDF viewing, interrupted-job recovery and dismissal, and a third upload passed.
- Route, page, lifecycle and readiness tests were brought up to the planned scope on 2026-12-16 (51 new tests): `test_routes.py` 35, `test_pages.py` 10, `test_app_lifecycle.py` 6, `test_check_ready.py` 10. They cover every route, each row of the business-rules.md §8 error table, the request checks, start-up and shutdown order, schema mismatch at start-up, start-up cleanup and notices, and the Step 5 correction (nothing created outside the data folder, no model calls at start-up). See the Step 8 to 10 results in the code-generation plan.
- Two route defects found by the new tests were fixed in `web/errors.py`: unknown routes and bad path IDs now answer 404 "Not found.". Run against the old handler, the new tests failed on exactly these two cases (2 failed, 33 passed).
- US-18 label evidence is grouped by paper (2026-12-16): `group_evidence` example tests, a Hypothesis property (every citation lands in its own paper's group in its original order; this paper first; others ascending; PBT-03, `deadline=None`), a three-paper page test (groups 3, 1, 2 for citations to 2, NEW and 1, each with its tag, passage and PDF link; an "Adds to" card shows both papers) and an escaping test. The two page-level tests fail against the old flat template.
- Full suite with `uv run pytest --hypothesis-seed=5940`: **720 passed, 2 skipped, 18 deselected** on each of three runs (2026-12-16). It was 715 before the US-18 fix and 664 before the test additions.
- `uvx ruff format` and `uvx ruff check --select F` pass on the changed Python files. `git diff --check` passes.

The full-workspace `ruff check --select F` reports 10 findings in unchanged files under the U0 and U4 tests. It reports none in the changed Python files.

## Known gaps

- `poll.js` has no automated tests (plan decision 2).

## Not run

- Live Ollama model checks.
- Manual browser upload and progress check on a laptop.
- Windows CI execution. The Windows job is configured but has not run.
- Real evaluation papers, the thinking-off/on comparison and the independent manual quote checklist. The papers and labels are not in this checkout.
