# U5 Interface and Persistence functional-design plan

## Status

U0 to U4 are approved (U4 code approved and reviewed 2026-12-16). U5 functional design started 2026-12-16. All questions and follow-ups are answered. The four design documents are in `construction/u5_interface_persistence/functional-design/`, approved 2026-12-16 by the owner; the reviewer (Tianran Song) review is still to be recorded. No U5 code exists yet.

## Checklist

- [x] Read the U5 unit definition, assigned stories (US-01, US-02, US-03, US-16, US-17, US-18, US-23), the stories U5 supports (US-04 to US-10, US-12 to US-15, US-19 to US-22), FR-1, FR-2, FR-10 to FR-15, NFR-1, NFR-3, NFR-4, `component-methods.md` sections 12 to 15, the U0 contracts (`storage/contracts.py`, `models.py`, `settings.py`, `errors.py`, `main.py`), U1's `PassageIndex` and `check_upload`, U4's `ThreadedJobRunner`, `render_markdown`, `cited_passages` and `format_record`, and every earlier design note that hands work to U5
- [x] Collect answers to the questions below and resolve any ambiguity
- [x] Define the SQLite schema: tables, columns, keys, JSON columns, and the schema-version check
- [x] Define the data folder layout (SQLite file, Chroma folder, PDFs by hash, `tracker.md`, `timing.jsonl`)
- [x] Define `commit`: paper ID allocation, write order, the single SQLite transaction, and how it removes its own partial writes on failure (U4 commit-failure design)
- [x] Define `cleanup_uncommitted`: the start-up cleanup order and how open job records become notices
- [x] Define the committed-only, relevant-only reads, `tracker_view`, `get_pages`, `pdf_path`, `write_tracker_md` and `append_timing`
- [x] Define per-thread SQLite connections and what the page may read while the worker commits
- [x] Define the start-up order in `create_app` and shutdown
- [x] Define every HTTP route, its checks, status codes and the error-to-message mapping
- [x] Define the pages and templates: create-tracker page, tracker page, cards, labels, citations (`<details>`), PDF links, notices, upload control, progress area
- [x] Define the polling script: interval, what it shows, and what happens when a paper finishes or fails
- [x] Define how `FakeTrackerStore` and the contract tests change, and the property-based test properties (PBT-02, PBT-03, PBT-07, PBT-08, PBT-09)
- [x] Record the U5 owner's review of the U4 commit-failure design (Question 4: accepted as written)
- [x] Produce `domain-entities.md`, `business-logic-model.md`, `business-rules.md` and `frontend-components.md` in `aidlc-docs/construction/u5_interface_persistence/functional-design/`
- [x] Record explicit U5 design approval (2026-12-16, owner Monisha Bommu)

## Facts found during analysis

