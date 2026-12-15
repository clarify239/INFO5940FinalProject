# U1 PDF and retrieval functional-design plan

## Status

Nicole Lin is the U1 owner and driver, as assigned by the user. U0 is approved and its 78 implemented tests passed, including four live-model tests. The user approved this U1 design with Alright please go ahead and continue. No U1 application code or code-generation approval is claimed.

## Checklist

- [x] Read U0 contracts, unit boundaries, requirements and assigned stories
- [x] Record Person 1 as driver without inventing a full name or reviewer
- [x] Define upload validation and duplicate-detection behavior
- [x] Define page-preserving byte-bounded chunks and Unicode properties
- [x] Define embedding batches and long-text aggregation
- [x] Define local index metadata, paper allowlists and refusal behavior
- [x] Produce domain, business-logic and business-rule artifacts
- [x] Record installed Chroma probe outcome
- [x] Record explicit U1 design approval

## Proposed decisions for review

| Decision | Proposed choice | Reason |
|---|---|---|
| Low-text rejection | Under 100 non-whitespace characters across the PDF | Simple measurable scan/empty-text heuristic |
| Chunking | At most 1200 UTF-8 bytes with up to 40 source characters of overlap | Preserve exact offsets with a conservative embedding budget |
| Embedding requests | At most eight chunks per batch | Bound batching and preserve output order |
| Long card/query embeddings | Mean normalized vectors from bounded non-overlapping spans | Avoid dropping the end of text that exceeds one embedding request |
| Index metric | Cosine for both local and Chroma search | Keep ranking definitions aligned |
| Display identity | Optional display_name on add_paper and exact get_passage lookup | Preserve titles while supporting source-scoped retrieval |

These are agent-proposed technical defaults. User approval of this design accepts them, or requested changes revise them. No unresolved product-scope question was identified that requires a separate feature decision. Laptop performance and retrieval quality must be measured during implementation and later evaluation.

## Boundaries and next gate

The design does not implement web upload, model-generated cards, comparison or persistence commit. U1 writes only its own PDF/indexing components after this design and a separate exact-file code-generation plan are approved. No frontend artifact is required because U1 exposes library functions used by later units.

## Chroma probe result

Verified Chroma 1.5.9 using a temporary local collection outside the repository. Explicit vector insertion and query, paper_id filtering and telemetry-off configuration passed. A refusing function with both __call__ and embed_query raised the intended error on document-only add and text query. The initial __call__-only probe failed with a missing embed_query attribute and was corrected before this design was presented. No default embedding model was used. This is a library capability check, not completed U1 implementation.
