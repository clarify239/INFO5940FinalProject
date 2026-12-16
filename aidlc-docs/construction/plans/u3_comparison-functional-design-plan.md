# U3 Comparison functional-design plan

## Status

U0, U1 and U2 are approved. Amber Wang owns U3 (Question 18). Claire reviews U3 (named by the user on 2026-12-15). All 18 answers below and both answers in `u3_comparison-functional-design-clarification-questions.md` are filled in. The design documents are written in `aidlc-docs/construction/u3_comparison/functional-design/`. The user approved the design with "looks good we can proceed" on 2026-12-15. No U3 code existed at that point; U3 code was generated and approved later on 2026-12-15.

## Checklist

- [x] Read U3 unit definition, assigned stories (US-11 to US-15), FR-6, FR-7, FR-8.2, FR-11.1, C-3, the U0 contracts (`models.py`, `errors.py`, `settings.py`, `model_client/`, `storage/contracts.py`), U1's `InMemoryPassages` and `embed_text`, and the U2 follow-ups
- [x] Collect answers to the questions below and resolve any ambiguity
- [x] Define the shared relevance criteria and the comparison prompts, including the prompt-injection guard (C-3)
- [x] Define the first-paper call (FR-6.0) and its retries
- [x] Define seeding, seed batches and the request budget for the loop (FR-6.1, FR-6.6)
- [x] Define the tool contract: names, argument limits, result fields and result sizes (FR-6.2)
- [x] Define the loop: how a turn ends with a label, the cap, re-asks and their wording (FR-6.3)
- [x] Define the final tool-free call, its evidence and its retries (FR-6.4)
- [x] Define the exact validation rules for labels, targets and citations (FR-6.5, FR-7)
- [x] Define how section names stay broad (FR-8.2) and how related sections are chosen (FR-7.2, FR-7.3)
- [x] Define the failure signals and the live Ollama checks for native tool calling
- [x] Produce `domain-entities.md`, `business-logic-model.md` and `business-rules.md` in `aidlc-docs/construction/u3_comparison/functional-design/`
- [x] Record explicit U3 design approval

## Facts found during analysis

- Fixed signatures from `component-methods.md`: `classify(card, new_passages, card_embedding, question, store, client, settings) -> Classification`, `classify_first`, `run_loop`, `final_call`, `validate_classification(raw, seen, store) -> Classification`, and `ToolBox` with `specs`, `seen_passages` and `call(name, arguments)`.
- `ClassificationOutput` already checks the label's shape: which of `section_id`, `new_section_name`, `redundant_with_paper_id` and `relationship` each kind needs, distinct related sections, a primary section not repeated as related, and at least one citation. U3 adds the checks that need the store and the retrieved evidence.
- `errors.py` has `InvalidToolCall`, `StepFailed` and `ModelError`, but no `ComparisonFailed`. The component methods name `ComparisonFailed`.
- **Request budget.** `input_budget` is 8192 − 2048 − 512 = 5632 tokens. Under U2's estimate (bytes ÷ 2), each request can be about 11 KB in total. That includes the system message, the three tool specs (about 1 to 1.5 KB), the new card, the seeds and every earlier turn and tool result in the conversation. A full chunk is up to 1200 bytes, so a `search_passages` result with 5 passages is about 6 KB on its own. A request over the budget is rejected before sending and counts as a failed turn.
- `comparison_cap` is 6 by default, allowed range 6 to 8. `final_attempts` is pinned at 3. The worst case is cap + 3 model calls.
- The collection holds at most 10 papers, so at most 9 saved papers can be comparison targets.
- `InMemoryPassages.search` and `PassageIndex.search` both cap results at `max_results` (10). `TrackerStore` has `relevant_paper_ids`, `similar_cards`, `search_passages`, `get_paper`, `get_passage` and `list_sections`.
- Native tool calling with Qwen3 through Ollama's OpenAI-compatible API has not been checked live yet. U2's live checks covered structured output only.
- U2 follow-ups for U3: decide whether unverified quotes are left out of, or clearly marked in, what the comparison model sees, and how a card with no findings is presented.

## Proposed defaults (accepted unless a question below changes them)