- **Fixed interfaces.** `TrackerStore` in `storage/contracts.py` has 24 methods (tracker, committed reads, `commit`, `write_tracker_md`, `cleanup_uncommitted`, jobs, notices, `append_timing`). U1, U3 and U4 already call them. U5 implements them; it should not rename or remove any.
- **Routes are fixed** in `component-methods.md` section 15: `GET /`, `POST /trackers`, `POST /api/trackers/{tracker_id}/papers` (202 with `JobStatus`), `GET /api/trackers/{tracker_id}/status`, `GET /papers/{paper_id}/pdf`, `GET /trackers/{tracker_id}/export`, `POST /notices/{notice_id}/dismiss`.
- **Start-up order is fixed**: settings, schema check, `cleanup_uncommitted`, `write_tracker_md`, `JobRunner.start`.
- **U4 commit-failure design (U5 owner must review).** The Processor never calls `cleanup_uncommitted` mid-run. `TrackerStore.commit` must remove anything it wrote (PDF file, Chroma entries, SQLite rows) before it re-raises, and the contract tests gain a case where `commit` fails after the PDF is written.
- **The contract tests expect ID reuse.** `test_failed_save_keeps_snapshot` expects the paper saved after a failed commit to get ID 2, not 3. So a failed commit must not use up a paper ID.
- **U1's `PassageIndex`** stores entries by positive paper ID, refuses to overwrite an existing paper ID, and has `delete_paper` (repeatable) but no method that lists the paper IDs it holds. Start-up cleanup therefore cannot find orphaned Chroma entries unless SQLite remembers which IDs were staged.
- **U1 `PdfRejected`** carries a message and a status (400, 404, 409, 413 or 422). `check_upload` already checks tracker existence, size, `%PDF-` header, the 10-paper limit, duplicates and extraction.
- **`ThreadedJobRunner`** keeps one in-memory `JobStatus` (not per tracker). `submit` raises `Busy` and calls `store.start_job`. After `done` the status holds `paper_id`; after `failed` it holds the fixed `error`; both clear on the next `submit`. It always calls `finish_job`, except for a paper still queued when `stop()` runs (U4 review follow-up 5): start-up cleanup then turns that open record into a notice.
- **U4 export helpers.** `render_markdown(view, passages)` needs the cited passages, which the caller fetches with `cited_passages(view)` and `get_passage`. `format_record(record)` gives one JSON line for `append_timing`. The upload route records the `extracting` step itself.
- **U2 fixed texts** (`quote_warning`, `card_note`): "Not verified: not found on PDF page N of [display name]", "Not verified: quote too short to locate reliably", "No quotes could be verified", "Not stated in the paper", "unavailable". The page must use these, not its own wording.
- **Ollama errors.** When Ollama is not running, the Model Client raises `ModelError("Local model request failed (ConnectError). Check Ollama, ...")`, and U4 shows the step's fixed message, for example "The paper's text could not be prepared for search. Upload it again to retry." US-01 asks for an error that names the missing piece, such as "Cannot reach Ollama at localhost:11434. Start Ollama and try again". Nothing does this yet.
- **Missing dependency.** FastAPI needs `python-multipart` to read form fields and file uploads. It is not in `pyproject.toml`. U5 owns the setup files, so adding it is a U5 change that everyone reviews.
- **`FakeTrackerStore`** raises `NotImplementedFeature` for `tracker_view`, `pdf_path`, `write_tracker_md`, `cleanup_uncommitted`, jobs, notices and `append_timing`. U4 worked around this with `RecordingStore` in its own tests. U5 maintains the fake and the contract tests after the U0 freeze.
- **`tracker.md` holds paper and model text as plain Markdown** (U4 review follow-up 10). It is only downloaded, never shown as HTML, unless U5 decides otherwise.
- **Demo timing** (U3 follow-up 3): one upload takes about 6 to 11 minutes with thinking off; the demo is 5 to 7 minutes. The page must stay useful during a long wait.
- **Windows Chroma flake** (U1 follow-up): `test_preflight_is_read_only` once failed on Windows right after `add_paper`. U5's `commit` calls `add_paper` on every upload, so Build and Test must watch for it.

## Proposed defaults (accepted unless a question below changes them)

| Decision | Proposed choice | Reason |
|---|---|---|
| SQL | Standard-library `sqlite3`, every value through `?` placeholders, no string-built SQL with user or model text | NFR-1.5, C-5 |
| Connections | One connection per thread (`threading.local`), foreign keys on, WAL journal mode so the page can read while the worker writes | `unit-of-work.md`; U4 runs the Processor on a worker thread |
| Paths | Everything under `settings.data_dir`: `tracker.sqlite3`, `chroma/`, `pdfs/{sha256}.pdf`, `tracker.md`, `timing.jsonl`. The folder is created at start-up if missing | FR-14.2, FR-2.4 |
| PDF file names | Only the SHA-256 hash is used on disk. The original filename is stored as text for display only | FR-2.4 |
| PDF route | Looks up the paper ID in SQLite (committed papers only) and serves that file inline as `application/pdf`. Unknown IDs, uncommitted papers and non-integer IDs give 404 and no file. No route takes a path | FR-12.4, US-17 |
| Autoescape | Jinja2 autoescape stays on. No template uses `|safe` on paper or model text | NFR-1.4, C-4 |
| Bind address | The README command adds `--host 127.0.0.1` (Uvicorn's default is already loopback, but stating it makes it explicit) | NFR-1.1 |
| Store reads | Every read except `get_tracker`, `list_notices` and job methods returns committed papers only. `relevant_paper_ids`, `similar_cards` and `search_passages` also drop papers without a primary section | Contract tests, U3 rules |
| `tracker_view` | Built from committed rows with U4's `compute_coverage`. Sections in ID order, papers in paper-ID (upload) order, not-relevant papers in their own list | FR-12.1, FR-9.5 |
| `write_tracker_md` | Renders with `render_markdown`, writes to a temporary file in the data folder, then replaces `tracker.md` in one step, so a failed write never leaves half a file | FR-13.1 |
| Notice dismissal | Deletes the job record completely | FR-11.6 |
| Settings | No new settings unless a question below adds one | FR-15.1 |
| Logging | Causes of errors go to `logging`; the page shows only fixed plain messages | C-6 |

---

## Question 1: U5 owner and reviewer
Who owns and who reviews U5? `unit-of-work.md` says the U5 owner should take no second unit, but there are four people and five units. Amber Wang owns U2 and U3, Nicole Lin owns U0 and U1, Claire Cheng (cqc6) owns U4. The U5 owner also reviews U4's commit-failure design (Question 4).

A) Name the owner and the reviewer after [Answer]: (for example "Owner: X, reviewer: Y").

