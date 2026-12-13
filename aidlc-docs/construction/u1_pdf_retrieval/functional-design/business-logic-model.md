# U1 PDF and retrieval business logic

## Scope

Implement PDF Intake, chunking, local embedding calls, in-memory new-paper retrieval and the local Chroma passage index. Primary stories are US-05 and US-06. U1 also supports the text and indexing portion of US-04 and supplies evidence retrieval for US-12 and US-18. It does not implement upload routes, job scheduling, cards, classification, tracker persistence or the final interface.

## Upload validation

1. Confirm that the requested tracker exists.
2. Reject an upload beyond 25 MiB or without the leading %PDF- marker.
3. Reject when ten committed papers are already saved. Not-relevant and redundant papers both count.
4. Hash the original bytes using SHA-256. Reject a committed duplicate before any model call.
5. Parse the in-memory bytes with pypdf. Reject unreadable and encrypted PDFs, including encryption with an empty password. Do not attempt decryption.
6. Reject zero pages and more than twenty pages.
7. Extract plain text page by page. Preserve empty pages and the exact resulting strings. Count non-whitespace characters across the document and reject fewer than 100.
8. Return ExtractedPdf without writing a file, database or index entry.

These checks occur during the upload request. A PDF header is a preliminary check, not proof of a valid PDF. Parser validation is still required. Exceptions become plain rejection messages. The size check does not guarantee a bound on decompressed parser memory, and the text threshold cannot perfectly distinguish scans or infer document language. OCR and automatic language detection remain outside the MVP.

## Chunking

Process pages in order and skip chunks only for pages with no non-whitespace text. Starting at character offset zero, extend each source slice while its UTF-8 representation stays within 1200 bytes. If the byte limit stops a chunk before page end, begin the next chunk up to 40 characters before the previous end. Never trim, normalize or rewrite a chunk's text. Ensure the next start advances at least one character. Include whitespace inside retained source spans.

Maintain all nonempty-page source coverage, including line breaks and Unicode characters. An individual Unicode code point must fit inside the configured byte budget. Chunk IDs are deterministic by page and chunk position. Long words do not need a special case because source slicing can split them and overlap supplies nearby context.

## Embeddings

Call the injected ModelClient in batches of at most eight chunks. Validate returned count, dimension and finite values before returning the combined batch. Embeddings from different batches must have the same dimension. No model call occurs for an empty chunk list. Do not index a partial result when any batch fails.

For embed_text used on a paper card or search query, split oversized text into the same bounded, non-overlapping spans. Embed those spans and average their vectors, then normalize the result to unit length. This produces one deterministic-size vector without dropping the end of a long card. Reject an empty or zero vector. Use the same local embedding model throughout a tracker. The aggregation is a retrieval design choice to evaluate later, not a claim of optimal ranking.

The loaded nomic runner reported a 2048-token context during U0. Use bounded spans rather than relying on the chat model's 8192-token configuration. Live U1 checks must exercise near-limit ASCII and Unicode spans, not only short probes.

## Retrieval

InMemoryPassages ranks new-paper chunks by cosine similarity using the supplied vectors and deterministic chunk-ID tie-breaking. It makes no model or disk call. Validate query dimension and reject nonfinite or zero vectors. Return up to the requested positive count, capped at ten, without inventing results for an empty index.

PassageIndex receives a local persistent Chroma client with anonymized_telemetry disabled and an explicit refusing embedding function for both collections. Supply both __call__ and embed_query refusal hooks required by the selected Chroma version. No document-only add, query_texts or default embedding download is permitted.

Before add_paper writes anything, validate IDs, unique chunk IDs, all vector counts and dimensions, page references and the supplied display name. Staged writes may still be interrupted across the two collections. U5 owns the final commit and startup cleanup. U1 provides repeatable delete_paper for removal from both collections and must report partial write failures rather than pretending to have a transaction across collections.

Queries use precomputed query vectors and a paper_id $in metadata filter on the explicit allowed set. Cap results by the number of eligible stored records. Recheck returned IDs against the allowed set. Do not fall back to an unfiltered query. Sort returned candidates by distance and stable ID for reproducibility, without promising global ordering of equal-distance candidates omitted by approximate search.

## Installed-library probe

A temporary Chroma probe is performed outside the application code to verify the refusing function, precomputed-vector add/query, allowed-paper filtering and telemetry-off configuration before selecting the implementation version. The initial probe showed that a __call__-only refusing function lacks embed_query for text queries. The revised probe includes both hooks. Actual probe outcomes and the selected version are recorded in the plan and audit, not assumed from documentation.

## References

- https://pypdf.readthedocs.io/en/stable/user/extract-text.html
- https://docs.trychroma.com/docs/collections/add-data
- https://docs.trychroma.com/docs/querying-collections/metadata-filtering

## Implementation details

The concrete PassageIndex accepts a local directory path. U5 supplies a path under its configured data directory. Existing collection vector dimensions are checked before writes so a mismatch can be rejected before either collection changes. Existing paper IDs cannot be overwritten. Search limits must be positive integers, and blank or whitespace-only displays are rejected before writes. These checks preserve the approved interface and visibility rules.

The refusing embedding function implements Chroma's EmbeddingFunction protocol, including empty serializable configuration and reconstruction, and registers its stable name. This avoids the legacy-function warning while preserving explicit refusal on both add and query. No inference provider is added.

## Readability review

Private chunking and validation helpers use descriptive names. Guard clauses keep dimension checks and chunk progress explicit. Public contracts and behavior are unchanged. Remove redundant test docstrings while retaining lowercase edge-case and later-unit handover notes.
