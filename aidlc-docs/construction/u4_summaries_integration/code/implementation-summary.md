# U4 Summaries, Coverage, Export, Evaluation and Integration: implementation summary

All application code is under `research_tracker/` and `tests/`. Nothing is in `aidlc-docs/`. No evaluation papers, model weights, databases or `eval-data/` content are in the repository.

## What was built

| File | Purpose |
|---|---|
| `research_tracker/coverage.py` | `compute_coverage(papers, sections)`: pure counts per primary section, redundant count, total, year range, unknown-year count |
| `research_tracker/timing.py` | `timed(...)` context manager, `format_record`, `read_records`, `configuration_of`, the `timing.jsonl` name |
| `research_tracker/tracker_updater.py` | `plan_update` and its prompts and checks. New angle and Adds to cost 2 model calls (summary 600 characters, overview 900). Redundant and Not relevant cost none. `UpdateKeep` lets a rerun reuse a summary that passed |
| `research_tracker/export.py` | `render_markdown(view, passages)` and `cited_passages(view)`. Footnotes numbered 1 to n by first use, failed quotes marked "Not verified" |
| `research_tracker/processor.py` | `Processor`: indexing, writing card, comparing, updating tracker, one commit, then `tracker.md`. Up to 2 reruns of indexing, writing card and updating tracker. Fixed failure messages ending "Upload it again to retry." |
| `research_tracker/jobs.py` | `ThreadedJobRunner`: one worker thread, `Busy` while a paper runs, `finish_job` always called |
| `research_tracker/evaluate/labels.py` | `LabelFile` rules, `load_labels`, `label_agreement` (kind only, 80% target) |
| `research_tracker/evaluate/checks.py` | `count_check` (independent recount against the page data and `tracker.md`), `stored_quote_check` (saved quotes against `tracker.md`) |
| `research_tracker/evaluate/checklist.py` | `write_checklist`, `score_checklist`, loopback-only link check |
| `research_tracker/evaluate/report.py` | `timing_summary`, `render_report`, `render_checklist_result` |
| `research_tracker/evaluate/__init__.py`, `__main__.py` | `run` and the command line (`run`, `score-checklist`) |
| `tests/fixtures/eval/labels.example.json` | Placeholder label file. The team's `labels.json` is not committed |

## Changes to earlier units

| File | Change |
|---|---|
| `errors.py` | `ProcessingFailed(step, message)` keeps both fields |
| `models.py` | `JobStatus.detail`, `TimingRecord.paper_label` |
| `cards.py` (U2) | Optional `on_detail` on `collect_notes` and `write_card` ("card batch N of M"). Amber Wang reviews this |
| `.gitignore` | `eval-papers/` |

## Behavior worth knowing

- Card batch progress: when a batch splits, the number stays and the total grows (3 of 8, 3 of 9, 4 of 9). Recorded in `business-rules.md` section 12.
- A failed commit relies on the real store's `commit` removing its own partial writes. The Processor never calls `cleanup_uncommitted` mid-run. This is a review item for U5's owner.
- A failed `write_tracker_md` after the commit is logged and ignored. The paper stays saved.
- `plan_update` reads the single tracker with `store.get_tracker()` (FR-1.3). It has no tracker ID parameter.
- The evaluation `run` only works in a folder named `eval-data`. A missing paper or a bad label file stops it before anything is cleared. It opens the real store from `research_tracker.storage.store`, which U5 adds, so it stops with a plain message until then.
- The evaluation command was exercised only with the fake store and fake model.

## Deviations from the plan

- `test_checks.py` covers `count_check` and `stored_quote_check`. `test_end_to_end.py` runs the real Processor and Job Runner with the fake model and `RecordingStore`.
- The live test imports the `pdf_factory` fixture from `tests/u1_pdf_retrieval/conftest.py` instead of copying it.

## Design back-propagation (2026-12-17)

- Design corrections 2026-12-17: `business-rules.md` sections 1, 7, 8, 9 and 10 and `business-logic-model.md` now match the final code (evaluation archiving, isolation check, `finish_job` exceptions, adds-to section not listed, checklist header variable). See `design-backpropagation-inventory.md` B-2 to B-8 and B-11.
