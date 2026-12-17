# Plan: carry final design changes back to requirements and user stories

## Why

The code is final and tested, and Build and Test is approved. `requirements.md` and `stories.md` were last changed on 2026-12-15, during U3 code generation (`dedc9c0`). The inception application-design files are older still: most date from 2026-11-24, and `unit-of-work.md` was last changed in `dedc9c0`. Since then, the U4 and U5 designs, their code-generation changes, the review follow-ups and the Build and Test decisions have added or changed behavior that the upper documents do not show. This plan finds those changes and records them in order: unit design, then application design, then requirements, then user stories.

**Rules for the whole plan**
- The code does not change. This is documentation only.
- Each edit gets a source tag in the existing style, for example `[U5 design Q9]` or `[Build and Test decision 2026-12-17]`.
- A change that would alter the approved MVP scope is not edited in. It goes to a question for the team, as the state file requires.
- Test results stay in `build-and-test-summary.md`. Requirements record decisions, not outcomes.

## Steps

### Phase A: Find the changes (read only)

- [x] **A1. Build the change inventory, one unit at a time (U0 to U5).** For each unit, read:
  - the `functional-design/` files: business rules, business logic model, domain entities, and frontend components where present
  - the `code/` summaries: implementation summary, verification summary, review notes
  - the answered design and code-generation plan questions in `construction/plans/`
  - the unit's decisions in `audit.md`

  Record every item that differs from, adds to, or settles something in `requirements.md` or `stories.md`.
- [x] **A2. Add the cross-unit decisions:**
  - the shared interface changes: `ProcessingFailed.step` and `message`, `JobStatus.detail`, `on_detail`, `should_stop`, `check_ready()`, `render_markdown` with `cited_passages`
  - the Build and Test decisions: qwen3:8b kept, thinking off accepted, the SC-3 thinking off/on comparison not run, the timeout guidance, an exact duplicate rejected before labelling, and the Windows `tracker.md` write fix
  - the closed review items, which were accepted as known limitations
- [x] **A3. Check each design file against the final code** for the items in A1, so the design that gets carried upward matches what was built. Known example: Claire Cheng's U3 review item 1, step 2 of `business-logic-model.md`.
- [x] **A4. Write the inventory** to `aidlc-docs/construction/design-backpropagation-inventory.md` as one table:

  | ID | Change | Source (file and decision) | Affects (FR, NFR, SC, assumption) | Affects (stories) | Kind | Proposed edit |
  |---|---|---|---|---|---|---|

  The Kind values are:
  - *settles*: a value that was to be "set in design", such as the A-2 cap, chunk size, batch size or quote length
  - *adds*: a new rule
  - *changes*: different from the requirement
  - *conflicts*: the design contradicts a requirement or story
  - *scope*: would change the MVP scope, so it needs the team

### Phase B: Fix the unit design files

- [x] **B1.** Wherever a unit's design differs from the final code (found in A3), correct the design file. Tag it `[final code, 2026-12-17]` and note it in that unit's implementation summary.

### Phase C: Carry the changes upward, layer by layer

- [x] **C1. Application design** (`inception/application-design/`): update the component methods, services, component dependencies, unit of work and the unit-to-story map for interfaces and responsibilities that changed. This is included only if Question 1 is answered A.
- [x] **C2. Requirements** (`inception/requirements/requirements.md`):
  - edit the FR, NFR and SC items in place, with source tags
  - settle the Section 9 assumptions that design and testing decided, such as A-2 and A-3
  - add a short change log at the end (Question 3)
- [x] **C3. User stories** (`inception/user-stories/stories.md` and `personas.md` if needed): update the acceptance criteria that follow from the C2 changes, and the story-to-requirement references.
- [x] **C4. Scope questions:** put every *scope* or *conflicts* item that is not settled into `construction/plans/design-backpropagation-questions.md`, and leave those items out of the edits until they are answered.

### Phase D: Check and close

- [x] **D1. Traceability check:**
  - every FR, NFR or SC ID cited in a story or design file exists
  - every changed requirement has been checked against the stories that cite it
  - every inventory row is marked done, deferred to a question, or no change needed
- [x] **D2. Content validation:** check the syntax of any Mermaid or ASCII diagram that was edited (`common/content-validation.md`).
- [ ] **D3.** Update `aidlc-state.md`, log in `audit.md`, and present the result for approval.
- [ ] **D4.** After approval, commit on the `build-and-test-results` branch. Do not push.

## Questions before starting

## Question 1
How far up should changes be carried?

A) Unit design, then the inception application-design files, then requirements, then user stories. The full chain, so no layer in between is left out of date (recommended)

B) Unit design, then requirements and user stories only. The application-design files stay as historical design

C) Other (please describe after [Answer]: tag below)

[Answer]: A. Every document should match what we built. If we skip the application-design files, they'd still describe the old design and contradict the requirements.

## Question 2
When a unit's design file and the final, tested code disagree, which wins?

A) The code. Correct the design file to match it and tag the change (recommended: the code is what was tested and evaluated)

B) Neither. Only list the disagreement in the inventory and leave both as they are

C) Other (please describe after [Answer]: tag below)

[Answer]: A. The code is what we tested and evaluated, so it's the true version. The design file should be corrected to match it, with a tag so the change is visible.

## Question 3
How should the history of requirement changes be kept?

A) Edit in place with source tags (the existing style), plus a short "Changes after design" log at the end of `requirements.md` (recommended)

B) Edit in place with source tags only

C) Leave `requirements.md` untouched and write every change in a separate addendum file

D) Other (please describe after [Answer]: tag below)

[Answer]: A. This keeps the style we already use. The short log at the end lets a reader see everything that changed after design without searching the whole file.

## Question 4
Should items the team already decided after testing go into the requirements? These are: thinking off as the setting, the SC-3 thinking off/on comparison dropped, and the label target applied to primary labels only.

A) Yes. Record them as decisions in the requirements and success criteria, tagged `[Build and Test decision 2026-12-17]`, with the measured results left in the Build and Test summary (recommended)

B) No. Requirements describe the original intent only, and the decisions stay in the state file and the summary

C) Other (please describe after [Answer]: tag below)

[Answer]: A. These are decisions we made based on test results, so the requirements should say what the app does now. The measured numbers stay in the Build and Test summary.
