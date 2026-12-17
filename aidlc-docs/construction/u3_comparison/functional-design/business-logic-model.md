# U3 Comparison business logic

## Scope

Give every paper exactly one valid label with evidence. Primary stories are US-11 to US-15. U3 does not create sections, rewrite summaries, count papers (U4) or save and show labels (U5). It reads saved data only through the `TrackerStore` interface, and only committed papers that have a primary section.

All comparison calls follow the `.env` thinking setting, which defaults to off (Q16). The evaluation compares on and off (US-29).

## The comparing step

`classify` runs these steps:

1. Read the tracker with `store.get_tracker()`, its sections with `list_sections` and its relevant papers with `relevant_paper_ids`.
2. Embed the research question with `embed_text` and pick the 2 chunks of the new paper closest to it ("question passages"). These make sure a label can always cite the new paper, even when its card has no findings. The first-paper call always picks them. The loop picks them only when the new card has no findings, as the loop and final-call sections below say. [final code, 2026-12-17] Corrected from "always picked" (Claire Cheng's U3 review item 1).
3. **No sections** (an empty tracker, or one holding only not-relevant papers): run the first-paper call (below) and return its label. The loop is skipped (FR-6.0).
4. **At least one section**: pick seeds, run the loop, and if the loop ends without a label, run the final call.
5. Return the `Classification`, or raise `ComparisonFailed`.

U3 owns every retry in the comparing step. U4's Processor never reruns it (Q15, FR-11.1).

## First-paper call (FR-6.0)

- One tool-free call with the `LabelOutput` JSON schema.
- The prompt holds the research question, the shared relevance criteria, the new card (compact) and the question passages.
- Allowed labels: "New angle" with a broad section name, or "Not relevant or relevance unclear".
- Citable passages: the new card's finding references and the question passages. All are from the new paper.
- If the call fails (model error, timeout, cut-off reply or invalid output), the same call is retried up to 2 more times with the same messages (3 attempts, Q15). Then `ComparisonFailed` is raised.

The first-paper call and the loop use the same relevance criteria text, so a paper's label does not depend on upload order (US-11).

## Seeds (FR-6.1, FR-6.6)

- Code calls `store.similar_cards(card_embedding, relevant_ids, seed_count)`, with `seed_count` 3 by default (Q3). Not-relevant papers are never seeds, because `relevant_ids` leaves them out.
- Each seed is shown in compact form with its one-line methods text (see `domain-entities.md`).
- Seed finding references go into the citable set (Q7).

## The loop (FR-6.3)

### First message

The first request holds:

- the system message: `SOURCE_RULE`, the task, the shared relevance criteria, the allowed labels, the `LabelOutput` JSON shape and the instruction "When you are ready, reply with only the JSON and no tool calls."
- the three tool specs
- one user message with the research question, the new card (compact), the section list (IDs and names), the seeds, and the question passages if the new card has no findings

The section list is always included, so the model can see existing names when it proposes a new one (Q11).

**Fit check.** The first request must leave at least 3,000 bytes of the budget free for tool results. If it does not, the least similar seed is removed, one at a time, down to 1 seed. If it still does not fit the budget with 1 seed, `ComparisonFailed` is raised. With the size limits in `domain-entities.md`, the worst case with 1 seed is about 7.6 KB of about 11.3 KB, so this is a defensive check only.

### Each turn

Each call to the model is one turn, and every turn counts once toward the cap of 6 (Q1), whatever it returns.

1. **Trim if needed** (Q5). Estimate the request size. While it is over the budget, replace the oldest tool result with a stub such as "[earlier result removed: passages 3/c4, 3/c9 from Lee 2023]". Stubbed passages stay citable. If the request still does not fit after every tool result is a stub, the loop ends and the final call follows.
2. **Call** the model with the tool specs and no JSON schema.
3. **Handle the reply:**
   - **Tool calls** (any text in the same reply is ignored): run up to 3 calls in order. Each gets a tool result message. A call with an unknown name or bad arguments is not run. Its tool result says what was wrong, and the turn counts as failed. Calls past the third get a result saying "too many tool calls in one turn", and the turn counts as failed. Every passage returned is added to the citable set and to the retrieved list. A tool call that runs successfully counts as a lookup, even if another call in the same turn fails.
   - **Text and no tool calls**: if no lookup has run yet in this loop, the turn fails with `no_lookup` and is re-asked (live-check decision). Otherwise parse it leniently (see `business-rules.md`) and validate it. A valid label ends the loop and is returned.
   - **Invalid text, an empty reply, a model error, a timeout or a cut-off reply**: the turn fails.
4. **After a failed turn**, the next turn is a re-ask: a short fixed message saying what was wrong (see `business-rules.md`). After a failed tool call, the error in its tool result is the re-ask, so no extra message is added. A turn can be re-asked up to 2 times. A third failure in a row ends the loop. A successful turn resets the count.
5. **Stop** when a valid label is returned, the cap is used up, a turn is still failing after 2 re-asks, or trimming cannot make the request fit.

If the loop ends without a label, `run_loop` returns `None`.

## Final call (FR-6.4)

- One tool-free call with the `LabelOutput` JSON schema.
- The prompt holds the research question, the shared relevance criteria, the new card, the seeds, the section list, the question passages if the new card has no findings, and then the retrieved passages, most recently retrieved first, as many as fit the budget (Q14).
- Citable passages: the passages shown in this call, plus the finding references of the new card and the seeds (Q14 answer).
- If the call fails or its output is invalid, only this call is retried, up to 2 more times with the same messages (3 attempts). The loop is never run again.
- If all 3 attempts fail, `ComparisonFailed` is raised and nothing is saved (FR-11.2).

## Call counts

| Path | Model calls |
|---|---|
| First paper | 1 to 3 |
| Loop ends with a label | 2 to 6 (at least one lookup turn, then the label) |
| Loop ends without a label | 1 to 6, then 1 to 3 final calls: at most 9 (cap + 3) |

Embedding calls for the question and for `search_passages` queries are separate and do not count toward the cap.

## Request budget

The budget is the Model Client's `input_budget` (5632 tokens, about 11.3 KB under the bytes ÷ 2 estimate) and covers the whole request: system message, tool specs and every earlier turn. U3 measures each request with the client's own estimate before sending it, so the client's over-budget rejection is a last line of defense.

| Part | Approximate size |
|---|---|
| System message with criteria | 1.6 KB |
| Three tool specs | 1.2 KB |
| New card (compact) | up to 2.2 KB |
| Section list | up to 0.7 KB |
| Seeds | 0.6 to 1.9 KB each |
| Reserved for tool results | at least 3.0 KB |

These sizes are design estimates. The live checks and the evaluation measure the real ones.

## Live checks (`model` marker)

Run with thinking off and on (Q17).

1. **Structured tool calls (format only).** A plain prompt asking for one tool call returns a `tool_calls` entry with JSON arguments, not tool syntax in text. Whether the model chooses to use tools is enforced by the lookup rule, not tested here (live-check decision).
2. **Classification JSON in text.** After a tool result, a reply carries a `LabelOutput` that the lenient parser can read. Run 10 times in each mode. A run counts as messy only if the lenient parser cannot read it; code fences and surrounding text do not count. If more than 2 of 10 runs in either mode are messy, the check fails (CQ2).
3. **Full loop.** On two small fixture papers, one saved with a section and one new, `classify` returns a valid label within the cap plus the final call, using at least 2 calls. The run records how many turns used tools.

If any check fails, stop and bring the result back for a decision. For check 2 the choice is whether to switch to option C of Question 2, where the loop only gathers evidence and the final call always labels.

## Live-check decision (2026-12-15)

The first live run showed that the model, especially with thinking on, labeled on its first loop call without any lookup, even when told to search first. Tool calls themselves were well formed in both modes. The user chose to require evidence gathering: a loop label is accepted only after at least one successful tool lookup in the loop. The first-paper call and the final call are unchanged. This adds about 5 to 10 seconds per paper with thinking off and about 1 to 1.5 minutes with thinking on, measured from the Ollama request log. The worst case stays at cap + 3 calls.

## Q2 and Q16 confirmed after the live checks (2026-12-15)

The user kept Q2 A (the classification as JSON in the loop reply text) and Q16 A (comparison follows the `.env` thinking setting, off by default) after the live results: 0 of 10 and 1 of 10 unreadable JSON replies, the same label in both modes, and about 50 seconds against 3.5 minutes per comparison. U4's evaluation must continue to compare thinking off and on, because these checks used one saved paper and do not measure label quality (SC-3).
