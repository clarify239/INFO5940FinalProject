# Services: Research Tracker

**Updated 2026-12-17** to match the final U4 and U5 code (tags `[U4 design]`, `[U5 design]`, `[final code]`).

There are three services, meaning components that call other components in sequence. The Paper Processor is the only one that chains processing steps (Q1). The Job Runner decides *when* the Processor runs in the app, and the Evaluation decides when it runs in tests.

## 1. Paper Processor

**Owns**: one paper's journey from `ExtractedPdf` to a committed `PaperRecord`, or to nothing.

### Flow

```text
(upload request, in Web)
  check_upload -> ExtractedPdf                    # FR-2.2, rejections are immediate
  Model Client check_ready                        # Ollama and both models installed, or 503 [U5 design Q8]
  JobRunner.submit                                # saves the job record, or raises Busy

(background, in the Processor)
  1. indexing          chunk_pages, embed_chunks
  2. writing_card      write_card (includes quote checks and one replacement per failed quote)
                       embed_text(card) -> card_embedding
  3. comparing         classify (first-paper call, or loop + final call)
  4. updating_tracker  plan_update (section summary + overview)
  -- everything so far lives in a PaperDraft in memory; nothing is on disk --
  5. commit            TrackerStore.commit(draft)      # PDF file + Chroma, then one SQLite transaction;
                                                       # on failure commit removes its own writes [U4 design §5]
  6. export            TrackerStore.write_tracker_md   # regenerated from saved data; a failure is logged only
  (Job Runner) finish_job, report done                 # except a paper stopped by shutdown [U5 design F1]
```

### Rules the Processor applies

| Concern | Behavior | Source |
|---|---|---|
| Progress | Calls `on_progress(step)` at the start of steps 1–4, and `on_detail(text)` for finer progress such as "card batch N of M" [U4 design §12] | FR-10.2 |
| Stopping | `should_stop()` is checked before each step and before saving, never during a model call. A stop raises `ProcessingFailed` with the fixed `STOPPED` message [U4 design §6] | FR-11.6 |
| Timing | Times extraction (passed in from the request) and steps 1–4, and appends one record per step to the timing log, with the step name, duration, model name and settings | FR-16.1, CQ7 |
| Step retries | Steps 1, 2 and 4: a `StepFailed` or `ModelError` reruns that step, up to 2 more times | FR-11.1 |
| Comparison | Step 3 is never rerun as a whole. Retries happen inside the agent (turn re-asks, then retries of the final call only) | FR-6.3, FR-6.4, FR-11.1 |
| Failure | After the retries run out, the draft is discarded. Because nothing was written yet, nothing is left. `ProcessingFailed(step, message)` is raised with a fixed message for the step that tells the user to upload again; the cause goes only to the log. The Job Runner then calls `finish_job` [U4 design §4] | FR-11.2, FR-11.3, FR-11.7 |
| Commit failure | If the commit itself fails partway (for example a disk error after the PDF is written), `TrackerStore.commit` removes what it wrote before re-raising, and the Processor reports a `saving` failure. The Processor never calls `cleanup_uncommitted` mid-run, because that would turn the open job record into a notice. If an undo step fails, the leftovers are removed at the next start-up [U4 design §5, U5 design R1.2] | FR-11.2, Q4 |
| Export after commit | If writing `tracker.md` fails after a successful commit, the paper stays saved. `tracker.md` is regenerated at the next start-up or after the next upload | Application design Q4, FR-13.1 |
| Quote failures | Never fail a step. They become quote statuses and the card-level note | FR-5.4, FR-11.5 |

### Worst-case model calls per paper

Per attempt: card writing calls (one metadata call, one notes call per batch, more if a batch is split, and one combining call), plus at most one replacement call per quote. Then the comparison step: at most 3 calls on the first-paper path, otherwise at most cap + 3 = 9 calls with the default cap of 6. Then the updating step: 2 calls for New angle or Adds to, none for Redundant or Not relevant, and at most 4 in total across its retries, because a summary that passed is kept. Steps 1 and 2 can each run up to 3 times [U2, U3, U4 designs].

## 2. Job Runner

**Owns**: running one paper at a time in the background, plus the start-up recovery.

### Submit and run

