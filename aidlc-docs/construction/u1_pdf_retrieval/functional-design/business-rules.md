# U1 PDF and retrieval business rules

## Validation and visibility

- Rejected uploads write no persistent state and make no model calls.
- Size is limited to 25 MiB, matching the approved U0 setting. Twenty pages and ten saved papers are inclusive maxima.
- Duplicate detection uses exact PDF bytes and committed hashes only. A failed uncommitted upload can be retried.
- All encrypted PDFs are rejected. Mixed blank and text pages retain their original PDF page positions.
- Extracted text is not normalized during ingestion or chunking. Later quote verification owns normalization.
- Chunks stay within one source page and the configured UTF-8 byte limit. IDs are paper scoped.
- Failed embedding batches return no partial indexable result. All chunk and card vectors within the index use one consistent nonzero dimension.
- New-paper retrieval uses NEW references and no persistent index. Saved retrieval always receives the store's committed-relevant allowlist.
- Index writes do not mark a paper committed. U5 controls exposure and recovery.
- Empty allowlists return no results, and invalid query vectors fail explicitly.
- Chroma must never generate embeddings, download a default embedding model or send telemetry.

## Required tests

| Area | Concrete evidence |
|---|---|
| Upload checks | Invalid magic, unreadable PDF, encryption, zero pages, twenty versus twenty-one pages, byte limit, missing tracker, full tracker and insufficient text |
| Duplicate checks | A committed matching hash is rejected before model use, while an uncommitted hash is allowed |
| Source preservation | Text and blank-page positions survive extraction and chunks map to exact source slices |
| Unicode chunking | Byte bounds, character offsets, deterministic IDs, overlap and forward progress |
| Embedding batches | Batch order, dimension consistency, failed later batches, empty input and bounded long card/query aggregation |
| New-paper search | Cosine ranking, NEW identity, ties, wrong dimensions, zero vectors and count bounds |
| Chroma integration | Real temporary local collections, explicit vectors, paper filters, empty filters, exact passage IDs, persistent reopen and repeated deletion |
| Automatic embedding refusal | Both collection add without vectors and text queries fail rather than calling a default embedding model |
| Live model | Planned local nomic model processes near-limit ASCII and Unicode spans with valid finite vectors |

Generate tiny PDF fixtures during tests using pypdf's own writer and explicit text streams. Do not add downloaded research papers or an extra PDF-generation dependency just for fixtures. Use synthetic text and temporary paths. Keep tests and source readable with short descriptive helpers and only necessary lowercase comments.

## Property-based tests

PBT-02 covers serialization of page-bounded chunks and references. PBT-03 covers exact source slices, full nonempty-page coverage, monotonic progress and byte bounds. PBT-07 requires reusable Unicode page and valid-vector generators. PBT-08 keeps shrinking enabled and logs seed 5940 in the existing CI workflow. PBT-09 continues using Hypothesis with pytest. Real-model output is tested through explicit examples and live probes, not property tests.

Other PBT rules remain advisory under the approved partial mode. Security and resiliency extensions remain disabled, while the existing local-processing and file-validation requirements still apply. Tests establish the defined local behavior, not scientific-paper completeness or classification quality.

## Upstream effects

Update the shared PassageIndex protocol for optional display names and exact lookups after this design is approved. Add U1 tuning settings without changing the accepted MVP limits. Clarify US-04's remaining page-or-pages wording to the approved one-page chunk contract. Carry the final implementation's dependency versions and run instructions into the technical document and README. No new user story or product feature is introduced.
