# U2 Paper Cards code-generation plan

## Status and scope

The user approved the U2 functional design with "continue to next stage" on 2026-12-15. Amber Wang owns and drives U2. The U2 reviewer is to be assigned. This plan is the single source of truth for U2 Code Generation. It is not yet approved.

Implement card writing, quote checking with one replacement, the shared-contract changes from the design, and the Model Client budget change. Saving cards, labels, routes, jobs and the evaluation stay in their later units.

The three U2 design artifacts in `aidlc-docs/construction/u2_paper_cards/functional-design/` are the source of truth for behavior.

## Unit context

| Item | Detail |
|---|---|
| Primary stories | US-09 (read a cited card), US-10 (see which quotes were checked) |
| Supported stories | US-02 (Model Client uses the settings), US-26 and US-27 (U4 uses `check_quote` and statuses), US-29 (thinking setting covers cards) |
| Depends on | U0 records, Settings and Model Client. U1's `Chunk` contract (one page per chunk, at most 1200 bytes) |
| Provides | `write_card`, `normalize`, `check_quote`, `check_with_replacement`, `quote_warning`, `card_note`, `StepFailed` |
| Used by | U3 (`Card`), U4 (`write_card`, `check_quote`, `StepFailed`), U5 (display texts, saved `Card` shape) |
| Database entities | None. U2 saves nothing. The changed `Card` shape affects U5's schema later |
| Not in U2 | Saving, labels, web display, evaluation, job retries |

## Exact files

### Create application files

- research_tracker/quotes.py
- research_tracker/cards.py

### Modify application files

- research_tracker/models.py
- research_tracker/errors.py
- research_tracker/settings.py
- research_tracker/model_client/base.py
- research_tracker/model_client/ollama.py
- .env.example

### Create test files

- tests/u2_paper_cards/__init__.py
- tests/u2_paper_cards/conftest.py
- tests/u2_paper_cards/strategies.py
- tests/u2_paper_cards/test_normalize.py
- tests/u2_paper_cards/test_check_quote.py
- tests/u2_paper_cards/test_quote_properties.py
- tests/u2_paper_cards/test_replacement.py
- tests/u2_paper_cards/test_cards.py
- tests/u2_paper_cards/test_model_cards.py

### Modify existing test files

- tests/conftest.py
- tests/u0_foundation/strategies.py
- tests/u0_foundation/test_models.py
- tests/u0_foundation/test_settings.py
- tests/u0_foundation/test_ollama_transport.py

### Modify documentation

- README.md
- TechnicalDocument.md
- aidlc-docs/inception/requirements/requirements.md
- aidlc-docs/inception/user-stories/stories.md
- aidlc-docs/inception/application-design/component-methods.md
- aidlc-docs/construction/plans/u2_paper_cards-code-generation-plan.md
- aidlc-docs/aidlc-state.md
- aidlc-docs/audit.md

### Create implementation summaries

- aidlc-docs/construction/u2_paper_cards/code/implementation-summary.md
- aidlc-docs/construction/u2_paper_cards/code/verification-summary.md

No application code goes inside aidlc-docs. No papers, model weights or generated databases enter the repository. Amend this plan before creating any other file or changing a design decision.

## Step 1: Shared contract changes

- [ ] `models.py`: limit `Metadata` to `title`, `authors` and `year`. Give `CardOutput` and `Card` required nonblank `methods` and `limitations`, 0 to 5 `findings`, and `no_findings_reason` with a validator: required when there are no findings, `None` otherwise. Blank or "unavailable" methods and limitations are rejected.
- [ ] `errors.py`: add `StepFailed(RuntimeError)`.
- [ ] `settings.py`: add `embedding_input_bytes` (default 2048, at most 2048) and a check that it is at least `chunk_bytes`. Add it to `.env.example`.
- [ ] Update the card fixture in `tests/conftest.py`, the card strategy in `tests/u0_foundation/strategies.py`, and `tests/u0_foundation/test_models.py` for the new card rules. Add a test for each new rule. Extend `test_settings.py` for the new setting.

## Step 2: Model Client budget

- [ ] `model_client/base.py`: add `estimate_tokens(payload)`, the serialized UTF-8 bytes divided by 3 and rounded up, so `cards.py` and the client measure requests the same way.
- [ ] `model_client/ollama.py`: `chat` rejects a request whose estimate is over `input_budget`. `embed` checks each text's raw bytes against `embedding_input_bytes`. The thinking mapping is unchanged.
- [ ] `test_ollama_transport.py`: test accept and reject at the exact boundary for chat, and the separate embedding limit.

