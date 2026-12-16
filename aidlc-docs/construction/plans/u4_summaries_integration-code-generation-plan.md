# U4 Summaries, Coverage, Export, Evaluation and Integration code-generation plan

## Status and scope

The plan was approved on 2026-12-16 with one change: the evaluation papers are not stored in the repo (copyrighted and large), so the default papers folder is a git-ignored `eval-papers/` and the label file stays at `tests/fixtures/eval/labels.json`. The U4 functional design was approved on 2026-12-16 by Claire Cheng (cqc6) as U4 owner and driver, on behalf of the team, with the four calls beyond the answers accepted. The U4 reviewer is to be determined and reviews the design and code later. This plan is the single source of truth for U4 Code Generation once approved. **It was approved with that change.**

Implement the Tracker Updater, Coverage, Markdown Exporter, timing helpers, the Paper Processor, the Job Runner and the Evaluation command, plus the small shared and U2 changes the design lists. Section storage, SQLite, Chroma, routes, templates and start-up wiring stay in U5.

The three U4 design artifacts in `aidlc-docs/construction/u4_summaries_integration/functional-design/` are the source of truth for behavior.

## Unit context

| Item | Detail |
|---|---|
| Primary stories | US-04, US-07, US-08, US-19, US-20, US-21, US-22, US-24, US-25, US-26, US-27, US-28, US-29 |
| Supported stories | US-11 to US-15 (placement, redundant count, counts), US-23 (start-up recovery), US-02 (thinking setting reaches summaries) |
| Depends on | U0 records, Settings, Model Client, `TrackerStore` interface. U1 `chunk_pages`, `embed_chunks`, `embed_text`, `InMemoryPassages`, `check_upload`. U2 `write_card`, `check_quote`, `quote_warning`, `card_note`, `SOURCE_RULE`, `source_block`. U3 `classify`, `ComparisonFailed` |
| Provides | `plan_update`, `compute_coverage`, `render_markdown`, `cited_passages`, `PaperProcessor`, `ProcessingFailed`, `JobRunner`, the timing helpers and the evaluation command |
| Used by | U5 (`render_markdown` and `cited_passages` from `write_tracker_md`, `compute_coverage` for the tracker view, `JobRunner` from the routes, `format_record` from `append_timing`, `create_app` start-up order) |
| Database entities | None. U4 saves nothing itself. It calls `commit`, `write_tracker_md`, `start_job`, `finish_job` and `append_timing` on the store |
| Not in U4 | SQLite and Chroma code, routes, pages, `main.py` wiring, the real `commit` and its partial-write cleanup, the upload route's `extracting` timing record |

## Exact files

### Create application files

- research_tracker/coverage.py (`compute_coverage`)
- research_tracker/export.py (`render_markdown`, `cited_passages`)
- research_tracker/timing.py (`TIMING_LOG_NAME`, `STEPS`, `format_record`, `read_records`, `timed`, `configuration_of`)
- research_tracker/tracker_updater.py (`plan_update`, `UpdateKeep`, summary and overview prompts, text checks)
- research_tracker/evaluate/__init__.py (`run`, `main`)
- research_tracker/evaluate/__main__.py
- research_tracker/evaluate/labels.py (`ExpectedLabel`, `LabelFile`, `load_labels`, `label_agreement`)
- research_tracker/evaluate/checks.py (`count_check`, `stored_quote_check`)
- research_tracker/evaluate/checklist.py (`write_checklist`, `score_checklist`)
- research_tracker/evaluate/report.py (`timing_summary`, `render_report`, report records)

### Modify application files

- research_tracker/errors.py (`ProcessingFailed` gets `step` and `message`)
- research_tracker/models.py (`JobStatus.detail`, `TimingRecord.paper_label`)
- research_tracker/cards.py (U2: optional `on_detail` on `write_card` and `collect_notes`)
- research_tracker/processor.py (keep the `PaperProcessor` protocol with the two new optional keywords, add `Processor` implementation, or put the implementation in the same module under a clear name)
- research_tracker/jobs.py (keep the `JobRunner` protocol, add the implementation)
- .env.example (no change expected. Confirm and leave unchanged)
- .gitignore (add `eval-papers/`, already done at plan approval)

The protocol names stay as U0 defined them. The classes are `Processor` and `ThreadedJobRunner` (decided 2026-12-16), and `component-methods.md` records them.

### Create test files

