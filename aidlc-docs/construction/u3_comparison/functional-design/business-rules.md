# U3 Comparison business rules

## Shared relevance criteria

The first-paper call, every loop turn and the final call use exactly this text (Q13):

> A paper is relevant if at least one of its findings, methods or data directly addresses the research question or a clearly named part of it. Sharing a general field or keywords is not enough. If the card does not show a direct connection, choose Not relevant or relevance unclear. Judge each paper on its own card, not on its similarity to other papers. Say agrees or contradicts only when the claims are comparable in methods, populations and conditions; otherwise say unclear. Describe the paper's place in the uploaded collection, not its quality or the state of the field.

It is defined once in `agent/prompts.py` and imported wherever it is used. A test checks that the first-paper prompt and the loop prompt contain the same text.

## Lookup rule

In the comparison loop, a label is checked only after at least one tool call has run successfully in that loop. A label before any lookup fails the turn with reason `no_lookup`, which counts toward the cap and the re-ask limit like any failed turn. A refused tool call (`InvalidToolCall` or a failed search) is not a lookup. The first-paper call and the final call have no tools and need no lookup (live-check decision).

## Label rules

`LabelOutput` is checked in this order. The first failing rule raises `InvalidOutput` with its reason code.

| # | Rule | Reason code |
|---|---|---|
| 1 | The reply parses as a `LabelOutput` | `bad_json` |
| 2 | `kind` is allowed on this path. First-paper call: `new_angle` or `not_relevant` only | `wrong_kind` |
| 3 | 1 to 6 citations. Duplicates are removed first | `no_citations` |
| 4 | Every citation is in the citable set (Q7, Q8). A citation that names a not-relevant paper is never in the set | `unseen_citation` |
| 5 | Fields the kind does not use are cleared, not rejected. For example, a `section_id` on a `new_angle` or a `relationship` on a `redundant` label is dropped | — |
| 6 | By kind: see the table below | see below |
| 7 | 0 to 2 related sections, each an existing section ID, distinct and different from the primary. A `new_angle` paper may name existing sections. A `not_relevant` paper has none (cleared by rule 5) (Q12) | `bad_related` |
| 8 | `reason` is nonblank. Over 300 characters it is cut at a word boundary, not rejected | `no_reason` |

| Kind | Rule | Reason code |
|---|---|---|
| `new_angle` | `new_section_name` is 1 to 8 words and at most 60 characters, and differs from every existing section name after case-folding and collapsing spaces (Q11). Every citation is from the new paper (FR-7.4) | `bad_section_name`, `wrong_paper` |
| `not_relevant` | Every citation is from the new paper (FR-7.4) | `wrong_paper` |
| `adds_to` | `section_id` is an existing section. `relationship` is one of agrees, contradicts, extends or unclear. At least one citation is from the new paper, and at least one is from a saved paper whose primary section is `section_id` (Q10) | `bad_section`, `no_relationship`, `missing_both_papers` |
| `redundant` | `redundant_with_paper_id` is a committed relevant paper. Code sets `section_id` to that paper's primary section, whatever the model gave (Q9). If that section is also in the related list, it is removed from the list. At least one citation is from the new paper and at least one is from the target paper | `bad_target`, `missing_both_papers` |

When all rules pass, code builds the shared `Classification`. Each citation becomes a `PassageRef` whose `pdf_page` comes from the citable set, never from the model. The shared `ClassificationOutput` shape rules then run as a final check.

## Lenient parsing

Used only for loop turns, where no JSON schema can be sent alongside tools (Q2).

1. Remove a surrounding code fence (```` ``` ```` or ```` ```json ````).
2. Take the text from the first `{` to the last `}`.
3. Parse it as JSON and validate it as `LabelOutput`.

Anything else is `bad_json`. The first-paper call and the final call send the JSON schema, and use the same parser for safety.

## Citable set (FR-6.5, Q7)

A passage is citable in a loop turn if it is any of:

- a finding reference on the new card
- a finding reference on a seed
- a question passage
- a passage returned by `search_passages`
- a finding reference on a card returned by `read_card`

Passages stay citable after their tool result is replaced by a stub (Q5). In the final call, the citable set is the passages shown in that call plus the finding references of the new card and the seeds (Q14).

## Tool rules (FR-6.2)

- The tools are read-only. They never write to the store, the files or the index, run commands or use the network.
- Saved-scope results and `read_card` cover only committed papers with a primary section in this tracker. `read_card` with any other ID is a bad argument.
- An unknown tool name, arguments that are not a JSON object, an unknown key, a wrong type or a value out of range raise `InvalidToolCall`. The tool is not run (U0 rule).
- At most 3 tool calls are run per turn.
- Tool result text sits inside a `<<<SOURCE>>>` block. Block markers inside paper text are removed first, as in U2 (C-3).

## Re-ask messages (FR-6.3)

Each message is fixed text. Paper text is never repeated in it.

