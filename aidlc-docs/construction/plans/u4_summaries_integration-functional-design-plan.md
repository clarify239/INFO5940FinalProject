# U4 Summaries, Coverage, Export, Evaluation and Integration functional-design plan

## Status

U0 to U3 are approved. All 24 answers below are filled in (2026-12-16). Claire Cheng (cqc6) owns U4 (Question 1); the U4 reviewer and U5 owner are to be determined. The design documents are written in `aidlc-docs/construction/u4_summaries_integration/functional-design/` and were approved on 2026-12-16. The U5 owner must still review the commit-failure part. No U4 code exists.

## Checklist

- [x] Read the U4 unit definition, assigned stories (US-04, US-07, US-08, US-19 to US-22, US-24 to US-29), FR-8, FR-9, FR-10, FR-11, FR-13, FR-16, FR-17, SC-2, SC-3, SC-5, the U0 contracts (`models.py`, `errors.py`, `settings.py`, `processor.py`, `jobs.py`, `storage/contracts.py`), and the U2 and U3 follow-ups
- [x] Collect answers to the questions below and resolve any ambiguity
- [x] Define the section-summary and overview prompts, batch sizes and the prompt-injection guard (C-3), including whether the overview is rewritten for not-relevant papers
- [x] Define `plan_update` for each label kind and how `TrackerUpdate` is validated
- [x] Define `compute_coverage` and its property-based test properties
- [x] Define `render_markdown`: layout, footnote numbering, unverified-quote marking, and its property-based test properties
- [x] Define the Processor: step order, progress, retries, timing, commit-failure handling and failure messages
- [x] Define the Job Runner: one worker, `Busy`, status lifetime, start-up recovery and shutdown
- [x] Define the timing log format and where it lives
- [x] Define the label file format and how a label is matched (SC-3)
- [x] Define the evaluation run, report, quote checklist, stored-data check and the thinking off/on comparison (US-29)
- [x] Define the end-to-end fake-model test
- [x] Produce `domain-entities.md`, `business-logic-model.md` and `business-rules.md` in `aidlc-docs/construction/u4_summaries_integration/functional-design/`
- [ ] Have U5's owner review the commit-failure part (open: owner not yet named; kept as a review item)
- [x] Record explicit U4 design approval (2026-12-16)

## Facts found during analysis

- Fixed signatures from `component-methods.md`: `plan_update(classification, card, question, store, client, settings) -> TrackerUpdate`, `compute_coverage(papers, sections) -> Coverage`, `render_markdown(view) -> str`, `PaperProcessor.process(tracker_id, extracted, on_progress) -> PaperRecord`, `JobRunner` (`start`, `stop`, `submit`, `status`, `is_busy`), and the evaluation functions `run`, `label_agreement`, `count_check`, `write_checklist`, `score_checklist`, `stored_quote_check`, `timing_summary`, `render_report`.
- `processor.py` and `jobs.py` hold protocols only. `errors.py` already has `ProcessingFailed`, `Busy`, `StepFailed`, `ComparisonFailed`, `ModelError`, `OutputLimitReached` and `ExportUnavailable`. `ProcessingFailed` carries no `step` field yet, although `component-methods.md` gives it `step` and `message`.
- `TrackerUpdate` already exists in `models.py`: `new_section`, `updated_section_id`, `section_summary`, `overview` and `citations`. It rejects setting both `new_section` and `updated_section_id`. `PaperDraft` already holds the extracted PDF, chunks, chunk embeddings, card embedding, card, classification and tracker update.
- `Coverage` already exists in `models.py`: `section_counts`, `redundant_count`, `total_count`, `earliest_year`, `latest_year` and `unknown_year_count`.
- `TrackerStore.append_timing(TimingRecord)` takes `step`, `elapsed_seconds`, `model_name` and a `configuration` dict. The store, not U4, decides where the log file is written.
- `TimingRecord` has no paper or job identifier, so a per-paper summary (US-28) needs either a new field or a different grouping rule.
- U3's `classify` raises `ComparisonFailed` after using all of its own retries. The Processor must never rerun the comparing step and maps `ComparisonFailed` to the failure display (U3 `business-rules.md`).
- U2's `write_card` raises `StepFailed` on invalid output and `ModelError` on transport errors. The Processor reruns the card step up to 2 more times. U2 exposes the fixed quote-warning text through `quote_warning` and `card_note`, so U4's export and U5's page show the same wording.
- A section name is fixed once created (FR-8.2). Summaries and the overview may be rewritten (FR-8.3). `plan_update` never renames a section.
- Counts are computed by code from saved data (FR-9.5, C-7). Not-relevant papers are in the total but in no section count (FR-9.3).
- **Worst-case time per paper.** U3 follow-up 3 records that one upload takes about 6 to 11 minutes with thinking off, and the demo is 5 to 7 minutes. Section-summary and overview calls add to that. This is a design constraint on step 4.
- **Live-check history.** On one saved paper, comparison took about 50 seconds with thinking off and 3.5 minutes with thinking on, with the same label in both modes. That run does not measure label quality, so U4's evaluation must compare thinking off and on (Open follow-up, 2026-12-15).
- **U3 follow-up 2.** Build and Test must run `classify` against U5's real store. Until then the end-to-end test uses `FakeTrackerStore`.
- The `TrackerStore` fake already supports `commit`, `write_tracker_md`, `start_job` and `append_timing`. U4 needs to check which `cleanup_uncommitted` and notice behavior it supports before designing start-up recovery.
- `unit-of-work.md` says the evaluation owner uses the labeled test set and should not write the labels alone, and that US-26 and US-27 can move to U2's owner if U4 is too heavy.