- tests/u4_summaries_integration/__init__.py
- tests/u4_summaries_integration/support.py (`RecordingStore`, scripted-reply builders, sample drafts)
- tests/u4_summaries_integration/strategies.py (Hypothesis generators for papers, sections, views, label files, timing records)
- tests/u4_summaries_integration/test_coverage.py
- tests/u4_summaries_integration/test_coverage_properties.py
- tests/u4_summaries_integration/test_export.py
- tests/u4_summaries_integration/test_export_properties.py
- tests/u4_summaries_integration/test_tracker_updater.py
- tests/u4_summaries_integration/test_updater_properties.py
- tests/u4_summaries_integration/test_timing.py
- tests/u4_summaries_integration/test_processor.py
- tests/u4_summaries_integration/test_jobs.py
- tests/u4_summaries_integration/test_end_to_end.py
- tests/u4_summaries_integration/test_labels.py
- tests/u4_summaries_integration/test_checks.py
- tests/u4_summaries_integration/test_checklist.py
- tests/u4_summaries_integration/test_report.py
- tests/u4_summaries_integration/test_evaluate_run.py
- tests/u4_summaries_integration/test_model_pipeline.py (live, `model` marker, written but not run in U4, see Step 10)
- tests/fixtures/eval/labels.example.json (placeholder filenames only, no real labels)

### Modify existing test files

- tests/u2_paper_cards/test_cards.py (the `on_detail` callback: called per batch, never changes the card, `None` by default)
- tests/u0_foundation/ model and error tests (the three new fields and `ProcessingFailed`). Step 1 names the exact file

### Modify documentation

- README.md (U4 test command, the evaluation command and options, label file example, current implementation paragraph)
- TechnicalDocument.md (evaluation command and the timing log, only if it describes them)
- aidlc-docs/inception/application-design/component-methods.md (the signature changes in `domain-entities.md`, the final class names)
- aidlc-docs/construction/plans/u4_summaries_integration-code-generation-plan.md
- aidlc-docs/aidlc-state.md
- aidlc-docs/audit.md

### Create implementation summaries

- aidlc-docs/construction/u4_summaries_integration/code/implementation-summary.md
- aidlc-docs/construction/u4_summaries_integration/code/verification-summary.md

No application code goes inside aidlc-docs. No papers (including `eval-papers/`), model weights, generated databases or `eval-data/` content enter the repository. Amend this plan before creating any other file or changing a design decision.

## Step 1: Shared changes (U0 and U2 files)

- [x] `errors.py`: `ProcessingFailed(step, message)` with both attributes and `str(error)` equal to the message. Keep it a `RuntimeError`.
- [x] `models.py`: `JobStatus.detail` and `TimingRecord.paper_label`, both optional with `None` default, so existing records and tests still validate.
- [x] `cards.py`: add `on_detail` to `write_card` and `collect_notes`. Call it with "card batch N of M" before each notes request, where M counts the batches done, the current one and those pending, so a split batch raises M. Behavior with `None` is unchanged.
- [x] Update `processor.py`'s protocol signature with `on_detail` and `should_stop` optional keywords.
- [x] Implementation class names (decided in the questions file): `Processor` in `processor.py` and `ThreadedJobRunner` in `jobs.py`, beside the protocols.
- [x] Tests for the new fields, `ProcessingFailed`, and the `on_detail` calls. The U0 to U3 suite must still pass unchanged: `uv run pytest --hypothesis-seed=5940` stays at 337 passed, 17 deselected, plus the new tests.
  - Result: 344 passed, 17 deselected (337 before, plus 7 new tests in `tests/u0_foundation/test_u4_shared_changes.py` and `tests/u2_paper_cards/test_cards.py`). Ruff format applied with `uvx ruff` (ruff is not a project dependency). The test file for the shared fields is `tests/u0_foundation/test_u4_shared_changes.py`.

## Step 2: Coverage (US-20, US-21)

- [x] `coverage.py`: `compute_coverage(papers, sections)` as in `business-logic-model.md` section 2, including the `ValueError` for a paper whose primary section is unknown.
- [x] `test_coverage.py`: examples for empty tracker, only not-relevant papers, redundant papers, unknown years, no known years, sections with 0 papers, and the unknown-section error.
- [x] `test_coverage_properties.py`: the four coverage properties (PBT-03, PBT-07 generators in `strategies.py`).

## Step 3: Timing (US-28)

- [x] `timing.py`: the constants, `format_record`, `read_records` (skips and counts bad lines), `timed` (ignores append failures), `configuration_of`.
- [x] `test_timing.py`: step names, elapsed time recorded once with retries included, append failure ignored, bad line skipped, no field outside the record leaks into the line.
- [x] Round trip property for `format_record` and `read_records` (PBT-02).

