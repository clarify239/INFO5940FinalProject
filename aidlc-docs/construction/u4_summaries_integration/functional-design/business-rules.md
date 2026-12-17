# U4 business rules

## 1. Which labels cost model calls (Q2, Q3)

| Label | Summary call | Overview call | Result |
|---|---|---|---|
| New angle | yes | yes | new section with a new summary; new overview |
| Adds to | yes | yes | target section's summary rewritten; new overview |
| Redundant | no | no | summary and overview unchanged |
| Not relevant | no | no | nothing changes except the counts, which code computes |

**Interpretation, confirmed by Amber Wang on 2026-12-17.** Q2 A as written said a redundant paper rewrites the summary only if its findings add a detail the summary lacks. Deciding that would itself need a model call, and the answer given ("a redundant paper adds nothing new, so skipping the call saves time") points to skipping. This design therefore never rewrites for a redundant paper. It also leaves the overview unchanged for a redundant paper, on the same reasoning, though Q3 only mentions not-relevant papers. Redundant papers still raise the section count and the redundant count, so they show in the numbers. If the team wants either rewrite for redundant papers, it is a change to one row of the table above.

Worst case for the updating step: 2 calls per attempt, 3 attempts, but the kept summary means at most 4 calls in total (summary once, overview up to 3 times, or a summary that failed up to 3 times followed by an overview that is not reached).

## 2. Valid summary or overview text (Q7 A)

Applies to the model's reply text for both calls. Anything else raises `StepFailed("The tracker summary could not be written.")`, and the Processor reruns the step.

- The reply has text (not `None`), and after stripping surrounding whitespace it is not blank.
- The stripped text is at most 600 characters for a summary and 900 for the overview. A reply that stopped at its length limit (`OutputLimitReached`) is a failed attempt as in U2.
- It does not start with `{`, `[` or a code fence, and no line starts with `#`, `-`, `*` or a digit followed by `.` (no JSON wrapper, headings or lists).
- It contains neither marker text `<<<SOURCE>>>` nor `<<<END_SOURCE>>>`.
- Whitespace runs are collapsed to single spaces before storing.

The model is never asked for a section name, so there is nothing to check about names. Counts are never asked for: the prompts say not to give counts or years, because code computes them (C-7). A model that writes a number anyway is not detected; the displayed counts always come from `compute_coverage`, so a number in prose cannot change them.

## 3. Prompt-injection guard (C-3)

- Every prompt starts with `SOURCE_RULE` and wraps every piece of paper-derived or model-derived text (the question, summaries, the overview, card text, reasons) in `source_block`, as U2 and U3 do.
- The reason and card text are cut to the lengths in `business-logic-model.md` section 1.1, so nothing unbounded is sent.
- U3's review of U4's prompts (unit-of-work.md, C-3) checks that these prompts use the same guard text and block markers.
- `render_markdown` writes paper and model text as plain Markdown text. It never builds HTML.

## 4. Failure messages (Q13 A, C-6)

`ProcessingFailed(step, message)`. Messages are fixed sentences with no model or paper text:

| Step | Message |
|---|---|
| `indexing` | The paper's text could not be prepared for search. Upload it again to retry. |
| `writing_card` | The paper could not be turned into a card. Upload it again to retry. |
| `comparing` | The text of the `ComparisonFailed` error, which U3 words as "The paper could not be compared with your tracker. Try uploading it again." If it is empty, "The paper could not be compared with your tracker. Upload it again to retry." |
| `updating_tracker` | The tracker summary could not be updated. Upload it again to retry. |
| `saving` | The paper could not be saved. Upload it again to retry. |
| stopped by shutdown (`should_stop`) | The app was closing before the paper was finished, so it was not saved. Upload it again to retry. |
| any other error in the worker (a bug) | Something went wrong while processing this paper. Upload it again to retry. |

Details of the cause go to the log (`logging`), never to the page.

## 5. Commit and export (Q14 A, FR-11.2, FR-13.1)

- **Commit fails.** The Processor raises `ProcessingFailed("saving", ...)`. Nothing before `commit` is on disk, so the Processor does not need to delete anything itself. It does **not** call `cleanup_uncommitted` mid-run, because that method also turns leftover job records into interruption notices, and the current job's record is still open. Instead the contract for U5 is: `TrackerStore.commit` removes anything it wrote (PDF file, Chroma entries, SQLite rows) before it re-raises, by the same rule start-up cleanup uses. The shared contract test gains a case where `commit` fails after the PDF is written and then the store holds no trace of the paper. **This is the commit-failure part that U5's owner must review.** Q14 A said the Processor calls "the store's cleanup for that paper"; the store has no per-paper cleanup method, so the cleanup moves inside `commit`.
- **Export fails.** If `write_tracker_md` raises after `commit` succeeded (any exception, including `ExportUnavailable`), the Processor logs it, still returns the `PaperRecord`, and the job reports `done`. `tracker.md` is regenerated at the next start-up or the next successful upload (FR-13.1).
- `tracker.md` is written by the store (U5) from `render_markdown`, reading only committed data. A failure before commit never touches the existing file.

