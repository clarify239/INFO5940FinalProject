# U2 Paper Cards implementation summary

## Scope

Amber Wang owns U2. Claire Cheng (cqc6) reviews U2 and finished the review on 2026-12-15: approved with follow-ups (see `review-notes.md`). The user approved the generated code on 2026-12-15. U2 implements card writing and quote checking for US-09 and US-10, plus the shared-contract and Model Client changes from the approved design and the live-check decision. Saving cards, labels, routes, jobs and evaluation stay in U3, U4 and U5.

## Created

- `research_tracker/quotes.py`: `normalize`, `check_quote`, `check_with_replacement`, `quote_warning`, `card_note`, the fixed display texts, the source-block helper and the replacement prompt.
- `research_tracker/cards.py`: `write_card` and its internal output records (`MetadataOutput`, `NoteFinding`, `NoteQuote`, `BatchNotes`, `SynthesisFinding`, `SynthesisOutput`), the prompts, batch planning, notes caps, check codes, split-and-redo and card validation.
- `tests/u2_paper_cards/`: `conftest.py`, `strategies.py`, `test_normalize.py`, `test_check_quote.py`, `test_replacement.py`, `test_cards.py`, `test_quote_properties.py` and `test_model_cards.py`.

## Modified

- `research_tracker/models.py`: `Metadata` keeps title, authors and year. New `CardBody` base for `CardOutput` and `Card` with required methods and limitations, 0 to 5 findings and `no_findings_reason`.
- `research_tracker/errors.py`: `StepFailed` and `OutputLimitReached`.
- `research_tracker/settings.py` and `.env.example`: `embedding_input_bytes` (default 2048), at least `chunk_bytes`.
- `research_tracker/model_client/base.py`: `message_dict`, `chat_payload` and `estimate_tokens` (bytes divided by 2, rounded up), shared by the client and `cards.py`.
- `research_tracker/model_client/ollama.py`: uses `chat_payload` and the ÷ 2 estimate, raises `OutputLimitReached` on a length-limited reply, and checks embeddings against `embedding_input_bytes`.
- `tests/conftest.py`, `tests/u0_foundation/strategies.py`, `test_models.py`, `test_settings.py` and `test_ollama_transport.py`: updated for the new card rules, setting and budget.
- `README.md`, `TechnicalDocument.md`, `requirements.md` (FR-4.2), `stories.md` (US-09) and `component-methods.md`.

## Decisions made during generation

- **Budget estimate.** The approved design used bytes divided by 3. A live check measured 2.11 bytes per token for table-like text, and Ollama silently cut an over-long prompt. Per the live-check decision, the estimate is now bytes divided by 2. Notes calls also carry a check code and are split and redone when cut short. The design artifacts were updated to match.
- **Check code placement.** The code is the first line of the system message, because Ollama cuts from the start of the prompt.
- **Chunk IDs per note finding.** Code keeps at most 3 chunk IDs per note finding, so the worst-case size of the notes is bounded when choosing caps. This is a small addition within the design's "shortening" rule.
- **Metadata input limit.** The metadata call sends only the first 6000 bytes of the first page. A token always covers at least one byte, so this request cannot exceed the 8192-token context or be cut short. Added at the user's request after review, replacing a fallback that packed first-page chunks under the estimate.
- **Note limits in bytes.** The notes field limits (240, 200, 200 and 300) are applied in UTF-8 bytes, not characters, so the worst-case notes size holds for non-English text.

## Known limits

- The synthesis and replacement calls have no check code. Under ÷ 2 a cut-short request is unlikely but not impossible, and nothing would report it. The user accepted this risk on 2026-12-15, because it is very unlikely except for very dense text, and a cut synthesis prompt lowers card quality while quote checks and metadata stay correct. A cut answer would fail the card step visibly. An earlier version of this summary wrongly said the user had accepted a similar metadata risk. That risk is now removed by the metadata input limit.
- The model can still write a weak or wrong finding. Validation checks shape and citations, not scientific accuracy. Quote verification checks location only (FR-5.5).
- Follow-ups for U3: whether unverified quotes are left out of, or marked in, what the comparison model sees, and how cards with no findings are presented.
- Shared changes to `models.py`, `errors.py`, Settings and the Model Client need review from U1, U3, U4 and U5 owners.
