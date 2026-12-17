# AI-DLC State Tracking

## Project Information

- **Project Name**: Research Tracker
- **Project Type**: Greenfield
- **Start Date**: 2026-11-24T01:16:21Z
- **Current Stage**: CONSTRUCTION - U5 Interface and Persistence Code Generation complete, awaiting generated-code approval
- **AI-DLC Version**: v1.0.1
- **MVP Deadline**: 2026-12-16

## Input Documents

- `VisionDocument.md` (product vision, MVP scope, open questions)
- `TechnicalDocument.md` (technical environment, prohibited libraries, security basics)
- `README.md` (team, LLM rationale, collaboration plan)

## Workspace State

- **Existing Code**: Yes, approved U0 Foundation and tests
- **Programming Languages**: Python 3.12
- **Build System**: uv with `pyproject.toml` and `uv.lock`
- **Project Structure**: `research_tracker/`, `tests/` and `aidlc-docs/`
- **Reverse Engineering Needed**: No
- **Workspace Root**: repository root of the active checkout
- **Rule Details Directory**: `.aidlc-rule-details/` (repository root)

## Code Location Rules

- **Application Code**: Workspace root (NEVER in aidlc-docs/)
- **Documentation**: aidlc-docs/ only
- **Structure patterns**: See code-generation.md Critical Rules

## Extension Configuration

| Extension | Enabled | Decided At |
|---|---|---|
| Security Baseline | No | Requirements Analysis |
| Property-Based Testing | Partial (PBT-02, PBT-03, PBT-07, PBT-08, PBT-09 blocking; others advisory) | Requirements Analysis |
| Resiliency Baseline | No | Requirements Analysis |

Note: Security Baseline is off, but the security rules in `TechnicalDocument.md` Section 5 remain project requirements.

## Execution Plan Summary

- **Total Stages**: 13 (plus Operations placeholder)
- **Stages to Execute**: Workspace Detection, Requirements Analysis, User Stories, Workflow Planning, Application Design, Units Generation, Functional Design (per unit), Code Generation (per unit), Build and Test
- **Stages to Skip**: Reverse Engineering (greenfield); NFR Requirements (tech stack and NFRs already fixed by TechnicalDocument.md and requirements.md); NFR Design (NFR Requirements skipped); Infrastructure Design (local-only, no cloud)

## Stage Progress

### INCEPTION PHASE

- [x] Workspace Detection
- [-] Reverse Engineering (SKIPPED - greenfield)
- [x] Requirements Analysis (approved)
- [x] User Stories (approved)
- [x] Workflow Planning (approved)
- [x] Application Design - EXECUTE (approved)
- [x] Units Generation - EXECUTE (approved)

### CONSTRUCTION PHASE

- [ ] Functional Design - EXECUTE (per unit)
- [-] NFR Requirements - SKIP
- [-] NFR Design - SKIP
- [-] Infrastructure Design - SKIP
- [ ] Code Generation - EXECUTE (per unit)
- [ ] Build and Test - EXECUTE

### Per-Unit Progress (one line per unit; each owner edits only their line)

