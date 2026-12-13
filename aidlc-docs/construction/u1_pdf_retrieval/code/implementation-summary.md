# U1 PDF and retrieval implementation

## Implemented

- PDF validation and page-by-page extraction with pypdf 7.3.1
- SHA-256 duplicate checks against committed records before extraction or model calls
- Exact page-bounded chunks with source offsets, 1200-byte limits and overlap
- Embedding batches and bounded long-text mean-vector aggregation
- In-memory cosine search over NEW passages
- Local Chroma 1.5.9 passage and card collections with supplied vectors, telemetry off and paper filters
- Exact passage lookup, persistent reopen and repeatable deletion

The code and tests use straightforward helpers and lowercase necessary comments. They contain no semicolons or em dashes. Current README, technical and vision prose also passes that punctuation check. Historical audit quotations and installed upstream rules are preserved verbatim.

## Boundaries

Person 1 drives U1. US-05 and US-06 rejection behavior is implemented and tested at the library boundary. US-04 extraction and indexing and US-12/US-18 retrieval are supported. Browser forms and error display remain U5 work. No paper card, classification, background job or SQLite tracker commit is implemented by U1.

U5 must supply committed-relevant paper allowlists, authorize exact lookups, provide the display title or filename and clean up staged entries after a failed commit. U2 receives exact source chunks and must retain their page references. U3 receives bounded query embeddings and read-only search data. Chroma cannot embed documents or queries itself.

## Review status

Implementation and verification are ready for review. All 133 implemented U0 and U1 tests passed, including seven live-model checks. U1 awaits generated-code approval. No commit or push occurred.

## Readability review

Clarified private chunking and validation helper names, used explicit progress checks and guard clauses, and removed two redundant test docstrings. The four retained source comments explain edge cases or U5 responsibilities and are lowercase. Public interfaces remain unchanged.