B) Nicole Lin owns U5; Claire Cheng (cqc6) reviews it.

C) Amber Wang owns U5; Nicole Lin reviews it.

D) Other (please describe after [Answer]: tag below)

[Answer]: D. Monisha Bommu owns U5 (decided 2026-12-16; this replaces the earlier answer naming Amber Wang, who already owns U2 and U3). Reviewer Tianran Song (ts667).

## Question 2: How paper data is laid out in SQLite
A saved paper has a card (metadata, methods, limitations, findings with passage references, quotes with statuses), a classification (kind, section, target, relationship, related sections, reason, citations) and page text. How should these be stored?

A) Hybrid: a `papers` row holds the columns other code filters or counts on (`paper_id`, `tracker_id`, `sha256`, `original_filename`, `display_name`, `kind`, `primary_section_id`, `year`, `state`), plus `card_json` and `classification_json` written with Pydantic's `model_dump_json` and read back with `model_validate_json`. Page text goes in a `pages` table (one row per page). Sections, tracker, jobs each get a table. Simple, and a round-trip property test (PBT-02) checks that saved records come back unchanged.

B) Fully normalized: separate tables for findings, passage references, quotes, citations and related sections. More joins and more code, but every field is queryable in SQL.

C) Other (please describe after [Answer]: tag below)

[Answer]: A, without the `state` column. Cards are written once and read back whole, so normalizing findings and quotes into separate tables would add joins and code without supporting any query we need. Half-saved papers live in `staged_papers` (Question 3), so every row in `papers` is a committed paper.


## Question 3: Paper IDs and leftover Chroma entries after a failed or interrupted commit

*Restored 2026-12-16. The original Question 3 was overwritten by a copy of Question 2 when the answers were saved, and its text was never committed, so this question was rewritten from the facts above ("The contract tests expect ID reuse" and "U1's `PassageIndex` ... has no method that lists the paper IDs it holds"). The answer under the copy of Question 2 is kept in the audit log.*

`commit` writes the PDF and the Chroma entries before the SQLite transaction. If the app crashes in between, start-up cleanup must find those leftovers, but Chroma cannot list which paper IDs it holds. The contract tests also expect a failed commit not to use up a paper ID (the next paper gets ID 2, not 3). How should `commit` pick the paper ID and remember what it has written?

A) A `staged_papers` table. Before writing anything, `commit` saves a row (paper ID, SHA-256) in its own short transaction. The paper ID is one more than the highest ID in `papers` or `staged_papers`, never SQLite `AUTOINCREMENT`. Then it writes the PDF and the Chroma entries, then one transaction adds the paper rows and deletes the staged row. On failure, `commit` deletes the PDF, calls `delete_paper` for that ID and deletes the staged row, so the ID is reused. Start-up cleanup does the same for every leftover staged row, then deletes any PDF file whose hash has no committed paper. No change to U1

B) No staging table. Add a `list_paper_ids()` method to U1's `PassageIndex` (a U1 contract change that Nicole Lin must approve). Start-up cleanup deletes every Chroma paper ID and every PDF file that has no committed paper. The paper ID is one more than the highest committed ID

C) Other (please describe after [Answer]: tag below)

