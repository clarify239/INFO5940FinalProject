# U1 PDF and retrieval code-generation plan

## Status and scope

The user approved the U1 functional design with Alright please go ahead and continue. The user approved this code plan with the request to continue and avoid semicolons and em dashes. Nicole Lin owns and drives U1. Implement PDF validation, source-preserving chunks, bounded local embeddings, new-paper search and the Chroma index. Keep routes, jobs, cards, classification and SQLite commit in their existing later units.

The three U1 design artifacts are the source of truth. U1 depends on approved U0 records, settings, ModelClient and TrackerStore contracts. Primary stories are US-05 and US-06. U1 supports extraction and indexing in US-04 and retrieval in US-12 and US-18. Full browser acceptance awaits U5.

## Exact files

### Create application files

- research_tracker/pdf_intake.py
- research_tracker/indexer.py
- research_tracker/vectors.py
- research_tracker/storage/passages.py

### Ensure package marker files

- research_tracker/__init__.py
- research_tracker/model_client/__init__.py
- research_tracker/storage/__init__.py
- tests/__init__.py
- tests/fakes/__init__.py
- tests/contracts/__init__.py
- tests/u0_foundation/__init__.py

These existing U0 package markers must also reach the original checkout during transfer.

### Create test files

- tests/u1_pdf_retrieval/__init__.py
- tests/u1_pdf_retrieval/conftest.py
- tests/u1_pdf_retrieval/strategies.py
- tests/u1_pdf_retrieval/test_pdf_intake.py
- tests/u1_pdf_retrieval/test_chunking.py
- tests/u1_pdf_retrieval/test_embeddings.py
- tests/u1_pdf_retrieval/test_search.py
- tests/u1_pdf_retrieval/test_passages.py
- tests/u1_pdf_retrieval/test_model_embeddings.py

### Modify existing files

- research_tracker/settings.py
- research_tracker/storage/contracts.py
- pyproject.toml
- uv.lock
- .env.example
- README.md
- TechnicalDocument.md
- VisionDocument.md
- tests/u0_foundation/test_settings.py
- tests/u0_foundation/test_scaffold.py
- aidlc-docs/inception/application-design/component-methods.md
- aidlc-docs/inception/application-design/components.md
- aidlc-docs/inception/user-stories/stories.md
- aidlc-docs/construction/plans/u1_pdf_retrieval-functional-design-plan.md
- aidlc-docs/construction/plans/u1_pdf_retrieval-code-generation-plan.md
- aidlc-docs/aidlc-state.md
- aidlc-docs/audit.md

### Create implementation summaries

- aidlc-docs/construction/u1_pdf_retrieval/code/implementation-summary.md
- aidlc-docs/construction/u1_pdf_retrieval/code/verification-summary.md

No application code goes inside aidlc-docs. No downloaded papers, model weights, temporary probes or generated databases enter the repository. Amend this plan before creating any additional project file or changing a design decision.

## Step 1 update dependencies and shared contracts

- [x] Add pypdf and Chroma to pyproject.toml. Use the verified Chroma 1.5.9 version and resolve a compatible current pypdf version. Regenerate uv.lock using uv and verify uv sync --locked.
- [x] Add validated tuning settings for 100 non-whitespace extraction characters, 1200-byte chunks, 40-character overlap, eight-text embedding batches and ten search results. Keep accepted upload and comparison limits unchanged. Document settings in .env.example.
- [x] Add optional display_name to PassageIndex.add_paper and exact get_passage to the shared protocol. Update component methods and the remaining US-04 page-or-pages wording to the approved single-page contract. Do not mark browser stories complete.

## Step 2 implement PDF Intake

- [x] Implement PdfRejected, sha256_of, extract_pages and check_upload in pdf_intake.py with the approved validation order.
- [x] Use pypdf on in-memory bytes. Reject malformed or encrypted files, zero or more than twenty pages and insufficient document text. Preserve every page's extracted text and its original position.
- [x] Check tracker existence, 25 MiB size, PDF marker, ten-paper limit and committed duplicate hash before background processing or model use. Return ExtractedPdf without saving any state. Use safe display-only filenames and plain errors for U5.

## Step 3 implement chunks and embeddings

- [x] Implement page-bounded byte-limited spans in indexer.py with exact character offsets, deterministic IDs and guaranteed forward progress. Preserve coverage of nonempty pages and never normalize source text.
- [x] Implement small vector helpers in vectors.py for dimension, finite-value and nonzero checks, cosine scores and normalization. Use simple loops and short descriptive names.
- [x] Implement embed_chunks in batches of eight and reject partial or inconsistent output. Implement embed_text using bounded non-overlapping spans, mean vectors and unit normalization. Do not silently truncate long cards or queries.

