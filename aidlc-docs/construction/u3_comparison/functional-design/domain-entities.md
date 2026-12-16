# U3 Comparison domain entities

## Status

Functional design written on 2026-12-15 from the answers in `u3_comparison-functional-design-plan.md` and `u3_comparison-functional-design-clarification-questions.md`. Amber Wang owns U3. Claire reviews U3. Design approved by the user on 2026-12-15.

## Shared records changed by U3

These are changes to the shared `errors.py` and Settings. Per the U0 handover, each needs review from every unit that uses the changed item.

| Item | Change | Reviewed by | Source |
|---|---|---|---|
| `errors.py` | New `ComparisonFailed(StepFailed)`. Raised when the comparing step has used all its attempts. U4's Processor never retries the comparing step as a whole | U4 | Q15 |
| Settings | New `seed_count`: default 3, allowed 1 to 3 | U5 (Settings owner) | Q3, A-2 |

`models.py` does not change. `ClassificationOutput` and `Classification` already have the fields U3 needs. A redundant label's `section_id` is filled in by code (Q9), so the shared shape rules stay as they are.

`comparison_cap` keeps its default of 6 (Q1). `final_attempts` stays at 3.

## U3-internal records

These live in `research_tracker/agent/`. They are never saved or shared.

| Record | Fields | Used by |
|---|---|---|
| `CitationOutput` | `paper_id` (positive integer or `"NEW"`), `chunk_id` (nonblank) | Model output. The model never gives a page number |
| `LabelOutput` | `kind`, `section_id`, `new_section_name`, `redundant_with_paper_id`, `relationship`, `related_section_ids`, `reason`, `citations` (list of `CitationOutput`). All but `kind`, `reason` and `citations` are optional | What the model returns in a loop turn's text, and the JSON schema for the first-paper call and the final call |
| `SeenPassages` | A map from `(paper_id, chunk_id)` to the real `PassageRef` | The citable set (Q7). Code takes the page number from here |
| `Evidence` | New-card view, seed views, section list, question passages, retrieved passages in retrieval order | The final call (Q14) |
| `InvalidOutput(ValueError)` | A fixed reason code (see `business-rules.md`) | Raised by validation and turned into a re-ask or a retry. It never leaves U3 |
| `LoopState` | Calls used, consecutive failed turns, whether a lookup has run, messages, and the tool results that can be stubbed | `run_loop` |

`LabelOutput` is deliberately looser than `ClassificationOutput`. Code checks it against the store and the seen passages, and then builds the shared `Classification`.

## Views shown to the model

Quotes are never shown to the comparison model (Q6). Every passage reference is shown as `paper_id`, `chunk_id` and PDF page.

| View | Contents | Approximate size |
|---|---|---|
| New card (compact) | `paper_id: NEW`, title, year, findings (each cut to 240 characters, with its passage references), methods (cut to 300 characters), or `no_findings_reason` when there are no findings | up to about 2.2 KB |
| Seed (compact) | Paper ID, display name, section name, year, findings (each cut to 240 characters, with references), and a methods line: the `methods` text cut at a word boundary to at most 300 characters, "…" added if cut (Q3, CQ1). A card with no findings shows its `no_findings_reason` | 0.6 to 1.9 KB |
| Section list | Every existing section's ID and name, no summaries | up to about 0.7 KB for 9 sections |
| Question passages | The 2 chunks of the new paper closest to the research question, with full text | up to about 2.4 KB |
| `search_passages` result | Up to 3 passages, each with paper ID, display name, chunk ID, PDF page and text cut to 600 characters | up to about 2.1 KB |
| `read_card` result | The full card without quotes: metadata, all findings with references, full methods and limitations, or `no_findings_reason` | up to about 2.5 KB |
| `list_sections` result | Each section's ID, name, summary (cut to 300 characters) and paper count | up to about 3.5 KB |

All cutting is done at a word boundary, and "…" is added if text was cut. Cut text stays citable, because the citation names the real passage.

## Tool contract

These are the names, arguments and result fields shared with U5's store. Argument JSON must be an object with only the listed keys.

| Tool | Arguments | Result |
|---|---|---|
| `search_passages` | `query`: string, 1 to 300 characters after trimming. `scope`: `"saved"` (default) or `"new"`. `k`: integer 1 to 3, default 3 | List of `{paper_id, display_name, chunk_id, pdf_page, text}`. May be empty |
| `read_card` | `paper_id`: integer, a committed paper with a primary section | `{paper_id, display_name, section, title, authors, year, findings, methods, limitations, no_findings_reason}` |
| `list_sections` | none | List of `{section_id, name, summary, paper_count}` |

`"saved"` scope searches only committed papers with a primary section, using `TrackerStore.search_passages`. `"new"` scope searches the new paper's own chunks with `InMemoryPassages.search`. The query is embedded with U1's `embed_text`. Embedding calls do not count toward the model-call cap, but an embedding error makes the turn fail (FR-11.1).

## Fixed texts

| Text | Where |
|---|---|
| The shared relevance criteria (see `business-rules.md`) | First-paper call, every loop message set, final call |
| `SOURCE_RULE` and the `<<<SOURCE>>>` block markers, reused from `quotes.py` | Every comparison system message. All card, seed, passage and tool-result text sits inside a source block |
| Re-ask messages (see `business-rules.md`) | After a failed loop turn |

## Public functions

| Function | Change from `component-methods.md` |
|---|---|
| `classify(card, new_passages, card_embedding, question, store, client, settings) -> Classification` | Unchanged signature. Reads the single tracker with `store.get_tracker()`. Raises `ComparisonFailed` |
| `classify_first(card, new_passages, question, client, settings) -> Classification` | Adds `settings` (for the budget, the attempt count and `embed_text`) |
| `run_loop(card, seeds, tools, question, client, settings) -> Classification \| None` | Unchanged |
| `final_call(card, evidence, question, client, settings) -> Classification` | `evidence` becomes an `Evidence` record instead of `list[Passage]`, because it also carries the seeds and section list. Adds `settings` |
| `validate_classification(raw, seen, store, context) -> Classification` | Adds `context`: the allowed label kinds, the sections and the relevant paper IDs read at the start of the step. Raises `InvalidOutput` |
| `ToolBox(store, new_passages, client, settings, tracker_id)` | Adds `tracker_id`, so the tools read only this tracker's relevant papers |

`component-methods.md` is updated with these changes during Code Generation.