[Answer]: A. A staging table records what a commit has started, so a failed or interrupted save can always be cleaned up without changing U1, and papers only ever holds complete papers. Since staged rows live in their own table, Question 2 drops the state column and Question 5 step 1 cleans up staged_papers rows.

## Question 4: Review of U4's commit-failure design
U4's design (approved 2026-12-16) says: `commit` removes its own partial writes before re-raising; the Processor does not call `cleanup_uncommitted` mid-run, because that would turn the current open job into an interruption notice. The shared contract tests gain a case where `commit` fails after the PDF is written and the store then holds no trace of the paper. As U5 owner, do you accept it?

A) Accept as written. U5 adds the contract case and a real-store test that fails after the PDF write, after the Chroma write, and inside the SQLite transaction.

B) Accept with changes (describe after [Answer]:).

C) Other (please describe after [Answer]: tag below)

[Answer]: A. If saving fails partway through, the paper should not leave leftovers.

## Question 5: Start-up cleanup order
`cleanup_uncommitted` runs once at start-up before anything else uses the store.

A) In this order: (1) for each staged `papers` row, `delete_paper` in Chroma, delete its PDF file, delete the row; (2) delete any file in `pdfs/` whose hash has no committed paper; (3) delete any leftover temporary `tracker.md` file; (4) turn every open job record into a notice (`state = 'interrupted'`) and return the notices. Each step is repeatable, so a crash during cleanup is fixed by the next start-up.

B) Same, but leave stray PDF files that have no row at all (step 2 skipped), since only `commit` writes PDFs.

C) Other (please describe after [Answer]: tag below)

[Answer]: A, with step 1 cleaning up each `staged_papers` row (Question 3) and step 3 removing any leftover `tracker.md.*.tmp` files (Question 17). If the app crashes after writing a PDF but before saving it to the database, the file would otherwise stay on disk forever, so removing it at start-up keeps the data folder clean.

## Question 6: Job records and notices
FR-11.6: an interrupted paper shows "[original filename] was still processing when the app closed, so it was not saved. Upload it again to retry." until dismissed; then nothing about it remains.

A) One `jobs` table: `job_id`, `tracker_id`, `sha256`, `original_filename`, `state` (`open` or `interrupted`), `started_at`. `start_job` inserts `open`. `finish_job` deletes the row (success or failure). Start-up cleanup changes `open` to `interrupted`. `list_notices` returns `interrupted` rows; the notice ID is the job ID. `dismiss_notice` deletes the row.

B) Two tables (`jobs` and `notices`); cleanup copies the filename into `notices` and deletes the job.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. The app only needs to remember which uploads are in progress and show a message if one was interrupted. One table with a state column does both so we do not need a second table. 

## Question 7: Schema version and an older data folder
`component-methods.md` defines `SchemaMismatch`: "Data folder uses an older format; delete data/ to start over."

A) Store the version in SQLite's `PRAGMA user_version` (version 1). A new, empty database is created at version 1. Any other version stops the app at start-up with the `SchemaMismatch` message in the terminal (like an invalid setting). No migrations in the MVP.

B) Same check, but instead of stopping, the app starts and shows the message on every page, with no upload allowed.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. The user is already expected to start the app through the terminal. Therefore it makes sense to show the error message in the terminal. B would start the web app just to show the same message there, which needs extra code with little difference. 

## Question 8: "Ollama is not running" error (US-01)
US-01 wants the page to name the missing piece, for example "Cannot reach Ollama at localhost:11434. Start Ollama and try again." Today the failure appears only after the upload starts, as U4's generic step message.

A) Check at upload time, in the request: after `check_upload` passes, call Ollama's local model list once (short timeout). If Ollama does not answer, reject with 503 "Cannot reach Ollama at localhost:11434. Start Ollama and try again." If the chat model or `nomic-embed-text` is missing, reject with 503 naming it and the command to fix it (`ollama create ...` or `ollama pull nomic-embed-text`). Nothing is saved. Adds one small request per upload.

B) Check only at start-up and print a warning in the terminal; uploads still fail with U4's step messages.

C) Change U4's mapping instead: when the step's error is a connection error, show the Ollama message rather than the step message (a U4 change, reviewed by Claire).

D) Other (please describe after [Answer]: tag below)

