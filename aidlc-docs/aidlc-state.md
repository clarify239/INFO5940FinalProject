# AI-DLC State Tracking

## Project Information

- **Project Name**: Research Tracker
- **Project Type**: Greenfield
- **Start Date**: 2026-11-24T01:16:21Z
- **Current Stage**: CONSTRUCTION - U4 Summaries, Coverage, Export, Evaluation and Integration Functional Design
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
- [ ] U4 Summaries, Coverage, Export, Evaluation and Integration: Functional Design [ ] · Code Generation [ ] · Owner: to be assigned
- [ ] U5 Interface and Persistence: Functional Design [ ] · Code Generation [ ] · Owner: to be assigned

### OPERATIONS PHASE

- [ ] Operations - PLACEHOLDER

## Current Status

- **Lifecycle Phase**: CONSTRUCTION
- **Current Stage**: U4 Functional Design (planning questions)
- **Next Stage**: Answer the U4 functional-design questions, then review and approve the U4 design
- **Status**: U0, U1, U2 and U3 complete. All 133 implemented U0/U1 tests passed, including seven live-model checks. U1 generated code approved on 2026-12-15. U2 functional design approved on 2026-12-15. U2 code-generation plan approved on 2026-12-15. U2 code generated: 225 deterministic tests and 11 live-model tests passed. The live-check decision changed the budget to bytes divided by 2 with check codes and split-and-redo. U2 generated code approved on 2026-12-15. U3 functional-design plan created with 18 questions on 2026-12-15. All 18 and both clarification questions answered. U3 functional design approved on 2026-12-15. U3 code-generation plan approved on 2026-12-15. U3 Steps 1 to 7 implemented: 105 U3 tests pass, full suite 333 passed. Live check 1 failed with thinking on (model labeled without calling tools); the user chose to require one lookup before a loop label. After Step 8a: 337 deterministic tests passed, and live checks 1 and 3 passed in both thinking modes. U3 generated code approved on 2026-12-15. U4 functional design started.

## Final-project continuation

The latest final-project directions require one shared workflow and one driver at a time. Finish each unit's design, code plan, implementation and review before proceeding to the next. The earlier November parallel-work dates are historical planning assumptions, not evidence of completed work. Current intended order is U0, U1, U2, U3, U4, U5, followed by integrated Build and Test.

Stop after Build and Test. Operations is not required. Preserve the accepted local MVP until the team explicitly approves a scope change. Every code or design change must be checked for impact on requirements and stories. The completed product must be exercised on each teammate's laptop, with one fresh setup check before submission.

The U0 transfer is present in /Users/nicolelin/INFO5940FinalProject. Its rebased U0 commit is daa9993, following 41fe227. This session prepares changes in the writable checkout for transfer to the original.

## Open follow-ups

- Confirm named owners for U4 and U5 and reviewers for U4 and U5. Amber Wang owns U2 and U3. Claire Cheng (cqc6) reviews U2 and U3, and finished both reviews on 2026-12-15 (approved with follow-ups; see `review-notes.md` in each unit's `code/` folder). U0 and U1 are owned by Nicole Lin. Amber Wang reviewed U1. U0 had whole-team freeze review.
- Select evaluation papers and independent manual labels.
- U4 Functional Design: the evaluation must compare thinking off and on for comparison labels (SC-3) and timing. Decided on 2026-12-15 when Q2 A and Q16 A were kept for U3.
- Claire's U2 review follow-ups (2026-12-15, recorded only): (1) Build and Test reports whether split-and-redo ran on real papers; (2) a paper with no relevant findings still returns 1 to 2 quotes and will likely show "Not verified", so expect it in the demo; (3) the README "Current implementation" section and the status line above are out of date (U1 "under review", 133 tests). Claire will report separately a U1 failure, `test_preflight_is_read_only` (Chroma "Nothing found on disk"), seen on Windows.
- Claire's U3 review follow-ups (2026-12-15, recorded only): (1) correct `business-logic-model.md` step 2, which says question passages are always picked while the loop section and code use them only when the new card has no findings; (2) Build and Test must run `classify` against U5's real store, since U3 is tested only with `FakeTrackerStore`; (3) demo timing is a constraint for U4 and U5 design: one upload takes about 6 to 11 minutes with thinking off, and the demo is 5 to 7 minutes.
- Complete fresh-laptop setup and later full-product evaluation.
- Account for the embedding runner's observed 2048-token context during U1 design.

Earlier stage history and test attempts remain in audit.md. U2 through U5 and integrated Build and Test remain pending. Operations is not required.
