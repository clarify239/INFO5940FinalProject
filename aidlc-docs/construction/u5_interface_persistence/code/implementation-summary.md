# U5 implementation summary

## Implemented

- Added Ollama readiness checking through `OllamaClient.check_ready()` and scripted fake readiness.
- Added loopback host, upload-header and same-origin request checks.
- Added the seven web routes, JSON/HTML error handling and server-rendered Jinja pages.
- Added `tracker.html`, cards, citation details, upload progress script, CSS and a no-JavaScript form fallback.
- Added U5 app lifecycle start-up and shutdown through `create_app`.
- Updated the Foundation scaffold tests to expect the real create-tracker page.
- Updated evaluation runs to archive prior reports, hand-ticked quote checklists and timing logs without mixing old timings into a new run; unexpected per-paper errors are logged and reported without stopping the evaluation.
- Added a Windows CI job and updated setup and current-implementation documentation.
- Added a generated-PDF route-to-store end-to-end test covering two uploads, restart persistence, export and PDF viewing, interrupted-job notice dismissal, and a third upload. Upload handling runs off the event loop so status polling remains responsive during PDF extraction.

## Route and web deviations from the design

Checked against business-logic-model.md §6 to §8, business-rules.md §8 and frontend-components.md on 2026-12-16. "Fixed" means changed in this review; the rest are open for the reviewers. No open deviation affects a story.

| # | Deviation | Design reference | Effect | Status |
|---|---|---|---|---|
| 1 | Unknown routes returned FastAPI's raw JSON `{"detail": "Not Found"}` on every path, not "Not found." as JSON under `/api/` and an HTML page elsewhere. The handler was registered for FastAPI's `HTTPException`, which the router's own 404 does not use | business-rules.md §8 | Wrong format and message for unknown routes | Fixed in `web/errors.py`; covered by `test_unknown_route_is_not_found` |
| 2 | A bad path ID (`/papers/abc/pdf`, `/notices/abc/dismiss`) returned 400 "Choose a PDF file to upload." | business-rules.md §8 ("bad path ID" → 404 "Not found.") | Misleading message | Fixed in `web/errors.py`; covered by `test_unknown_or_bad_paper_id_is_not_found` |
| 3 | Label evidence on a card is one list in citation order. The design groups it by paper: this paper first, then each other paper in paper-ID order under its display name | frontend-components.md §4 (US-18) | Evidence is all present, but not grouped as US-18 describes | Fixed 2026-12-16: `group_evidence` in `web/views.py` and an `evidence-group` block per paper in `_card.html` (heading = display name, "(this paper)" on the card's own group); covered by 5 tests in `test_pages.py` |
| 4 | Routes are registered inside the lifespan (at start-up), not in `create_app`. Starting the same app object a second time stacks a second router, and the first router's handlers still point at the closed store | business-logic-model.md §6 | None under uvicorn, which starts the app once per process. Tests build a new app for each start | Open, low risk; reviewers decide whether to move route registration into `create_app` |
| 5 | FastAPI parses the multipart body before the upload handler runs, so the busy check (step 3) happens after the file has been received, not before the body is read | business-logic-model.md §7 ("the busy check comes before reading the body") | A second upload still never reaches `check_upload` (tested), so no time is spent extracting; the bytes are transferred and spooled first | Open, accepted as is unless reviewers object |
| 6 | The missing-file check (400) runs after the busy check; the design's table does not fix its place | business-logic-model.md §7 | None | Recorded only |
| 7 | The 413 message is fixed text "Upload a PDF no larger than 25 MiB." rather than built from `max_upload_bytes` | business-logic-model.md §7 | None today, because `Settings` fixes `max_upload_bytes` at exactly 25 MiB | Recorded only |
| 8 | The lifespan builds the Model Client before opening the store; the design lists it in step 5, after cleanup | business-logic-model.md §6 | None: building the client makes no network call (tested: no model calls and no Ollama check at start-up) | Recorded only |
| 9 | `main.py` keeps `get_model_client` (used by `tests/u0_foundation/test_scaffold.py`) and an unused `setup_routes`, and builds a module-level `app = create_app()` for `uvicorn research_tracker.main:app` | component-methods.md §15 | `setup_routes` is dead code | Open: remove `setup_routes` or document it |
| 10 | `component-methods.md` said dismiss answers 404 for an unknown ID; the U5 design and the code always answer 303 | business-logic-model.md §8, Q18 | Documentation mismatch | Fixed in `component-methods.md` |

## Review items

- Claire Cheng should review the U4 `ThreadedJobRunner` stopped-paper change.
- Amber Wang should review `check_ready()` in the shared Model Client.
- Everyone should review `python-multipart`, `httpx`, the fake-store change and the route deviations.
- Tianran Song should review the U5 design and generated code.
- The U4 evaluation artifact-preservation and per-paper failure-handling follow-ups are implemented and covered by tests; Claire Cheng should review those changes as part of the U4 follow-up.

## Review outcome (2026-12-16)

- U5 generated code reviewed and approved by Amber Wang. Monisha Bommu (mrb359) built Steps 1 to 10; Tianran Song (ts667) built Steps 11 to 13.
- `check_ready()` in the shared Model Client: reviewed and approved by Amber Wang.
- `jobs.py` STOPPED change: Claire Cheng's (cqc6) review recorded on Amber Wang's instruction.
- Not recorded: Tianran Song's review of the U5 functional design; Claire Cheng's review of the evaluation archiving and per-paper-error changes; a reviewer for the evaluation labels.
- Open deviations 4, 5 and 9 above were accepted with the approval.

## Design back-propagation (2026-12-17)

- Design corrections 2026-12-17: `business-logic-model.md` sections 6 and 7 now record deviations 4 to 9. See `design-backpropagation-inventory.md` B-9.