[Answer]: A, with the address in the message taken from `RESEARCH_TRACKER_OLLAMA_BASE_URL` (without `/v1`) and the model names taken from settings, not hardcoded. If Ollama isn't running or a model is missing, the user finds out right away instead of getting a vague failure after processing has already started.

## Question 9: Upload route checks and their order
The upload route must reject busy uploads (FR-2.5) and run `check_upload` (FR-2.2, FR-2.3).

A) Order: tracker exists (404) → runner busy (409 "Wait until the current paper finishes.") → read the body with a 25 MiB + 1 byte cap (413) → `check_upload` (its own status and message) → Ollama check (if Question 8 A) → record the `extracting` timing → `submit` (which can still raise `Busy`, mapped to 409). The busy check comes first so a second upload never spends time extracting.

B) Run `check_upload` first and check busy last, so the user learns about a bad file even while another paper is processing.

C) Other (please describe after [Answer]: tag below)

[Answer]: A, with the 25 MiB cap applied while reading the uploaded file, the route as a plain def so extraction doesn't block status polling, and the Ollama check after check_upload. Checking busy first avoids extracting a PDF that will be refused anyway, and the upload control is disabled while processing, so B's early file feedback would rarely be seen.

## Question 10: Original filename shown on the page
The filename comes from the browser and is shown on the page, in notices and in `tracker.md`.

A) Keep only the last path part (browsers may send `C:\fakepath\x.pdf`), trim whitespace, cut to 200 characters, and fall back to "upload.pdf" if nothing is left. It is always escaped on output and never used as a path.

B) Store it exactly as sent (still escaped on output, never used as a path).

C) Other (please describe after [Answer]: tag below)

[Answer]: A, also replacing control characters such as line breaks with a space, since the name is also written to tracker.md, notices and logs. Cleaning it once in the route before check_upload means every later copy is already safe; escaping alone wouldn't stop a long or multi-line name from breaking tracker.md.


## Question 11: Page structure
How should the tracker page be organized?

A) One page, top to bottom: header (question, paper count "N of 10", Export link) → notices → upload box and progress area → overview → coverage (totals, redundant count, year range, unknown years) → one block per section (name, summary, paper count, then its paper cards) → "Not relevant or relevance unclear" group → a short note that "PDF p." means the PDF's own page number, which may differ from the printed one. Each paper card is a `<details>` block, closed by default except the most recently added paper.

B) Same order, but every card is fully open (no collapsing).

C) Two pages: the tracker page with sections and short paper lines, and a separate page per paper with its full card and label evidence.

D) Other (please describe after [Answer]: tag below)

[Answer]: A. One page keeps the tracker structure visible while the cards' `<details>` keep evidence one click away. C would need routes that aren't in the fixed route list, and B makes 10 papers too long to scan in a demo. Sections and cards get anchor IDs for related-section, redundant and scroll links; the newest card is the highest paper ID; an empty tracker shows a single "Upload a PDF to start." line.

## Question 12: What a paper card shows
A) Display name, authors, year (or "unavailable"), label badge (New angle / Adds to (agrees, contradicts, extends or unclear) / Redundant with [paper] / Not relevant), the one-sentence reason, "Related sections" links, methods, limitations, findings each with its citation tags, the 1 or 2 quotes each with its status (verified, or the U2 warning text) and its PDF link, and the card-level note when no quote is verified. Unverified quotes and the note use a distinct style (border and a text label, not colour alone).

B) Same, but hide methods and limitations behind their own "More" toggle.

C) Other (please describe after [Answer]: tag below)

[Answer]: A, also showing the no-findings reason when a card has no findings, "unavailable" for any missing title, authors or year, and U4's label_text wording so the page matches tracker.md. B would put a second click inside an already collapsed card to hide two short fields.

## Question 13: Citation tags and expanded passages (US-16, US-18)
A) Each citation is `<details><summary>(Smith 2021, PDF p. 4)</summary> passage text + "Open PDF at page 4" link </details>`. No script needed. The tag uses the first author's surname and year when both exist, else the display name. The surname is the last word of the first author string. Label evidence is grouped by paper (new paper first, then the earlier paper) under the reason. Passage text comes from `get_passage`; if a passage cannot be found, the tag shows "passage unavailable" instead of failing the page.