## Step 4 implement new-paper retrieval

- [x] Implement InMemoryPassages with injected chunks and vectors, no disk or model calls. Preserve NEW references and an optional display name.
- [x] Validate query vectors, clamp positive result counts to ten and rank by cosine with deterministic source-ID tie-breaking. Empty collections return no results.

## Step 5 implement the local Chroma index

- [x] Implement the concrete PassageIndex in storage/passages.py with two persistent cosine collections, telemetry disabled and an explicit refusing embedding function implementing both __call__ and embed_query.
- [x] Validate all inputs before writes. Store source metadata and supplied vectors with paper-scoped IDs. Add a neutral fallback display name, never an invented title.
- [x] Implement filtered search, similar_paper_ids, exact get_passage and repeatable delete_paper across both collections. Empty allowlists return immediately. Recheck allowed IDs after query and never fall back to unfiltered search.
- [x] Report interrupted or partial writes explicitly. U5 retains responsibility for SQLite-gated visibility and startup orphan cleanup. Do not claim cross-collection atomicity.

## Step 6 add deterministic and property tests

- [x] Generate tiny synthetic PDFs using pypdf writer and text streams in conftest.py. Avoid downloaded papers, binary fixtures and extra PDF-writing dependencies.
- [x] Test all rejection reasons, inclusive limits, duplicates before model calls, unchanged store snapshots, mixed blank/text pages and page-preserving extraction.
- [x] Add reusable Hypothesis strategies and properties for exact source slices, Unicode byte limits, monotonic progress, complete nonempty-page coverage, stable IDs and chunk JSON round trips. Keep shrinking enabled and use existing seed-5940 CI.
- [x] Test embedding batches, batch order, mismatched dimensions, zero/nonfinite vectors, failed later batches, long-text aggregation and empty inputs.
- [x] Test in-memory ranking, source identity, ties and count bounds. Test real temporary Chroma persistence, filtered queries, exact IDs, reopen, repeated deletion and refusal on document-only add and text query. These tests must not contact Ollama or default embedding providers.
- [x] Extend existing settings tests for new limits and invalid overlaps. Keep comments lowercase and necessary. Prefer straightforward loops and guard clauses over compressed logic.

## Step 7 run live embeddings and regression checks

- [x] Add model-marked tests for near-limit ASCII and Unicode chunks through the real local nomic model. Check valid vectors, consistent dimensions and full input-span coverage. Distinguish bounded-input checks from general long-paper quality.
- [x] Run uv sync --locked, the seeded deterministic suite and the full suite including U0 and U1 live-model tests. Record exact commands, versions, outcomes and any warning or unavailable prerequisite.
- [x] Check syntax, lowercase comments, formatting, required file inventory and git diff --check. Ensure temporary databases, weights and test output remain outside submission files. Fix failures through the design-first workflow.

## Step 8 document results and present code review

- [x] Update README and TechnicalDocument with only the new dependencies, settings, commands and implemented U1 library scope. Do not imply the upload interface is ready.
- [x] Write concise implementation and verification summaries. Record US-05/US-06 library evidence and later U5 display dependencies, plus retrieval and source-preservation evidence.
- [x] Update executed plan checkboxes, audit and state accurately. Present generated code and real test results for approval. Do not mark U1 complete or start U2 before generated-code approval. Do not commit or push without instruction.

## Extension coverage

| Rule | Implementation evidence planned |
|---|---|
| PBT-02 | Chunk and source-reference serialization round trips |
| PBT-03 | Exact slices, coverage, page identity, byte bounds and progress |
| PBT-07 | Reusable valid Unicode pages and constrained vector generators |
| PBT-08 | Enabled shrinking and existing logged CI seed 5940 |
| PBT-09 | Existing Hypothesis and pytest setup |

Other PBT rules remain advisory under partial mode. Security and resiliency extensions remain disabled. Existing local processing, upload checks and telemetry restrictions remain requirements.

## Next gate

Request Changes to revise this plan, or Continue to Next Stage to approve this exact file inventory and sequence. Plan approval permits U1 code generation. It does not approve the generated code or start U2.

## Current result

The planned implementation and verification are complete. The final terminal-server run passed all 133 implemented tests, including seven live-model checks. Earlier restricted-server failures remain in the verification record. U1 generated code was approved by the user with Continue to next stage on 2026-12-15. No failed check was waived.

## User-requested readability correction

Revise private helper names and guard clauses in research_tracker/indexer.py and research_tracker/storage/passages.py. Remove redundant module docstrings in tests/fakes/fake_store.py and tests/u0_foundation/test_model_smoke.py. Keep public interfaces unchanged and rerun the full suite. Update existing implementation, verification, state and audit records with actual outcomes.