## Proposed defaults (accepted unless a question below changes them)

| Decision | Proposed choice | Reason |
|---|---|---|
| Paper text in prompts (C-3) | Card text and passages go in delimited blocks, with `SOURCE_RULE` and `source_block` from `quotes.py`, the same wording U2 and U3 use | One guard across U2, U3 and U4 |
| Section names | `plan_update` never changes a name. A new section's name comes from the classification's `new_section_name` | FR-8.2 |
| Counts and years | Computed by `compute_coverage` from `list_papers()` and `list_sections()` on every view | FR-9.5, US-20 |
| Model in export | `render_markdown` makes no model call and reads only `TrackerView` | FR-13.1 |
| Timing | One record per step (indexing, writing card, comparing, updating tracker). Extraction time comes from the upload request | FR-16.1 |
| Comparing step | Never rerun by the Processor | FR-11.1, U3 Q15 |

---

## Question 1: U4 owner and reviewer
Who owns and reviews U4? `unit-of-work.md` says its owner should take no second unit, and that U5's owner reviews the commit-failure part of the design.

A) Name the owner and the reviewer after [Answer]:. U5's owner reviews the commit-failure design.

B) Amber Wang owns U4 (she owns U2 and U3, so this would be a second heavy unit). Reviewer named below.

C) Other (please describe after [Answer]: tag below)

[Answer]: C. Claire Cheng (cqc6) owns U4, since she owns no other unit. The U4 reviewer is to be determined by the team. U5's owner, also to be determined, reviews the commit-failure design.

## Question 2: Section summary for each label kind
After a paper is classified, which section summary does `plan_update` write?

A) New angle: write the first summary for the new section from the new card. Adds to: rewrite the target section's summary from the current summary and the new card. Redundant: rewrite the target section's summary only if the new paper's findings add a detail the summary lacks; otherwise return the summary unchanged with no model call. Not relevant: no section is touched. (Recommended: saves a call for redundant papers, which add nothing.)

B) Same as A, but a redundant paper always triggers a rewrite, so the summary stays consistent with the paper count.

C) A redundant paper never changes the summary, so it never costs a call.

D) Other (please describe after [Answer]: tag below)

[Answer]: A. A redundant paper adds nothing new, so skipping the call saves time.

## Question 3: Overview rewrite for not-relevant papers
`unit-of-work.md` leaves open whether the overview is rewritten for not-relevant papers.

A) Not rewritten. A not-relevant paper leaves the overview unchanged and costs no model call. (Recommended: the overview describes the relevant collection, and it saves several minutes per off-topic upload.)

B) Rewritten every time, so the overview can mention that off-topic papers were set aside.