B) Same, but expand with a small script into a side panel instead of in place.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. The surname comes from the part before the first comma, else the last word ignoring suffixes like Jr., with "et al." removed, falling back to the display name. Long display names are shortened in the tag only. Label evidence groups this paper first, then each other paper in ID order. Passages are fetched once with U4's cited_passages, and missing ones use U4's "Passage text unavailable." commit must pass the final display name to add_paper so expanded passages show the right name. B would add a script for the same result.


## Question 14: Not-relevant papers
FR-8.4 lists not-relevant papers in their own group "with their reason".

A) Show the same card as other papers (with its quotes and findings), inside the "Not relevant or relevance unclear" group.

B) Show only the display name, the reason and its citations; no full card.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. "Not relevant" is the label a student is most likely to question, and the paper still uses one of the 10 slots, so its full card and label evidence should be one click away. The card already exists and the export already shows it, so A also keeps the page and tracker.md consistent.


## Question 15: Polling and progress display
`JobStatus` has `state`, `step`, `detail` (for example "card batch 2 of 4"), `original_filename`, `error` and `paper_id`. One upload can take 6 to 11 minutes.

A) `poll.js` polls the status route every 2 seconds while `state` is `processing`. It shows the filename, the current step in plain words (Indexing text, Writing card, Comparing with your tracker, Updating tracker, Saving), the detail line, and time elapsed since upload. The upload control is disabled while processing. On `done` it reloads the page once (so the new card appears) and scrolls to it; on `failed` it shows the error and enables the upload control. When the page loads and a paper is already processing (for example after a refresh), polling starts at once.

B) Same, but poll every 5 seconds.

C) Same, but on `done` show a "Paper added: reload to see it" message instead of reloading automatically.

D) Other (please describe after [Answer]: tag below)

[Answer]: A, polling every 2 seconds, which is cheap because the status is in memory. The page reloads only when it saw processing change to done, never just because the status already says done when the page loads, and a failure is shown on page load since nothing else records it. Elapsed time is counted on the page, next to a fixed "usually 6 to 11 minutes" line, rather than changing JobStatus. Steps use a fixed label map, and a lost connection gets its own message.

## Question 16: Upload form without the script
A) The upload is sent by `poll.js` with `fetch` (so the 202 JSON and error messages can be shown in place). Without JavaScript the form still posts, and the route answers with plain JSON; the README notes that JavaScript is needed for progress. Error messages from the route are shown in the progress area.

B) Make the route also accept a normal form post and redirect (303) to `/` with the message, so it works with no JavaScript at all.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. Upload uses fetch so the 202 and errors show in place, with "Checking PDF…" while the request runs, and the no-JavaScript case is just a README note since progress needs JavaScript anyway. B would need content guessing on a fixed API route and messages in the URL. The upload route requires an X-Requested-With header, and the other POST routes check Origin and Host, so other websites can't post to the local app.


## Question 17: Export route (FR-13.4)
A) `GET /trackers/{id}/export` calls `write_tracker_md` (no model call, from saved data) and then sends the file as an attachment named `tracker.md`. That way the download is current even if an earlier write failed. If writing fails, it sends the last saved file if one exists, otherwise 503 "The summary could not be exported. Try again."

B) Send the existing `tracker.md` as it is; 404 if it does not exist.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. Regenerating from saved data on every export keeps the download current even if the write after a commit failed (FR-13.1, FR-13.4), and it needs no model call. The route reads the new file into memory and sends it, rather than streaming the file, so the worker can still replace tracker.md on Windows. Each write uses its own temp file name, and start-up cleanup removes any leftovers.

## Question 18: Error status codes and messages
A) Use `component-methods.md` section 15 as is, with `PdfRejected.status` and `.message` passed straight through, `Busy` → 409 with its message, unknown tracker → 404 "This tracker does not exist.", empty question → 400 "Enter a research question.", tracker already exists → 409 "A tracker already exists.", unknown paper or notice → 404 "Not found.", and any unexpected error → 500 "Something went wrong. Check the terminal for details." with the cause logged. API routes answer JSON `{"error": message}`; page routes answer a short HTML page with the message and a link back.

B) Other (please describe after [Answer]: tag below)

