# U3 Comparison code-generation plan

## Status and scope

The user approved the U3 functional design with "looks good we can proceed" on 2026-12-15. Amber Wang owns and drives U3. Claire reviews U3. This plan is the single source of truth for U3 Code Generation. The user approved it on 2026-12-15 with "approved, move to the next step".

Implement the comparing step: the first-paper call, seeds, the capped tool loop with re-asks and trimming, the final tool-free call, the three read-only tools, label validation, the shared relevance criteria and the comparison prompts. Section creation, summaries, counts, saving, display and job retries stay in U4 and U5.

The three U3 design artifacts in `aidlc-docs/construction/u3_comparison/functional-design/` are the source of truth for behavior.

## Unit context

| Item | Detail |
|---|---|
| Primary stories | US-11 (first relevant paper starts the tracker), US-12 (see how a new paper relates), US-13 (keep a redundant paper), US-14 (off-topic papers set aside), US-15 (see related sections) |
| Supported stories | US-18 (citations on the label, shown by U5), US-29 (thinking setting covers comparison) |
| Depends on | U0 records, Settings, Model Client and `TrackerStore` interface. U1's `InMemoryPassages` and `embed_text`. U2's `Card`, `StepFailed`, `SOURCE_RULE` and `source_block` |
| Provides | `classify`, `ComparisonFailed`, the tool contract (names, arguments and result fields) |
| Used by | U4 (`classify`, `ComparisonFailed` in the Processor), U5 (store methods the tools read, label display) |
| Database entities | None. U3 saves nothing. `Classification` is unchanged |
| Not in U3 | Saving, section creation and summaries, counts, web display, job retries, the evaluation |

## Exact files

### Create application files

- research_tracker/agent/__init__.py
- research_tracker/agent/prompts.py (relevance criteria, system text, re-ask messages, views of cards, seeds, sections and passages)
- research_tracker/agent/validation.py (`CitationOutput`, `LabelOutput`, `InvalidOutput`, the lenient parser, `validate_classification`)
- research_tracker/agent/tools.py (`ToolBox` and the three tools)
- research_tracker/agent/comparison.py (`classify`, `classify_first`, `run_loop`, `final_call`, seeds, trimming)

### Modify application files

- research_tracker/errors.py (add `ComparisonFailed(StepFailed)`)
- research_tracker/settings.py (add `seed_count`, default 3, allowed 1 to 3)
- .env.example (add `RESEARCH_TRACKER_SEED_COUNT=3`)

### Create test files

- tests/u3_comparison/__init__.py
- tests/u3_comparison/conftest.py (fake store with saved sections and papers, new card and chunks, reply builders)
- tests/u3_comparison/test_validation.py
- tests/u3_comparison/test_validation_properties.py
- tests/u3_comparison/test_tools.py
- tests/u3_comparison/test_prompts.py
- tests/u3_comparison/test_first_paper.py
- tests/u3_comparison/test_loop.py
- tests/u3_comparison/test_final_call.py
- tests/u3_comparison/test_model_comparison.py (live, `model` marker)

### Modify existing test files

- tests/u0_foundation/test_settings.py (the new setting and its bounds)

### Modify documentation

- README.md (U3 test command, `seed_count`, replace the "will be implemented in U3" sentence)
- TechnicalDocument.md (the U3 live-check command)
- aidlc-docs/inception/application-design/component-methods.md (`ComparisonFailed`, `InvalidOutput`, the signature changes in `domain-entities.md`)
- aidlc-docs/construction/plans/u3_comparison-code-generation-plan.md
- aidlc-docs/aidlc-state.md
- aidlc-docs/audit.md

### Create implementation summaries

- aidlc-docs/construction/u3_comparison/code/implementation-summary.md
- aidlc-docs/construction/u3_comparison/code/verification-summary.md

No application code goes inside aidlc-docs. No papers, model weights or generated databases enter the repository. Amend this plan before creating any other file or changing a design decision.

## Step 1: Shared changes

- [x] `errors.py`: add `ComparisonFailed(StepFailed)`.
- [x] `settings.py`: add `seed_count` (default 3, at least 1, at most 3). Add it to `.env.example`.
- [x] `test_settings.py`: default, accepted bounds, and rejection of 0 and 4.

