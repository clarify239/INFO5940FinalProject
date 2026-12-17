# U4 business logic model

## Purpose

Keep the tracker's summaries and numbers right, run each paper end to end, and measure the app. Primary stories: US-04, US-07, US-08, US-19 to US-22, US-24 to US-29. U4 does not choose labels (U3), write cards or check quotes (U2), or store, serve or show anything (U5). It uses the store only through `TrackerStore`.

## 1. Tracker Updater: `plan_update`

Inputs: the validated `Classification`, the new `Card`, the question, the store, the client, the settings, and an optional `UpdateKeep`.

1. Read the tracker (`get_tracker()`, because `plan_update` has no tracker ID and the MVP has one tracker) and its sections (`list_sections`). The tracker's current overview and each section's name and summary come from here.
2. Branch on `classification.kind`:
   - **Not relevant**: return `TrackerUpdate(overview=<current overview>)` with no model call.
   - **Redundant**: return `TrackerUpdate(updated_section_id=section_id, section_summary=<that section's current summary>, overview=<current overview>)` with no model call.
   - **New angle**: the target is a new section named `new_section_name`, with no current summary.
   - **Adds to**: the target is the existing section `section_id`.
3. For the two writing branches, **summary call** (step name `section_summary`):
   - If `kept.summary` is set, skip the call and use it.
   - Otherwise build the messages (section 1.1), check they fit, call the model with no tools and no schema, validate the text (`business-rules.md` section 2), and store it in `kept.summary`.
4. **Overview call** (step name `overview`): build the messages (section 1.2), trim to fit, call, validate.
5. Return `TrackerUpdate` with `new_section` or `updated_section_id`, `section_summary`, `overview`, and empty `citations`.

Nothing is saved here. The section name is never part of any model output. For an existing section the name is read from the store, and for a new one it comes from the classification, so no rewrite can rename a section (FR-8.2, US-19).

### 1.1 Summary messages

- System: `SOURCE_RULE`, then: "You write the summary of one section of a student's research tracker. Write 2 to 4 plain sentences, at most 600 characters, about what the papers in this section say about the research question. Say where papers agree or contradict only if the label below says so. Describe only the uploaded papers, not the research field. Do not give counts, do not use lists, headings or JSON."
- User: `source_block` containing the research question, the section name, the current summary (or "none yet"), the new paper in compact form (title, year, methods cut to 300 characters, each finding cut to 240 characters, no quotes), the label kind, the relationship if any, and the label's reason (cut to 300 characters).
- The messages must fit `settings.input_budget` under the same size estimate U2 and U3 use. If they do not fit, findings are dropped from the end of the card one at a time until they do. If they still do not fit with no findings, the step fails with `StepFailed`.

### 1.2 Overview messages

- System: `SOURCE_RULE`, then: "You write the overview of a student's research tracker: 3 to 5 plain sentences, at most 900 characters, that tell the reader what the uploaded papers say about the research question and where they agree, contradict or leave gaps. Describe only the uploaded papers, not the research field. Do not give paper counts or years. Do not use lists, headings or JSON."
- User: `source_block` containing the question, the previous overview (or "none yet"), the new paper in compact form with its label, and one entry per section: name, and its summary cut to 300 characters. For the section just changed, the entry uses the new summary (from the summary call or `kept`).
- Trimming (Q5 A): if the messages do not fit, cut section summaries to nothing, oldest section first (lowest section ID), keeping every name. If they still do not fit, drop findings from the new paper's compact form as in 1.1. If that still fails, `StepFailed`.

## 2. Coverage: `compute_coverage(papers, sections)`

Pure. For every section, count the papers whose `primary_section_id` is that section (a section with no papers gets 0). `redundant_count` counts papers with a `redundant` label. `total_count` is `len(papers)`. The year range is the minimum and maximum `card.year` over papers with a known year, including not-relevant ones. Papers with `year` of `None` add to `unknown_year_count`. With no known years both bounds are `None`. A paper whose `primary_section_id` names a section not in `sections` is a data error and raises `ValueError`, so a store bug cannot silently lose a paper from the counts.

## 3. Markdown: `render_markdown(view, passages)` and `cited_passages(view)`

Pure and deterministic. No model call (FR-13.1).

Order of the document:

1. `# {question}`, then the line "These assessments cover only the uploaded papers, not the research field."
2. `## Overview` and the overview text, or "No overview yet."
3. `## Coverage` and the fixed coverage lines (`domain-entities.md` section 5).
4. `## Sections`: for each section in ID order, `### {name} ({count} papers)`, its summary, then each paper whose primary section it is, in paper ID order. A paper's card shows: display name, title, authors, year ("unavailable" for missing values), methods, limitations, findings (each with footnote marks), the card note if no quote is verified (`card_note`), the quotes (each with a footnote mark and, when failed, the fixed warning from `quote_warning`), the label line, the reason with footnote marks, and related sections by name.
5. `## Not relevant or relevance unclear`: the not-relevant papers in paper ID order with the same card form and their reasons. Omitted heading text is replaced by "None." when empty.
6. `## Footnotes`: `[n] {display name}, PDF p. {page}: "{text}"` and, for a failed quote, ` Not verified: {warning}`.