C) Rewritten only when the tracker has no sections yet, so the overview is never empty.

D) Other (please describe after [Answer]: tag below)

[Answer]: A. The overview describes the relevant collection, and off-topic uploads shouldn't cost several minutes.

## Question 4: Number of model calls in the updating step
Each call takes tens of seconds, and U3 follow-up 3 says the demo is 5 to 7 minutes. How should the summary and overview be written?

A) Two calls: one for the section summary, one for the overview. The overview call sees the overview so far, the new card and every section's name and summary. (Recommended: each call stays small and checkable.)

B) One call returns both the section summary and the overview as one JSON object (`TrackerUpdate`). Fastest, but a bad answer for one field forces a retry of both.

C) Three or more calls, with the overview built from section summaries in batches as the collection grows.

D) Other (please describe after [Answer]: tag below)

[Answer]: A. Two small calls are easier to check, and one bad field doesn't force redoing both.

## Question 5: Batch size for the overview (FR-6.6 style limit, U4 prompts)
With up to 10 papers and one summary per section, the overview prompt can outgrow the 5632-token input budget. What do we do?

A) The overview prompt carries the previous overview, the new card in compact form, and each section's name plus a summary cut to 300 characters. If it is still over the budget, drop the oldest sections' summaries first and keep their names. No batching. (Recommended: the budget is small but 10 papers keeps the section count low.)

B) Split the sections into batches of 3, write a partial overview from each, then combine them in a final call.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. With at most 10 papers the section count stays small, so batching isn't needed.

## Question 6: What the summary and overview may cite
`TrackerUpdate` has a `citations` list. What do the summary and overview cite?

A) Nothing. The summary and overview are plain text and cite no passages. Evidence lives on cards and labels. `citations` stays empty. (Recommended: the requirements ask for citations on labels and quotes only.)

B) The summary may cite passages from the new card's findings, checked against that card's passage references.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. Requirements ask for citations on labels and quotes only, and evidence already lives on cards and labels.

## Question 7: Checking the summary and overview output
How does code decide a summary or overview is valid, since a bad one makes the step fail and retry?

A) Non-blank, at most 600 characters for a summary and 900 for the overview, plain text with no JSON wrapper or Markdown headings, and the section name unchanged (never in the output). Failures raise `StepFailed` so the Processor retries the step. (Recommended.)

B) Only non-blank. Length is left to the prompt.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. Clear limits let code catch a bad rewrite and retry it.

## Question 8: Thinking mode for summaries
Cards and comparison follow the `.env` thinking setting.

A) Summaries and the overview follow the same `.env` setting, off by default. The evaluation compares on and off for the whole pipeline (US-29). (Recommended.)

B) Always off for summaries, since they are short rewrites.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. One setting for the whole pipeline keeps the thinking off/on comparison fair.

## Question 9: Coverage details (FR-9, SC-5)
`compute_coverage(papers, sections)` is pure. Confirm the rules.

A) Section counts use primary sections only. Redundant papers count toward their section and also raise `redundant_count`. `total_count` counts every saved paper, including not-relevant ones. The year range uses every saved paper with a known year, including not-relevant ones. Papers with no year add to `unknown_year_count`. A section with no papers appears with a count of 0. (Recommended: follows FR-9.1 to FR-9.4 as written.)

B) Same as A, but sections with 0 papers are left out.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. It follows FR-9.1 to FR-9.4 as written, and showing empty sections with 0 is clearer.

## Question 10: Markdown layout (FR-13)
What does `tracker.md` look like?

A) Order: title and question; a one-line note that assessments cover only the uploaded papers; overview; coverage (total, per-section counts, redundant count, year range, unknown-year count); each section with its summary, count and its papers' cards (title, authors, year, methods, limitations, findings, label, reason, related sections); the not-relevant group with reasons; footnotes at the end. Citations are numbered footnotes [1], [2] in order of first use. Each footnote gives the display name, PDF page and quoted passage text, and "Not verified" for a failed quote. (Recommended.)

B) Same as A, but footnote numbers restart in each section.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. A single footnote numbering is easier to read in one exported file.

