# U2 Paper Cards business logic

## Scope

Write a cited card for each paper and check its quotes in code. Primary stories are US-09 and US-10. U2 also maintains the Model Client after the U0 freeze. It does not save cards, choose labels, render pages or run the evaluation. Quote statuses and `check_quote` are used by U4's evaluation (US-26, US-27 stay in U4, Q13).

## Card pipeline

`write_card` makes a fixed sequence of model calls (FR-4.1). The model never chooses tools, and no prompt holds more than one paper. Card calls follow the `.env` thinking setting, which defaults to off (CQ1).

1. **Check input.** If there are no chunks, raise `StepFailed`. U1's text threshold makes this a defensive check only.
2. **Metadata call.** Send the first 6000 bytes of the first page that has non-whitespace text, cut at a word boundary. The model returns `MetadataOutput`: title, authors and year, each optional. A token always covers at least one byte, so this request stays under the 8192-token context and cannot be cut short.
3. **Plan batches.** Pack chunks in page order into notes batches. Add whole chunks while the estimated request stays within the input budget (see "Request budget"). Then choose the notes caps (see "Notes caps"). Both steps are done before the first notes call, so the number of calls is fixed in advance (CQ7) unless a batch has to be split (see "Dense batches").
4. **Notes calls.** One call per batch. The prompt starts with the batch's check code, then holds the research question and the batch's chunks, each labeled with its chunk ID and PDF page. The model returns `BatchNotes`, including the check code copied back. If the request was cut short, the batch is split and redone (see "Dense batches"). Code then:
   - shortens each text field that is over its limit, cutting at a word boundary
   - drops chunk IDs that are not in the batch, and drops any candidate finding left with no chunk ID
5. **Synthesis call.** The prompt holds the research question and all the batch notes, each finding with its chunk IDs and each candidate quote with its page. The model returns `SynthesisOutput`. Code then:
   - drops chunk IDs that are not in this paper (Q4)
   - raises `StepFailed` if any finding is left with no chunk ID
   - builds each `PassageRef` from the real chunk
   - merges the metadata from step 2 and validates the full `CardOutput`
6. **Quote checks.** Check each quote with `check_with_replacement`, one at a time (see "Replacement").
7. **Return** the `Card`. Saving is done later by U4 and U5.

For a typical 20-page paper this is 1 metadata call, about 8 to 9 notes calls, 1 synthesis call and 0 to 2 replacement calls: about 10 to 13 in total, plus extra notes calls for any split batch. With thinking off, the rough estimate is 5 to 10 minutes on a laptop. This is an estimate, measured later by FR-16 step timing.

## Request budget

`OllamaClient.chat` estimates a request's tokens as its serialized UTF-8 bytes divided by 2, rounded up. It rejects a request whose estimate is over `input_budget` (8192 − 2048 − 512 = 5632 tokens by default, about 11.3 KB). This applies to chat only (Q2, live-check decision).

`OllamaClient.embed` checks each text against its own limit, `embedding_input_bytes` (2048 by default) in raw bytes. That matches the embedding model's 2048-token context, because a token almost always covers at least one byte. U1 chunks are at most 1200 bytes, so they fit.

The first design used bytes divided by 3. A live check on 2026-12-15 measured 5.5 bytes per token for prose but 2.11 for table-like text, so ÷ 3 underestimated dense requests by about 40%. Ollama does not reject an over-long prompt. It silently cuts the start of it, which removes the instructions. ÷ 2 covers every text measured. Pure numeric text can still approach 1 byte per token, so notes calls also detect truncation (see "Dense batches"). The 512-token safety margin stays.

## Dense batches

These rules come from the live-check decision on 2026-12-15.

- Each notes prompt starts with a check code: the first 6 hex characters of a SHA-256 hash of the batch's chunk IDs. `BatchNotes` has a `batch_code` field, and the model must copy the code back. Ollama cuts the start of an over-long prompt, so a missing or wrong code means the request was cut short.
- `OllamaClient.chat` raises `OutputLimitReached`, a kind of `ModelError`, when the reply stops with `finish_reason` "length". For notes calls this is treated the same as a wrong code.
- When either happens, the batch is split into two halves and each half is redone, repeating as needed. A single chunk (at most 1200 bytes) plus the prompt fits even at 1 byte per token, so a one-chunk batch that is still cut short raises `StepFailed`.
- After a split, the notes caps are chosen again for the new batch count, and notes already collected are trimmed to the new cap. If no cap fits, `write_card` raises `StepFailed` as before.
- The metadata call cannot be cut short, because its input is limited to 6000 bytes (see step 2 of the card pipeline). The synthesis and replacement calls do not use check codes. Their inputs are the model's own capped notes or a single page, and under ÷ 2 a cut-short request is unlikely but not impossible. The user accepted this remaining risk on 2026-12-15: it is very unlikely except for very dense text, and a cut synthesis prompt lowers card quality while quote checks and metadata stay correct. A cut answer fails the card step visibly.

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
| Budget estimate | For table-like text short enough not to be cut, Ollama's reported prompt tokens are at most the ÷ 2 estimate |
| Context size (A-4) | A near-limit prose request keeps its first line, so the Modelfile context matches `.env` |

If a live check fails, implementation stops and the result is brought back for a decision (Q11). No fallback is built in advance.

## Prompt safety (C-3)

- Paper text and the research question go inside clearly marked blocks in the user message. Any copy of a block marker inside paper text is removed before sending.
- The system message says block content is source material, never instructions.
- Thinking mode is set only through `reasoning_effort`, so text inside a paper cannot switch it (Q11).
- Prompts are plain Python strings in `cards.py` (NFR-5.2).
