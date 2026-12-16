# U2 Paper Cards functional-design plan

## Status

U0 and U1 are approved. Amber Wang owns U2. Claire reviews U2 and finished the review on 2026-12-15. All answers below and in `u2_paper_cards-functional-design-clarification-questions.md` are filled in. The user approved the design with "continue to next stage" on 2026-12-15. No U2 code existed at that point; U2 code was generated and approved later on 2026-12-15.

## Checklist

- [x] Read U2 unit definition, assigned stories (US-09, US-10), FR-4, FR-5, NFR-4.4, NFR-4.6, A-3, A-4 and the U0 contracts (`models.py`, `model_client/`, `settings.py`, `errors.py`)
- [x] Collect answers to the questions below and resolve any ambiguity
- [x] Define the card prompt sequence, batch sizing and the prompt-injection guard (C-3)
- [x] Define card output validation, including finding citations and the failure signal
- [x] Define exact normalization rules and the `check_quote` algorithm
- [x] Define the replacement request and its failure handling
- [x] Define how thinking mode and JSON schemas interact, plus the live Ollama checks (A-3, A-4, Q6)
- [x] Define property-based test properties and the NFR-4.6 hard-case list
- [x] Produce `domain-entities.md`, `business-logic-model.md` and `business-rules.md` in `aidlc-docs/construction/u2_paper_cards/functional-design/`
- [x] Record explicit U2 design approval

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

[Answer]: A. Every chunk is read so methods and limitations aren't missed. A separate call for title, authors, and year ensures that this information can be parsed. Given hardware constraints, the model might take a long time to run so keep thinking off.

## Question 2: Request budget and batch size
The budget check counts UTF-8 bytes against a limit sized in tokens, so only about 5.6 KB fits per request, schema included (roughly three chunks). How should U2 handle this?

A) Keep the byte check as is. Size each notes batch dynamically by measuring the real serialized request, packing as many whole chunks as fit. Accept more calls per paper.

B) Change the Model Client (U2 maintains it after the U0 freeze) to estimate tokens as bytes ÷ 3 instead, which is still conservative. Then size batches dynamically under that estimate. Fewer calls per paper. Needs review from other users of the client (U1, U3, U4). (Recommended)

C) Fixed batch of 3 chunks, keeping the byte check.

D) Other (please describe after [Answer]: tag below)

[Answer]: D. Apply bytes/3 to chat requests only, so more chunks fit per notes call and cards are fast enough to test and demo. Give embeddings their own limit of at most 2,048 bytes against the embedding model's 2,048-token context

## Question 3: Number of findings
How many findings should a valid card have?

A) 1 to 5 findings. Zero findings fails the card step. (Recommended)

B) 0 to 5 findings. A paper with nothing relevant to the question may have none.

C) 3 to 5 findings.

D) Other (please describe after [Answer]: tag below)

[Answer]: D. Each card should have 0-5 findings. The vision doc requires us to label off-topic papers as 
"not relevant" rather than letting them fail the card step. A zero-findings card must include a short reason, otherwise it fails as invalid output. All other card rules stay the same.

## Question 4: Invalid finding citations
A finding cites a chunk ID that does not exist in this paper. What happens?

A) The whole card output is invalid and the card step fails, so the Processor retries it (US-09: badly formatted output is a failed step). (Recommended)

B) Drop the bad reference. Fail only if a finding is left with no valid reference.

C) Other (please describe after [Answer]: tag below)

[Answer]: B. One invalid chunk ID is a small issue while retrying the card could cost minutes. With option B we still check quality by ensuring every finding is supported by at least one valid reference.

## Question 5: Normalization rules
FR-5.1 requires joining words split by line-break hyphens and collapsing whitespace. Should `normalize` do more?

A) Only FR-5.1: join hyphen + line break, collapse all whitespace to one space and strip. Case-sensitive.

B) FR-5.1 plus Unicode NFKC (turns PDF ligatures such as "ﬁ" into "fi"), straight versions of curly quotes and dashes, and case-folding. (Recommended: PDF extraction often yields ligatures and curly quotes, while the model writes plain text.)

C) Same as B but case-sensitive.

D) Other (please describe after [Answer]: tag below)

[Answer]: B. PDFs often transform text and change formatting which the model often doesn't do. This would cause correct quotes to be marked as unverified. Normalization should only be used for comparison while the user only sees the original text.

## Question 6: Hyphen at a line break
A real compound such as "self-report" may be split across lines as "self-\nreport". Joining it gives "selfreport", which will not match a quote written as "self-report". How should this be handled?

A) Join only when a lowercase letter follows the line break, and accept that rare compound words split at a line break will fail to match.

B) Check two normalized page versions, one joined ("selfreport") and one keeping the hyphen ("self-report"). The quote is verified if it matches either. (Recommended)

C) Remove every hyphen from both page and quote before comparing.

D) Other (please describe after [Answer]: tag below)

[Answer]: C. After joining hyphen + line break per FR-5.1, remove all remaining hyphens from both page and quote before comparing, so hyphenated words and multi-line words will match. A quote still has to match the page word for word, so ignoring hyphens only affects spelling within words and doesn't change where the quote is found and is simpler than the two page version.

