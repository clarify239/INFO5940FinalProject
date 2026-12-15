# U2 Paper Cards business rules

## Card validity

A card is valid only when all of these hold. Otherwise `write_card` raises `StepFailed`, and U4's Processor retries the card step (US-08).

- It has 0 to 5 findings (Q3).
- A card with no findings has a nonblank `no_findings_reason`. A card with findings has none (CQ2).
- Each finding cites at least one real chunk of this paper. Unknown chunk IDs are dropped first, and only a finding left with none fails the card (Q4).
- `methods` and `limitations` are nonblank. "Not stated in the paper" is the valid value when the paper does not state them. A blank or "unavailable" value fails the card (CQ3).
- It has 1 or 2 quotes, each with a PDF page number of at least 1.
- Title, authors and year may be missing. They display as "unavailable" (FR-4.2).
- The model cannot set quote status, `replaced`, page numbers of findings or paper IDs. Code sets all of these.

A failed quote never makes a card invalid. Quote failures are warnings (FR-11.5). A card where no quote is verified is still saved, with the card-level note "No quotes could be verified" (FR-5.4).

## Normalization

`normalize(text)` applies these steps in order:

1. Unicode NFKC, so PDF ligatures such as "ﬁ" become "fi" (Q5).
2. Curly quotes become straight quotes. Hyphen and dash characters (U+2010 to U+2015 and the minus sign U+2212) become a plain "-". Soft hyphens (U+00AD) are removed.
3. A letter, then "-", then a line break (with any spaces around it), then a letter, is joined into one word (FR-5.1).
4. All runs of whitespace become one space, and leading and trailing spaces are removed (FR-5.1).
5. Case-folding, then NFKC again so the result is stable (Q5).
6. A "-" with a letter directly on both sides is removed, so "self-report" and "self-\nreport" both become "selfreport" (Q6, CQ4). Minus signs, number ranges and spaced dashes are kept, so "-5%" does not match "5%".

Words are the space-separated tokens of the normalized text. The minimum quote length is 8 words (FR-5.7).

## Quote status

| Condition | Status | Shown as |
|---|---|---|
| Fewer than 8 words after normalization (checked first) | `too_short` | "Not verified: quote too short to locate reliably" |
| Cited page is out of range | `not_found` | "Not verified: not found on PDF page N of [display name]" |
| Not on the cited page at word boundaries, including a quote that runs onto the next page | `not_found` | Same |
| Found on the cited page at word boundaries | `verified` | The quote, with no claim that it is interpreted correctly (FR-5.5) |

## Replacement rules

- Each failed quote gets at most one replacement request (FR-5.2).
- A replacement is checked exactly like the original.
- A returned replacement is saved even if it also fails, with `replaced=True` (CQ6).
- A failed replacement request keeps the original quote with `replaced=False` (Q9).
- No request is made when the cited page is out of range and the card has no findings (CQ5).
- Saved cards are never re-checked or changed later (FR-4.4).

## Required tests

| Area | Concrete evidence |
|---|---|
| Card pipeline (fake model) | Call order and count for one and several batches. Batches respect the budget. Caps drop from full to reduced, and fail when neither fits. Over-length notes fields are shortened at a word boundary. A wrong or missing check code, and a length-limited reply, each split the batch and redo both halves, with caps chosen again. A one-chunk batch that is still cut short fails |
| Card validation (fake model) | 0 findings with and without a reason. A reason alongside findings. 6 findings. Unknown chunk IDs dropped. A finding with only unknown IDs fails. Blank and "unavailable" methods fail. "Not stated in the paper" passes. Missing title, authors and year pass. `PassageRef` pages come from chunks |
| Thinking setting | Card calls send `reasoning_effort` `none` by default and `medium` when the setting is on |
| Prompt safety | Block markers inside paper text are removed. Paper text never appears in the system message |
| NFR-4.6 hard cases | 7 words is `too_short` and 8 is `verified`. Empty quote. Line-break hyphenation. A hyphenated compound split at a line break. Ligatures and curly quotes. Different capitalization. A quote running across a page break. The right quote on the wrong page. Page 0, a negative page and a page past the end. "-5%" against "5%". "result" against "results" |
| Replacement (fake model) | Verified first time, so no call. A replacement that passes. A replacement that also fails is saved with `replaced=True`. A failed request keeps the original with `replaced=False`. Empty context makes no call |
| Display texts | `quote_warning` and `card_note` return the exact fixed wording |
| Model Client | The ÷ 2 estimate accepts and rejects at the boundary. A length-limited reply raises `OutputLimitReached`. The embedding byte limit is enforced separately. Settings rejects `embedding_input_bytes` below `chunk_bytes` or above 2048 |
| Live model (`model` marker) | The four checks in `business-logic-model.md` |

Use synthetic text and the fake model. Keep tests and source simple and readable, with only necessary lowercase comments.

## Property-based tests (Q12 B)

| Rule | Property |
|---|---|
| PBT-03 | `normalize` is idempotent |
| PBT-03 | `normalize` output has no leading, trailing or doubled spaces |
| PBT-03 | Adding whitespace or line breaks between words does not change `normalize` output |
| PBT-03 | A run of at least 8 words taken from a page is `verified` on that page |
| PBT-03 | Any quote under 8 words is `too_short` |
| PBT-03 | Any page number out of range gives `not_found` for a quote of 8 or more words |
| PBT-03 | A verified quote stays verified when only its whitespace differs |
| PBT-03 | A quote made from text unique to page i is `not_found` when cited on any other page j |
| PBT-07 | Reusable generators for page text, and for page sets whose quoted runs appear on only one page |
| PBT-08 | Shrinking stays on, and the seed 5940 is logged |
| PBT-09 | Hypothesis with pytest |

PBT-02 applies to the changed `Card` round trip. The U0 card strategy is updated for required methods and limitations and the new reason field. Model behavior is tested with the fake model and the evaluation, not property tests (NFR-4.5).

## Upstream effects (applied after approval)

- `models.py`, `errors.py` and Settings change as listed in `domain-entities.md`. Review needed from U3, U4 and U5.
- The Model Client budget change needs review from U1 (Nicole Lin), U3 and U4.
- FR-4.2 and US-09: findings become 0 to 5, a card with no findings carries a reason, and missing methods or limitations read "Not stated in the paper".
- `component-methods.md`: add `quote_warning`, `card_note` and `StepFailed`.
- Follow-ups for U3 Functional Design:
  - decide whether unverified quotes are left out of, or clearly marked in, what the comparison model sees (Q9)
  - decide how a card with no findings is presented to the comparison model
- No new user story or product feature is introduced.