## Step 3: Quote checking (US-10)

- [ ] `quotes.py`: `normalize` with the six steps in `business-rules.md`, in order.
- [ ] `check_quote`: `too_short` first, then page range, then a word-boundary match on the cited page only.
- [ ] `check_with_replacement`: one request at most, with the save rules for `replaced` and the empty-context skip from the design.
- [ ] `quote_warning` and `card_note` with the exact fixed wording.
- [ ] Replacement prompt as a plain Python string with marked source blocks (C-3).

## Step 4: Card writer (US-09)

- [ ] `cards.py`: the internal output records `MetadataOutput`, `NoteFinding`, `BatchNotes`, `SynthesisFinding` and `SynthesisOutput`.
- [ ] Prompts for the metadata, notes and synthesis calls as plain strings. Paper text and the question go in marked blocks, and block markers inside paper text are removed.
- [ ] Batch planning with `estimate_tokens`, and the full, reduced or `StepFailed` cap choice, all made before the first notes call.
- [ ] Code-side shortening of notes fields at word boundaries. Unknown chunk IDs dropped. `PassageRef` built from real chunks with `paper_id="NEW"`.
- [ ] Final validation into `CardOutput`, raising `StepFailed` on invalid output. Then the quote checks with the replacement context rules, returning a `Card`.

## Step 5: Deterministic tests

- [ ] `conftest.py`: synthetic pages and chunks, plus helpers that script the fake model's replies.
- [ ] `test_normalize.py` and `test_check_quote.py`: every NFR-4.6 hard case listed in `business-rules.md`.
- [ ] `test_replacement.py`: each replacement outcome, including no call when the quote is already verified and no call for empty context.
- [ ] `test_cards.py`: call order and count, budget-bound batches, cap levels, shortening, every card validation rule, prompt safety, the display texts, and `reasoning_effort` following the thinking setting.

## Step 6: Property tests

- [ ] `strategies.py`: reusable generators for page text, and for page sets whose quoted runs appear on only one page.
- [ ] `test_quote_properties.py`: the eight properties in `business-rules.md`, including the cross-page property.
- [ ] Shrinking stays on, and the existing seed 5940 is used.

## Step 7: Live model tests

- [ ] `test_model_cards.py`, marked `model`, with the four checks in `business-logic-model.md`:
  - schema output with thinking off
  - schema output with thinking on
  - the ÷ 3 estimate against Ollama's reported prompt tokens
  - context size
- [ ] If a live check fails, stop and report the result for a decision. Do not build a fallback.

## Step 8: Run checks

- [ ] `uv` is not installed in this session's environment. Tests run with `uv sync --locked`, `uv run pytest --hypothesis-seed=5940` and `uv run pytest -m '' --hypothesis-seed=5940` in a terminal that has `uv` and a running Ollama. Ask before installing `uv` here. If tests cannot run, record them as not run rather than passing.
- [ ] Check syntax, lowercase and necessary comments only, no semicolons or em dashes in Python source, simple readable code and `git diff --check`.

## Step 9: Documents and review

- [ ] Update FR-4.2 and US-09 for 0 to 5 findings, the no-findings reason and "Not stated in the paper". Add `quote_warning`, `card_note` and `StepFailed` to `component-methods.md`. Add the new setting and the budget rule to README and TechnicalDocument.
- [ ] Write the implementation and verification summaries with real results only.
- [ ] Update plan checkboxes, state and audit. Present the generated code for approval. Do not commit or push without instruction.

## Extension coverage

| Rule | Planned evidence |
|---|---|
| PBT-02 | Round trip of the changed `Card` through the updated U0 strategy |
| PBT-03 | The eight `normalize` and `check_quote` properties |
| PBT-07 | Reusable page and unique-run generators |
| PBT-08 | Shrinking on, seed 5940 |
| PBT-09 | Hypothesis with pytest |

Other PBT rules stay advisory under partial mode. The Security and Resiliency extensions stay disabled. C-3 prompt safety and the local-only rules still apply.

## Next gate

Request Changes to revise this plan, or Continue to Next Stage to approve this exact file inventory and step order. Approval permits U2 code generation. It does not approve the generated code.