| Decision | Proposed choice | Reason |
|---|---|---|
| Paper text in prompts (C-3) | Card text, seed text and tool results go in clearly delimited blocks. The system message says this text is source material, never instructions. Same wording as U2's guard | One consistent guard across U2, U3 and U4 |
| Passage identity in prompts | Every passage the model sees is shown with `paper_id`, `chunk_id` and PDF page. Citations name `paper_id` and `chunk_id` only, and code fills in the page from the real passage | The model cannot invent page numbers |
| New paper's identity | The new paper is always `paper_id="NEW"` in prompts and citations | Matches `PassageRef` before commit |
| Tool arguments | `query`: 1 to 300 characters, non-blank. `scope`: `"saved"` or `"new"`. `k`: 1 to 3, default 3. `paper_id` for `read_card`: a committed relevant paper ID | Keeps one tool result near 3.6 KB at most |
| Unknown tool or bad arguments | `ToolBox.call` raises `InvalidToolCall`, the tool is not run, and the turn counts as invalid (FR-6.3) | Follows the U0 rule: never run unknown tools |
| Re-ask wording | One short user message: "Your last reply could not be used: [reason]. Reply again using only the listed tools, or give the classification as JSON." The reason is a fixed phrase per error type, never raw paper text | Short, fixed text the model cannot be steered by |
| Counting | Every model call in the loop counts once, whatever it returns, including over-budget rejections, timeouts and model errors | FR-6.3 and U0 rule |

---

## Question 1: Model-call cap
FR-6.3 allows a cap of 6 to 8 calls. Each call may take tens of seconds on a laptop, and the worst case is cap + 3. What should the default be?

A) 6. Fastest worst case (9 calls). Tune upward with the evaluation if labels suffer. (Recommended)

B) 7.

C) 8. Most room for tool use, slowest worst case (11 calls).

D) Other (please describe after [Answer]: tag below)

[Answer]: A. Card generation already takes several minutes per paper, so the comparison should keep its worst case as short as possible. Later we can raise it to 7 or 8 if the evaluation shows we need more

## Question 2: How the loop produces a label
The tool contract has three read-only tools. How does a loop turn deliver its classification?

A) A turn with no tool calls must contain the `ClassificationOutput` as JSON in its text. Code parses and validates it. Invalid JSON or a failed check makes the turn invalid and it is re-asked. No output schema is sent with tools, since the two together are not checked on Ollama. (Recommended)

B) Add a fourth tool, `submit_classification`, whose arguments are the classification. The loop ends when it is called with valid arguments. This changes the three-tool contract in FR-6.2 and the component methods.

C) The loop only gathers evidence and never labels. When the model stops calling tools, or the cap is reached, the final tool-free call always produces the label with a JSON schema. Simpler validation, but always one extra call.

D) Other (please describe after [Answer]: tag below)

[Answer]: A. Use the lenient parser to strip code fences and extra text. Plan A would only include an extra call if the formatting off (which should be rare). Use the Question 17 check to measure how often the JSON is messy; if its frequent, switch to C.

## Question 3: Seeds
FR-6.1 seeds the loop with the most similar saved cards (by card embedding, relevant papers only). How many seeds, and how are they shown?

A) Up to 3 seeds. Each is shown in compact form: paper ID, display name, section name, year, and the findings with their passage references and text. Methods, limitations and quotes are left out; the model can call `read_card` for the full card. (Recommended: about 0.6 to 1 KB per seed.)

B) Up to 2 seeds, shown as full cards.

C) Up to 5 seeds in compact form.

D) Other (please describe after [Answer]: tag below)

[Answer]: D. Use A (up to 3 compact seeds), but add a one-line methods summary to each. The Vision only allows agree or contradict when methods and populations are comparable, so without methods the model would often spend a call on read_card just to check them. Limitations and quotes do not get added and are available through read_card.

## Question 4: Small batches (FR-6.6)
FR-6.6 says existing cards are compared in small batches, never all at once. How should this work?

A) The first loop message holds the new card plus one batch of seeds (Question 3). Further cards reach the model only through `read_card`, one per tool call, and `search_passages` returns at most 3 passages. No single message ever holds more than 3 saved cards. (Recommended)

B) Seeds are sent in batches of 2 across separate model calls before tools are offered. This uses cap calls on seeding.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. It meets the "small batches" requirement by keeping 3 saved cards per message, and doesn't spend the 6 call spend limit for showing cards.

## Question 5: Keeping the loop under the request budget
The whole conversation is re-sent on every call and must stay under about 11 KB. Tool results pile up. What should happen as it grows?

A) Before each call, measure the request. If it is over the budget, replace the oldest tool results with a short stub ("[earlier result removed: passages P1, P2 from paper 3]") until it fits. The passages stay in `seen_passages`, so they can still be cited. If it still does not fit, the turn counts as failed and the loop moves to the final call. (Recommended)

B) Keep the full history. A call over the budget is rejected and counts toward the cap. Simple, but long loops will end early.

C) Never keep tool results in history. Each call sees only the new card, the seeds and a running list of passage references.

D) Other (please describe after [Answer]: tag below)

