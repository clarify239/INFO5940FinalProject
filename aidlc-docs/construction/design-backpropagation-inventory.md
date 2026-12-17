# Design back-propagation inventory

Built on 2026-12-17 under `plans/design-backpropagation-plan.md`.

**Sources read:**
- each unit's `functional-design/` and `code/` files
- the answered plan questions
- the audit decisions
- the final code, wherever a design and the code could differ

**Baseline:** `requirements.md` and `stories.md` as of `dedc9c0` (2026-12-15). U0 to U3 had already carried their changes up: FR-3.2 and FR-4.2 (U0, U2), FR-6.3 (U3), US-04, US-09 and US-12. Rows below cover what had not been carried up.

**Kinds:**
- *settles*: a value left "to design"
- *adds*: a new rule
- *changes*: differs from the requirement
- *conflicts*: the design contradicts the requirement or the code
- *scope*: would change the MVP, so it needs the team
- *none*: checked, no change needed

## Unit design against the final code (Phase B)

| ID | Design text | Final code | Kind | Edit |
|---|---|---|---|---|
| B-1 | U3 `business-logic-model.md` step 2: question passages are always picked | Picked for the first-paper call always, and in the loop only when the new card has no findings (`agent/comparison.py` `classify`). This is Claire Cheng's U3 review item 1 | conflicts | Correct step 2 |
| B-2 | U4 `business-rules.md` §1: redundant overview skip is an "interpretation to confirm" | Code skips both rewrites. Confirmed by Amber Wang on 2026-12-17 | settles | Mark confirmed |
| B-3 | U4 §7 Match: relationship, section and redundant-target differences are "listed" | `label_agreement` does not list the `adds_to` section difference (U4 review item 3, accepted) | conflicts | State the limitation |
| B-4 | U4 §7 Isolation: refuses the configured normal data folder | Checks only that the folder name is `eval-data` (U4 review item 4, accepted) | conflicts | Correct §7 |
| B-5 | U4 §7 and `business-logic-model.md`: each run clears `eval-data/`, and the team keeps the first report with `--report` | Earlier `report.md`, `quote-checklist.md` and `timing.jsonl` are archived as `*.previous*` before clearing (U4 review item 1, implemented) | changes | Correct both files |
| B-6 | U4 §7: labels are reviewed by a second member (open) | Claire Cheng reviewed the labels | settles | Record |
| B-7 | U4 §8: `finish_job` always runs | Not on the `STOPPED` failure (U5 F1 A), and not for a paper still queued at `stop()` (U4 review item 5, accepted) | conflicts | Correct §8 |
| B-8 | U4 §9 and §10: open reviews by the U5 owner | Closed 2026-12-17 on the basis of testing | settles | Record |
| B-9 | U5 design, against implementation-summary deviations 4 to 9 | Routes are registered at start-up; the busy check comes after the multipart body is parsed; the missing-file check comes after the busy check; the 413 text is fixed; the client is built before the store; `setup_routes` is unused | conflicts (accepted) | Note each in the U5 design files, tagged |
| B-10 | U5 `frontend-components.md` elapsed line "usually 6 to 11 minutes" | Same text in `poll.js`. Build and Test found about 20 minutes per paper on a CPU-only laptop | none (design matches code) | Question QA-2 |
| B-11 | U4 §7 checklist header: "start the app with `DATA_DIR=eval-data`" | Code prints the same, but the setting is `RESEARCH_TRACKER_DATA_DIR` (`settings.py` `env_prefix`). The instruction does not work as written | conflicts (code bug) | Question QA-1. Design text corrected to the working variable |

## Requirements and stories (Phase C)

