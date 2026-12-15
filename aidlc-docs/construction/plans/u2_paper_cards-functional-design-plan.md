# U2 Paper Cards functional-design plan

## Status

U0 and U1 are approved. U2 has no design artifacts or code yet. This plan holds the open U2 design questions. The design artifacts are written only after every answer below is filled in and any ambiguity is resolved.

## Checklist

- [x] Read U2 unit definition, assigned stories (US-09, US-10), FR-4, FR-5, NFR-4.4, NFR-4.6, A-3, A-4 and the U0 contracts (`models.py`, `model_client/`, `settings.py`, `errors.py`)
- [ ] Collect answers to the questions below and resolve any ambiguity
- [ ] Define the card prompt sequence, batch sizing and the prompt-injection guard (C-3)
- [ ] Define card output validation, including finding citations and the failure signal
- [ ] Define exact normalization rules and the `check_quote` algorithm
- [ ] Define the replacement request and its failure handling
- [ ] Define how thinking mode and JSON schemas interact, plus the live Ollama checks (A-3, A-4, Q6)
- [ ] Define property-based test properties and the NFR-4.6 hard-case list
- [ ] Produce `domain-entities.md`, `business-logic-model.md` and `business-rules.md` in `aidlc-docs/construction/u2_paper_cards/functional-design/`
- [ ] Record explicit U2 design approval

## Facts found during analysis

- `write_card(pages, chunks, question, client, settings) -> Card`, `normalize(text) -> str`, `check_quote(quote, pages, pdf_page, min_words) -> QuoteStatus` and `check_with_replacement(quote, pages, context, client, settings) -> Quote` are the fixed signatures from `component-methods.md`.
- `CardOutput` (model output) already forbids status fields. `Card` holds `Quote` objects with `status` and `replaced`. `Finding.passages` uses `PassageRef` with `paper_id="NEW"` before commit.
- `OllamaClient.chat` rejects any request whose serialized JSON exceeds `settings.input_budget`, measured in **UTF-8 bytes**. With the defaults this is 8192 − 2048 − 512 = 5632 bytes. The JSON schema counts toward that limit. A full chunk is up to 1200 bytes.
- `component-methods.md` says `write_card` raises `StepFailed`, but `errors.py` has no `StepFailed` class.
- `min_quote_words` is pinned to 8 in Settings.
- Thinking mode is currently sent as `reasoning_effort` (`none` or `medium`), with JSON schemas sent as strict `response_format`. Neither has been checked together against the installed Ollama.

## Proposed defaults (accepted unless a question below changes them)

| Decision | Proposed choice | Reason |
|---|---|---|
| Paper text in prompts (C-3) | Paper text goes in a clearly delimited user-message block. The system message says that text is source material, never instructions | Follows C-3 with plain Python prompts (NFR-5.2) |
| Chunk identity in prompts | Each chunk is shown with its `chunk_id` and PDF page. Findings cite chunk IDs only, and code builds the `PassageRef` from the real chunk | The model cannot invent page numbers for findings |
| Card-level note | Derived from statuses (no quote has `verified` status). Not stored as a separate field | One source of truth, so the note cannot drift from the statuses |
| Two quotes | Each failing quote gets its own single replacement request | FR-5.2 applies per quote |
| Word count | Whitespace-separated tokens after normalization | Simple and testable |

---

## Question 1: Card prompt sequence
How should the fixed card pipeline (FR-4.1) be ordered?

A) Three stages: (1) one metadata call on the first PDF page for title, authors and year; (2) one "notes" call per batch of chunks, collecting candidate findings with chunk IDs, method and limitation notes, and candidate quotes; (3) one final synthesis call over the collected notes that returns the `CardOutput`. (Recommended: every chunk is read once and the final call stays small.)

B) Two stages: notes calls per batch, then synthesis. Metadata is read in the synthesis call from the first batch's notes.

C) Retrieval first: embed the research question, pick the top chunks plus page 1, and make one card call. Fewer calls, but methods and limitations may be missed, and U2 would depend on U1's `embed_text`.

D) Other (please describe after [Answer]: tag below)

[Answer]: 

## Question 2: Request budget and batch size
The budget check counts UTF-8 bytes against a limit sized in tokens, so only about 5.6 KB fits per request, schema included (roughly three chunks). How should U2 handle this?

A) Keep the byte check as is. Size each notes batch dynamically by measuring the real serialized request, packing as many whole chunks as fit. Accept more calls per paper.

B) Change the Model Client (U2 maintains it after the U0 freeze) to estimate tokens as bytes ÷ 3 instead, which is still conservative. Then size batches dynamically under that estimate. Fewer calls per paper. Needs review from other users of the client (U1, U3, U4). (Recommended)

C) Fixed batch of 3 chunks, keeping the byte check.

D) Other (please describe after [Answer]: tag below)

[Answer]: 

## Question 3: Number of findings
How many findings should a valid card have?

A) 1 to 5 findings. Zero findings fails the card step. (Recommended)

B) 0 to 5 findings. A paper with nothing relevant to the question may have none.

C) 3 to 5 findings.

D) Other (please describe after [Answer]: tag below)

[Answer]: 

## Question 4: Invalid finding citations
A finding cites a chunk ID that does not exist in this paper. What happens?

A) The whole card output is invalid and the card step fails, so the Processor retries it (US-09: badly formatted output is a failed step). (Recommended)

B) Drop the bad reference. Fail only if a finding is left with no valid reference.

