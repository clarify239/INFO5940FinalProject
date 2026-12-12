# U0 Foundation domain entities

## Review status

Proposed functional design for the final project's Foundation unit. This document requires review before code generation. It uses the technical choices drafted at the user's request and the instruction to continue U0. It does not certify laptop setup, team assignments or model accuracy.

## Purpose and sources

Define the shared data contracts needed by the existing units. Sources are the U0 definition, approved component methods, requirements FR-1 through FR-17, stories US-01 through US-29 and the U0 design plan. U0 implements the contracts and test fixtures, not the later units' business logic.

## Representation decisions

- Python 3.12 is the supported runtime.
- Pydantic models reject unknown fields. Semantic boundary validation rejects impossible values instead of silently repairing them.
- Persistent data models use typed missing values internally. The web page and Markdown render those as unavailable.
- Raw model output is separate from application-validated records. Generated output cannot declare a quote verified or a paper committed.
- Lists use deterministic order in serialized output. Individual source references are immutable and hashable for evidence validation.
- JSON round trips preserve typed meaning. Bytes in an extracted PDF remain an in-memory input and are not placed inside model prompts or ordinary record JSON.

## Identifiers and source references

| Identifier | Representation and rule |
|---|---|
| Tracker ID | Positive integer allocated by the store. Only one tracker is exposed in the MVP |
| Paper ID | Positive integer allocated for a committed paper. Uncommitted citations use the explicit NEW sentinel |
| Section ID | Positive integer allocated by the store. A proposed new section has a name before commit |
| Job and notice ID | Positive integer. Job state is operational metadata, not a committed paper |
| Chunk ID | Stable string unique within one paper, derived from its 1-based PDF page and chunk position. Retrieval uses the pair of paper ID and chunk ID, never the chunk ID alone. During one uncommitted upload, NEW identifies that draft's paper scope |
| PDF page | Positive integer. A validator with the source document must also check the upper bound |
| PDF digest | Lowercase SHA-256 hexadecimal string, exactly 64 characters |

Each retrievable chunk belongs to exactly one PDF page. Multiple chunks may share a page, and one model request may receive chunks from several pages. Citation resolution is deterministic and never guesses which page within a multipage chunk supports a quote.

NEW is resolved only at commit. Every reference to NEW in the incoming card, label and summary update is rewritten to the new paper ID in the same validated commit. References to existing papers must resolve to a committed permitted record. The real commit implementation belongs to U5, while the fake exercises the same contract.

## Publication metadata

| Field | Internal value | Display behavior |
|---|---|---|
| Title | Nonempty string or missing | Show title or unavailable |
| Authors | Ordered nonempty author names or missing | Show names or unavailable |
| Year | Positive four-digit-compatible integer or missing | Show year or unavailable |
| Methods | String describing available methods or missing | Show description or unavailable |
| Limitations | String describing stated limitations or missing | Show description or unavailable |

A missing year is not zero and is not included in the numeric year range. No current-year assumption is used to invent an unknown date. Blank and unavailable metadata from model output are normalized to a missing value at the validated boundary. A paper's display name falls back to the safe original filename when its title is missing. The original filename never determines a storage path.

## Shared records

| Record | Required information and invariants |
|---|---|
| ExtractedPdf | PDF bytes, original filename, digest and ordered extracted pages. Byte and page limits are validated by U1 |
| Chunk | Chunk ID, one PDF page, text and offsets within that page. Text must match the referenced extracted page span |
| PassageRef | Paper ID or NEW, chunk ID and PDF page. Stable equality supports the agent's seen-evidence set |
| Passage | PassageRef, display name and the actual retrieved text |
| RawQuote | Model-proposed text and PDF page only. It has no verification field |
| Quote | Text, PDF page, application-computed status and whether a replacement was requested |
| Finding | Finding text and source references. Relevant factual findings need supporting references |
| CardOutput | Metadata, findings, methods, limitations and one or two raw supporting quotes under the approved card requirement |
| Card | Validated metadata, findings and application-checked quotes. Once committed, later uploads do not change it |
| ClassificationOutput | Model-proposed label, targets, relationship, related sections, reason and citations. It is not trusted until checked |
| Classification | Validated label with one primary placement or no placement for a not-relevant paper |
| Section | Stable ID and name plus a rewritable summary |
| Tracker | Stable ID, nonblank research question and current overview |
| TrackerUpdate | Proposed section creation or summary rewrite plus overview. It does not write storage |
| PaperDraft | New extracted PDF, chunks, embeddings, card, classification and tracker update, all held before commit |
| PaperRecord | Committed paper ID, original filename, display name, card, classification and section membership |
| Coverage | Counts computed by application code from committed records. Every saved paper, including redundant and not-relevant papers, counts toward the ten-paper limit. Redundant papers count once in their primary section and separately in the redundant subtotal. Not-relevant papers contribute no section count. Secondary links never add counts. Year bounds use all committed papers, including not-relevant papers, and exclude unknown years, whose count is shown separately. Bounds are missing when no publication year is known |
| TrackerView | Committed tracker, sections, papers, coverage and operational notices for rendering |
| JobStatus | Idle, processing, done or failed state, optional step, filename, error and committed paper ID |
| Notice | Stable ID and original filename for an interrupted uncommitted upload |
| TimingRecord | Step name, elapsed duration, model identity and nonsecret configuration snapshot |

