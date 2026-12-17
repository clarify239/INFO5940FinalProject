# U5 business logic model

How U5's storage and web layer behave, step by step. Exact limits, messages and status codes are in `business-rules.md`. The pages are in `frontend-components.md`.

## 1. Connections and threads

- `TrackerStore` opens one SQLite connection per thread (`threading.local`). Web requests and the Job Runner's worker never share a connection.
- Every connection turns on foreign keys, uses WAL journal mode (so pages can read while the worker commits) and a 5-second busy timeout.
- All SQL lives in `storage/db.py` and passes every value through `?` placeholders (C-5).
- Only the worker thread writes papers. The web thread writes only the tracker (create), job records (through `submit`), notice dismissals, timing lines and `tracker.md` (export).
- `TrackerStore(settings, *, passage_index=None)` in `storage/store.py` owns one U1 `PassageIndex`: the one passed in, or by default a real one at `data_dir/chroma`. No other code touches Chroma.

## 2. `commit(tracker_id, draft)`: the all-or-nothing save

U4's commit-failure design is accepted as written (Q4 A): `commit` removes everything it wrote before re-raising, and the Processor never calls `cleanup_uncommitted` mid-run.

```text
1. Validate (no writes yet)
   - tracker exists; fewer than max_papers committed papers; sha256 not committed
   - check chunk spans and vectors (as the fake does)
   - place(), check_targets(), resolve_refs() from storage/rules.py
   - build the PaperRecord (display_name from the card title, else the filename)
   Any failure here: raise; nothing was written.

2. Reserve an ID (own short transaction)
   - paper_id = 1 + max(highest papers.paper_id, highest staged_papers.paper_id, 0)
   - INSERT staged_papers(paper_id, tracker_id, sha256, now)
   - COMMIT

3. Write outside SQLite
   a. PDF bytes -> pdfs/{sha256}.pdf (temporary name, then replace)
   b. PassageIndex.add_paper(paper_id, chunks, chunk_embeddings, card_embedding,
                             display_name=record.display_name)       # Q13

4. Final transaction (the commit point)
   BEGIN IMMEDIATE
     INSERT papers row, INSERT pages rows
     INSERT new section, or UPDATE the target section's summary
     UPDATE trackers.overview
     DELETE staged_papers row
   COMMIT

5. Return the PaperRecord.
```

**On a failure in steps 3 or 4**, `commit` undoes its own writes, then re-raises the original error:

1. Roll back the open transaction, if any.
2. Delete `pdfs/{sha256}.pdf` if this commit wrote it.
3. Call `PassageIndex.delete_paper(paper_id)` (repeatable; harmless if nothing was added).
4. **Only if steps 1 to 3 all succeeded**, delete the `staged_papers` row.

If an undo step fails, it is logged and the remaining steps 1 to 3 still run, but the staged row is **kept**. This matters because the staged row is the only record of which paper ID may still have Chroma entries. Chroma cannot list the IDs it holds, so without the row, start-up cleanup could never find those entries.

| Undo result | Staged row | Reserved ID | What removes leftovers |
|---|---|---|---|
| Every step succeeded | Deleted | Free again; the next paper reuses it (`test_failed_save_keeps_snapshot`) | Nothing left |
| Any step failed, or deleting the staged row failed | Kept | Stays reserved; the next paper gets the next ID, so U1's `add_paper` never meets an existing ID | Start-up cleanup (§3) retries the PDF delete and `delete_paper`, then deletes the row |

The cost of a failed undo is a permanent gap in paper IDs. This is harmless, because nothing relies on gap-free IDs (business-rules.md R1.3).

**A crash or kill during steps 2 to 4** leaves at most a staged row, a PDF and Chroma entries. Start-up cleanup removes all three (§3). Nothing in `papers` changes until step 4 commits, so readers never see a half-saved paper.

## 3. `cleanup_uncommitted()`: start-up recovery

Runs once at start-up, before the Job Runner starts or any request is served (Q5 A). Every step can be repeated, so a crash during cleanup is fixed by the next start-up.

```text
1. For each staged_papers row:
     PassageIndex.delete_paper(paper_id)
     delete pdfs/{sha256}.pdf unless a committed paper has that sha256
     delete the staged row
2. Delete every file in pdfs/ whose name is not {sha256}.pdf of a committed paper
3. Delete every tracker.md.*.tmp file in the data folder
4. UPDATE jobs SET state = 'interrupted' WHERE state = 'open'
5. Return the interrupted jobs as Notices
```

## 4. Reads

| Method | Behavior |
|---|---|
| `get_tracker`, `get_tracker_by_id` | The single tracker row, or `None` |
| `paper_count`, `paper_exists` | Count or look up rows in `papers` only (staged papers do not count) |
| `list_sections` | Sections in ID order |
| `list_papers` | Committed papers in paper-ID order |
| `get_paper` | One committed paper, or `None` |
| `get_pages` | Page texts in order; `ValueError` for an unknown paper, as in the fake |
| `relevant_paper_ids` | IDs of committed papers with a primary section |
| `similar_cards`, `search_passages` | Ask `PassageIndex` with `allowed` intersected with `relevant_paper_ids`, then load the matching records (U3 rules) |
| `get_passage` | `PassageIndex.get_passage`, but only for committed papers; otherwise `None` |
| `tracker_view` | Load tracker, sections, papers and interrupted notices, then call `build_tracker_view` (shared with the fake) |
| `pdf_path` | The file path for a committed paper whose file exists; `None` otherwise. A committed row whose file is missing logs a warning |
| `list_notices` | Interrupted jobs for the tracker, oldest first |

## 5. Writes outside `commit`