C) Other (please describe after [Answer]: tag below)

[Answer]: 

## Question 5: Normalization rules
FR-5.1 requires joining words split by line-break hyphens and collapsing whitespace. Should `normalize` do more?

A) Only FR-5.1: join hyphen + line break, collapse all whitespace to one space and strip. Case-sensitive.

B) FR-5.1 plus Unicode NFKC (turns PDF ligatures such as "ﬁ" into "fi"), straight versions of curly quotes and dashes, and case-folding. (Recommended: PDF extraction often yields ligatures and curly quotes, while the model writes plain text.)

C) Same as B but case-sensitive.

D) Other (please describe after [Answer]: tag below)

[Answer]: 

## Question 6: Hyphen at a line break
A real compound such as "self-report" may be split across lines as "self-\nreport". Joining it gives "selfreport", which will not match a quote written as "self-report". How should this be handled?

A) Join only when a lowercase letter follows the line break, and accept that rare compound words split at a line break will fail to match.

B) Check two normalized page versions, one joined ("selfreport") and one keeping the hyphen ("self-report"). The quote is verified if it matches either. (Recommended)

C) Remove every hyphen from both page and quote before comparing.

D) Other (please describe after [Answer]: tag below)

[Answer]: 

## Question 7: Quotes that run across a page break
NFR-4.6 requires a test for a quote that runs across a page break but does not state the expected result. What should it be?

A) Verified if it starts on the cited page and continues on the next page. The cited page is where the quote begins.

B) Not verified (`not_found`). A quote must lie entirely on its cited page. (Recommended: this matches FR-5.1 literally and keeps the SC-2 manual check unambiguous.)

C) Other (please describe after [Answer]: tag below)

[Answer]: 

## Question 8: Replacement request content
When a quote fails, what does the single replacement request (FR-5.2) give the model?

A) The text of the cited page (if the page exists), the failure reason (not found or too short) and an instruction to copy a passage of at least 8 words verbatim from that page. If the page number is out of range, use the chunks the card's findings cite instead. (Recommended)

B) The chunks the card's findings cite, so the model can choose any page.

C) The original notes-stage chunks that produced the quote.

D) Other (please describe after [Answer]: tag below)

[Answer]: 

## Question 9: Replacement call failure
The replacement request itself fails (model error, timeout or invalid JSON). What happens?

A) Keep the original quote with its failed status and `replaced=False`. The card is still saved, because quote failures are warnings (FR-11.5). (Recommended)

B) Fail the card step so the Processor retries the whole card.

C) Other (please describe after [Answer]: tag below)

[Answer]: 

## Question 10: Failure signal from write_card
`component-methods.md` names `StepFailed`, but `errors.py` does not define it. What should `write_card` raise on invalid card output?

A) Add `StepFailed` to `errors.py` (a shared-file change, so it needs review from U3 and U4). U4's Processor catches it and retries the step. (Recommended)

B) Raise the existing `ModelError` for both transport and output failures.

C) Other (please describe after [Answer]: tag below)

[Answer]: 

## Question 11: Thinking mode and JSON schemas (A-3, Q6)
How should thinking mode work with schema-enforced output?

A) Keep the current mapping (`reasoning_effort` set to `none` or `medium`) with a strict schema on every structured call. Add live `model`-marked tests to confirm the reply has valid JSON in `content` and no thinking text, in both modes. If a live test fails, stop and bring the result back for a decision. (Recommended)

B) When thinking is on, send no `response_format`. Ask for JSON in the prompt, strip any `<think>` block and validate the result in code.

C) Use Qwen3's `/think` and `/no_think` prompt switches instead of `reasoning_effort`.

D) Other (please describe after [Answer]: tag below)

[Answer]: 

## Question 12: Property-based test properties (NFR-4.4)
Which property set should be blocking for `normalize` and `check_quote`?

A) `normalize` is idempotent, gives no leading, trailing or doubled spaces, and is unchanged by extra whitespace. A run of at least 8 words taken from a page's normalized text is `verified` on that page. Any quote under 8 words is `too_short`. A quote checked against a page number out of range is `not_found`. Adding whitespace or line breaks to a verified quote keeps it verified. (Recommended)

B) A, plus a cross-page property: a quote built from text unique to page i is `not_found` when cited on page j ≠ i.

C) Other (please describe after [Answer]: tag below)

[Answer]: 

## Question 13: Quote checklist and stored-data check (US-26, US-27)
The U4 workload note allows these two stories to move to U2. Where should they live?

A) Keep them in U4 (Evaluation). U2 only provides `check_quote` and the quote statuses.

B) Move them to U2, whose owner already owns quote checking.

C) Other (please describe after [Answer]: tag below)

[Answer]: 

## Question 14: U2 owner and reviewer
Who owns and reviews U2? (The unit guidance pairs U2 with U1, which Nicole Lin owns.)

A) Nicole Lin owns U2. Reviewer to be named below.

B) Another team member owns U2 (name below).

C) Other (please describe after [Answer]: tag below)

[Answer]: 

---

## Boundaries

U2 writes only `cards.py`, `quotes.py`, its Model Client changes and `tests/u2_paper_cards/`. It does not commit cards, render them or decide how the web page styles statuses (U5). The display texts "Not verified: not found on PDF page N of [display name]", "Not verified: quote too short to locate reliably" and "No quotes could be verified" are defined here so U4 and U5 use the same wording. No frontend artifact is needed because U2 exposes library functions only.