```text
submit(tracker_id, extracted)
  if busy -> raise Busy                      # FR-2.5, checked under a lock
  job_id = store.start_job(...)              # saved BEFORE processing, outside the paper commit (FR-11.6)
  status = processing(step=None, filename)
  hand (job_id, tracker_id, extracted) to the worker thread

worker thread
  processor.process(..., on_progress=update status.step)
  success -> status = done(paper_id)
  ProcessingFailed -> status = failed(message)
  any other error -> status = failed("Something went wrong while processing this paper. ...")
  finally -> store.finish_job(job_id), except on the STOPPED failure; busy = False   [U5 design F1]
```

- **One worker thread**, started with the app (Q2: B). It uses its own SQLite connection.
- **Status** is kept in memory and read by `GET /status`. A refreshed page or a new tab sees the current step right away (Q3).
- **After `done` or `failed`**, the status stays visible until the next upload, so the page can show the result or the error.
- **Status detail**: `JobStatus.detail` carries the finer progress text, such as "card batch 3 of 9" [U4 design].

### Start-up recovery (before the worker starts)

Run in the app's lifespan (`main.py`), not by the Job Runner itself [final code].

```text
open the store                                # a database format other than user_version 1 stops start-up [U5 design Q7]
notices = store.cleanup_uncommitted()         # staged rows, orphan PDFs, tracker.md temporary files, then open jobs
  - delete PDF files and Chroma entries whose paper is not committed
  - leftover job records for uncommitted papers become interruption notices
store.write_tracker_md(tracker)               # always regenerated; cheap, no model
JobRunner.start()
```

- **Notices** are shown on the tracker page until they are dismissed. Dismissing one deletes the record, so nothing about that paper remains (FR-11.6).

### Shutdown

`stop(timeout=5)` asks the worker to stop. Nothing partial can be committed, because commit is the last step. Anything already written is cleaned up at the next start. A paper stopped this way, or still queued, keeps its open job record, which becomes an interruption notice at the next start [U5 design F1, U4 review item 5].

## 3. Evaluation

**Owns**: measuring the pipeline on the labeled test set (Q9: A).

```text
run(labels, papers_dir, thinking, report, base_url)     # defaults: tests/fixtures/eval/labels.json, eval-papers/ [U4 design]
  settings = load_settings(overrides={"data_dir": "eval-data", "thinking": --thinking if given})
  check the label file and that every paper exists          # stops before anything is cleared
  archive report.md, quote-checklist.md, timing.jsonl as *.previous*  [U4 review item 1]
  delete and recreate eval-data/ (name must be eval-data)   # FR-17.2
  store = TrackerStore(settings); tracker = create_tracker(question from label file)
  processor = PaperProcessor(store, client, settings)     # same Processor, no Job Runner
  for paper in labels (in upload order):
      extracted = check_upload(...)                      # same intake checks
      try processor.process(...) except any error -> record failure, log it, continue   [U4 review item 2]
  report = label_agreement + count_check + stored_quote_check + timing_summary + settings used
  write_checklist(eval-data/quote-checklist.md)
  print and save the report

score-checklist(path)
  read found / not found / unmarked marks -> SC-2 result
```

- **Real model by default**, so the results measure Qwen3. Its own tests use the fake model.
- **Viewing results**: setting `RESEARCH_TRACKER_DATA_DIR=eval-data` in `.env` and starting the web app opens the run's results (FR-17.4). The checklist header gives the same setting (fixed 2026-12-17).

## Interaction Summary

| Caller | Calls | When |
|---|---|---|
| Web (upload route) | PDF Intake, Model Client `check_ready`, then Job Runner `submit` | During the upload request |
| Web (status route) | Job Runner `status` | Every few seconds while the page polls |
| Web (pages, export, PDF) | TrackerStore reads, Coverage, Exporter | On page load or download |
| Job Runner | Paper Processor | In the worker thread |
| Paper Processor | Indexer, Card Writer, Comparison Agent, Tracker Updater, TrackerStore | In order, per paper |
| Comparison Agent | Agent Tools, Model Client | Inside the comparing step |
| Evaluation | PDF Intake, Paper Processor, TrackerStore, Coverage, Quote Checker, Exporter | Command line |