## Step 4: Tracker Updater (US-19, FR-8)

- [x] `tracker_updater.py`: the constants, the summary and overview prompts with `SOURCE_RULE` and `source_block`, the compact card view, the fit and trimming rules, the text checks in `business-rules.md` section 2, `UpdateKeep`, and `plan_update` for all four label kinds.
- [x] Step names `section_summary` and `overview`. Both calls are tool-free with no schema and follow the client's thinking setting.
- [x] `test_tracker_updater.py`: each label kind (calls made or not made), sections never renamed, every text check and its failure, `UpdateKeep` reuse on a rerun, trimming order, `StepFailed` when nothing fits, guard wording and block markers, and no quotes in any prompt.
- [x] `test_updater_properties.py`: the `plan_update` invariants.

## Step 5: Markdown export (US-22)

- [x] `export.py`: `cited_passages` and `render_markdown(view, passages)` with the layout and footnote rules in `business-logic-model.md` section 3, the fixed coverage lines, `quote_warning` and `card_note` wording from U2.
- [x] `test_export.py`: layout order, empty tracker, not-relevant group, related sections, unverified quote marking, missing passage text, whitespace collapse, a `"NEW"` citation raising `ValueError`, footnote reuse.
- [x] `test_export_properties.py`: footnote numbering, verified quotes appear as stored, determinism, `cited_passages` matches the footnotes.

## Step 6: Processor (US-04, US-08)

- [x] `processor.py`: the four steps, `UpdateKeep`, `card_embedding_text`, retry loop (up to 2 more on `StepFailed` and `ModelError`, never for comparing or saving), `should_stop` checks, `on_progress` and `on_detail` calls, `timed` around each step, fixed failure messages, commit failure and export failure rules in `business-rules.md` section 5.
- [x] `test_processor.py`: step order and progress, retries per step with counts, comparing never rerun, saving never retried, `ComparisonFailed` message used, each failure message, `should_stop`, store unchanged after a failure, commit failure, export failure keeps the paper, timing records per step, `on_detail` passed to `write_card`.

## Step 7: Job Runner (US-07, US-08)

- [x] `jobs.py`: the worker thread, `submit` with `Busy` under one lock, `start_job` before work, status updates and copies, `finish_job` always, `stop(timeout)`, `is_busy`, the generic message for unexpected errors.
  - Result (Steps 2 to 7): 103 tests in `tests/u4_summaries_integration/`, passed in three runs. The full suite gives 447 passed and 17 deselected with `--hypothesis-seed=5940`. `uvx ruff format --check` is clean on all 84 files.
- [x] `test_jobs.py`: `Busy` for a second submit, two simultaneous submits (one wins), `start_job` failure releases busy, `done` and `failed` statuses and how long they stay, `finish_job` on both, a worker error becoming the generic message, `stop` and `should_stop`, the thread stops cleanly. Tests use events, never sleeps that depend on timing.

## Step 8: Evaluation records and label file (US-24, US-25, US-29)

- [x] `evaluate/labels.py`: `ExpectedLabel`, `LabelFile`, `load_labels` with every rule in `business-rules.md` section 7 and plain error messages, and `label_agreement`.
- [x] `test_labels.py`: every label-file rule accepted and rejected, the match rule, failed papers as non-matches, notes for relationship and redundant-target differences, the 80% line.
- [x] Round trip property for `LabelFile` (PBT-02) and the agreement oracle property.

## Step 9: Evaluation checks, checklist, report, command (US-24 to US-29)

- [x] `evaluate/checks.py`: `count_check` (independent recount, view and `tracker.md` lines) and `stored_quote_check` (every `QuoteMismatch` kind).
- [x] `evaluate/checklist.py`: `write_checklist` and `score_checklist` with the format and marking rules in `business-rules.md` section 7, and a loopback check on `--base-url`.
- [x] `evaluate/report.py`: `timing_summary` and `render_report` (settings block, per-paper table, label result, count result, quote result, timing).
- [x] `evaluate/__init__.py` and `__main__.py`: `main(argv)` with `run` and `score-checklist`, options `--labels`, `--papers`, `--thinking on|off`, `--report`, `--base-url`, the `eval-data` guard, clearing and recreating `eval-data/`, one failed paper not stopping the run. The default label file is `tests/fixtures/eval/labels.json`. Only `labels.example.json` (placeholder filenames) is committed until the team writes real labels, and `run` stops with a plain message naming the missing file if the default does not exist. The default papers folder is `eval-papers/` at the repo root (git-ignored, never committed); `--papers DIR` overrides it. If a paper named in the label file is missing, the run stops before clearing `eval-data/` with a message naming the file and the folder.
- [x] Tests: `test_checks.py`, `test_checklist.py` (including the mark and score round trip), `test_report.py`, `test_evaluate_run.py` (a full run with `RecordingStore` and the fake model on two small generated PDFs or stubbed `check_upload`, a failed paper, the `data/` folder untouched, the `eval-data` guard, `--thinking` override).