## Step 2: Validation (US-11 to US-15)

- [x] `validation.py`: the `CitationOutput` and `LabelOutput` records, and `InvalidOutput` carrying a reason code.
- [x] The lenient parser: strip a code fence, take the text from the first `{` to the last `}`, parse and validate.
- [x] `validate_classification(raw, seen, store, context)`: the eight rules and the per-kind rules in `business-rules.md`, in order. This covers clearing unused fields, setting the redundant section from the target, dropping the primary from the related list, cutting the reason to 300 characters and taking page numbers from the citable set. Then build the shared `Classification`.

## Step 3: Prompts (C-3)

- [x] `prompts.py`: the relevance criteria as one constant, the system texts for the first-paper call, the loop and the final call, and the fixed re-ask messages by reason code.
- [x] Views: compact new card, compact seed with the 300-character methods line, section list, question passages and retrieved passages. Findings are cut to 240 characters and passages to 600 characters, at word boundaries with "…". Quotes are never included.
- [x] Every piece of paper text goes through `source_block` from `quotes.py`, and system messages hold only fixed text.

## Step 4: Tools (US-12, US-14)

- [x] `tools.py`: `ToolBox(store, new_passages, client, settings, tracker_id)` with `specs` for the three tools and the citable set.
- [x] `search_passages`, `read_card` and `list_sections` with the argument limits and result fields in `domain-entities.md`. Saved scope and `read_card` use only relevant paper IDs.
- [x] `call(name, arguments)` raises `InvalidToolCall` for an unknown tool, arguments that are not a JSON object, unknown keys, wrong types or values out of range, and runs nothing.
- [x] Every returned passage and every finding reference on a returned card is added to the citable set and the retrieved list.

## Step 5: Comparing step (US-11, US-12, US-13, US-15)

- [x] `classify`: read the tracker, sections and relevant IDs, embed the question, pick the 2 question passages, then choose the first-paper path or the loop path.
- [x] `classify_first`: tool-free call with the `LabelOutput` schema, at most 3 attempts, then `ComparisonFailed`.
- [x] Seeds from `similar_cards` with `seed_count`, and the first-request fit check that drops the least similar seed while fewer than 3,000 bytes are left for tool results.
- [x] `run_loop`: the cap of `comparison_cap` calls, at most 3 tool calls per turn, re-asks up to 2 in a row, trimming of the oldest tool results to stubs, and the stop conditions in `business-logic-model.md`.
- [x] `final_call`: evidence with retrieved passages most recent first, cut to the budget, the `LabelOutput` schema, at most 3 attempts with the same messages, then `ComparisonFailed`.
- [x] Every comparison call uses the step name `comparing` and the Model Client's thinking setting.

## Step 6: Deterministic tests

- [x] `conftest.py`: a `FakeTrackerStore` with committed relevant and not-relevant papers, a new `Card` with and without findings, `InMemoryPassages` over synthetic chunks, and builders for text, JSON and tool-call replies.
- [x] `test_validation.py`: every rule and reason code in `business-rules.md`, and the lenient-parser cases.
- [x] `test_tools.py`: result fields, every `InvalidToolCall` case with nothing run, scope separation, no not-relevant paper ever returned, and the citable set updates.
- [x] `test_prompts.py`: identical relevance criteria in every path, no quotes in any view, no paper text in system messages, block markers removed, the cutting limits and the fixed re-ask wording.
- [x] `test_first_paper.py`: the path choice and the first-paper cases in `business-rules.md`.
- [x] `test_loop.py`: seeds, the fit check, counting, re-asks, the reset after a good turn, the tool-call limit, trimming and stubs that stay citable, and a label on the last allowed call.
- [x] `test_final_call.py`: runs only without a label, evidence order and budget, same messages on retry, at most cap + 3 calls in total, and `ComparisonFailed`.
- [x] Thinking setting: comparison calls send `reasoning_effort` `none` by default and `medium` when on.

## Step 7: Property test

- [x] `test_validation_properties.py`: for generated citable sets and `LabelOutput` values, validation never accepts a citation outside the set. Shrinking stays on, and the seed 5940 is used. Advisory under PBT Partial.

