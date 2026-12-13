# U1 PDF and retrieval domain entities

## Status

Functional design approved by the user on December 12, 2026. Person 1 drives U1 under the user's instruction. No other human identity or reviewer is inferred.

## Existing records

Use the approved ExtractedPdf, Chunk, PassageRef and Passage models. Extracted pages are an ordered list, with list index zero representing PDF page one. Preserve extracted page strings exactly so later quote checks use the same text. Empty pages remain in the list.

Chunk identifiers are p{page}-c{position}, with positive page and chunk positions. They are unique within a paper. Each chunk has one PDF page and exact character offsets into that page. Its text equals the source slice. New-paper passages carry NEW, while saved passages carry a positive paper ID.

## New errors

PdfRejected carries a short user-facing message and an HTTP-compatible status code for U5. Reject invalid files, size and page limits, encryption, insufficient text, missing trackers and duplicate committed hashes. Do not expose parser internals or document text in errors. Indexing errors remain background-step failures and are not reported as successfully accepted papers.

## Proposed tuning settings

| Setting | Initial value | Reason |
|---|---|---|
| Minimum extractable text | 100 non-whitespace characters across the PDF | Reject empty and nearly empty extraction without rejecting individual blank pages |
| Chunk byte limit | 1200 UTF-8 bytes | Keep text below the observed embedding context with a conservative margin |
| Chunk overlap | Up to 40 source characters | Preserve nearby context without large repeated passages |
| Embedding batch size | 8 chunks | Bound each request's batch and simplify output alignment |
| Maximum search results | 10 | Fit the collection limit and bound tool-result growth |

These are design defaults, not accuracy or latency guarantees. Input uses character offsets but chunks are limited by UTF-8 bytes. Do not confuse byte counts with model tokens. Validate positive settings and an overlap smaller than the minimum possible full chunk length under the byte limit so chunking always advances.

## Chroma representation

Use local persistent collections named passages and cards with cosine distance. Store precomputed vectors only. Passage IDs are {paper_id}:{chunk_id}. Card IDs are the decimal paper ID. Passage metadata contains paper_id, chunk_id, pdf_page, start_offset, end_offset and display_name. Passage documents contain exact extracted chunk text. Card records need only paper_id and the supplied card vector.

All entries carry a positive paper_id, including staged entries. SQLite commit in U5 determines whether a paper is visible. Chroma never decides commitment. Every saved search takes an explicit allowed-paper set from the store. An empty set returns no results without querying Chroma.

## Contract refinements for review

Keep existing upload and indexing function names from component-methods.md. The concrete PassageIndex implements add_paper, delete_paper, search and similar_paper_ids. Add an optional display_name keyword to add_paper so U5 can supply the card title or safe filename. The fallback is the neutral identifier Paper {paper_id}, never an invented title. Add get_passage(paper_id, chunk_id) for exact lookup. U5 must authorize that lookup against committed paper IDs before serving it to users or tools.

InMemoryPassages receives the new chunks and vectors and returns NEW passages. It does not store or commit a PDF. Its display name defaults to New paper and may be supplied by its caller.