[Answer]: A, plus: FastAPI's own errors are mapped too (a bad path ID gives 404 "Not found.", a missing form field gives 400, and the body is always `{"error": ...}`); paths under `/api/` answer JSON and everything else a short HTML page; the 503s from the Ollama check (Question 8) and the export (Question 17) are included; a stored PDF row whose file is missing gives 404 and a logged warning; the app runs with `debug=False`; the question is trimmed, cleaned like filenames and capped at 500 characters (400 "Keep the question under 500 characters."); and dismissing an already-dismissed notice redirects (303) instead of 404, a small change from section 15. Cross-site protection: a `Host` check on every request, an `X-Requested-With` header on upload (403), and `Sec-Fetch-Site`/`Origin` checks on the other POST routes (403), so other websites can't act on the local app.

## Question 19: The fake store and the contract tests
`FakeTrackerStore` raises `NotImplementedFeature` for `tracker_view`, `pdf_path`, `write_tracker_md`, `cleanup_uncommitted`, jobs, notices and `append_timing`. U5 adds contract cases for these and for the commit-failure rule.

A) Extend `FakeTrackerStore` to support jobs, notices, `cleanup_uncommitted` (open jobs become notices), `tracker_view` and `append_timing` in memory, so the same contract cases run against both stores. `pdf_path` and `write_tracker_md` stay real-store only (marked as such in the tests). Web route tests use the real store in a temporary folder with the fake model, so no Ollama is needed.

B) Leave the fake as it is. Put the new cases in a real-store-only test file.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. Contract cases run against both the fake and the real store (real Chroma in a temp folder), with real-only cases marked. Commit's placement and NEW-resolution rules and tracker_view's assembly move into shared pure functions so the two stores can't drift. RecordingStore stays as is. Web route tests use the real store, the fake model and a swappable Ollama check passed to create_app.

## Question 20: Property-based tests (PBT-02, PBT-03 are blocking)
A) (1) Round-trip: any valid `PaperRecord` (generated with Hypothesis strategies built from the U0 and U4 strategies) written to SQLite and read back is equal (PBT-02). (2) Invariant: for any sequence of commits where some fail at a random point, committed reads show exactly the successful papers, paper IDs are 1..N with no gaps, and no PDF file or Chroma entry exists for a failed paper (PBT-03, using a fake `PassageIndex` so the test is fast). (3) Invariant: the citation tag function always ends in "PDF p. N" with the right N and never contains raw `<` from its input once rendered. Seeds are fixed by `--hypothesis-seed=5940` as in the other units (PBT-08).

B) Only (1); test the rest with ordinary example tests.

C) Other (please describe after [Answer]: tag below)

[Answer]: A, extended: (1) round-trip at the row level through an in-memory SQLite, plus real-store commit followed by `get_paper` compared with the fake store's commit; (2) a state-machine test with commit failures at each step, crashes and restarts, checking that only successful papers are committed and no leftovers survive restart. Gap-free IDs are checked only when there is no crash, since a crash leaves a staged ID that restart removes; in general IDs only increase. (3) Citation tags always end in "PDF p. N", and an HTML round trip shows rendered text equals the input. Also: cleaning functions are idempotent, and `build_tracker_view` places every committed paper exactly once. Lone surrogate characters are rejected in U0 model validation (a U0 change for the whole team to review). Store tests use `deadline=None` to avoid Windows timing failures; seed 5940; strategies extend U0 and U4's.

## Question 21: Shutdown and a paper still processing
`ThreadedJobRunner.stop(timeout)` sets the stop flag; the Processor checks it before each step, never during a model call. A model call can take minutes.

A) On shutdown, `create_app` calls `stop(timeout=5)`. If the worker is still inside a model call, the app exits anyway (the thread is a daemon). Nothing was committed, so the next start-up turns the open job into the interruption notice. This matches U4 review follow-up 5, which is accepted as is.

B) Wait for the current step to finish (up to `timeout_seconds`, 180 seconds) before exiting.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. Ctrl+C should exit within seconds; nothing is saved before commit, and the staging table covers a kill during commit. But the runner currently calls finish_job when the Processor stops at a step boundary, which deletes the job record, so a clean shutdown loses FR-11.6's notice. U4 change for Claire to review: skip finish_job when the stop flag is set, so start-up turns the job into the notice, the same as queued papers. stop is called in the FastAPI lifespan handler.