## 6. Retry rules (Q12 A, FR-11.1)

- `indexing`, `writing_card` and `updating_tracker`: on `StepFailed` or `ModelError`, rerun the step, up to 2 more times (3 attempts, `settings.step_retries`). The card embedding belongs to `writing_card`, so a failed embedding reruns the whole card step.
- `comparing`: never rerun, whatever the error. All retries are inside U3.
- Text extraction problems are rejections during the upload request, never retried.
- The rerun of `updating_tracker` reuses `UpdateKeep.summary`, so a good summary is not written twice.
- `saving` is never retried: a failed commit is a failed paper.
- Quote failures never fail a step (FR-5.4, FR-11.5).
- `should_stop` is checked before each step and never during a model call.

## 7. Evaluation rules

- **Label file** (Q18 A): JSON. `question` is non-blank. `papers` has 1 to 10 entries. Filenames are unique, end in `.pdf`, and each exists in the papers folder (default `eval-papers/`; a missing file stops the run before `eval-data/` is cleared, with a message naming the file and folder). `kind` is one of the four label kinds. `relationship` is allowed only for `adds_to`. `with_filename` is allowed only for `adds_to` and `redundant`, and must name an entry earlier in the list. A `redundant` entry must have `with_filename`. Unknown keys are rejected. A problem is reported as one plain message naming the entry. The labels were written by Amber Wang and reviewed by Claire Cheng (cqc6), recorded 2026-12-17.
- **Match** (Q19 A): `kind` equals the app's kind. Relationship, section and redundant target differences are listed but not scored. [final code, 2026-12-17] The report does not list a different section for an `adds_to` entry (`with_filename` is not compared for `adds_to`). This was accepted as a known limitation on 2026-12-17 (U4 review item 3). A failed or rejected paper is a non-match. The report states the rate and "meets the 80% target" or "does not meet the 80% target".
- **Failures** (Q20 A): one failed paper does not stop the run. The failure message appears in the report. This includes unexpected errors, which are logged and reported (U4 review item 2).
- **Isolation**: the run uses `eval-data/` only and never reads `data/`. [final code, 2026-12-17] The code refuses to delete a folder whose name is not `eval-data`. It does not separately compare the folder with the configured normal data folder. The command line always passes `eval-data`, so this is safe in use (U4 review item 4, accepted 2026-12-17). Before clearing, the previous `report.md`, `quote-checklist.md` and `timing.jsonl` are archived in the new folder as `report.previous.md`, `report.previous-2.md` and so on, and earlier archives are kept (U4 review item 1).
- **Thinking** (Q21 A): `--thinking on|off` overrides the `.env` setting for that run only. The report states it in the settings block. Without the option the `.env` value is used.
- **Checklist** (Q22 A): `eval-data/quote-checklist.md`. A header line says to start the app with the data folder set to `eval-data` so the links work. [final code, 2026-12-17] The header names the working setting, `RESEARCH_TRACKER_DATA_DIR=eval-data`. It said `DATA_DIR=eval-data` until it was fixed on 2026-12-17 (`design-backpropagation-questions.md` Q1). Each verified quote (status `verified`, including replaced ones) has an entry:

  ```text
  ### 3. Display name (paper 2), PDF p. 4
  <!-- quote 2:0 -->
  Quote: "text of the quote on one line"
  Open: [PDF page 4](http://127.0.0.1:8000/papers/2/pdf#page=4)
  - [ ] found
  - [ ] not found
  ```

  `--base-url` replaces `http://127.0.0.1:8000`, and must be a loopback address. `score-checklist` reads each entry: exactly one box ticked (`[x]` or `[X]`) counts as found or not found; none ticked, or both ticked, counts as unmarked. It reports found, not found and unmarked counts, and whether found equals the total. With no verified quotes it reports "no verified quotes to check" and `complete` is false. An entry in the file that does not match a quote marker is reported, not ignored.