- [x] U0 Foundation: Functional Design [x] · Code Generation [x] · Owner: Nicole Lin
- [x] U1 PDF and Retrieval: Functional Design [x] · Code Generation [x] · Owner: Nicole Lin · Reviewer: Amber Wang
- [x] U2 Paper Cards: Functional Design [x] · Code Generation [x] · Owner: Amber Wang · Reviewer: Claire Cheng (cqc6) (review complete 2026-12-15, approved with follow-ups)
- [x] U3 Comparison: Functional Design [x] · Code Generation [x] · Owner: Amber Wang · Reviewer: Claire Cheng (cqc6) (review complete 2026-12-15, approved with follow-ups)
- [x] U4 Summaries, Coverage, Export, Evaluation and Integration: Functional Design [x] (approved 2026-12-16 by Claire Cheng as U4 owner on behalf of the team) · Code Generation [x] (plan approved 2026-12-16 with the eval-papers change; generated code approved 2026-12-16) · Owner: Claire Cheng (cqc6) · Reviewer: Amber Wang (review complete 2026-12-16, approved with follow-ups)
- [ ] U5 Interface and Persistence: Functional Design [x] (approved 2026-12-16 by owner Monisha Bommu; Tianran Song's review still to be recorded) · Code Generation [ ] (plan approved 2026-12-16; implementation generated, awaiting generated-code approval) · Owner: Monisha Bommu (mrb359), named 2026-12-16 · Reviewer: Tianran Song (ts667), named 2026-12-16

### OPERATIONS PHASE

- [ ] Operations - PLACEHOLDER

## Current Status

- **Lifecycle Phase**: CONSTRUCTION
- **Current Stage**: U5 code generation complete, awaiting generated-code approval
- **Next Stage**: U5 review, then integrated Build and Test
- **Status**: U0 through U4 are complete. U5 implements SQLite, files, web routes, pages, polling and lifecycle work. On 2026-12-16, at the owner's request, the route, page, lifecycle and readiness tests were brought up to the plan's scope (51 new tests). The new tests found two error-table defects (unknown routes and bad path IDs), and both are fixed. US-18 label evidence is now grouped by paper. The deterministic suite gives 720 passed, 2 skipped and 18 deselected with `uv run pytest --hypothesis-seed=5940`, repeated three times. The scripted route-to-store end-to-end test passes. The implementation summary lists 10 route and web deviations: 4 are fixed, and none of the open ones affects a story. Live Ollama tests, Windows CI execution, real-paper evaluation and the manual browser check remain pending.

## Final-project continuation

The latest final-project directions require one shared workflow and one driver at a time. Finish each unit's design, code plan, implementation and review before proceeding to the next. The earlier November parallel-work dates are historical planning assumptions, not evidence of completed work. Current intended order is U0, U1, U2, U3, U4, U5, followed by integrated Build and Test.

Stop after Build and Test. Operations is not required. Preserve the accepted local MVP until the team explicitly approves a scope change. Every code or design change must be checked for impact on requirements and stories. The completed product must be exercised on each teammate's laptop, with one fresh setup check before submission.

The U0 transfer is present in /Users/nicolelin/INFO5940FinalProject. Its rebased U0 commit is daa9993, following 41fe227. This session prepares changes in the writable checkout for transfer to the original.

## Open follow-ups

- U5 owner Monisha Bommu and reviewer Tianran Song (ts667), both named 2026-12-16. Amber Wang owns U2 and U3. Claire Cheng (cqc6) reviews U2 and U3, and finished both reviews on 2026-12-15 (approved with follow-ups; see `review-notes.md` in each unit's `code/` folder). U0 and U1 are owned by Nicole Lin. Amber Wang reviewed U1. U0 had whole-team freeze review.
- Select evaluation papers and independent manual labels. The papers are not stored in the repo (copyrighted and large): each teammate puts the PDFs in a git-ignored `eval-papers/` folder at the repo root (`--papers DIR` overrides it), and only the small label file `tests/fixtures/eval/labels.json` is committed. The team must agree how the PDFs are shared, outside git (decided 2026-12-16).
- U4 Functional Design: the evaluation must compare thinking off and on for comparison labels (SC-3) and timing. Decided on 2026-12-15 when Q2 A and Q16 A were kept for U3.
- Claire's U2 review follow-ups (2026-12-15, recorded only): (1) Build and Test reports whether split-and-redo ran on real papers; (2) a paper with no relevant findings still returns 1 to 2 quotes and will likely show "Not verified", so expect it in the demo; (3) the README "Current implementation" section and the status line above are out of date (U1 "under review", 133 tests). Claire will report separately a U1 failure, `test_preflight_is_read_only` (Chroma "Nothing found on disk"), seen on Windows.
- Claire's U3 review follow-ups (2026-12-15, recorded only): (1) correct `business-logic-model.md` step 2, which says question passages are always picked while the loop section and code use them only when the new card has no findings; (2) Build and Test must run `classify` against U5's real store, since U3 is tested only with `FakeTrackerStore`; (3) demo timing is a constraint for U4 and U5 design: one upload takes about 6 to 11 minutes with thinking off, and the demo is 5 to 7 minutes.
- U1 follow-up (2026-12-15): `test_preflight_is_read_only` in `tests/u1_pdf_retrieval/test_passages.py` failed once on Claire's Windows laptop, on the first full-suite run after setup, on the checkout before U3 (225 tests, `--hypothesis-seed=5940`), with `chromadb.errors.InternalError: Error creating hnsw segment reader: Nothing found on disk`. It came from `_check_dimensions` in `research_tracker/storage/passages.py` (`collection.get(limit=1, include=["embeddings"])` right after a paper was added). It was not reproduced: 10 runs of `test_passages.py` (11 passed each) and 3 full-suite runs (337 passed, 17 deselected each) on the same Windows 11 machine all passed. No code or design change was made. Likely cause, not confirmed: timing (the vector not yet on disk when read back), possibly antivirus scanning on the first run. Watch it during Build and Test and on the demo laptop, because U5 will call `add_paper` on real uploads.
- Amber Wang's U4 review follow-ups (2026-12-16; see `u4_summaries_integration/code/review-notes.md`). Items 1 and 2 are implemented in the current worktree and covered by tests: prior reports, hand-ticked checklists and timing logs are archived between runs, and unexpected per-paper errors are logged/reported without stopping the evaluation. Claire Cheng's review is still needed. Remaining recorded items: (3) `adds_to` `with_filename` is not compared; (4) `clear_eval_folder` checks only the folder name; (5) a paper queued at `stop()` never gets `finish_job` (U5 owner to note); (6) to (8) nits in prompt wording, footnote names and quote-line parsing; (9) README line 40 is out of date; (10) U5 must escape `tracker.md` text if it shows it as HTML.
- Complete fresh-laptop setup and later full-product evaluation.
- Account for the embedding runner's observed 2048-token context during U1 design.

Earlier stage history and test attempts remain in audit.md. U4, U5 and integrated Build and Test remain pending. Operations is not required.

## U4 design follow-ups (2026-12-16)

- Owners: Claire Cheng (cqc6) owns U4. Amber Wang is the U4 reviewer (named 2026-12-16; review complete 2026-12-16, approved with follow-ups). Monisha Bommu (mrb359) owns U5 (named 2026-12-16); Tianran Song (ts667) reviews U5 (named 2026-12-16). The U5 owner must review the commit-failure design (`commit` removes its own partial writes; the Processor does not call `cleanup_uncommitted` mid-run).
- U2 change for Amber Wang to review: optional `on_detail` callback on `write_card` ("card batch N of M"). Shared changes for U5 and others to review: `ProcessingFailed.step/message`, `JobStatus.detail`, `TimingRecord.paper_label`, optional `on_detail` and `should_stop` on `process`, `render_markdown(view, passages)` with `cited_passages`.
- Interpretation to confirm at design approval: redundant papers cause no summary or overview rewrite (Q2 A and Q3 A reasoning).
- Label file: the team must name who writes the labels and who reviews them before the evaluation run in Build and Test. Evaluation papers are still to be selected, and they live only in the git-ignored `eval-papers/` folder (never in the repo). The label file `tests/fixtures/eval/labels.json` is committed and holds filenames only.
- U4 design approved 2026-12-16 with the four beyond-answer calls accepted. Still open: U5 owner's review of the commit-failure design once named; Amber Wang reviewed U4, including the `write_card` `on_detail` change and the prompt guard wording, on 2026-12-16 and approved with follow-ups (see Open follow-ups).
