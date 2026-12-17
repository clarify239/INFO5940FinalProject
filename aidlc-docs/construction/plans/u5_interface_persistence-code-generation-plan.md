# U5 Interface and Persistence code-generation plan

## Status and scope

Written 2026-12-16. **Approved 2026-12-16 by the owner, Monisha Bommu, including the three decisions below and the Ollama check moved into the Model Client.** The U5 functional design was approved on 2026-12-16 by the owner, Monisha Bommu (mrb359). The reviewer, Tianran Song (ts667), reviews the design and the generated code. Once approved, this plan is the single source of truth for U5 Code Generation.

Implement the real `TrackerStore` (SQLite, files, staged commit, start-up cleanup), the shared storage rules, the extended fake store, the web routes, templates, stylesheet and polling script, the `create_app` start-up and shutdown, and the small changes outside U5 that the design lists.

The four U5 design documents in `aidlc-docs/construction/u5_interface_persistence/functional-design/` are the source of truth for behavior.

## Unit context

| Item | Detail |
|---|---|
| Primary stories | US-01, US-02, US-03, US-16, US-17, US-18, US-23 |
| Supported stories | US-04 to US-10, US-12 to US-15, US-19 to US-22 (routes, pages, storage those stories need) |
| Depends on | U0 records, Settings, errors, `TrackerStore` and `PassageIndex` protocols, the Model Client (gains `check_ready()`). U1 `PassageIndex` (real, at `data_dir/chroma`) and `check_upload`. U2 fixed texts (`NOT_FOUND_WARNING`, `TOO_SHORT_WARNING`, `NO_VERIFIED_NOTE`, `NOT_STATED`). U4 `compute_coverage`, `render_markdown`, `cited_passages`, `label_text`, `NO_PASSAGE`, `SCOPE_NOTE`, `format_record`, `Processor`, `ThreadedJobRunner`, `STOPPED` |
| Provides | `research_tracker.storage.store.TrackerStore` (already imported by U4's `evaluate.open_store`), `create_app`, the HTTP routes and pages |
| Database entities | `trackers`, `sections`, `papers`, `pages`, `staged_papers`, `jobs` (domain-entities.md §2) |
| Not in U5 | Model calls, card writing, comparison, summaries, coverage arithmetic, Markdown layout, evaluation logic |

## Decisions made in this plan (confirm at approval)

1. **Commit failure injection for the shared contract tests.** `test_failed_save_keeps_snapshot` sets `store.fail_before_commit = True` today. The real store will not carry a test flag. Instead, the contract fixture gives each store a `break_next_commit(store)` helper. For the fake it sets the existing flag. For the real store it swaps the final-transaction function for one that raises. The contract tests call the helper, never the flag directly.
2. **`poll.js` has no automated JavaScript tests.** The project has no JavaScript test tools, and adding them is out of scope. Route tests check the status JSON and the page's starting state. Step 12 lists a short manual browser check, which Build and Test repeats on each laptop.
3. **The Foundation placeholder page is removed.** `foundation.html` and the two tests in `tests/u0_foundation/test_scaffold.py` that expect it are replaced by the real pages and their tests. The checks those tests make (no model calls on page load, `/docs` and `/openapi.json` disabled, autoescaping, no files created before a tracker exists) move into the new web tests.

## Exact files

### Create application files

- research_tracker/storage/rules.py (`place`, `check_targets`, `resolve_refs`, `display_name`, `build_tracker_view`, `clean_filename`, `clean_question`, `citation_tag`)
- research_tracker/storage/schema.sql
- research_tracker/storage/db.py (per-thread connections, pragmas, schema version check, `SchemaMismatch`, row helpers)
- research_tracker/storage/files.py (PDF write and delete, `tracker.md` atomic write, temporary-file and orphan-PDF cleanup, timing append)
- research_tracker/storage/store.py (`TrackerStore`)
- research_tracker/web/security.py (host list, `X-Requested-With` and same-origin checks)
- research_tracker/web/errors.py (status and message mapping, JSON and HTML error responses)
- research_tracker/web/routes.py (the seven routes)
- research_tracker/web/views.py (page context: passages dictionary, citation tags, step labels, evidence grouping)
- research_tracker/web/templates/base.html, create_tracker.html, tracker.html, _card.html, _citation.html, error.html
- research_tracker/web/static/style.css, poll.js

### Modify application files

- research_tracker/main.py (`create_app(settings=None, client=None, ollama_check=None)`, lifespan start-up and shutdown order, middleware, static files, `debug=False`)
- research_tracker/jobs.py (U4 change: skip `finish_job` only on `ProcessingFailed` whose message is `processor.STOPPED`; Claire Cheng reviews)
- research_tracker/errors.py (`SchemaMismatch`, which does not exist yet; `OllamaUnavailable` for the readiness check)
- research_tracker/model_client/base.py, ollama.py, fake.py (`check_ready()`; Amber Wang reviews, U2 maintains the Model Client)
- pyproject.toml, uv.lock (add `python-multipart`; move `httpx` from dev to runtime dependencies; everyone reviews)

### Delete application files

- research_tracker/web/templates/foundation.html (decision 3)

### Create test files

- tests/u5_interface_persistence/__init__.py
- tests/u5_interface_persistence/support.py (temporary data folder, real store builder, fake and failing `PassageIndex`, sample drafts, `TestClient` builder with the fake model and a replaced Ollama check)
- tests/u5_interface_persistence/strategies.py (Hypothesis generators built from the U0 and U4 strategies, lone surrogates excluded)
- tests/u5_interface_persistence/test_rules.py and test_rules_properties.py
- tests/u5_interface_persistence/test_db.py and test_db_properties.py (schema, version check, row round trip)
- tests/u5_interface_persistence/test_files.py
- tests/u5_interface_persistence/test_store.py (reads, jobs, notices, `tracker_view`, `pdf_path`, `write_tracker_md`, `append_timing`)
- tests/u5_interface_persistence/test_commit.py (staged commit, failure at each point, failed undo, cleanup)
- tests/u5_interface_persistence/test_commit_properties.py (commit sequence with injected failures)
- tests/u5_interface_persistence/test_check_ready.py (the real client's `check_ready()` with a stub `http_client` transport, and the fake's)
- tests/u5_interface_persistence/test_routes.py (every route, the error table, request checks)
- tests/u5_interface_persistence/test_pages.py (page content, escaping, cards, citations, notices, empty tracker)
- tests/u5_interface_persistence/test_app_lifecycle.py (start-up order, schema mismatch, cleanup and notices after restart, shutdown)
- tests/u5_interface_persistence/test_end_to_end.py (upload with the fake model through the real store and runner, reopen, add another paper)

### Modify existing test files

- tests/conftest.py (`store_factory` parametrized over the fake and the real store; `break_next_commit` helper)
- tests/contracts/test_tracker_store_contract.py (use `break_next_commit`; add jobs, notices, cleanup, `tracker_view` and commit-failure cases; mark real-only cases)
- tests/fakes/fake_store.py (call `storage/rules.py`; support jobs, notices, `cleanup_uncommitted`, `tracker_view` and `append_timing` in memory)
- tests/u0_foundation/test_models.py (`test_fake_reports_unsupported_work`: only `pdf_path` and `write_tracker_md` still raise)
- tests/u0_foundation/test_scaffold.py (decision 3)
- tests/u4_summaries_integration/test_jobs.py (new test: a `STOPPED` failure leaves the job open; other failures still finish it)

### Modify setup and documentation

- .github/workflows/tests.yml (add a Windows job, `continue-on-error: true`)
- README.md (business-rules.md §11; not the full reorganization)
- aidlc-docs/inception/application-design/component-methods.md (§12 constructor, §15 `create_app` parameter and the dismiss redirect)
- aidlc-docs/construction/plans/u5_interface_persistence-code-generation-plan.md, aidlc-docs/aidlc-state.md, aidlc-docs/audit.md

### Create implementation summaries

- aidlc-docs/construction/u5_interface_persistence/code/implementation-summary.md
- aidlc-docs/construction/u5_interface_persistence/code/verification-summary.md

No application code goes inside `aidlc-docs/`. No papers, generated databases, `data/` or `eval-data/` content enter the repository. Amend this plan before creating any other file or changing a design decision.

## Step 1: Dependency and baseline

- [x] Run `uv run pytest --hypothesis-seed=5940` before any change and record the baseline count.
- [x] Add `python-multipart` to `pyproject.toml` and move `httpx` from the dev group to the runtime dependencies (`model_client/ollama.py` imports it directly). Run `uv lock`, then `uv sync --locked`.
- [x] Add `SchemaMismatch` and `OllamaUnavailable` to `errors.py`.
  - Result: uv 0.13.16 installed with Homebrew on Monisha Bommu's laptop (it had no uv and only Python 3.9). `uv sync --locked` created `.venv` with Python 3.12.16 from the committed lock. Baseline before any change: 524 passed, 18 deselected (matches the state file). `uv lock` added only `python-multipart` 0.0.34 and moved `httpx` (0.29.0, unchanged) to the runtime dependencies; no other package changed. `SchemaMismatch` (default message from `component-methods.md`) and `OllamaUnavailable` (carries `message`) added, both `RuntimeError`. After the changes: 524 passed, 18 deselected. `uvx ruff format --check` clean on `errors.py`.

## Step 2: Shared storage rules and the extended fake store (Q19)

- [x] `storage/rules.py`: move `place`, `check_targets` and the `NEW` resolution out of the fake store unchanged in behavior. Add `display_name`, `build_tracker_view` (uses `compute_coverage`), `clean_filename`, `clean_question` and `citation_tag` (domain-entities.md §4, business-rules.md §3, frontend-components.md §5).
- [x] `tests/fakes/fake_store.py`: call the shared rules. Add in-memory jobs, notices, `cleanup_uncommitted` (open jobs become notices), `tracker_view` and `append_timing`. `pdf_path` and `write_tracker_md` still raise `NotImplementedFeature`.
- [x] Update `test_fake_reports_unsupported_work`.
- [x] `test_rules.py`: each placement case and its rejection, filename and question cleaning examples (Windows path, control characters, 200 and 500 limits, empty fallback), citation tag cases (comma surname, suffixes, "et al.", missing year, long display name).
- [x] `test_rules_properties.py`: cleaning is idempotent and the filename result has no control characters or slashes; `build_tracker_view` places every paper exactly once; the citation tag ends in "PDF p. N".
- [x] The whole existing suite still passes, so moving the rules changed no behavior.
  - Result: `research_tracker/storage/rules.py` holds `check_chunks`, `place`, `check_targets`, `resolve_ref`, `resolve_refs`, `resolve_draft`, `display_name`, `build_tracker_view`, `clean_text`, `clean_filename`, `clean_question`, `surname` and `citation_tag`. `check_chunks` and `resolve_draft` also moved, since the real store needs the same checks. `place` changes the sections dictionary it is given (callers pass a copy), as the fake did. The fake store calls these rules, keeps `fail_before_commit` and `_drafts` (U4 tests use them), and gains in-memory jobs, notices, `cleanup_uncommitted`, `tracker_view` and `append_timing`; `pdf_path` and `write_tracker_md` still raise. U4's `RecordingStore` overrides are unaffected. New tests: `tests/u5_interface_persistence/strategies.py`, `test_rules.py` (35) and `test_rules_properties.py` (4); 39 passed. Full suite: 563 passed, 18 deselected (524 before plus 39). `uvx ruff format --check` clean on 102 files; `git diff --check` clean.

## Step 3: SQLite layer (domain-entities.md §2)

- [x] `storage/schema.sql` with the six tables, keys, checks and `PRAGMA user_version = 1`.
- [x] `storage/db.py`: one connection per thread, foreign keys on, WAL, 5-second busy timeout, schema creation for an empty database, `SchemaMismatch` for any other version, row-to-model helpers.
- [x] `test_db.py`: new database at version 1, a mismatched version stops with the exact message, separate connections per thread, foreign keys enforced.
- [x] `test_db_properties.py`: `PaperRecord` row round trip (PBT-02), and the `kind` and `year` columns always match the JSON (PBT-03).
  - Result: `storage/schema.sql` creates the six tables and sets `user_version` 1; `storage/db.py` holds `Database` (per-thread connections in autocommit mode with `check_same_thread=False` so `close()` can close them all; `busy_timeout` 5000, foreign keys, WAL; schema created in one transaction on an empty file; `SchemaMismatch` for any other version or for unversioned tables; `transaction()` with `BEGIN IMMEDIATE`) and the row helpers (`paper_row`, `INSERT_PAPER`, `paper_from_row`, `tracker_from_row`, `section_from_row`, `notice_from_row`). `test_db.py` (11) and `test_db_properties.py` (2) pass, including the SQL-injection-as-data check. Full suite: 576 passed, 18 deselected. Format and `git diff --check` clean.

## Step 4: Files (domain-entities.md §1)

- [x] `storage/files.py`: create folders, write a PDF by hash through a temporary name, delete a PDF, write `tracker.md` through a unique temporary name and `os.replace`, remove `tracker.md.*.tmp`, list orphan PDFs, append a timing line.
- [x] `test_files.py`: atomic replace, two writers never collide, temporary leftovers removed, only `{sha256}.pdf` names kept.
  - Result: `storage/files.py` holds `Files` (folder and file names, `create_folders`, `pdf_path` that accepts only a 64-character lowercase hex digest, `write_pdf`, `delete_pdf`, `remove_orphan_pdfs`, `write_tracker_md`, `read_tracker_md`, `remove_temporary_files`, `append_timing_line`) and `write_replacing` (unique temporary name, `fsync`, `os.replace`, temporary removed on failure). PDF temporary files live in `pdfs/`, so the orphan-PDF rule removes them too. `test_files.py`: 15 passed. Full suite: 591 passed, 18 deselected. Format and `git diff --check` clean. Risk to watch on Windows: `os.replace` can fail while another process holds `tracker.md` open; `test_two_writers_never_collide` covers it and runs in the non-blocking Windows CI job.

## Step 5: The real `TrackerStore` (business-logic-model.md §1 to §5)

- [x] `storage/store.py`: `TrackerStore(settings, *, passage_index=None)`; tracker, reads, `relevant_paper_ids`, `similar_cards`, `search_passages`, `get_passage` (committed only), `get_pages`, `pdf_path`, jobs and notices, `append_timing`, `tracker_view`, `write_tracker_md`.
- [x] `commit`: validate with the shared rules, reserve the ID in `staged_papers`, write the PDF and Chroma, final transaction, undo on failure that keeps the staged row when any undo step fails (R1.2).
- [x] `cleanup_uncommitted` in the Q5 order.
- [x] `test_store.py`: each read, committed-only and relevant-only filters, jobs and notices including dismissing twice, `pdf_path` for a missing file, `write_tracker_md` output equals `render_markdown` of the view, `append_timing` uses `format_record`.
- [x] `test_commit.py`: failure after the PDF write, after the Chroma write and inside the final transaction each leave no trace and free the ID (Q4); a failing `delete_paper` during undo keeps the staged row, the next paper gets the next ID, and the next cleanup removes the leftovers; a crash simulated by leaving a staged row, a PDF and Chroma entries is cleaned at start-up; cleanup run twice equals once.
- [x] `test_commit_properties.py`: the commit-sequence property with a fake `PassageIndex` (PBT-03), `deadline=None`.
  - Result: `storage/store.py` holds `TrackerStore(settings, *, passage_index=None)`: reads, jobs, notices, `tracker_view`, `pdf_path`, `write_tracker_md`, `append_timing`, `close`; `commit` validates with `storage/rules.py`, chooses the next ID from `papers` and `staged_papers` under a lock, reserves it, writes the PDF and Chroma, then saves all rows in `_save_rows` (one `BEGIN IMMEDIATE` transaction that also deletes the staged row); `_undo` deletes the PDF and the index entries and releases the staged row only if both succeeded; `cleanup_uncommitted` follows the Q5 order and keeps a staged row it cannot clean. `tests/u5_interface_persistence/support.py` adds `make_draft`, `store_settings` and `MemoryIndex` (switches to fail after the passages or on delete). `tests/conftest.py`'s `draft_factory` now calls `make_draft` (behavior unchanged; this file was planned for Step 6). New tests: `test_store.py`, `test_commit.py` (each failure point, failed undo, crash cleanup, cleanup idempotent and never touching committed data) and `test_commit_properties.py` (PBT-03 commit sequence, `deadline=None`); 30 passed. One test uses real Chroma. Full suite: 621 passed, 18 deselected. Format, `ruff check --select F` and `git diff --check` clean.
  - Plan correction for Step 9: `test_app_lifecycle.py` listed "no files created before a tracker exists", carried over from the U0 scaffold test. The design opens the store (and so creates `data/` and `tracker.sqlite3`) at start-up, before any tracker exists, so that check cannot hold. Step 9 will instead check that nothing is created outside the configured data folder and that start-up makes no model calls.

## Step 6: Shared contract tests on both stores

- [x] `tests/conftest.py`: `store_factory` runs each contract test against the fake and the real store (real Chroma in a temporary folder), and `break_next_commit` (decision 1).
- [x] `test_tracker_store_contract.py`: switch to the helper; add jobs, notices, `cleanup_uncommitted`, `tracker_view` and the "commit fails after the PDF is written" case (U4 commit-failure design); mark real-only cases.
  - Result: `tests/conftest.py` adds `store_kind` (`fake`, `real`), a parametrized `store_factory` (the real store gets its own temporary data folder and real Chroma, and is closed at teardown) and `break_next_commit` (fake: sets `fail_before_commit` for one commit; real: replaces `_save_rows` once, after the PDF and Chroma writes). Only the contract tests use `store_factory`, so no other unit's tests changed. `test_failed_save_keeps_snapshot` uses the helper. New cases: failed commit leaves no trace, jobs become notices only when left open, cleanup keeps committed papers, tracker view split; real-store-only cases (skipped for the fake): PDF path and `tracker.md`, failed commit removes its PDF and staged row. Contract suite: 42 passed, 2 skipped (all 15 original cases pass on the real store too). Full suite: 647 passed, 2 skipped, 18 deselected. Format, `ruff check --select F` and `git diff --check` clean.

## Step 7: U4 runner change (follow-up 1)

- [x] `jobs.py`: skip `finish_job` only when the Processor raised `ProcessingFailed` and `error.message == processor.STOPPED`.
- [x] `test_jobs.py`: a `STOPPED` failure leaves the job open; an ordinary failure and a success still call `finish_job`; the existing stop tests still pass.
  - Result: `research_tracker/jobs.py` imports `STOPPED` from `processor.py` (no import cycle) and skips `finish_job` only when `ProcessingFailed.message == STOPPED`, logging that the job stays open for the next start. Three new tests in `tests/u4_summaries_integration/test_jobs.py`: a `STOPPED` failure leaves the job open and frees the runner; a paper saved while the stop flag is set still closes its job; an ordinary failure while stopping still closes its job. The existing stop test (message "Closing.") passes unchanged. U4 job tests: 15 passed. Full suite: 650 passed, 2 skipped, 18 deselected. **Claire Cheng to review** (U4 owner).

## Step 8: Model Client readiness check and request security

- [x] Model Client `check_ready()`  (business-rules.md §7): add it to the `ModelClient` protocol in `model_client/base.py`; `OllamaClient.check_ready()` calls `/v1/models` through its existing `openai` client with a 3-second timeout for this call only, matches names with or without `:latest`, and raises `OllamaUnavailable` with the three messages, taking the model names and the address (base URL without `/v1`) from settings; `FakeModelClient.check_ready()` succeeds by default and can be scripted to fail. No new HTTP client and no other module calls Ollama.
- [x] `web/security.py`: `TrustedHostMiddleware` hosts, the `X-Requested-With` check for uploads, the `Sec-Fetch-Site` and `Origin` check for the other POST routes.
- [x] `web/errors.py`: the error table in business-rules.md §8, JSON under `/api/` and HTML elsewhere, FastAPI's own errors mapped, causes logged, no stack trace sent.
- [x] `test_check_ready.py`: no answer, chat model missing, embedding model missing, `:latest` matching, address without `/v1`, the 3-second timeout used for this call only (real `OllamaClient` with a stub `httpx` transport passed as `http_client`, no real Ollama); the fake succeeds by default and fails when scripted.
- [x] The existing U0 and U2 Model Client tests still pass unchanged.
  - Result: `check_ready()` is in the `ModelClient` protocol. `OllamaClient.check_ready()` calls `models.list(timeout=3)` through its existing `openai` client, accepts names with or without `:latest`, and maps missing models and any `OpenAIError`/`httpx.HTTPError` to `OllamaUnavailable` with the §7 messages, using the base URL without `/v1`. `FakeModelClient(ready_error=...)` scripts a failure. `web/security.py` adds `TrustedHostMiddleware` (`127.0.0.1`, `localhost`, any port), `check_upload_request` (`X-Requested-With: fetch`) and `check_post_request` (`Sec-Fetch-Site` `same-origin`/`none`, else an `Origin` whose host equals the request host). `web/errors.py` answers JSON under `/api/` and the HTML error page elsewhere, logs unexpected errors and sends no stack trace. **Fix on 2026-12-16 during review:** the HTTP handler was registered for FastAPI's `HTTPException`, so unknown routes returned FastAPI's raw `{"detail": "Not Found"}`, and a bad path ID such as `/papers/abc/pdf` returned 400 "Choose a PDF file to upload."; the handler now covers Starlette's `HTTPException` and maps both to 404 "Not found." (business-rules.md §8). `test_check_ready.py`: 10 tests: `:latest` on either model, exact-name matching, missing chat model, missing embedding model (exact message), unreachable Ollama, a 500 answer treated as unreachable, `GET {base}/models` with the address reported without `/v1` on a non-default port, and the 3-second timeout used for `check_ready()` only (a later call keeps `timeout_seconds`); the fake succeeds by default and fails when scripted. The U0 and U2 Model Client tests pass unchanged.

## Step 9: Routes and app start-up (business-logic-model.md §6 to §8)

- [x] `web/routes.py`: the seven routes. The upload route follows the approved step order, including the `extracting` timing record.
- [x] `main.py`: `create_app(settings=None, client=None, ollama_check=None)`, with start-up cleanup, `tracker.md` generation, Processor and runner start, shutdown and loopback middleware.
- [x] Removed `foundation.html` and replaced the scaffold tests.
- [x] `test_routes.py`: every route, the error table in business-rules.md §8 and the request checks.
- [x] `test_app_lifecycle.py`: start-up order, schema mismatch, cleanup and notices after restart, shutdown, and (Step 5 correction) nothing created outside the data folder and no model calls at start-up.
  - Result: `web/routes.py` holds the seven routes; the upload route is a plain `def` and follows the §7 order (Host, `X-Requested-With`, tracker, busy, capped read, filename cleaning, timed `check_upload`, Ollama check, `extracting` timing record, `submit`, 202). `main.py` `create_app(settings=None, client=None, ollama_check=None)` disables `/docs`, `/redoc` and `/openapi.json`, adds the host middleware, static files and error handlers; its lifespan opens the store, runs `cleanup_uncommitted`, writes `tracker.md` if a tracker exists (a failure is logged), builds the Processor and runner, registers the routes and starts the runner; shutdown calls `runner.stop(timeout=5)`, closes an `OllamaClient` it created and closes the store. `foundation.html` is removed; `tests/u0_foundation/test_scaffold.py` keeps its two tests, now against the create-tracker page (no model calls on page load, `/docs` and `/openapi.json` 404, configuration not rendered as script). Deviations from the design are listed in `u5_interface_persistence/code/implementation-summary.md`. The first pass of this step had only 3 route tests and 1 lifecycle test, and the checkbox text was narrowed to match; on 2026-12-16, at the owner's request, the tests were brought up to the planned scope. `test_routes.py` (35): loopback host (400 "Invalid host header", any port accepted); upload without `X-Requested-With` (403 JSON, nothing queued); cross-site, same-site, foreign or look-alike `Origin` and missing headers refused on `POST /trackers` and dismiss (403), `Sec-Fetch-Site: none` and a same-host `Origin` accepted; empty, missing and 501-character questions (400), exactly 500 accepted, second tracker (409); upload to an unknown tracker (404); busy refused before `check_upload` runs, `Busy` from `submit` (409); `PdfRejected` status and message; a bad file reported before the Ollama check; a failed Ollama check (503, no paper, job, notice, timing line or PDF); an accepted upload (202 `JobStatus`, `extracting` timing line); status JSON and unknown tracker; unknown, non-numeric and negative paper IDs (404 "Not found."); unknown HTML and `/api/` routes (404 "Not found."); export attachment equal to `tracker.md`, unknown tracker, fallback to the last saved file, 503 with no file; dismiss always 303, twice and for an unknown ID; an unexpected error (500, generic message in HTML and JSON, cause logged, no exception text or traceback sent). `test_app_lifecycle.py` (6): start-up order open store → cleanup → `tracker.md` → runner start, shutdown order runner stop (timeout 5) → store close; `user_version` 2 stops start-up with the exact `SchemaMismatch` message; an open job and a `tracker.md.*.tmp` left from a crash become a notice and are removed at start-up; a failing `tracker.md` write at start-up is logged and the app still serves `/`; with a separate working folder, start-up and page loads create nothing outside `data_dir`, make no model calls and do not run the Ollama check; the earlier restart test is kept.

## Step 10: Pages, stylesheet and script (frontend-components.md)

- [x] `web/views.py`: build the page context: cited passages, citation tags and newest-paper state.
- [x] Templates: `base.html`, `create_tracker.html`, `tracker.html`, `_card.html`, `_citation.html`, `error.html`, using U2's and U4's fixed texts.
- [x] `style.css`: layout and text-labelled quote statuses.
- [x] `poll.js`: fetch upload, progress polling and lost-contact handling.
- [x] `test_pages.py`: page content, escaping, cards, citations, notices, empty tracker.
  - Result: `web/views.py` builds the page context once per load (cited passages fetched once through `cited_passages` and `get_passage`, display names, section names, newest paper ID, `citation_tag`, `label_text`, `NO_PASSAGE`, step labels). The templates follow frontend-components.md §2 to §5 with U2's and U4's fixed texts; `poll.js` uploads with `fetch` and `X-Requested-With`, polls status, and shows lost contact; `style.css` gives text-labelled quote statuses. Label evidence was first listed as one flat list in citation order (deviation 3 in the implementation summary). **Fixed 2026-12-16:** `views.group_evidence(paper, names)` groups the label's citations by paper (this paper first, then the others in paper-ID order, citation order kept inside each group) and `_card.html` renders one `evidence-group` per paper under its display name, marking the card's own group "(this paper)"; `style.css` indents the groups. Five tests in `test_pages.py`: two examples for `group_evidence`, a Hypothesis property (PBT-03), the three-paper page test and an escaping test. The first pass had 2 page tests and narrowed checkbox text; on 2026-12-16 the tests were brought up to the planned scope. `test_pages.py` (10): create-tracker form (`required`, `maxlength="500"`); empty tracker shows header, export link, scope note, upload input, "Upload a PDF to start.", footer and idle starting status, and no overview, coverage or not-relevant sections; a committed paper shows the overview, coverage numbers, section anchor and "(1 papers)", "No summary yet.", "None.", the tag "(Smith 2021, PDF p. 1)", the passage text and the `target="_blank" rel="noopener"` PDF link; a passage that cannot be found shows "Passage text unavailable."; missing authors and year show "unavailable", "not known" and the display-name tag; verified, not-found and too-short quotes show their labels and U2's warnings, and "No quotes could be verified" appears only on the card with none verified; only the newest card is open; hostile card text is escaped. Notices are checked in `test_app_lifecycle.py` and `test_end_to_end.py`. `poll.js` has no automated tests (decision 2).

## Step 10 test addition note

The route, page, lifecycle and readiness tests added on 2026-12-16 use only existing test helpers plus `make_pdf`, which moved from `test_end_to_end.py` to `tests/u5_interface_persistence/support.py` so the route tests can share it. No file outside the plan's inventory was created.

## Step 11: End-to-end with the fake model (US-23, SC-1, SC-4)

- [x] `test_end_to_end.py`: generated PDFs pass through the upload and status routes with a scripted fake model and real SQLite/Chroma persistence; restart, export, PDF viewing, interrupted-job notice/dismissal, and a third upload are covered. Focused test passed.
  - Result: one test, `test_upload_restart_and_continue`. It creates a tracker, uploads two generated three-page PDFs through `POST /api/trackers/1/papers` with a scripted `FakeModelClient` (`combined_script`, kinds new angle, adds to, redundant), waits on the runner queue and reads `done` from the status route; checks both cards, "2 of 10 papers", export and the inline PDF; leaves an open job, restarts the app on the same data folder, and checks the cards survive, the interruption notice appears and dismissing it removes it; then uploads a third paper and checks "3 of 10 papers" and "- Total papers: 3" in `tracker.md`. Real SQLite and real Chroma in a temporary folder; no live Ollama. Upload handling runs off the event loop, so status polling stays responsive during extraction.

## Step 12: Setup, documentation and checks

- [x] `.github/workflows/tests.yml`: Windows job with `continue-on-error: true`.
- [x] README: setup, JavaScript note, local data and current implementation updated.
- [x] `component-methods.md`: §12 constructor, §15 `create_app` parameter and dismiss redirect updated.
- [x] Ran `uv run pytest --hypothesis-seed=5940` three times: 664 passed, 2 skipped, 18 deselected each time.
- [x] Formatted changed Python files with `uvx ruff format`; changed-file `ruff check --select F` and `git diff --check` passed. Full-workspace F-check reports 10 pre-existing issues in unchanged files.
- [x] Manual browser check recorded as not run; create a tracker, upload a PDF, watch progress, open a citation and PDF link, export, dismiss a notice, and refresh during processing remain for Build and Test.
  - Build and Test update (2026-12-17): run on Amber Wang's laptop with live Ollama. Creating a tracker passed. Two uploads failed during card writing and saved nothing (44.6 s and 505.4 s; a failed step still logs its time). The remaining items (refresh during processing, citation and PDF link, export, notice dismissal, evidence grouping in the browser) are blocked by hardware and handed off in `construction/build-and-test/build-and-test-summary.md`.
  - Result: `.github/workflows/tests.yml` gains a `windows-tests` job on `windows-latest` with `continue-on-error: true`; it has not run yet. README setup, the JavaScript note, local data and current-implementation sections are updated. `component-methods.md` §12 shows `TrackerStore(settings, *, passage_index=None)`, §15 shows `create_app(..., ollama_check=None)`; the dismiss row was corrected on 2026-12-16 to "303 even if already dismissed or unknown", matching business-logic-model.md §8 (it still said "404 unknown ID"). Suite at the end of the first pass: 664 passed, 2 skipped, 18 deselected on three runs. **After the 2026-12-16 test additions and the error-handler fix: 715 passed, 2 skipped, 18 deselected on each of three runs; after the US-18 grouping fix: 720 passed, 2 skipped, 18 deselected on each of three runs** (`uv run pytest --hypothesis-seed=5940`). `uvx ruff format`, `uvx ruff check --select F` on the changed files and `git diff --check` are clean. Not run: the manual browser check, live Ollama tests, Windows CI, real-paper evaluation.

## Step 13: Summaries and review

- [x] Update implementation and verification summaries with real results, archive behavior, and reviewer assignments.
- [x] Update plan checkboxes, state and audit. Generated code is ready for approval; do not commit or push without instruction.

## Story traceability

| Story | Steps |
|---|---|
| US-01 | 1, 8 (`check_ready()`), 9 (start-up), 12 (README) |
| US-02 | 9 (settings errors at start-up), 8 (`check_ready()` model names from settings), 12 |
| US-03 | 9 (`GET /`, `POST /trackers`), 10 |
| US-16 | 2 (`citation_tag`), 10 |
| US-17 | 5 (`pdf_path`), 9 (PDF route), 10 |
| US-18 | 10 (evidence grouped by paper) |
| US-23 | 5 (committed-only reads, cleanup), 9 (start-up), 11 |
| Supported: US-04, US-07, US-08 | 5, 7, 9, 10, 11 |
| Supported: US-09 to US-15, US-19 to US-22 | 9, 10, 11 |

## Cross-unit items

| Item | Who | Where |
|---|---|---|
| `ThreadedJobRunner` `STOPPED` rule | Claire Cheng | Step 7 |
| `python-multipart`, `httpx` moved to runtime dependencies | Everyone | Step 1 |
| `check_ready()` in the Model Client | Amber Wang (U2) | Step 8 |
| Fake store rules moved to `storage/rules.py`, fake extended | Everyone | Step 2 |
| `create_app` `ollama_check`, `TrackerStore` `passage_index`, dismiss redirect | Everyone | Steps 5, 9, 12 |
| Foundation page removed | Nicole Lin (U0) | Step 9 |
| U3 follow-up 2: `classify` against the real store | Build and Test | after U5 |
| Windows Chroma flake (U1 follow-up) | Watch in Step 12 and Build and Test | |

## Extension coverage

| Rule | Planned evidence |
|---|---|
| PBT-02 | Row round trip; real-store commit equals the fake store's (Steps 3, 6) |
| PBT-03 | Copies match JSON, commit sequence, cleaning, `build_tracker_view`, citation tag (Steps 2, 3, 5, 10) |
| PBT-07 | Generators in `tests/u5_interface_persistence/strategies.py`, built from U0 and U4's; lone surrogates excluded (known limitation) |
| PBT-08 | Seed 5940; `deadline=None` for store tests |
| PBT-09 | Hypothesis with pytest |

Other PBT rules stay advisory. Security and Resiliency extensions stay disabled. C-1 to C-7 still apply.

## Next gate

**Generated code approved 2026-12-16 by Amber Wang**, who reviewed U5. Monisha Bommu built Steps 1 to 10 and Tianran Song Steps 11 to 13. Amber Wang reviewed and approved `check_ready()` (Step 8). Claire Cheng's review of the `jobs.py` STOPPED change (Step 7) is recorded on Amber Wang's instruction. The manual browser check in Step 12 was started but not finished, and moves to Build and Test.


Request Changes to revise this plan, or Continue to Next Stage to approve this exact file inventory and step order. Approval permits U5 code generation. It does not approve the generated code.