[Answer]: A. This way, we would only cut context if the conversation is exceeding the limit. B is not preferable because we don't want this stage to fail just because there are many comparisons. C is also not preferrable because this unnecessarily throws away context.

## Question 6: Unverified quotes and no-findings cards (U2 follow-ups)
What should the comparison model see of quotes that failed verification, and of cards with no findings?

A) Leave quotes out of everything the comparison model sees; it compares findings and their passages, which are real chunks. A card with no findings is shown with its `no_findings_reason` in place of findings. (Recommended: quotes are not needed for comparison and leaving them out saves space.)

B) Include quotes, marked "Not verified" where they failed.

C) Include only verified quotes.

D) Other (please describe after [Answer]: tag below)

[Answer]: A. Comparison relies on findings and the actual cited passages, which are stored in code. Therefore, quotes aren't needed. Leaving them out means an unverified quote can never be used as evidence.

## Question 7: Which passages count as "seen" (FR-6.5)
Citations must come from tool results or seeded cards. Which passages are in the allowed set?

A) The passages returned by any tool call, the passages referenced by the seeds' findings, and the passages referenced by the new card's findings (the model saw the new card). A seed finding's reference counts even though its full text was not shown, because the finding text was. (Recommended)

B) Only passages whose full text the model actually saw: tool results, and seed or new-card passages only if their text was shown.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. The findings were written from their cited passages, so the citation is based on actual passage text. Requiring full text as in B would spend calls from our cap of 6 on re-fetching.

## Question 8: Invalid citations in a classification
A classification cites a passage that was never retrieved, or one from a not-relevant paper. FR-6.5 and US-12 say this is invalid output. U2 chose to drop bad references on cards. What should U3 do?

A) Follow FR-6.5 as written: the whole output is invalid and the turn is re-asked (or the final call retried). (Recommended: labels drive sections and counts, and the requirement is explicit.)

B) Drop the bad citations. The output is invalid only if the remaining citations break the rules (at least one citation, and for cross-paper labels one from each paper). This changes FR-6.5 and US-12, so the requirements must be updated.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. Labels are important for defining sections and deciding which section a paper belongs to. If the model cites a passage that wasn't in its tool results or cited by a finding it was shown, we can't trust the label, so we ask again. This also meets our design requirements.

## Question 9: Redundant label target
A "Redundant with [paper]" label has both `redundant_with_paper_id` and `section_id`. How must they relate?

A) `section_id` must equal the target paper's primary section; otherwise the output is invalid. (Recommended: FR-7.1 places the paper in the referenced paper's section.)

B) Code ignores the model's `section_id` and sets it from the target paper's section.

C) Other (please describe after [Answer]: tag below)

[Answer]: B. If a paper is redundant with another paper, its content is very similar. Therefore, they should be in the same content section. This avoids re-asking over a mismatch and can't place the paper in the wrong section.

## Question 10: Both-paper citation rule
For "Adds to [section]", what counts as the "other paper" (FR-7.4)?

A) At least one citation from the new paper and at least one from a saved paper whose primary section is the named section. (Recommended)

B) At least one citation from the new paper and at least one from any saved relevant paper.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. A paper added to a section should be compared with the papers already in that section, so the second citation must come from one of them. Citing a paper from a different section wouldn't support the claimed agreement or contradiction.

## Question 11: Keeping section names broad (FR-8.2)
How should a new section name be kept broad?

A) The prompt asks for a broad subtopic, method or viewpoint name of 2 to 6 words, with examples, and says not to name a single paper's result. Code requires 1 to 8 words and at most 60 characters, and rejects a name equal to an existing section's name (ignoring case and spacing). (Recommended)

B) Prompt guidance only; no code limits besides non-blank.

C) Prompt guidance plus a check that the name is not a near-duplicate of an existing section (for example by embedding similarity).

D) Other (please describe after [Answer]: tag below)

[Answer]: A. The code check keeps sections broad by limiting the length of the title. Since the model sees existing section names, it can use reasoning to avoid creating a new, near-duplicate section. We don't expect many conceptual duplicates.

## Question 12: Related sections (FR-7.2, FR-7.3)
How many secondary "related sections" may a paper have, and what is allowed?

A) 0 to 2, each an existing section ID at upload time, distinct and different from the primary. A "New angle" paper may also name existing related sections. Any unknown ID makes the output invalid. (Recommended)

B) 0 to 2, but unknown IDs are dropped rather than invalidating the output.

C) No limit beyond existing distinct sections.

D) Other (please describe after [Answer]: tag below)

[Answer]: A. 0-2 is a good range and avoids linking the paper to too many sections. This plan also ensures that the related sections are identifiable through ID, and are distinct.

