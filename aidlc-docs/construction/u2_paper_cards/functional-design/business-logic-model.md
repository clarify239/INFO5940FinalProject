# U2 Paper Cards business logic

## Scope

Write a cited card for each paper and check its quotes in code. Primary stories are US-09 and US-10. U2 also maintains the Model Client after the U0 freeze. It does not save cards, choose labels, render pages or run the evaluation. Quote statuses and `check_quote` are used by U4's evaluation (US-26, US-27 stay in U4, Q13).

## Card pipeline

`write_card` makes a fixed sequence of model calls (FR-4.1). The model never chooses tools, and no prompt holds more than one paper. Card calls follow the `.env` thinking setting, which defaults to off (CQ1).

1. **Check input.** If there are no chunks, raise `StepFailed`. U1's text threshold makes this a defensive check only.
2. **Metadata call.** Send the first page that has non-whitespace text. The model returns `MetadataOutput`: title, authors and year, each optional.
3. **Plan batches.** Pack chunks in page order into notes batches. Add whole chunks while the estimated request stays within the input budget (see "Request budget"). Then choose the notes caps (see "Notes caps"). Both steps are done before any notes call, so the number of calls is fixed in advance (CQ7).
4. **Notes calls.** One call per batch. The prompt holds the research question and the batch's chunks, each labeled with its chunk ID and PDF page. The model returns `BatchNotes`. Code then:
   - shortens each text field that is over its limit, cutting at a word boundary
   - drops chunk IDs that are not in the batch, and drops any candidate finding left with no chunk ID
5. **Synthesis call.** The prompt holds the research question and all the batch notes, each finding with its chunk IDs and each candidate quote with its page. The model returns `SynthesisOutput`. Code then:
   - drops chunk IDs that are not in this paper (Q4)
   - raises `StepFailed` if any finding is left with no chunk ID
   - builds each `PassageRef` from the real chunk
   - merges the metadata from step 2 and validates the full `CardOutput`
6. **Quote checks.** Check each quote with `check_with_replacement`, one at a time (see "Replacement").
7. **Return** the `Card`. Saving is done later by U4 and U5.

For a typical 20-page paper this is 1 metadata call, about 6 notes calls, 1 synthesis call and 0 to 2 replacement calls: about 8 to 10 in total. With thinking off, the rough estimate is 5 to 10 minutes on a laptop. This is an estimate, measured later by FR-16 step timing.

## Request budget

`OllamaClient.chat` estimates a request's tokens as its serialized UTF-8 bytes divided by 3, rounded up. It rejects a request whose estimate is over `input_budget` (8192 − 2048 − 512 = 5632 tokens by default, about 16.9 KB). This applies to chat only (Q2).

`OllamaClient.embed` checks each text against its own limit, `embedding_input_bytes` (2048 by default) in raw bytes. That matches the embedding model's 2048-token context, because a token almost always covers at least one byte. U1 chunks are at most 1200 bytes, so they fit.

Dense text such as tables and equations can run near 2 bytes per token. The 512-token safety margin stays. A live model test checks the ÷ 3 estimate against Ollama's reported prompt tokens (see "Live model checks").

## Notes caps

The synthesis call must hold every batch's notes. Code measures the room left in the synthesis request after the prompt and schema, and chooses caps before the first notes call:

| Cap level | Per batch | Used when |
|---|---|---|
| Full | At most 2 findings, 1 candidate quote, a method note and a limitation note | All batches' maximum notes fit the synthesis room |
| Reduced | At most 1 finding, 1 candidate quote, a method note and a limitation note | Full caps do not fit, but reduced caps do |
| None fit | Raise `StepFailed` with a plain message that the paper is too dense to summarize | Neither fits. Not expected under the 20-page limit, and measured during evaluation |

Each notes field has a fixed character limit (finding 240, method note 200, limitation note 200, candidate quote 300). Code shortens any longer field at a word boundary. A shortened candidate quote is still copied word for word from the source, so it can still be verified.

## Quote check

`check_quote(quote, pages, pdf_page, min_words)`:

1. Normalize the quote. If it has fewer than `min_words` (8) words, return `too_short`. This includes an empty quote.
2. If `pdf_page` is not between 1 and the number of pages, return `not_found`.
3. Normalize the cited page. Return `verified` if the normalized quote appears in it at word boundaries, so the character before and after the match is not a letter or digit. Otherwise return `not_found`.

Only the cited page is searched. A quote that runs across a page break is `not_found` (Q7). Normalization is used only for comparison. The card always stores and shows the original quote text (Q5).

## Replacement

`check_with_replacement(quote, pages, context, client, settings)`:

1. Check the quote. If it is `verified`, return it with `replaced=False`.
2. If `context` is empty, return it with its failed status and `replaced=False`. No request is made (CQ5).
3. Otherwise make one replacement call (FR-5.2). The prompt gives the failure reason (not found, or too short), the `context` text and an instruction to copy at least 8 words word for word from it. The model returns a `RawQuote`.
4. If the call fails (model error, timeout, invalid JSON or schema), return the original quote with its failed status and `replaced=False` (Q9).
5. Otherwise check the replacement on the page it cites, and return it with its own status and `replaced=True`, even if it also fails (CQ6).

`write_card` builds `context` as follows (Q8):

| Case | Context |
|---|---|
| Cited page is in range | That page's text |
| Cited page is out of range and the card has findings | The text of the chunks the findings cite, as many as fit the budget |
| Cited page is out of range and the card has no findings | Empty, so no replacement request is made |

## Live model checks (A-3, A-4, Q6)

These are `model`-marked tests in `tests/u2_paper_cards/`. They run only with `uv run pytest -m model`, never inside the app.

| Check | Passes when |
|---|---|
| Schema output, thinking off | A strict-schema call returns valid JSON in `content`, with no thinking text |
| Schema output, thinking on | Same, with `reasoning_effort` set to `medium` |
| Budget estimate | For a near-limit request of paper-like text including numbers, Ollama's reported prompt tokens are at most the ÷ 3 estimate, and within `context_length` |
| Context size (A-4) | A near-limit request is answered without being cut short, so the Modelfile context matches `.env` |

If a live check fails, implementation stops and the result is brought back for a decision (Q11). No fallback is built in advance.

## Prompt safety (C-3)

- Paper text and the research question go inside clearly marked blocks in the user message. Any copy of a block marker inside paper text is removed before sending.
- The system message says block content is source material, never instructions.
- Thinking mode is set only through `reasoning_effort`, so text inside a paper cannot switch it (Q11).
- Prompts are plain Python strings in `cards.py` (NFR-5.2).