## Step 8: Live model tests

- [x] `test_model_comparison.py`, marked `model`, with the three checks in `business-logic-model.md`, each with thinking off and on:
  - structured tool calls
  - classification JSON in text, 10 runs per mode, failing if more than 2 are unreadable by the lenient parser
  - a full `classify` on two small fixture papers within cap + 3 calls
- [x] If a live check fails, stop and report the result for a decision. Do not build a fallback.
  - Result on 2026-12-15: check 2 (JSON, 0 and 1 of 10 messy) and check 3 (full loop, 1 call each) passed in both modes. Check 1 (structured tool calls) passed with thinking off and failed with thinking on: the model labeled instead of calling a tool, although a plain "call the tool" prompt gave structured tool calls 3 of 3. Implementation stopped. The decision is asked in `u3_comparison-live-check-questions.md`.
- [x] Step 9 checks that need no model, run while waiting: `uv run pytest --hypothesis-seed=5940` gave 333 passed and 17 deselected. Ruff formatting, `git diff --check` and the source-style checks are clean.

## Step 8a: Live-check amendment

Added on 2026-12-15 after the decision in `u3_comparison-live-check-questions.md`. Files are unchanged from the inventory above, plus `requirements.md` and `stories.md` for FR-6.3 and US-12.

- [x] `comparison.py`: a loop label is accepted only after at least one successful tool lookup. Otherwise the turn fails with `no_lookup` and is re-asked. `prompts.py`: the loop system and user messages ask for a lookup first, and the `no_lookup` re-ask text is added. The first-paper and final calls are unchanged.
- [x] Deterministic tests: add a lookup turn to the 10 tests that labeled on the first loop call. New tests for a label before a lookup, a refused tool call not counting, labels that never follow a lookup ending in the final call, and the prompt wording.
- [x] Design updates in the three U3 design documents. FR-6.3 and US-12 gain the lookup rule.
- [x] Rewrite live check 1 to test only the tool-call format, and make check 3 require at least 2 calls and record tool turns. Rerun only checks 1 and 3.
  - Result: checks 1 and 3 passed with thinking off and on. Check 3 used 3 calls with 1 tool turn in each mode.

## Step 9: Run checks

- [x] Run `uv sync --locked`, `uv run pytest --hypothesis-seed=5940` and `uv run pytest -m model --hypothesis-seed=5940`. Record tests that cannot run as not run, never as passed.
- [x] Format the new files with ruff. Check lowercase and necessary comments only, no semicolons or em dashes in Python source, simple readable code, and `git diff --check`.

## Step 10: Documents and review

- [x] Update `component-methods.md`, README and TechnicalDocument as listed above.
- [x] Write the implementation and verification summaries with real results only.
- [x] Update plan checkboxes, state and audit. Present the generated code for approval. Do not commit or push without instruction.

## Story traceability

| Story | Steps |
|---|---|
| US-11 | 2, 3, 5 (`classify_first`), 6 (`test_first_paper.py`) |
| US-12 | 2, 3, 4, 5 (loop and final call), 6, 8 |
| US-13 | 2 (redundant rules), 6 (`test_validation.py`) |
| US-14 | 4 (relevant-only tools), 5 (seeds), 6 (`test_tools.py`, `test_loop.py`) |
| US-15 | 2 (related-section rules), 6 |

## Extension coverage

| Rule | Planned evidence |
|---|---|
| PBT-02 | Not applicable: U3 changes no shared record shape |
| PBT-03 | Advisory: the citable-set property in Step 7 |
| PBT-07 | Generators for citable sets and label outputs in Step 7 |
| PBT-08 | Shrinking on, seed 5940 |
| PBT-09 | Hypothesis with pytest |

Other PBT rules stay advisory under partial mode. The Security and Resiliency extensions stay disabled. C-3 prompt safety and the local-only rules still apply.

## Result

All steps are complete. The user approved the generated U3 code on 2026-12-15 with "continue".

## Next gate

Request Changes to revise this plan, or Continue to Next Stage to approve this exact file inventory and step order. Approval permits U3 code generation. It does not approve the generated code.