## Question 7: Quotes that run across a page break
NFR-4.6 requires a test for a quote that runs across a page break but does not state the expected result. What should it be?

A) Verified if it starts on the cited page and continues on the next page. The cited page is where the quote begins.

B) Not verified (`not_found`). A quote must lie entirely on its cited page. (Recommended: this matches FR-5.1 literally and keeps the SC-2 manual check unambiguous.)

C) Other (please describe after [Answer]: tag below)

[Answer]: B. When the model chunks text, each chunk stays on one page. Therefore, it is unlikely the model would pick multi-page quotes in the first place. Additionally, page breaks often contain headers, page numbers etc. that would break the quote matching. Option B keeps the logic simple. 

## Question 8: Replacement request content
When a quote fails, what does the single replacement request (FR-5.2) give the model?

A) The text of the cited page (if the page exists), the failure reason (not found or too short) and an instruction to copy a passage of at least 8 words verbatim from that page. If the page number is out of range, use the chunks the card's findings cite instead. (Recommended)

B) The chunks the card's findings cite, so the model can choose any page.

C) The original notes-stage chunks that produced the quote.

D) Other (please describe after [Answer]: tag below)

[Answer]: A. The model already chose that page, so the correct passage is likely there and it only needs to copy it exactly. One page keeps the call small and fast, and the fallback to the findings' chunks handles an invalid page number.

## Question 9: Replacement call failure
The replacement request itself fails (model error, timeout or invalid JSON). What happens?

A) Keep the original quote with its failed status and `replaced=False`. The card is still saved, because quote failures are warnings (FR-11.5). (Recommended)

B) Fail the card step so the Processor retries the whole card.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. Quote failures are warnings under FR-11.5, so a failed replacement shouldn't throw away an otherwise good card and cost minutes to redo. The original quote stays on the card and is shown to users as "Not verified." Follow-up for U3 Functional Design: decide whether unverified quotes are excluded from, or clearly marked in, what the comparison model sees.

## Question 10: Failure signal from write_card
`component-methods.md` names `StepFailed`, but `errors.py` does not define it. What should `write_card` raise on invalid card output?

A) Add `StepFailed` to `errors.py` (a shared-file change, so it needs review from U3 and U4). U4's Processor catches it and retries the step. (Recommended)

B) Raise the existing `ModelError` for both transport and output failures.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. Since files already define this error it should be added to errors.py to keep the code consistent. It keeps ModelError distinct from this specific error

## Question 11: Thinking mode and JSON schemas (A-3, Q6)
How should thinking mode work with schema-enforced output?

A) Keep the current mapping (`reasoning_effort` set to `none` or `medium`) with a strict schema on every structured call. Add live `model`-marked tests to confirm the reply has valid JSON in `content` and no thinking text, in both modes. If a live test fails, stop and bring the result back for a decision. (Recommended)

B) When thinking is on, send no `response_format`. Ask for JSON in the prompt, strip any `<think>` block and validate the result in code.

C) Use Qwen3's `/think` and `/no_think` prompt switches instead of `reasoning_effort`.

D) Other (please describe after [Answer]: tag below)

[Answer]: A. reasoning_effort is enforced by Ollama, keeps thinking text out of the JSON, and can't be flipped by text inside a paper (prevent prompt-injection). U2 card calls use thinking off (reasoning_effort none) by default for speed (Q1). It is also possible to switch to on in other stages.

## Question 12: Property-based test properties (NFR-4.4)
Which property set should be blocking for `normalize` and `check_quote`?

A) `normalize` is idempotent, gives no leading, trailing or doubled spaces, and is unchanged by extra whitespace. A run of at least 8 words taken from a page's normalized text is `verified` on that page. Any quote under 8 words is `too_short`. A quote checked against a page number out of range is `not_found`. Adding whitespace or line breaks to a verified quote keeps it verified. (Recommended)

B) A, plus a cross-page property: a quote built from text unique to page i is `not_found` when cited on page j ≠ i.

C) Other (please describe after [Answer]: tag below)

[Answer]: B. A covers failing quotes while B also checks that a quote is actually on the page its cited as, which is what SC-2 depends on.

## Question 13: Quote checklist and stored-data check (US-26, US-27)
The U4 workload note allows these two stories to move to U2. Where should they live?

A) Keep them in U4 (Evaluation). U2 only provides `check_quote` and the quote statuses.

B) Move them to U2, whose owner already owns quote checking.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. Both stories depend on the evaluation run and the saved database and tracker.md, which U4 and U5 build, so they fit best in U4.

## Question 14: U2 owner and reviewer
Who owns and reviews U2? (The unit guidance pairs U2 with U1, which Nicole Lin owns.)

A) Nicole Lin owns U2. Reviewer to be named below.

B) Another team member owns U2 (name below).

C) Other (please describe after [Answer]: tag below)

[Answer]: B. Amber owns U2

---

## Boundaries

U2 writes only `cards.py`, `quotes.py`, its Model Client changes and `tests/u2_paper_cards/`. It does not commit cards, render them or decide how the web page styles statuses (U5). The display texts "Not verified: not found on PDF page N of [display name]", "Not verified: quote too short to locate reliably" and "No quotes could be verified" are defined here so U4 and U5 use the same wording. No frontend artifact is needed because U2 exposes library functions only.