## Question 22: README and setup changes U5 owns
A) U5 updates the README: setup steps exactly as FR-15.4 (with `--host 127.0.0.1`), the English, text-based, 10 papers and 20 pages limits (A-1), how to make a fallback model, the note that `.env`'s context length must match the Modelfile, the "Current implementation" section (out of date per Claire's U2 review), and how to open evaluation results by setting the data folder to `eval-data/`. U5 also adds `python-multipart` to `pyproject.toml` and `uv.lock` (reviewed by everyone, per the U0 handover).

B) Same, but the README changes wait until Build and Test.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. python-multipart is needed for the routes to run at all, and the README's status, run and evaluation sections are wrong once U5 lands, so both change in U5 Code Generation; only measured timings wait for Build and Test. The README is reorganized as one user flow (install, models, run, use, limits, reset, tests, evaluation), with the Ollama address taken from .env. CI also runs on Windows, since U5's real-store tests are where the Chroma flake appeared. No other new dependencies.

---

## Follow-up Questions (2026-12-16)

All 22 answers are complete and consistent with each other. Three points need a decision before the design documents are written.

## Follow-up 1: When the Job Runner should skip `finish_job` (Question 21)

The Question 21 answer says to skip `finish_job` "when the stop flag is set." In `jobs.py`, the flag can be set *after* the Processor has already committed the paper (for example, Ctrl+C during the `tracker.md` write). Skipping `finish_job` then would leave the job open, and the next start-up would show "was not saved" for a paper that *was* saved.

What exact rule should the U4 change use?

A) Skip `finish_job` only when the Processor stopped before saving: it raised `ProcessingFailed` with the `STOPPED` message. A committed paper, or any other failure, always calls `finish_job`

B) Skip `finish_job` whenever the stop flag is set, and have start-up cleanup delete (not turn into a notice) any open job whose SHA-256 matches a committed paper

X) Other (please describe after [Answer]: tag below)

[Answer]: A. Skip finish_job only when the Processor raised ProcessingFailed with the STOPPED message (compared against the processor.STOPPED constant), so a paper that was committed, or failed for another reason, always closes its job.

## Follow-up 2: Which `Host` values the app accepts (Question 18)

Question 18 adds a `Host` check on every request, which protects against DNS rebinding. The rule needs to know which hosts and ports count as the app itself.

A) Accept `127.0.0.1` and `localhost` with any port (or no port). Anything else gets 403. This works whatever port Uvicorn uses, and needs no new setting

B) Accept only `127.0.0.1:{port}` and `localhost:{port}`, with the port from a new setting (default 8000)

X) Other (please describe after [Answer]: tag below)

[Answer]: A. Only the host name matters against DNS rebinding, and Starlette's TrustedHostMiddleware with ["127.0.0.1", "localhost"] already ignores the port. Route tests set the test client's base URL to http://127.0.0.1.

## Follow-up 3: Extras beyond the MVP requirements, given the deadline

Several answers add work that no requirement or story asks for. Each one is reasonable, but today (2026-12-16) is the MVP date in the vision document, and Build and Test plus the evaluation run still follow U5. The extras are:

- (a) cross-site protection: the `Host`, `X-Requested-With`, `Origin` and `Sec-Fetch-Site` checks (Q16, Q18)
- (b) the state-machine property test with crashes and restarts (Q20). PBT Partial requires only round trips and invariants, which (1), (3) and the simpler commit invariant already cover
- (c) Windows in CI (Q22)
- (d) the U0 change rejecting lone surrogate characters (Q20), which needs a whole-team review
- (e) reorganizing the whole README (Q22), beyond fixing the out-of-date sections

Which should be in U5's design?

A) All of them, as answered

B) Keep (a) and (c), since both are small and protect the demo laptop. Defer (b), (d) and (e) to after the MVP, and record them as follow-ups. U5 still fixes the README's wrong sections and adds the required tests

C) Defer all five, and record them as follow-ups

X) Other (please describe after [Answer]: tag below)

[Answer]: B, with Windows CI non-blocking at first. PBT-03 is still covered by a plain commit-sequence invariant test (no crash or restart); test strategies exclude lone surrogates until the U0 check lands, recorded as a known limitation.