| Reason code | Message |
|---|---|
| `bad_json` | "Your last reply could not be used: it was not valid classification JSON. Call a listed tool, or reply with only the classification JSON." |
| `wrong_kind` | "...: that label is not allowed here." |
| `no_citations` | "...: it needs 1 to 6 citations." |
| `unseen_citation` | "...: it cited a passage you were not shown. Cite only passages from the cards and tool results above." |
| `wrong_paper` | "...: this label may cite only the new paper (paper_id NEW)." |
| `bad_section_name` | "...: the new section name must be a broad topic of 1 to 8 words, different from existing section names." |
| `bad_section` | "...: section_id must be one of the listed sections." |
| `no_relationship` | "...: an Adds to label needs a relationship of agrees, contradicts, extends or unclear." |
| `missing_both_papers` | "...: cite at least one passage from the new paper and one from the paper or section you compared it with." |
| `bad_target` | "...: redundant_with_paper_id must be a saved paper listed above." |
| `bad_related` | "...: related sections must be up to 2 different listed sections, not the primary one." |
| `no_reason` | "...: it needs a one-sentence reason." |
| `no_lookup` | "...: call at least one listed tool to check the evidence before giving the classification." |
| Model error, timeout or cut-off reply | "Your last reply could not be used. Call a listed tool, or reply with only the classification JSON." |
| Bad tool call (in the tool result) | "Error: [unknown tool name / arguments must be a JSON object / unknown argument X / X must be ...]. The tool was not run." |

"..." stands for "Your last reply could not be used". Each message ends with "Call a listed tool, or reply with only the classification JSON." The same reason codes are used, without the re-ask message, when the first-paper call or the final call is retried.

## Prompt safety (C-3)

- The system message holds only fixed text: `SOURCE_RULE`, the task, the relevance criteria and the output shape. The research question, cards, passages and tool results are in user or tool messages, inside source blocks.
- The thinking setting is sent through `reasoning_effort`, so paper text cannot switch it.
- U3 reviews U2's and U4's prompts for the same guard wording. U2's prompts already use `SOURCE_RULE` and `source_block` from `quotes.py`.

## Failure signals

| Situation | Result |
|---|---|
| A loop turn fails | Re-asked, counting toward the cap |
| The loop ends without a label | Final call |
| First-paper call fails 3 times | `ComparisonFailed` |
| Final call fails 3 times | `ComparisonFailed` |
| First request does not fit with 1 seed | `ComparisonFailed` |
| Store read fails before the loop | The store's error is raised unchanged. U4's Processor reports it |

`ComparisonFailed` is a `StepFailed`. Its message is plain text for the progress page, for example "The paper could not be compared with your tracker. Try uploading it again." U4 maps it to the failure display (C-6).

## Required tests

| Area | Concrete evidence |
|---|---|
| Path choice (fake store) | No sections goes to the first-paper call. Only not-relevant papers goes to the first-paper call. One section goes to the loop |
| First-paper call | `new_angle` and `not_relevant` pass. `adds_to` fails. A citation to a saved paper fails. Fails, fails, passes uses 3 calls. 3 failures raise `ComparisonFailed`. A card with no findings can cite a question passage |
| Seeds | Up to 3, most similar first. Not-relevant papers never appear. Quotes never appear. Methods line cut at 300 characters with "…". Seeds dropped from least similar when the first request is too large |
| Tools | Each tool's result fields. Unknown tool, bad JSON, unknown key, `k` of 0 or 4, empty query and a not-relevant `paper_id` raise `InvalidToolCall` and run nothing. New scope searches only the new paper. Saved scope never returns a not-relevant paper. Fourth tool call in a turn is refused |
| Loop counting | Every call counts, including errors, timeouts, cut-off replies and re-asks. 2 re-asks then a third failure ends the loop. A good turn resets the re-ask count. A label on turn 6 is accepted. The cap of 6 is never passed. A label before any lookup is re-asked. A refused tool call is not a lookup. Labels that never follow a lookup end in the final call |
| Trimming | Oldest tool result is stubbed first. A stubbed passage stays citable. A request that cannot fit ends the loop |
| Final call | Runs only when the loop has no label. Retrieved passages most recent first, cut to the budget. Same messages on each retry. At most 3 attempts. Total calls never exceed cap + 3 |
| Validation | Every rule and reason code in the label tables. Redundant `section_id` set from the target. Related list loses the primary. Page numbers come from the citable set |
| Lenient parser | Plain JSON, fenced JSON, JSON with a sentence before and after, and broken JSON |
| Prompt safety | Block markers inside paper text are removed. Paper text never appears in a system message. The relevance criteria are identical in every path |
| Thinking setting | Comparison calls send `reasoning_effort` `none` by default and `medium` when on |
| Live model (`model` marker) | The three checks in `business-logic-model.md` |

PBT is advisory for U3 (no U3 function is in the blocking list). One property test is planned: for any generated citable set and `LabelOutput`, validation never accepts a citation outside the set.

## Impact on requirements and stories

- FR-6.3 and US-12 gain the lookup rule from the live-check decision. FR-6.0, FR-6.1, FR-6.2, FR-6.4 to FR-6.7, FR-7.1 to FR-7.5 and FR-8.2 are met as written.
- `component-methods.md`: add `ComparisonFailed` in `errors.py`, `InvalidOutput` in U3, and the signature changes in `domain-entities.md`.
- Settings gains `seed_count` (review by U5).
- U4's Processor must not retry the comparing step and should map `ComparisonFailed` to its failure display (review by U4).
- U5's store must keep `similar_cards`, `search_passages` and `get_paper` committed-only and relevant-only, as the contract tests already require.