## Question 11: What a footnote quotes
FR-13.3 says each footnote gives "the quoted passage". What text does it show?

A) The card's quote text for a quote citation, and the passage text from `get_passage` (cut to 600 characters) for a finding or label citation. Failed quotes show the same text with "Not verified" and U2's fixed warning wording. (Recommended.)

B) Always the full passage text, never the model's quote.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. It shows the actual quote when there is one, and keeps U2's warning wording consistent.

## Question 12: Processing steps and retries (FR-11)
Confirm the order and retry rules.

A) Steps in order: indexing (chunk, embed chunks), writing card, then embedding the card, comparing, updating tracker, then commit and export. Indexing, writing card and updating tracker rerun up to 2 more times on `StepFailed` or `ModelError`. Comparing is never rerun. Card embedding is part of the writing-card step and reruns with it. Extraction problems are never retried. (Recommended: follows `services.md`.)

B) Same as A, but the card embedding is its own small step with its own retries.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. It follows services.md and U2's existing retry assumption. Comparing is never rerun because U3 already retries.

## Question 13: Failure messages (C-6)
`ProcessingFailed` has a plain-language message. What does it say?

A) A fixed sentence per step, with no model or paper text in it. For example "The paper could not be turned into a card. Upload it again to retry." and, for comparison, the message carried by `ComparisonFailed`. `ProcessingFailed` gains a `step` field. The message always ends with the instruction to upload again. (Recommended.)

B) One generic message for all steps.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. A fixed message per step tells the user what failed without exposing model or paper text.

## Question 14: Commit and export failure (FR-11.2, FR-13.1)
Commit is the last step. What happens when it or the export fails?

A) If `commit` raises, nothing is saved: the Processor calls the store's cleanup for that paper (the same rule as start-up cleanup), then raises `ProcessingFailed` for the committing step. If `write_tracker_md` raises after a successful commit, the paper stays saved, the failure is logged, the job reports done, and `tracker.md` is regenerated at the next start-up or upload. U5's owner reviews this. (Recommended.)

B) If the export fails, the job reports failed even though the paper is saved.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. A failed export shouldn't throw away a saved paper, since tracker.md can be regenerated.

## Question 15: Progress and the job status
How is progress shown?

A) `on_progress` is called with `indexing`, `writing_card`, `comparing`, `updating_tracker` at the start of each step. The status stays in memory, and after `done` or `failed` stays until the next upload. A refreshed page sees the current step. (Recommended: matches `services.md` and FR-10.2.)

B) Same as A, plus a finer sub-step such as "card batch 2 of 3" while writing the card, so a long step does not look frozen.

C) Other (please describe after [Answer]: tag below)

[Answer]: B. Card writing takes 5 to 10 minutes, so "card batch N of M" shows the app is still working, which matters for the demo. If this needs an optional progress callback on U2's write_card, record that as a U2 change for Amber Wang to review.

## Question 16: Job Runner behavior
Confirm the runner.

A) One worker thread started with the app. `submit` raises `Busy` while a paper is processing (checked under a lock) and otherwise saves the job record before processing. `finish_job` always runs, on success or failure. `stop(timeout)` asks the worker to stop between steps, and anything unfinished is cleaned up at the next start. (Recommended: follows `services.md`.)

B) Same as A, but a stop request interrupts the model call in progress.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. It follows services.md, and stopping between steps avoids half-finished model calls.

## Question 17: Timing log (FR-16, US-28)
`TimingRecord` has no paper or job identifier. How do we get per-paper times?

A) Add an optional `paper_label` field to `TimingRecord`, the paper's original filename, so the summary can group records by paper. It is a change to `models.py` and needs review from U5, who stores the log. The log is one JSON object per line. (Recommended.)

B) No model change. A paper's records are the consecutive records between two extraction records, since only one paper runs at a time.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. Grouping by filename is more reliable than guessing from record order. U5's owner, to be determined, reviews the model change.

## Question 18: Label file format (FR-17.5)
What is the team's manual label file?

A) A JSON file with the research question and a list in upload order. Each entry has `filename`, `kind` (`new_angle`, `adds_to`, `redundant` or `not_relevant`), and for `adds_to` and `redundant` an optional `relationship` and `with_filename` (the paper it relates to). The evaluator labels each paper alone, on paper only; a second teammate reviews the file. (Recommended: readable and easy to validate.)

