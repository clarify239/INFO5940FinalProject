# U3 Comparison implementation summary

## Status

Amber Wang owns U3. Claire Cheng (cqc6) reviews U3 and finished the review on 2026-12-15: approved with follow-ups (see `review-notes.md`). Code generated on 2026-12-15 under `u3_comparison-code-generation-plan.md`, including Step 8a from the live-check decision. The user approved the generated code on 2026-12-15 with "continue". The code was committed in `dedc9c0` ("u3 implementation").

U3 implements the comparing step for US-11 to US-15: the first-paper call, seeds, the capped tool loop, the final tool-free call, the three read-only tools, label validation and the comparison prompts. Saving labels, creating sections, summaries, counts, display and job retries stay in U4 and U5.

## Files

### Created

| File | Contents |
|---|---|
| `research_tracker/agent/__init__.py` | Package marker |
| `research_tracker/agent/prompts.py` | Shared relevance criteria, system texts for the first-paper call, loop and final call, fixed re-ask messages, and the compact views of cards, seeds, sections and passages. All paper text goes through `source_block` |
| `research_tracker/agent/validation.py` | `CitationOutput`, `LabelOutput`, `LabelContext`, `InvalidOutput`, the lenient parser and `validate_classification` |
| `research_tracker/agent/tools.py` | `ToolBox` with `search_passages`, `read_card` and `list_sections`, their specs, argument checks and the citable set |
| `research_tracker/agent/comparison.py` | `classify`, `classify_first`, `run_loop`, `final_call`, seed fitting, trimming, the lookup rule and `Evidence` |
| `tests/u3_comparison/` | `conftest.py`, 7 deterministic test files, 1 property test file and 1 live test file |

### Modified

| File | Change |
|---|---|
| `research_tracker/errors.py` | `ComparisonFailed(StepFailed)` |
| `research_tracker/settings.py`, `.env.example` | `seed_count`, default 3, allowed 1 to 3 |
| `tests/u0_foundation/test_settings.py` | Default and bounds of `seed_count` |
| `README.md`, `TechnicalDocument.md` | U3 section, test commands, history trimming |
| `component-methods.md` | `ComparisonFailed`, the signature changes and the tool limits |
| `requirements.md` (FR-6.3), `stories.md` (US-12) | The lookup rule from the live-check decision |

## Behavior

- **No sections:** one tool-free call with a JSON schema, labels limited to New angle or Not relevant. It cites the new card's findings or the 2 new-paper chunks closest to the question. At most 3 attempts, then `ComparisonFailed`.
- **Loop:**
  - Up to `seed_count` seeds, least similar dropped until 3,000 bytes stay free for tool results.
  - A cap of `comparison_cap` calls (6), at most 3 tool calls per turn, and up to 2 re-asks in a row.
  - The oldest tool results are replaced with stubs when the request grows past the budget. Their passages stay citable.
  - A label is accepted only after at least one successful lookup.
- **Final call:** the new card, seeds, sections and retrieved passages, most recent first, cut to the budget. At most 3 attempts with the same messages, then `ComparisonFailed`. The worst case is cap + 3 = 9 calls.
- **Validation:** the rules and reason codes in `business-rules.md`. Page numbers come from the citable set. A redundant label takes its target's section.

## Decisions made during code generation

- **Live check 1 failed at first.** With thinking on, the model labeled without any lookup, even when told to search first. Tool calls themselves were well formed. The user chose to require one lookup before a loop label and to test only the format in check 1 (`u3_comparison-live-check-questions.md`, Step 8a).
- **Test fixes, no behavior change:**
  - Two loop tests first assumed which passage a hash-based fake search returns. They now find a reachable passage first.
  - The property generator first produced almost no accepted labels (2 in 2,000). It was reshaped to about 7 in 100 and runs 300 examples.
- `run_loop` gained an optional `question_passages` keyword, so a card with no findings can still cite the new paper in the loop.

## Known limits

- In the final live runs the model still tried to label first, was re-asked, then made one lookup and labeled. The lookup rule therefore costs about two extra calls per paper in practice, not one: the rejected label and the lookup.
- Label quality is not measured here. It is measured by the evaluation (SC-3, US-25) with thinking off and on.
- `FakeTrackerStore.similar_cards` and `search_passages` read tracker 1 only. The real store is U5's.

## Design back-propagation (2026-12-17)

- Design correction 2026-12-17: `business-logic-model.md` step 2 now matches the code (question passages in the loop only when the card has no findings). See `design-backpropagation-inventory.md` B-1.