- **Stored-data check** (FR-17.7): reads the saved card (store) and the footnote line (`tracker.md`, found by the quote's footnote mark in the card block) for each quote. A quote verified in the store must have a footnote without "Not verified" with the same page and text. A quote not verified must have the "Not verified" text. Page, text and flag are compared against the store, and `check_quote` is run again on `store.get_pages`. Any difference is a `QuoteMismatch`.
- **Count check** (SC-5): recomputes independently, as in `business-logic-model.md` section 7.
- **Timing summary** (US-28): average and longest per step, total per paper, and the number of unreadable lines. Logs stay on disk under `data_dir` (FR-16.2).

## 8. Job Runner rules

- One paper at a time. `submit` checks and sets `busy` under one lock, so two simultaneous uploads cannot both start (US-07).
- `start_job` is called before processing, outside the paper's commit (FR-11.6). If `start_job` raises, `busy` is released and the error propagates to the upload route.
- `finish_job` runs after the paper ends, on success or failure. An error from `finish_job` is logged. [final code, 2026-12-17] There are two exceptions. A paper stopped by shutdown (`ProcessingFailed` with the `STOPPED` message, U5 F1 A) keeps its open job record. A paper still queued when `stop()` is called is never started and gets no `finish_job` (U4 review item 5, accepted). In both cases start-up cleanup turns the open record into the interruption notice (FR-11.6).
- The worker uses the store through the same `TrackerStore` object. The real store (U5) opens one SQLite connection per thread, as `unit-of-work.md` requires.
- `status()` returns a copy, so a poll cannot see a half-updated object.
- `JobStatus` after `done` holds `paper_id`; after `failed` it holds `error` (the fixed message). Both clear on the next `submit`.

## 9. Scope and cross-unit items

| Item | Owner | Needs |
|---|---|---|
| `write_card` optional `on_detail` | Amber Wang (U2) | Review before code generation (Q15) |
| `ProcessingFailed.step/message`, `JobStatus.detail`, `TimingRecord.paper_label` | shared `models.py`, `errors.py` | Review by U5 owner (to be determined) and the U4 reviewer |
| `render_markdown(view, passages)`, `cited_passages` | U4 | U5 calls them from `write_tracker_md`; U5 owner reviews |
| `commit` removes its own partial writes | U5 | Closed 2026-12-17 on the basis of testing (`test_commit.py` and the end-to-end GPU run). No separate written review |
| `append_timing` writes `format_record(...)` lines to `data_dir/timing.jsonl`; upload route records `extracting` | U5 | U5 owner reviews |
| U3 reviews U4's prompts for the same guard wording | U3 (Amber Wang) | During code review |
| Owner Claire Cheng (cqc6); reviewer Amber Wang (named 2026-12-16), U5 owner to be determined | team | Recorded as open follow-ups |

## 10. Requirement and story impact check

Written at design time: no requirement or story changes. **Updated 2026-12-17:** the redundant and not-relevant rows of section 1 change FR-8.1 and US-19, and the evaluation rules settle FR-17. These are carried up under `design-backpropagation-inventory.md` (R-1, R-2, R-20 to R-24). FR-8, FR-9, FR-10, FR-11, FR-13, FR-16, FR-17 and US-04, US-07, US-08, US-19 to US-22, US-24 to US-29 are covered as written. Two design choices go beyond the text and are recorded here: redundant papers skip the overview rewrite (section 1), and the Processor cannot clean a failed commit by itself (section 5). Neither contradicts a requirement. The accepted local MVP scope is unchanged.

## 11. Extension compliance

| Rule | Status |
|---|---|
| PBT-01 properties identified | Compliant: `business-logic-model.md` section 9, with "no properties" reasons for orchestration |
| PBT-02 round trips | Planned: timing record, label file, checklist |
| PBT-03 invariants | Planned: coverage, markdown footnotes, `plan_update` |
| PBT-07 generators | To be built in code generation: domain generators for papers, sections, views |
| PBT-08 shrinking and reproducibility | Applies to the code: tests run with `--hypothesis-seed=5940` as for U1 to U3 |
| PBT-09 framework | Hypothesis, already set up in U0 |
| Security Baseline, Resiliency Baseline | Off (state file) |

## 12. Card batch progress text (decided 2026-12-16)

`on_detail` text for card writing is "card batch N of M", where N is the number of batches finished plus the one now running, and M adds the batches still pending. When a request is cut short and its batch is split in two, the number stays the same and the total grows by one, so the user can see "card batch 3 of 8", then "card batch 3 of 9", then "card batch 4 of 9". The number never goes backwards. The team considered a "(split to fit)" label and kept the plain text, because the changing total is accurate and splits should be rare. Tests assert this sequence.
