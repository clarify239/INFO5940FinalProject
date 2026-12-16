# U2 Paper Cards domain entities

## Status

Functional design written on 2026-12-15 from the answers in `u2_paper_cards-functional-design-plan.md` and `u2_paper_cards-functional-design-clarification-questions.md`. Amber Wang owns U2. Claire reviews U2 and finished the review on 2026-12-15. Design approved by the user on 2026-12-15.

## Shared records changed by U2

These are changes to the shared `models.py` and `errors.py`. Per the U0 handover, each needs review from every unit that uses the changed type (U3, U4, U5).

| Record | Change | Source |
|---|---|---|
| `CardOutput`, `Card` | `findings` holds 0 to 5 items (was unbounded) | Q3 |
| `CardOutput`, `Card` | New `no_findings_reason: Nonblank \| None`. Required when `findings` is empty. Must be `None` when there is at least one finding | Q3, CQ2 |
| `CardOutput`, `Card` | `methods` and `limitations` become required nonblank text. When the paper does not state them, the value is exactly "Not stated in the paper" | CQ3 |
| `Metadata` | Keeps only `title`, `authors` and `year`, which stay optional and display as "unavailable" | FR-4.2 |
| `errors.py` | New `StepFailed(RuntimeError)` for invalid card output | Q10 |
| `errors.py` | New `OutputLimitReached(ModelError)`, raised by the Ollama client when a reply stops at its length limit | Live-check decision |

Unchanged: `quotes` holds 1 or 2 items. `Finding.passages` holds at least one `PassageRef`. `Quote` keeps `status` and `replaced`.

### Meaning of `Quote.replaced`

- `replaced=True`: the saved text is the model's replacement quote, whatever its status (CQ6).
- `replaced=False`: the saved text is the original quote. This covers a quote that passed the first time, a replacement request that failed (Q9), and a skipped replacement (CQ5).

## Settings change

| Setting | Value | Reason |
|---|---|---|
| `embedding_input_bytes` | Default 2048, at most 2048, and at least `chunk_bytes` | Gives embeddings their own limit, sized to the embedding model's 2048-token context (Q2) |

Settings is maintained by U5 after the U0 freeze, so U5 reviews this change.

## U2-internal model-output records

These live in `cards.py`. They are never saved or shared.

| Record | Fields | Used by |
|---|---|---|
| `MetadataOutput` | `title`, `authors`, `year` (each optional) | Metadata call |
| `NoteFinding` | `text`, `chunk_ids` (at least one) | Notes call |
| `BatchNotes` | `batch_code`, `findings` (capped, see business rules), `method_note`, `limitation_note`, `quote_candidates` (at most 1, each `text` and `pdf_page`) | Notes call |
| `SynthesisFinding` | `text`, `chunk_ids` (at least one) | Synthesis call |
| `SynthesisOutput` | `findings` (0 to 5), `methods`, `limitations`, `quotes` (1 or 2 `RawQuote`), `no_findings_reason` | Synthesis call |
| `RawQuote` (shared, reused) | `text`, `pdf_page` | Replacement call |

The model cites chunk IDs only. Code builds each `PassageRef` from the real chunk, with `paper_id="NEW"` and the chunk's own `pdf_page`, so the model never supplies a page number for a finding.

## Fixed texts

U2 defines these so U4 and U5 show the same wording.

| Text | When |
|---|---|
| "Not verified: not found on PDF page N of [display name]" | Quote status `not_found` |
| "Not verified: quote too short to locate reliably" | Quote status `too_short` |
| "No quotes could be verified" | No quote on the card has status `verified`. Derived from statuses, never stored |
| "Not stated in the paper" | Value of `methods` or `limitations` when the paper does not state them |
| "unavailable" | Display of a missing title, authors or year |

## Public functions

| Function | Change from `component-methods.md` |
|---|---|
| `write_card(pages, chunks, question, client, settings) -> Card` | Unchanged signature. Raises `StepFailed` on invalid output. Transport errors stay `ModelError` |
| `normalize(text) -> str` | Unchanged. Rules defined in `business-rules.md` |
| `check_quote(quote, pages, pdf_page, min_words) -> QuoteStatus` | Unchanged |
| `check_with_replacement(quote, pages, context, client, settings) -> Quote` | Unchanged. `context` is the text the replacement request shows the model. An empty `context` skips the request |
| `quote_warning(quote, display_name) -> str \| None` | New. Returns the fixed warning text, or `None` for a verified quote |
| `card_note(card) -> str \| None` | New. Returns "No quotes could be verified" or `None` |