## Step 10: End-to-end and live tests

- [x] `test_end_to_end.py`: the scenarios in `business-logic-model.md` section 8, using `RecordingStore`, `FakeModelClient` and the real Processor and Job Runner.
- [x] `test_model_pipeline.py` (`model` marker, written but not run during U4; it runs in Build and Test on a laptop with Ollama and both models): one small fixture paper through `process` with the real model, checking the four steps finish, the overview and summary pass their checks, and timings are recorded. If it fails, stop and bring the result back for a decision. Do not build a fallback. Real-store and full live evaluation runs belong to Build and Test.
  - Result: written and collected, not run (needs Ollama). It runs in Build and Test.

## Step 11: Run checks

- [x] Run `uv sync --locked`, `uv run pytest --hypothesis-seed=5940`, and the new tests three times. Run `uv run pytest -m model` for the new live test only when asked. Record tests that cannot run as not run, never as passed.
  - Result: `uv sync --locked` fine. `uv run pytest --hypothesis-seed=5940` gave 524 passed and 18 deselected in each of three runs and a fourth after the last edit. The U4 folder alone: 180 passed, 1 deselected. The live test was not run.
- [x] Format the new and changed files with ruff. Check lowercase and necessary comments only, no semicolons or em dashes in Python source, simple readable code, and `git diff --check`.

## Step 12: Documents and review

- [x] Update `component-methods.md`, README and TechnicalDocument as listed above. Correct the stale `tracker_view` and `write_tracker_md` notes only if the code makes them wrong.
- [x] Write the implementation and verification summaries with real results only.
- [x] Update plan checkboxes, state and audit. Present the generated code for approval. Do not commit or push without instruction.

## Story traceability

| Story | Steps |
|---|---|
| US-04 | 1, 6 (progress, timing), 7, 10 |
| US-07 | 7 |
| US-08 | 6 (retries, failure, commit failure), 7, 10 |
| US-19 | 4, 10 |
| US-20, US-21 | 2, 5 (coverage lines) |
| US-22 | 5, 6 (export after commit) |
| US-24 | 8, 9 |
| US-25 | 8 (`label_agreement`), 9 (`count_check`, report) |
| US-26 | 9 (`write_checklist`, `score_checklist`) |
| US-27 | 9 (`stored_quote_check`) |
| US-28 | 3, 9 (`timing_summary`) |
| US-29 | 9 (`--thinking`, settings block) |

## Cross-unit items carried into code generation

| Item | Where handled |
|---|---|
| Amber Wang reviews the `write_card` `on_detail` change | Step 1; noted in the implementation summary and state |
| U5 owner reviews commit-failure design, `append_timing` line format, `write_tracker_md` using `render_markdown` and `cited_passages`, and the `extracting` timing record | Implementation summary lists exactly what U5 must do. Owner not yet named |
| U3 reviews U4's prompts for the same guard wording (C-3) | Step 4 tests check the guard text. Review at code review |
| U3 follow-up 2: `classify` against the real store | Build and Test, after U5 |
| Demo timing (6 to 11 minutes per upload) | Redundant and not-relevant papers skip both summary calls. Step 10's live test records timings. No other change in U4 |

## Extension coverage

| Rule | Planned evidence |
|---|---|
| PBT-02 | Round trips: timing record, label file, checklist mark and score (Steps 3, 8, 9) |
| PBT-03 | Invariants: coverage, export footnotes, `plan_update` (Steps 2, 4, 5) |
| PBT-07 | Generators in `strategies.py`: papers, sections, views, label files, timing records |
| PBT-08 | Shrinking on, seed 5940 |
| PBT-09 | Hypothesis with pytest |

Other PBT rules stay advisory under partial mode. The Security and Resiliency extensions stay disabled. C-2 (local only), C-3 (prompt safety), C-6 (plain messages) and C-7 (code, not model, for counts, quote checks and export) still apply.

## Next gate

Request Changes to revise this plan, or Continue to Next Stage to approve this exact file inventory and step order. Approval permits U4 code generation. It does not approve the generated code.
