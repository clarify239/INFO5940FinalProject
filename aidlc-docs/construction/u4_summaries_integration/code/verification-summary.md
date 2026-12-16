# U4 verification summary

Results are from runs on 2026-12-15 on this checkout. Every test below used the fake model client and a test store. Nothing ran against a real model, the real store or real papers.

## Test results

| Command | Result |
|---|---|
| `uv sync --locked` | Checked 98 packages |
| `uv run pytest --hypothesis-seed=5940` (three runs, then a fourth after the last edit) | 524 passed, 18 deselected each time |
| `uv run pytest tests/u4_summaries_integration --hypothesis-seed=5940` | 180 passed, 1 deselected |

Before U4 the suite was 337 passed and 17 deselected. U4 added 187 tests (5 shared-change tests, 2 `on_detail` tests, 180 in `tests/u4_summaries_integration`) and one live test.

| File | Tests |
|---|---|
| `test_coverage.py`, `test_coverage_properties.py` | 8, 4 |
| `test_timing.py` | 8 |
| `test_tracker_updater.py`, `test_updater_properties.py` | 31, 1 |
| `test_export.py`, `test_export_properties.py` | 17, 4 |
| `test_processor.py` | 18 |
| `test_jobs.py` | 12 |
| `test_labels.py` | 22 |
| `test_checks.py` | 16 |
| `test_checklist.py` | 13 |
| `test_report.py` | 5 |
| `test_evaluate_run.py` | 15 |
| `test_end_to_end.py` | 6 |

## Property tests (Hypothesis, seed 5940, shrinking on)

Coverage invariants and oracle, export footnote invariants and idempotence, `plan_update` invariants, timing record round trip, label file round trip, label agreement oracle, and checklist mark-then-score round trip. PBT-02, 03, 07, 08 and 09 are covered.

## Checks

- `uvx ruff format --check` is clean on all Python files. It also flags `TechnicalDocument.md`, which is not Python and was not changed.
- `git diff --check` found only line-ending warnings.
- Greps found no semicolons, em dashes or capitalized comments in the new Python source.

## Not run

| Item | Why |
|---|---|
| `tests/u4_summaries_integration/test_model_pipeline.py` (`model` marker) | Written, collected, not run. It needs Ollama and both models. It runs in Build and Test. |
| `evaluate run` on real papers | Needs the real store (U5), the team's papers and labels |
| `classify` against U5's real store | U5 does not exist yet |
| Timing on a laptop | Needs the live model |

## Open items

- Amber Wang reviewed the `write_card` `on_detail` change on 2026-12-16 and accepted it (see `review-notes.md`).
- U5's owner reviews the commit-failure design and the `append_timing` line format.
- Amber Wang reviewed U4 on 2026-12-16: approved with follow-ups (see `review-notes.md`). Re-run with the same seed, the full suite gave 524 passed, 18 deselected.
- The team names who writes and reviews the evaluation labels and chooses the papers.
- U3's check of U4's prompts for guard wording consistency was done in Amber Wang's review on 2026-12-16 and accepted.
