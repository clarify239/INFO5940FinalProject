# U3 Comparison live-check decision

Code generation reached Step 8 (live model tests). Per the approved design (Q17), a failed live check stops implementation until a decision is made. The runs used Ollama in `~/.local/ollama` with `research-tracker-qwen3` (qwen3:8b, `num_ctx 8192`) and `nomic-embed-text`, on 2026-12-15.

## Results

| Live check | Thinking off | Thinking on |
|---|---|---|
| 1. Structured tool calls, with the full comparison prompt plus "call search_passages first" | Passed 4 of 4 runs | **Failed 4 of 4 runs.** No tool call. The model answered with a label instead |
| 1a. Diagnostic: a short prompt that only says "call the list_sections tool now" | Not run | 3 of 3 structured tool calls, no tool text in the reply |
| 2. Classification JSON in text, 10 runs | Passed: 0 of 10 messy, 0 fenced | Passed: 1 of 10 messy (limit is 2), 0 fenced |
| 3. Full `classify`, one saved paper with a section | Passed: `adds_to` section 1 in 1 call | Passed: `adds_to` section 1 in 1 call |

The one messy run in check 2 had valid JSON with no `citations` key, so the parser rejected it. That is a missing field, not a formatting problem. In the real loop it would be re-asked.

## What the failure means

- **Tool calls themselves work in both modes.** When thinking is on, Ollama returns proper structured `tool_calls` (check 1a). Nothing comes back as tool syntax inside text, which is what check 1 was meant to catch.
- **With thinking on, the model chooses not to use tools** when the card already gives it enough to decide. It ignored an explicit "call search_passages first" every time.
- **Even with thinking off, the full loop labeled on its first call** without any tool, using the new card and the seed. That is allowed by FR-6.1 to FR-6.3, because the seeds exist so the model can often decide quickly. But it means the tools may rarely be used, so label quality depends mainly on the seeds and the card.
- Check 1 as written mixes two things: whether tool calls are well formed (a format question) and whether the model decides to call a tool (a behavior question). The second is what failed.

## Question 1
How should the failed check 1 be handled?

A) Treat it as a test design problem. Change check 1 to test only the format, with a prompt that plainly asks for one tool call (as in 1a), in both modes. Keep the loop as designed: the model may label without tools. Whether labels are good enough without tool use is measured by the evaluation (SC-3, US-25) with thinking on and off. Record in the verification summary that the model rarely used tools in these runs. (Recommended: the format works, and FR-6 does not require tool use.)

B) Require evidence gathering. The first loop turn must contain at least one tool call; a label on the first turn is re-asked. This spends at least one more call on every paper (worst case unchanged at cap + 3), changes the approved loop design, and may make labels better supported. Needs a design and test update.

C) Same as A, but also add a short line to the loop prompt asking the model to check the saved passages with `search_passages` before an Adds to or Redundant label, without enforcing it in code. The live checks would record how often tools are then used.

D) Other (please describe after [Answer]: tag below)

[Answer]: D. Do B because labels would be more supported, and change the tests to test format (A). Require one lookup before labeling, except for the first paper. For the live checks, only rerun those that were affected.

## Decision record

Recorded on 2026-12-15. The user chose B with A's test change:

- In the comparison loop, a label is accepted only after at least one tool lookup has run successfully in the loop. A label given before any lookup is re-asked with the fixed reason `no_lookup`, and the turn counts toward the cap like any failed turn.
- The first-paper call (FR-6.0) has no tools and is unchanged. The final tool-free call (FR-6.4) is unchanged and needs no lookup.
- Live check 1 tests only the format of tool calls, with a plain prompt asking for one tool call, in both thinking modes.
- Only the affected live checks are rerun: check 1 (rewritten) and check 3 (full loop, whose behavior changes). Check 2 is unaffected because it already runs after a tool result.
