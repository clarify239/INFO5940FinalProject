# U4 Summaries, Coverage, Export, Evaluation and Integration review notes

- **Reviewer**: Amber Wang
- **Owner**: Claire Cheng (cqc6)
- **Review date**: 2026-12-16
- **Verdict**: Approved with follow-ups

## What was checked

- Ran `uv run pytest --hypothesis-seed=5940`: 524 passed, 18 deselected. Ran the U4 tests, the shared-change tests and `tests/u2_paper_cards/test_cards.py`: 223 passed, 1 deselected (the live test, not run). The working tree was unchanged afterwards.
- Read `processor.py`, `jobs.py`, `tracker_updater.py`, `export.py`, `coverage.py`, `timing.py`, the `errors.py` and `models.py` changes, and `research_tracker/evaluate/`, and compared them with `business-rules.md`. They match on these points:
  - Model calls per label: New angle and Adds to make 2 calls, Redundant and Not relevant make none.
  - Summary and overview text checks: 600 and 900 characters, no lists, headings, JSON or markers.
  - Retries: 3 attempts for indexing, writing the card and updating the tracker. Comparing is never rerun. `UpdateKeep` reuses a summary that passed.
  - Failure messages are fixed text, and details go only to the log.
  - A failed commit becomes a `saving` failure. A failed `tracker.md` write after the commit is logged and the paper stays saved.
  - `should_stop` is checked before each step and before saving.
  - A timing write never fails a paper.
  - The Job Runner checks and sets `busy` under one lock and calls `finish_job` after each paper that runs.
  - Coverage counts and footnote numbering follow the design.
- **U2 `on_detail` change (assigned to me as U2 owner)**: accepted. `collect_notes` reports "card batch N of M" before each request. After a split, N stays the same and M grows by one, as `business-rules.md` section 12 says.
- **Prompt guard check (assigned to me as U3 owner)**: accepted. The summary and overview prompts start with `SOURCE_RULE` and wrap all paper and model text in `source_block`, the same guard U2 and U3 use. Reason and card text are shortened before they are sent.

## Follow-ups (recorded only; no fixes started)

Fix items 1 and 2 before the evaluation run in Build and Test.

1. **Medium: an evaluation run deletes the previous run's results.** `clear_eval_folder` (`evaluate/__init__.py`) deletes all of `eval-data/` at the start of each run. That folder also holds the default `report.md`, `timing.jsonl` and the hand-ticked `quote-checklist.md`. The thinking off and on comparison (open follow-up for SC-3 and timing) needs two runs, so the second run deletes the first report unless `--report` points outside `eval-data/`. A rerun before `score-checklist` also deletes the checklist ticks. The README does not warn about either case.
2. **Medium: one unexpected error stops the whole evaluation run.** `process_paper` catches only `PdfRejected` and `ProcessingFailed`. Any other error, such as the `ValueError` from `target_section` when a label names a missing section, or a bug, ends the run without a report. Rule Q20 A says one failed paper does not stop the run. The Job Runner already turns such errors into its generic message, but the evaluation command does not.
3. **Low:** `label_agreement` never compares `with_filename` for `adds_to` entries. `business-rules.md` section 7 says section differences are listed, though not scored.
4. **Low:** `clear_eval_folder` checks only the folder name. Section 7 also says to refuse the configured normal data folder. The command line is safe because it forces `eval-data`, but a direct call to `run()` relies on the name check alone.
5. **Low:** if `stop()` is called while a paper is queued but has not started, the worker skips it and `finish_job` is never called. Start-up cleanup turns the open record into an interruption notice, which is probably acceptable, but section 8 says `finish_job` always runs. The U5 owner should know about this.
6. **Nit:** `label_view` in `tracker_updater.py` produces ungrammatical prompt text, such as "(the papers agrees)" and "(the papers unclear)".
7. **Nit:** footnote lines in `export.py` do not pass `display_name` through `one_line`, although headings do. The risk is low, because display names come from filenames.
8. **Nit:** `QUOTE_LINE` in `evaluate/checks.py` could match a finding whose whole text is in quotation marks and has one citation. The quote numbering would then shift and report false mismatches. This is rare.
9. **Docs:** `README.md` (line 40) still says U4 "is generated and waiting for approval".
10. **For U5:** `tracker.md` contains paper and model text as plain Markdown. If U5 shows it as HTML, it must escape or sanitize that text.

## Resolution (2026-12-17)

Amber Wang closed the remaining items with no code change, after Build and Test:
- **Items 3 to 8:** accepted as known limitations. Changing prompts or the pipeline after the real-paper evaluation would mean the 80% label result no longer describes the submitted code.
- **Item 9:** done. The README was updated on 2026-12-17.
- **Item 10:** resolved. The app sends `tracker.md` only as a file download (`Content-Disposition: attachment` in `web/routes.py`) and never shows it as HTML.

## Source

Review carried out by Claude for Amber Wang in the session of 2026-12-16. Amber Wang chose the verdict. Logged in `aidlc-docs/audit.md`.