| ID | Change | Source | Requirement | Stories | Kind |
|---|---|---|---|---|---|
| R-1 | Only New angle and Adds to rewrite a section summary and the overview. Redundant and Not relevant make no model call, and the summaries and overview stay the same | U4 design Q2, Q3; confirmed 2026-12-17 | FR-8.1 | US-19 | changes |
| R-2 | Summary at most 600 and overview at most 900 characters of plain text, with no lists, headings or JSON | U4 design Q7 | FR-8.3 | US-19 | adds |
| R-3 | The question is cleaned (control characters become spaces, then trimmed). An empty question is rejected, and so is one over 500 characters | U5 design Q10, Q18 | new FR-1.5 | US-03 | adds |
| R-4 | 25 MB is 25 MiB. "Too little text" means fewer than 100 non-whitespace characters across the PDF | U1 design; `settings.py` | FR-2.2 | US-05 | settles |
| R-5 | The upload filename is cleaned: last path part only, control characters replaced, trimmed, at most 200 characters, `upload.pdf` if empty | U5 design Q10 | new FR-2.6 | US-04 | adds |
| R-6 | After the upload checks pass, Ollama and both models are checked (3 s). A failure gives 503 with a message naming the missing piece, and nothing is saved | U5 design Q8 | new FR-2.7 | US-01 | adds |
| R-7 | Uploads must come from the page (`X-Requested-With`), so uploading and progress need JavaScript. Reading, citations, PDF links, export and notices work without it | U5 design Q18, frontend | new FR-2.8 | US-04 | adds |
| R-8 | Chunk 1200 UTF-8 bytes within one page, 40-character overlap. Embedding requests of up to 8 spans, each input at most 2048 bytes. Card note batches sized at 2 bytes per token, with a check code, split and redone when cut short | U1 design, U2 live-check decision | FR-3.3 | US-29 | settles |
| R-9 | Card pipeline: one metadata call (first 6000 bytes of page 1), one notes call per batch, one combining call | U2 design | FR-4.1 | US-09 | settles |
| R-10 | First-paper call: at most 3 attempts | U3 design | FR-6.0 | US-11 | settles |
| R-11 | Up to 3 seeds (`seed_count`). Cap of 6 model calls by default (6 to 8 allowed). At most 3 tool calls per turn. Old tool results are shortened to stubs when the request grows, and their passages stay citable | U3 design | FR-6.1, FR-6.3, FR-6.6 | US-12 | settles |
| R-12 | Labels have 1 to 6 citations, and the reason is cut at 300 characters. Related sections: 0 to 2. A new section name is 1 to 8 words, at most 60 characters, and unlike existing names | U3 design Q10 to Q12 | FR-7.2, FR-7.4, FR-8.2 | US-12, US-15 | settles |
| R-13 | Progress also shows "card batch N of M" and the elapsed time. On success the page moves to the new card | U4 design §12, U5 frontend | FR-10.2 | US-04 | adds |
| R-14 | Failure messages are fixed sentences ending "Upload it again to retry." Details go only to the terminal log | U4 design §4, U5 §8 | new FR-11.7 | US-08 | adds |
| R-15 | `tracker.md` is regenerated after every commit, at every start-up and on every export | U5 design Q17 | FR-13.1 | US-22 | changes |
| R-16 | If regeneration fails on export, the last saved file is downloaded. With none, a 503 "The summary could not be exported. Try again." | U5 design §8 | FR-13.4 | US-22 | adds |
| R-17 | A database in another format stops start-up with "Data folder uses an older format; delete data/ to start over." No migrations | U5 design Q7 | new FR-14.4 | US-23 | adds |
| R-18 | Settings use the `RESEARCH_TRACKER_` prefix and include the request timeout (default 180 s; raise it, for example to 900, on CPU-only machines). Thinking is off by default, which is the team's chosen setting | U0 design; Build and Test decision 2026-12-17 | FR-15.1 | US-02, US-29 | settles |
| R-19 | Setup adds `cp .env.example .env`, `uv sync --locked` and `--host 127.0.0.1` | U5 design §11 | FR-15.4 | US-01 | settles |
| R-20 | Timing lines go to `timing.jsonl` in the data folder. A failed timing write never fails a paper | U4 design | FR-16.1 | US-28 | settles |
| R-21 | Command: `evaluate run` with `--labels`, `--papers`, `--thinking`, `--report`, `--base-url`, plus `evaluate score-checklist`. Papers go in a git-ignored `eval-papers/` and are not committed | U4 design Q18 to Q22 | FR-17.1, FR-17.5 | US-24 | settles |
| R-22 | Earlier report, checklist and timing files are archived as `*.previous*` before `eval-data/` is cleared | U4 review item 1 | FR-17.2 | US-24, US-29 | changes |
| R-23 | Only the primary kind is scored. Relationship and redundant-target differences are listed (the `adds_to` section is not). A failed paper is a non-match and does not stop the run | U4 design Q19, Q20; review item 3 | FR-17.3 | US-25 | settles |
| R-24 | `--thinking on/off` overrides `.env` for one run | U4 design Q21 | new FR-17.8 | US-29 | adds |
| R-25 | The host header must be 127.0.0.1 or localhost. Other POSTs must be same-origin. Debug is off, and no stack trace or paper text appears in an error | U5 design §8 | new NFR-1.8 | C-1, C-6 | adds |
| R-26 | `tracker.md` is sent only as a download, never shown as HTML | U4 review item 10 | NFR-1.4 | US-22 | settles |
| R-27 | `tracker.md` is replaced in one step and never left half-written. Writes take turns, and a busy file is retried (the Windows fix) | U5 design R5.2; fix 2026-12-17 | new NFR-3.4 | US-22 | adds |
| R-28 | Live timing on the CPU-only teammate laptops was blocked by hardware. The real-paper run used a GPU machine, and the demo shows a tracker processed beforehand | Build and Test decision 2026-12-17 | NFR-2.1 | US-28 | changes |
| R-29 | SC-3 is measured on primary labels with thinking off. The thinking off/on comparison is dropped, and thinking off is accepted. An exact copy is rejected at upload, so a "redundant pair" needs a near-duplicate | Build and Test decisions 2026-12-17 | SC-3, §8 | US-25, US-29 | changes |
| R-30 | A-2 and A-3 are settled (values above; thinking through `reasoning_effort` none or medium) | U0, U2, U3 designs | A-2, A-3 | US-29 | settles |
| R-31 | The Windows `tracker.md` fix, the commit undoing its own writes, the reuse of paper IDs and the Model Client internals | U4, U5 designs | none | none | none (internal, covered by FR-11.2 and NFR-3.1) |