## Question 13: Shared relevance criteria (FR-6.0, FR-6.7, US-11, US-14)
The same written criteria must be used in the first-paper call and the loop. What should they say?

A) Use this text (refined in the design): "A paper is relevant if at least one of its findings, methods or data directly addresses the research question or a clearly named part of it. Sharing a general field or keywords is not enough. If the card does not show a direct connection, choose Not relevant or relevance unclear. Judge each paper on its own card, not on its similarity to other papers. Say agrees or contradicts only when the claims are comparable in methods, populations and conditions; otherwise say unclear. Describe the paper's place in the uploaded collection, not its quality or the state of the field." (Recommended)

B) Same as A but more inclusive: a paper is relevant if it addresses the research question's topic area, even indirectly.

C) Other (please write or describe the criteria after [Answer]: tag below)

[Answer]: A. A paper should count as relevant only if it directly addresses the research question, not just the same general topic, which B would allow. This criteria is strict enough to filter out only loosely related papers.

## Question 14: Evidence for the final tool-free call (FR-6.4)
When the loop ends without a label, what does the final call see? Everything seen may be more than fits.

A) The new card (compact), the seeds, then the retrieved passages, most recently retrieved first, as many as fit the budget. Only passages actually shown may be cited in this call. The same evidence is reused on each retry. A JSON schema is sent (no tools). (Recommended)

B) The new card and the seeds only, so citations are limited to seed and new-card finding passages.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. The final call should use the evidence the model already gathered instead of discarding it, as B would. As in Q7, passages cited by the findings shown on the new card and seeds remain citable along with the passages included.

## Question 15: First-paper call retries and failure signal (FR-6.0)
With no sections, one tool-free call labels the paper. Who retries it if it fails, and what is raised?

A) U3 retries it itself up to 2 more times (3 attempts, matching U0's rule), then raises `ComparisonFailed`. Add `ComparisonFailed` to `errors.py` as a subclass of `StepFailed`. U4's Processor treats the comparing step as never retried as a whole. The loop path raises the same error after the final call's attempts. (Recommended: one rule for the whole comparing step.)

B) `classify_first` raises `StepFailed` once, and U4's Processor retries the comparing step up to 2 more times for this path only. The loop path raises `ComparisonFailed`, which the Processor does not retry.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. Whether it's the first paper or a later one, U3 retries a failed labeling call up to 2 more times and then reports failure, and U4 never retries comparison on top of that. Keeping all retries in U3 means one rule to build and test instead of a special case in U4.

## Question 16: Thinking mode for comparison
Card calls follow the `.env` thinking setting, off by default. What about comparison?

A) Follow the same `.env` setting (off by default). The evaluation compares on and off (US-29). (Recommended: one setting, as FR-15.1 describes.)

B) Always turn thinking on for comparison calls, because labels need more reasoning. Slower, and adds a second setting.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. Thinking likely helps comparison more than cards, but it was slower in our live model tests and uses context the loop needs. We'll start with off and use the on/off evaluation run to decide. If labels are clearly better with thinking on can change the .env setting

## Question 17: Live checks for native tool calling
Tool calling with Qwen3 through Ollama has not been checked. What live (`model`-marked) checks should U3 run?

A) Three checks with thinking on and off: (1) a tool call comes back as a structured `tool_calls` entry with JSON arguments, not as text; (2) a reply after a tool result can carry classification JSON in its text (Question 2 A); (3) a full loop on two small fixture papers ends within the cap. If a check fails, stop and bring the result back for a decision. (Recommended)

B) Only check (1).

C) No live checks in U3; rely on the evaluation run.

D) Other (please describe after [Answer]: tag below)

[Answer]: A. Our Q2 choice relies on (2) to measure messy JSON, and testing both thinking modes makes sure the on/off evaluation from Q16 works.

## Question 18: U3 owner and reviewer
Who owns and reviews U3? The unit guidance says U3 is heavy, so its owner should take no second unit.

A) Amber Wang owns U3. Reviewer named below.

B) Another team member owns U3 (name below), with Amber Wang as reviewer.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. Reviewer not yet decided.

---

## Boundaries

U3 writes only `research_tracker/agent/` (`comparison.py`, `tools.py`, `validation.py`, `prompts.py`), its additions to `errors.py` and Settings, and `tests/u3_comparison/`. It does not create sections, rewrite summaries or count papers (U4), and does not store or display labels (U5). Store methods are used only through the `TrackerStore` interface and `FakeTrackerStore`. No frontend artifact is needed because U3 exposes library functions only. Per C-3, U3 also reviews U2's and U4's prompts for consistent wording of the prompt-injection guard.