Rules for footnotes:

- Numbers go in order of first use while rendering the document top to bottom, 1 to n without gaps. A key used again reuses its number.
- A passage citation's text comes from `passages[(paper_id, chunk_id)]`, cut to 600 characters. If it is missing, the text is "Passage text unavailable."
- A quote's footnote shows the card's quote text and its stored page, never replaced by passage text.
- A citation to a new paper with identity `"NEW"` cannot appear, because the view holds committed papers only. If one does, rendering raises `ValueError`.
- Text from papers and the model is collapsed to one line (whitespace runs become one space) so a stray line break cannot start a heading or list item. Nothing is HTML-escaped, since the file is Markdown, not HTML.

`cited_passages(view)` walks the same order and returns the passage refs (not quotes) that need text, without duplicates. The caller fetches each with `store.get_passage` and builds `passages`.

## 4. Paper Processor: `process`

```text
process(tracker_id, extracted, on_progress, on_detail, should_stop)
  tracker = store.get_tracker_by_id(tracker_id)           # question
  label = extracted.original_filename                       # timing paper_label
  keep = UpdateKeep()

  step indexing        retried up to 2 more times
     chunks = chunk_pages(extracted.pages, settings)
     chunk_embeddings = embed_chunks(chunks, client)
  step writing_card    retried up to 2 more times
     card = write_card(pages, chunks, question, client, settings, on_detail)
     card_embedding = embed_text(card_embedding_text(card), client, settings)
  step comparing       never rerun
     classification = classify(card, InMemoryPassages(chunks, chunk_embeddings),
                               card_embedding, question, store, client, settings)
  step updating_tracker  retried up to 2 more times (keep.summary survives the rerun)
     update = plan_update(classification, card, question, store, client, settings, keep)

  draft = PaperDraft(...)                                   # everything in memory
  step saving          not retried
     record = store.commit(tracker_id, draft)
  export               failure is logged and ignored
     store.write_tracker_md(tracker_id)
  return record
```

- Before each step, `should_stop()` is checked. If it is true, the Processor raises `ProcessingFailed` for that step with the closing message (`business-rules.md` section 4), and nothing was written.
- At the start of each of the four background steps `on_progress(step)` is called with `indexing`, `writing_card`, `comparing`, `updating_tracker`, and `on_detail("")` clears any detail text. `saving` reports no progress step.
- `card_embedding_text(card)`: the title (if known), each finding's text, then the methods text, joined with blank lines. It is never empty, because methods is required. `embed_text` splits and averages longer text.
- Each step is wrapped by `timed(...)`, so one timing record holds the step's total time with all its retries.
- A step reruns only on `StepFailed` or `ModelError`. After the third failure it raises `ProcessingFailed(step, message)`. The `ComparisonFailed` from `classify` is a `StepFailed` but is never rerun. Errors that are not `StepFailed` or `ModelError` (bugs) are not caught here.
- Because everything before `saving` lives in memory, a failure before then leaves nothing on disk (FR-11.2). The job record (`start_job`) is the Job Runner's concern.
- `commit` is all-or-nothing, and the real store (U5) must remove its own partial writes before it re-raises (`business-rules.md` section 5).

## 5. Job Runner

```text
start()   one worker thread (daemon) waits on a queue
submit(tracker_id, extracted)
   with lock:
      if busy: raise Busy("Wait until the current paper finishes.")
      busy = True
   try: job_id = store.start_job(tracker_id, sha256, filename)
   except: busy = False; raise
   status = JobStatus(state="processing", original_filename=filename)
   queue.put((job_id, tracker_id, extracted))

worker loop
   on_progress(step) -> status = processing, step, detail None
   on_detail(text)   -> status.detail = text
   try:     record = processor.process(..., should_stop=stop_requested)
            status = done(paper_id)
   except ProcessingFailed as e:  status = failed(e.message)
   except Exception:  log it; status = failed(generic message)
   finally: store.finish_job(job_id) (errors logged); busy = False

status()    returns a copy of the current JobStatus (idle before any upload)
is_busy()   reads busy under the lock
stop(timeout)  set stop_requested, join the worker up to timeout
```

- After `done` or `failed` the status stays until the next `submit` (services.md).
- `stop` lets the paper in flight reach its next step boundary (where `should_stop` makes it raise), so no model call is cut off. Anything on disk is cleaned at the next start (FR-11.4). If the worker does not finish within `timeout`, `stop` returns anyway, because the thread is a daemon.
- Start-up recovery (`cleanup_uncommitted`, `write_tracker_md`, then `start`) is called by `create_app` in U5, in the order in `component-methods.md`. U4 provides no extra recovery code.

## 6. Timing

