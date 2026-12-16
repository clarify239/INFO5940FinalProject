# U5 business rules

Testable rules for U5. Each rule names its source: the plan's questions (Q1–Q22), follow-ups (F1–F3), or a requirement.

## 1. Paper IDs and the staged commit (Q3 A, Q4 A)

- R1.1 A paper ID is `1 + max(highest committed ID, highest staged ID, 0)`. SQLite `AUTOINCREMENT` is never used for papers.
- R1.2 A failed `commit` never leaves a `papers` or `pages` row. If its undo fully succeeds, it also leaves no staged row, no PDF file it wrote and no Chroma entries for its ID, and the next paper reuses the ID. If any undo step fails, the staged row is kept and the ID stays reserved until start-up cleanup removes the leftovers. A staged row is deleted only after its PDF and Chroma entries are gone.
- R1.3 `papers` IDs are 1..N with no gaps, including after a crash, **unless an undo step failed**. In that case the reserved ID is skipped for good. Nothing relies on gap-free IDs.
- R1.4 Readers never see a paper until the final transaction commits.
- R1.5 `commit` rejects, before writing anything: an unknown tracker, a full tracker (`max_papers`), a duplicate SHA-256, chunk spans that do not match the page text, bad vectors, a label or update that does not match the sections, a redundant target that is not a committed relevant paper in the same section, and any citation that does not resolve. These are the same rules the fake store applies, through `storage/rules.py`.
- R1.6 The display name passed to `add_paper` equals the saved `display_name` (Q13).

## 2. Start-up cleanup (Q5 A)

- R2.1 The order is: staged rows → orphan PDFs → `tracker.md.*.tmp` → open jobs become interrupted.
- R2.2 Running cleanup twice in a row gives the same result as running it once.
- R2.3 A PDF file is kept only if its name is `{sha256}.pdf` for a committed paper.
- R2.4 Cleanup never changes a committed paper, section or tracker row.

## 3. Input cleaning (Q10, Q18)

**Filename** (`clean_filename`), applied in the upload route before `check_upload`:

1. Keep only the last path part (split on `/` and `\`).
2. Replace control characters (including line breaks and tabs) with a space.
3. Trim whitespace.
4. Cut to 200 characters.
5. If nothing is left, use `upload.pdf`.

**Question** (`clean_question`), applied in `POST /trackers`: steps 2 and 3 above. Then:

- empty → 400 "Enter a research question."
- longer than 500 characters → 400 "Keep the question under 500 characters."

Both functions are idempotent: cleaning a cleaned value changes nothing. Cleaned values are still escaped on output and never used as paths.

## 4. Jobs and notices (Q6 A, F1 A, FR-11.6)

- R4.1 `start_job` saves an `open` job before processing starts.
- R4.2 `finish_job` deletes the job. The runner calls it after every outcome **except** `ProcessingFailed` whose message equals `processor.STOPPED` (F1 A, a U4 change).
- R4.3 At start-up, every `open` job becomes `interrupted`, and the tracker page shows: "[original filename] was still processing when the app closed, so it was not saved. Upload it again to retry."
- R4.4 Dismissing a notice deletes its job row, so nothing about that paper remains. Dismissing an already-dismissed notice still redirects to `/` (303).

## 5. Exports and files

- R5.1 `tracker.md` is regenerated from saved data, with no model call, after every commit, at every start-up (if a tracker exists) and on every export request (Q17).
- R5.2 `tracker.md` is replaced in one step (`os.replace`), never left half-written. Each write uses its own temporary file name.
- R5.3 The export route reads the file into memory before sending it, so the worker can still replace `tracker.md` on Windows.
- R5.4 PDFs are served only by committed paper ID. Unknown IDs, non-integer IDs and IDs whose file is missing give 404 with no file. No route accepts a file path (FR-12.4).

## 6. Schema version (Q7 A)

- R6.1 A new database is created at `PRAGMA user_version = 1`.
- R6.2 Any other version stops start-up and prints: "Data folder uses an older format; delete data/ to start over." No migrations in the MVP.

## 7. Ollama check (Q8 A)

Run once per upload, after `check_upload` passes, with a 3-second timeout.

**Where it runs.** The check is a Model Client method, `check_ready()`, not a separate web module. This keeps the application-design rule that only the Model Client makes network calls (C-2), so there is one network path to Ollama and its address is checked once.

- `OllamaClient.check_ready()` sends `GET {ollama_base_url}/models` (that is, `/v1/models`) through the client's existing `openai` client, with a 3-second timeout for this call only. It uses no new HTTP client or dependency, and tests can pass the client's existing `http_client` with a stub transport.
- `FakeModelClient.check_ready()` succeeds by default. Tests can script a failure.
- `create_app`'s `ollama_check` parameter defaults to calling the client's `check_ready()`. Route tests can still replace it.
- No answer → 503 "Cannot reach Ollama at {address}. Start Ollama and try again." The address is the configured base URL without `/v1`, never a hard-coded value.
- The chat model (`settings.model_name`) is missing → 503 "The model {model_name} is not installed. Run: ollama create {model_name} -f Modelfile".
- The embedding model (`settings.embedding_model`) is missing → 503 "The model {embedding_model} is not installed. Run: ollama pull {embedding_model}".
- A model counts as installed if it is listed with or without the `:latest` suffix.
- Nothing is saved when the check fails.

## 8. Errors and request checks (Q18, F2 A)

| Case | Status | Message |
|---|---|---|
| `Host` not `127.0.0.1` or `localhost` (any port) | 400 | "Invalid host header" (Starlette `TrustedHostMiddleware`) |
| Upload without `X-Requested-With` | 403 | "Uploads must be sent from the Research Tracker page." |
| Other POST with `Sec-Fetch-Site` not `same-origin` or `none`, or an `Origin` whose host is not the request host | 403 | "This request did not come from the Research Tracker page." |
| `PdfRejected` | its `status` | its `message` |
| Busy (before upload or from `submit`) | 409 | "Wait until the current paper finishes." |
| Unknown tracker | 404 | "This tracker does not exist." |
| Empty question | 400 | "Enter a research question." |
| Question too long | 400 | "Keep the question under 500 characters." |
| Tracker already exists | 409 | "A tracker already exists." |
| Unknown paper, bad path ID, unknown route | 404 | "Not found." |
| Missing form field or file | 400 | "Choose a PDF file to upload." (upload) or "Enter a research question." (tracker form) |
| Ollama check fails | 503 | §7 |
| Export could not be written and no earlier file exists | 503 | "The summary could not be exported. Try again." |
| Any other error | 500 | "Something went wrong. Check the terminal for details." The cause is logged |

- Paths under `/api/` answer JSON `{"error": message}`. All other paths answer a short HTML page with the message and a link back to `/`.
- The app runs with `debug=False`. No stack trace or paper text is ever sent in an error.

## 9. Property-based and other required tests (Q19, Q20, F3 B)

PBT Partial: PBT-02, PBT-03, PBT-07, PBT-08 and PBT-09 are blocking.

| Test | Rule |
|---|---|
| Row round trip (PBT-02) | Any valid `PaperRecord` written to an in-memory SQLite and read back is equal. Real-store `commit` then `get_paper` equals the fake store's `commit` result for the same draft |
| Copies match JSON (PBT-03) | `papers.kind` and `papers.year` always equal the values inside the stored JSON |
| Commit sequence (PBT-03) | For any sequence of commits where some fail at a chosen point (before the PDF, after the PDF, after Chroma, inside the transaction), committed reads show exactly the successful papers, IDs are 1..N with no gaps (the injected failures are in `commit`, and undo always succeeds in this test), and no PDF file or Chroma entry exists for a failed paper. Uses a fake `PassageIndex` for speed. No crash and restart (state-machine test deferred, F3 B) |
| Citation tag (PBT-03) | Always ends in "PDF p. N" with the right N; rendering it through Jinja2 and reading the HTML text back gives the input text unchanged |
| Cleaning (PBT-03) | `clean_filename` and `clean_question` are idempotent; the filename result has no control characters, no `/` or `\`, and is 1–200 characters |
| `build_tracker_view` (PBT-03) | Every committed paper appears exactly once: relevant papers in `papers`, the rest in `not_relevant` |
| Generators (PBT-07) | Built from the U0 and U4 Hypothesis strategies. Lone surrogate characters are excluded until the U0 check lands (known limitation, F3 B) |
| Reproducibility (PBT-08) | `--hypothesis-seed=5940`; store tests use `deadline=None` to avoid Windows timing failures |
| Framework (PBT-09) | Hypothesis, already a dev dependency |

Example-based tests:

- Contract cases in `tests/contracts/` run against both stores. Real-store-only cases (`pdf_path`, `write_tracker_md`, real Chroma in a temporary folder) are marked.
- Real-store tests fail `commit` after the PDF write, after the Chroma write and inside the SQLite transaction (Q4 A).
- A real-store test makes `delete_paper` fail during undo. It checks that the staged row survives, that the next paper gets the next ID without error, and that the next start-up's cleanup removes the leftover Chroma entries and the staged row.
- Web route tests use the real store in a temporary folder, the fake model and a replaced Ollama check, with `TestClient(base_url="http://127.0.0.1")`.

## 10. Accessibility and display rules

- Verified quotes, unverified quotes and the "No quotes could be verified" note differ by a border and a text label, never colour alone (Q12).
- Paper and model text is always autoescaped. No template uses `|safe` on it (NFR-1.4).
- U2's fixed texts (`NOT_FOUND_WARNING`, `TOO_SHORT_WARNING`, `NO_VERIFIED_NOTE`, "Not stated in the paper", "unavailable") and U4's `label_text` and `NO_PASSAGE` are reused, not reworded.

## 11. Setup files U5 changes (Q22 A, F3 B)

- Add `python-multipart` to `pyproject.toml` and `uv.lock` (everyone reviews).
- README: fix the out-of-date "Current implementation", run and evaluation sections; give the setup steps as in FR-15.4 with `--host 127.0.0.1`; state the English, text-based, 10-paper and 20-page limits; explain the fallback model and that `.env`'s context length must match the Modelfile; explain opening evaluation results by setting the data folder to `eval-data/`; say uploading and progress need JavaScript; take the Ollama address from `.env`. The full README reorganization is deferred (F3 B).
- CI: add a Windows job to `.github/workflows/tests.yml`, marked `continue-on-error: true` at first (F3 B).

## 12. Changes outside U5 that need approval

| Change | Approver |
|---|---|
| `ThreadedJobRunner` skips `finish_job` only on the `STOPPED` failure (F1 A) | Claire Cheng (U4) |
| `python-multipart` dependency | Everyone |
| Fake store rules moved into `storage/rules.py` | Whole team (U5 now maintains the fake) |
| Dismissing a missing notice redirects (303) instead of 404 | Everyone (differs from `component-methods.md` §15) |
| `create_app` gains an `ollama_check` parameter | Everyone (differs from `component-methods.md` §15) |
| `check_ready()` added to the Model Client (`model_client/base.py`, `ollama.py`, `fake.py`) | Amber Wang (U2 maintains the Model Client after the U0 freeze) |
| `httpx` moved from dev to runtime dependencies, because `model_client/ollama.py` imports it directly | Everyone |
| `TrackerStore` constructor gains an optional keyword-only `passage_index` | Everyone (extends `component-methods.md` §12; `TrackerStore(settings)` still works) |

## 13. Deferred (F3 B)

Recorded as follow-ups, not part of U5:

- the crash-and-restart state-machine property test
- the U0 check that rejects lone surrogate characters
- the full README reorganization