## Label variants

| Kind | Required fields | Forbidden or constrained fields |
|---|---|---|
| New angle | Broad new-section name, reason and new-paper evidence | No existing primary section, redundant target or addition relationship |
| Adds to | Existing primary section, relationship, reason and evidence from new and existing relevant papers | No new-section name or redundant target |
| Redundant | Existing relevant paper, that paper's primary section, reason and both-paper evidence | No new-section name or addition relationship |
| Not relevant | Reason and new-paper evidence | No primary section, new-section name, redundant target, relationship or secondary sections |

All relevant variants may name distinct existing secondary sections. A secondary link never duplicates the primary section, creates a new section or contributes to counts. Target existence and retrieved-evidence checks require store context and belong to U3. U0 implements only structural validation and contracts for these checks.

## Settings contract

| Setting | Initial design value or rule |
|---|---|
| Model | A local custom model built from Qwen3 8B using the supplied Modelfile |
| Embedding model | nomic-embed-text |
| Ollama address | Loopback only with an explicit port. Remote URLs and embedded credentials are rejected |
| Data directory | data by default. Tests and evaluation must use a separate directory |
| Context length | Initial proposed value 8192, matching the Modelfile. Not a measured performance claim |
| Thinking | Off initially and configurable for real-model comparisons |
| Output allowance | Initial proposed value 2048 tokens with room reserved for instructions and tool schemas |
| Timeout | Finite and configurable, initially 180 seconds per model request |
| Comparison cap | Six comparison-loop request attempts, including all re-asks, malformed outputs, timeouts and model errors. A failed turn may be re-asked twice while budget remains. If no valid classification is reached, allow one final tool-free request and up to two retries using the same evidence. Maximum nine attempts per comparison. Never restart the loop or retry the entire comparison step |
| Step retries | Two additional attempts for other failing background steps, owned by the Processor. Comparison uses only its explicit six-plus-three budget, owned by U3. SDK and transport retries are disabled. With no existing sections, the separate tool-free classification path allows at most three attempts under FR-6.0 and FR-11.1 |
| Quote minimum | Eight words as already approved |
| Upload limits | Ten saved papers, 20 PDF pages and 25 MiB |

Chunk sizes, batch sizes, seed counts and extraction thresholds are finalized in U1 or U3 against the same context budget. Settings validate positive bounds and reject a comparison cap outside the approved six-to-eight range. A setting that cannot fit a required message must produce an actionable error, not silent source truncation.

No request to Ollama is needed merely to construct Settings or display the Foundation page. Model readiness is checked explicitly and failures surface when a real-model operation is requested.

## Open factual dependencies

Demo-laptop RAM and installed model versions are unconfirmed. Real evaluation papers and manual labels have not been supplied. Owner assignments are proposals. These do not change the domain contracts and must not be reported as completed setup, evaluation or team approvals.

## Provisional model settings and measurement

The 8192-token context and 2048-token maximum output are initial settings for laptop testing, not measured performance guarantees. The output allowance is a ceiling, not a required response length. Reserve it inside the context window, leaving at most 6144 tokens for instructions, schemas, passages and tool history before an additional safety margin. Use bounded retrieval and batches instead of placing complete papers in one request.

The 180-second timeout applies to one model request, not a whole paper upload. Measure cold and warm latency, peak memory, timeout frequency, output truncation and full upload duration on the demo laptop. Record RAM, model quantization and installed versions before choosing final settings. Larger context uses more memory. Comparison can take up to nine request attempts, so its total duration can substantially exceed one request timeout.

These notes mirror the review comments in the Google Doc. They do not claim that benchmarking has run.

## Functional-design approval

Approved by the user's response Alright continue on December 12, 2026 after the five review clarifications were synchronized. Earlier proposed-status wording describes the drafting history. This approves the design, not a code-generation plan, generated code, hardware readiness, evaluation results or human ownership assignments.

## Foundation protocol details

PassageIndex exposes add_paper, delete_paper, search and similar_paper_ids using supplied vectors and allowed paper IDs. TrackerStore also exposes get_passage with paper ID and chunk ID for deterministic source lookup. These contracts do not create a database or execute index operations in U0. The in-memory store uses supplied vectors for deterministic cosine ranking and raises an explicit unavailable error for real file paths, tracker views, export, recovery, job metadata, notices and timing persistence. Its commit validates a candidate snapshot before publishing it and checks source references and matching section updates. Actual API and persistence integration remains with U4 and U5.

## Installed-model observation for U1 handover

The live Foundation smoke tests passed with Ollama 0.40.22. The loaded custom chat runner reported context 8192, while the loaded nomic embedding runner reported context 2048. U1 must use the embedding runner's actual context when designing chunk sizes and explicitly verify long-input behavior. The short U0 smoke probes do not prove that long inputs avoid truncation. Do not use the shared chat context as evidence of embedding capacity.