## Application design (Phase C1)

| ID | File | Change |
|---|---|---|
| D-1 | `component-methods.md` | Add what is missing: `check_ready`, `STOPPED`, `clean_filename` and `clean_question`, `group_evidence`, the schema version check, `storage/rules.py`, evaluation archiving |
| D-2 | `components.md` | Bring Model Client, Storage, Job Runner, Web and Evaluation in line with the final responsibilities |
| D-3 | `services.md` | Bring the Processor, Job Runner (`STOPPED`, start-up recovery, schema check, `tracker.md` at start-up) and Evaluation flows in line |
| D-4 | `component-dependency.md` | Web uses the Model Client's `check_ready`. The fake and real stores share `storage/rules.py` |
| D-5 | `unit-of-work.md`, `unit-of-work-dependency.md`, `unit-of-work-story-map.md` | Owners, reviewers and final status; story map checked against the stories changed above |
| D-6 | `application-design.md` | A combined copy frozen at 2026-11-24. Regenerate it from the four updated files, with its own "Key Design Decisions" and "Items Left for Functional Design" sections updated |

## Questions for the team (Phase C4)

| ID | Issue | Why it needs a decision |
|---|---|---|
| QA-1 | The checklist header says `DATA_DIR=eval-data`. It should say `RESEARCH_TRACKER_DATA_DIR=eval-data` | **Answered A (2026-12-17):** fixed in `evaluate/checklist.py`; the test now checks the full name |
| QA-2 | The progress page says "usually 6 to 11 minutes" | **Answered A (2026-12-17):** estimate removed from `poll.js`; only the elapsed time is shown |