| Method | Behavior |
|---|---|
| `create_tracker` | Insert the tracker; `ValueError` if one already exists (one tracker, FR-1.3) |
| `start_job` | Insert a `jobs` row with state `open`; return `job_id` |
| `finish_job` | Delete the job row (success or ordinary failure) |
| `dismiss_notice` | Delete the interrupted job row. Unknown IDs do nothing (the route redirects anyway, Q18) |
| `append_timing` | Append `format_record(record)` plus a newline to `timing.jsonl` |
| `write_tracker_md` | `view = tracker_view(...)`; fetch each `cited_passages(view)` reference once with `get_passage`; `render_markdown(view, passages)`; write to `tracker.md.{random}.tmp`; `os.replace` onto `tracker.md`. A unique temporary name per write means the worker and an export request never collide (Q17) |

## 6. Start-up and shutdown (`create_app` lifespan)

Start-up, in the fixed order:

1. Load settings (a bad setting stops the app with `SettingsError`, US-02).
2. Open the store: create the data folders, open SQLite, check `user_version` (mismatch stops the app with `SchemaMismatch`, Q7), open the `PassageIndex`.
3. `cleanup_uncommitted()`.
4. `write_tracker_md()` if a tracker exists. A failure is logged and the app still starts.
5. Build the Model Client, the Paper Processor and the `ThreadedJobRunner`, then `start()` it.

[final code, 2026-12-17] The code builds the Model Client before step 2. Building it makes no network call, so the order has no effect (deviation 8). The web routes are registered inside the lifespan, not in `create_app`. Starting the same app object twice would stack a second router, which uvicorn never does (deviation 4, accepted). `main.py` keeps an unused `setup_routes` (deviation 9, accepted).

Shutdown (Q21 A): the lifespan's exit calls `runner.stop(timeout=5)`. The worker thread is a daemon, so if it is inside a model call the app still exits. Nothing is committed before step 4 of `commit`, and the staging table covers a kill during `commit`.

**U4 change (follow-up 1 A, for Claire Cheng to review).** `ThreadedJobRunner._run` skips `finish_job` only when the Processor raised `ProcessingFailed` whose message equals `processor.STOPPED`. Every other outcome, including a committed paper, still calls `finish_job`. The open job record left by a stop becomes the interruption notice at the next start-up (FR-11.6), the same as for a paper still queued at `stop()`.

`create_app(settings=None, client=None, ollama_check=None)` takes an optional `ollama_check` so tests can replace the Ollama reachability check (Q19). By default it calls the Model Client's `check_ready()` (business-rules.md §7).

## 7. Upload route: `POST /api/trackers/{tracker_id}/papers`

A plain `def` route, so FastAPI runs it in a worker thread and extraction never blocks status polling (Q9).

```text
0. (middleware) Host must be 127.0.0.1 or localhost                     -> 400
1. X-Requested-With: fetch header present                               -> else 403
2. tracker exists                                                       -> else 404
3. runner not busy                                                      -> else 409 "Wait until the current paper finishes."
4. read the file part with a cap of max_upload_bytes + 1                -> over: 413
5. clean the filename (business-rules.md §3)
6. check_upload(data, filename, store, tracker_id, settings)            -> PdfRejected: its status and message
   (time this step for the "extracting" timing record)
7. Ollama check: client.check_ready() (business-rules.md §7)           -> 503 with a fix-it message
8. append_timing(extracting)
9. runner.submit(tracker_id, extracted)                                 -> Busy: 409
10. 202 with JobStatus JSON
```

The busy check comes before `check_upload`, so a second upload never spends time extracting (Q9). [final code, 2026-12-17] FastAPI parses the multipart body before the handler runs, so the file's bytes are received and spooled before the busy check (deviation 5, accepted). The missing-file check (400) runs after the busy check (deviation 6). The 413 message is the fixed text "Upload a PDF no larger than 25 MiB." (deviation 7). The Ollama check runs after `check_upload`, so a bad file is reported first.

## 8. Other routes

| Route | Flow |
|---|---|
| `GET /` | No tracker: create-tracker page. Otherwise the tracker page built from `tracker_view`, the cited passages (fetched once, as in `write_tracker_md`) and the current `JobStatus` |
| `POST /trackers` | Same-origin check (business-rules.md §8); clean the question; empty: 400; too long: 400; tracker exists: 409; else create and 303 to `/` |
| `GET /api/trackers/{id}/status` | Unknown tracker: 404; else `runner.status()` as JSON |
| `GET /papers/{paper_id}/pdf` | `pdf_path`; `None`: 404 "Not found."; else the file inline as `application/pdf` |
| `GET /trackers/{id}/export` | Unknown tracker: 404. `write_tracker_md()`, read the file into memory, send as an attachment named `tracker.md`. If writing fails: send the last saved `tracker.md` if one exists, else 503 (Q17) |
| `POST /notices/{notice_id}/dismiss` | Same-origin check; `dismiss_notice`; always 303 to `/`, even if the notice was already gone (Q18) |

## 9. How U5 supports each of its stories

| Story | Where |
|---|---|
| US-01 Install and start | §6 start-up, README (business-rules.md §11), Ollama check §7 |
| US-02 Smaller model | Settings errors at start-up §6; model names in the Ollama check come from settings |
| US-03 Create a tracker | `GET /`, `POST /trackers` |
| US-16 Expand a citation | frontend-components.md §5 |
| US-17 Open the PDF at the page | `GET /papers/{id}/pdf`, `pdf_path` |
| US-18 Evidence behind a label | frontend-components.md §4–5 |
| US-23 Reopen and keep going | §2 (only committed data), §3 recovery, §6 start-up regenerates `tracker.md` |
| Supported: US-04, US-07, US-08 | §7 upload route, polling, notices, §2–3 |
| Supported: US-09 to US-15, US-19 to US-22 | the tracker page and export |