B) A CSV with the same columns.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. JSON is easy to validate. Who writes the labels and who reviews them is to be determined by the team before the evaluation run in Build and Test.

## Question 19: What counts as a matching label (SC-3)
SC-3 needs 80% of primary labels to match. What is compared?

A) Only `kind`. A paper matches when the app's kind equals the team's kind. The report also lists section and relationship differences for review, without scoring them. (Recommended: sections are named by the model, so names cannot be compared exactly.)

B) `kind` and, for `redundant`, the target paper.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. Section names are chosen by the model, so only kind can be compared fairly. Differences are still listed for review.

## Question 20: Evaluation papers and failures
Which papers does the run use, and what happens to failures?

A) Papers named in the label file, processed in file order through the same `PaperProcessor`. A paper that fails is reported as failed and counts as a non-match; the run continues. The run clears `eval-data/` first and never touches `data/`. (Recommended: follows US-24.)

B) Same as A, but a failed paper stops the run.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. One failed paper shouldn't hide results for the rest, and keeping eval-data separate protects real data.

## Question 21: Thinking off and on in the evaluation (US-29, SC-3)
The user decided on 2026-12-15 that the evaluation must compare thinking off and on for comparison labels and timing. How is it run?

A) `run` takes a `--thinking on|off` option that overrides `.env` for that run. The report states the setting. The team runs it twice, and each run clears `eval-data/` so results never mix. The reports are compared by hand. (Recommended: one setting and no new run mode.)

B) One command runs both settings back to back and prints a side-by-side table. It doubles one command's time.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. Two separate runs keep results from mixing, with no extra run mode to build.

## Question 22: Quote checklist and stored-data check
Confirm the checklist and the stored-data check.

A) The checklist is a Markdown file in `eval-data/` with one entry per verified quote: display name, quote text, PDF page, a `/papers/{id}/pdf#page=N` link and `[ ] found  [ ] not found`. `score-checklist` reports found, not found and unmarked counts and whether found is 100%. The stored-data check reads the saved cards and `tracker.md`, compares each quote's flag, page and text, and re-runs `check_quote` on stored page text. (Recommended: follows FR-17.6 and FR-17.7.)

B) Same as A, but US-26 and US-27 move to U2's owner as `unit-of-work.md` allows.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. It keeps US-26 and US-27 in U4 as planned, following FR-17.6 and FR-17.7.

## Question 23: End-to-end test
What is the end-to-end test before U5 exists?

A) A fake-model test of the whole pipeline (`process` for a first paper, an adds-to paper, a redundant paper and a not-relevant paper) against `FakeTrackerStore`, plus a job runner test for `Busy` and failure. Real-store runs happen in Build and Test. (Recommended.)

B) Also add a live-model test marked `model` for one paper, to check the whole pipeline's timing.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. A fake-model test covers every label path quickly. Live and real-store runs happen in Build and Test once U5 exists.

## Question 24: Property-based test properties
PBT-02, PBT-03, PBT-07, PBT-08 and PBT-09 are blocking. Which properties?

A) `compute_coverage`: section counts plus the not-relevant count equal the total; redundant count never exceeds the total; year range matches min and max of known years; the result does not depend on paper order. `render_markdown`: every footnote number in the text has a footnote; footnotes are numbered 1 to n without gaps; every verified quote appears exactly as stored; output is the same for the same view. (Recommended.)

B) Only the `compute_coverage` properties.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. These properties check the counting and footnote rules that matter most for correctness.

---

## Boundaries

U4 writes `research_tracker/tracker_updater.py`, `coverage.py`, `export.py`, `processor.py`, `jobs.py`, `timing.py`, `research_tracker/evaluate/`, its additions to `errors.py`, `models.py` and Settings, and `tests/u4_summaries_integration/`. It does not choose labels (U3), write cards or check quotes (U2), or store, serve or display anything (U5). Store methods are used only through the `TrackerStore` interface and `FakeTrackerStore`. No frontend artifact is needed, because U4 exposes library functions and a command only.