`timed(store, step, settings, paper_label)` measures with `time.perf_counter`, then calls `store.append_timing(TimingRecord(step, elapsed_seconds, model_name, configuration, paper_label))`. `format_record` and `read_records` define the file (one JSON object per line). `timing_summary(path)` groups records by step (count, average, longest) and by `paper_label` (sum of that paper's steps), and reports how many lines it could not read.

## 7. Evaluation

Command: `uv run python -m research_tracker.evaluate run [--labels PATH] (default `tests/fixtures/eval/labels.json`) [--papers DIR] (default `eval-papers/` at the repo root, git-ignored) [--thinking on|off] [--report PATH] [--base-url URL]` and `uv run python -m research_tracker.evaluate score-checklist [PATH]`.

`run`:

1. Load the label file (`labels.py`). Reject a malformed file with a plain message that names the problem, before anything else happens.
2. `settings = load_settings({"data_dir": "eval-data", "thinking": <flag if given>})`. Delete and recreate `eval-data/` (FR-17.2). The check that the folder is `eval-data` and never `data` is made before deleting.
3. Create the store, create the tracker from the file's question.
4. For each paper in file order: read the PDF from the papers folder (default `eval-papers/`, git-ignored, never committed), time and run `check_upload` (a `PdfRejected` is a failed paper), record `extracting` timing, then `PaperProcessor.process`. A `ProcessingFailed` or `PdfRejected` becomes a failed `PaperOutcome` and the run goes on.
5. Build the report: `label_agreement`, `count_check`, `stored_quote_check`, `timing_summary`, and the settings used (model name, thinking, context length, comparison cap, seed count, chunk size, embedding model).
6. `write_checklist` to `eval-data/quote-checklist.md`, then `render_report`, print it, and write it to `--report` (default `eval-data/report.md`).

`label_agreement` (SC-3): for each label in file order, the paper matches when the paper was saved and its kind equals the expected kind. A failed paper is a non-match. Notes list differences in relationship, and for redundant labels whether the target paper is the expected one (matched by filename through `original_filename`). Rate is matched divided by total; target is at least 0.8.

`count_check` (SC-5): recomputes, with its own simple loops, the per-section counts, redundant count, total and year range from `list_papers` and `list_sections`, then compares them with `tracker_view(...).coverage` and with the fixed coverage lines parsed from `tracker.md`. Any difference is listed.

`write_checklist` and `score_checklist` (FR-17.6, SC-2): see `business-rules.md` section 7.

`stored_quote_check` (FR-17.7): for every quote on every saved card, re-read the card from the store and the footnote from `tracker.md`; compare flag, page and text; re-run `check_quote` on `store.get_pages(paper_id)`; list any `QuoteMismatch`.

Running twice with `--thinking off` and `--thinking on` gives two reports to compare by hand (Q21 A). Each run clears `eval-data/`, so results never mix. [final code, 2026-12-17] Before clearing, the previous report, checklist and timing log are archived as `*.previous*` files in `eval-data/`, so the first report is kept without `--report`. The team did not run the thinking-on comparison. Thinking off was accepted on 2026-12-17.

## 8. End-to-end fake-model test

With `RecordingStore` and `FakeModelClient`, run `PaperProcessor.process` for: a first paper (new angle, first section), an adds-to paper, a redundant paper, and a not-relevant paper. Check after each: the saved record, the sections and summaries, the unchanged overview where required, timing records, progress calls, and `tracker.md` text. Also: a failed step reruns twice then raises `ProcessingFailed` and leaves the store unchanged; a comparing failure is not rerun; a commit failure leaves the store unchanged; an export failure keeps the paper and reports done; `JobRunner` raises `Busy`, reports `done` and `failed`, and always calls `finish_job`. Real-store runs and live-model runs happen in Build and Test.

## 9. Testable properties (PBT-01)

| Component | Property | Category |
|---|---|---|
| `compute_coverage` | Section counts plus the not-relevant count equal `total_count` | Invariant |
| `compute_coverage` | `redundant_count <= total_count`, and every redundant paper is also in a section count | Invariant |
| `compute_coverage` | `earliest_year` and `latest_year` equal the min and max of the known years, and `unknown_year_count` plus the number of known years equals the total | Invariant, oracle (a plain loop) |
| `compute_coverage` | Shuffling the papers gives an equal result | Commutativity |
| `render_markdown` | Footnote numbers used in the text are exactly 1 to n, and each has one footnote line | Invariant |
| `render_markdown` | Every verified quote appears in a footnote exactly as stored, with its page | Invariant |
| `render_markdown` | Same view and passages give the same text | Idempotence |
| `render_markdown` / `cited_passages` | The passages `cited_passages` returns are exactly the passage footnotes in the output | Invariant |
| `timing.format_record` / `read_records` | A record written and read back equals the original | Round trip (PBT-02) |
| `LabelFile` | JSON dump then load equals the original | Round trip (PBT-02) |
| `write_checklist` / `score_checklist` | Marking a random subset of entries found, not found or leaving them blank, then scoring, gives the counts of that subset | Round trip, oracle |
| `plan_update` | The output never has both a new and an existing section, never changes any section name, and never has citations | Invariant |
| `label_agreement` | Rate equals matches over total, and is 1.0 when every actual kind equals the expected kind | Oracle |
| Processor, Job Runner, `run`, prompts | Example tests with the fake model (section 8). No PBT properties: they are orchestration with side effects, covered by the end-to-end test | n/a |
