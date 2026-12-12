# U0 Foundation business rules

## Review status

Proposed rules for explicit functional-design review. This stage does not authorize implementation or claim test results.

## Foundation acceptance boundaries

| ID | Rule | Verification planned for U0 |
|---|---|---|
| U0-R01 | Metadata uses typed missing values internally and unavailable at the display boundary | Example tests and generated serialization round trips |
| U0-R02 | Model output cannot set quote verification or commitment state | Raw-output schema rejects those extra fields |
| U0-R03 | Incoming evidence uses NEW until commit and committed evidence uses a stable paper ID | Round-trip tests and fake-store commit tests |
| U0-R04 | A chunk belongs to one real PDF page and a passage resolves to its stored page | Structural reference tests now, document-span tests in U1 |
| U0-R05 | Each label variant has required and forbidden fields | Boundary examples and generated valid variants |
| U0-R06 | Only committed relevant papers are eligible comparison targets | Shared store contract tests against the fake now and real store in U5 |
| U0-R07 | Returning mutable values must not allow callers to alter saved records | Copy or immutable snapshot tests |
| U0-R08 | The fake model consumes a scripted queue for each step and raises when exhausted | Deterministic call-order tests |
| U0-R09 | Production wiring never silently swaps in the fake client | App and client construction tests |
| U0-R10 | Settings reject invalid values and nonloopback endpoints | Configuration examples and boundary tests |
| U0-R11 | Failures before commit leave committed data unchanged | Fake-store contract tests with injected failure |
| U0-R12 | Export failure after commit preserves the paper and is recoverable | Contract recorded now, actual implementation tests in U4 and U5 |
| U0-R13 | Foundation scaffold reports incomplete features truthfully | HTTP tests for the placeholder and unavailable processing |
| U0-R14 | Real model tests are opt-in and never replace an independent human quote check | Pytest selection and evaluation documentation |

## Validation layers

1. Parse raw transport responses without executing model-provided text.
2. Validate the output schema and reject unknown fields.
3. Enforce structural rules such as positive page numbers and label-specific fields.
4. Later units enforce document bounds, target existence, allowed evidence and quote matching using the actual source data.
5. Application code computes derived fields and persists validated records.

A valid schema does not prove a research claim or relationship is correct. Model-quality evaluation and the independent quote checklist remain required.

## Store interface rules

The interface separates unrestricted committed reads used by the interface from committed-relevant reads used by the agent. Not-relevant papers remain visible to the user but never become comparison seeds or saved-scope evidence results.

Pending jobs and notices are operational records and do not count toward committed paper totals. All committed papers, including redundant and not-relevant papers, count toward the ten-paper limit. Redundant papers count once in their primary section and in the separate redundant subtotal. Not-relevant papers are excluded from section counts. Secondary links add no counts. The year range covers known years across every committed paper, including not-relevant papers, with unknown years counted separately. No known years means unavailable bounds. While one job is running, the Job Runner rejects new jobs. User-facing operational behavior is implemented in U4 and U5.

The fake store honors ID allocation, NEW resolution, immutable snapshots and comparison filtering. A passage lookup is scoped by both paper ID and chunk ID. Staged records never appear in committed reads. Fake-store failure tests verify these visibility rules but cannot establish cross-system atomicity. U5 must implement and test staged writes, SQLite-gated visibility and repeatable startup cleanup for PDF and Chroma orphans.

The contract test factory must be reusable with a temporary real store in U5. U0 does not import Chroma or SQLite inside the fake or require a real database to run Foundation tests.

## Model-client rules

- Use one application protocol for chat and embeddings.
- Preserve tool-call identifiers and original argument JSON so later tool results can be associated with the correct call.
- Keep malformed tool arguments visible as an explicit validation error for the comparison loop. Do not execute unknown tools.
- Return structured-output content to the owning pipeline for semantic validation.
- Use a finite timeout and disable SDK and transport retries. U3 counts every comparison request attempt toward six loop attempts, including invalid responses, timeouts, errors and up to two re-asks for a failed turn. If needed, one final tool-free request may be retried twice with the same evidence. The comparison maximum is nine attempts and the Processor never reruns it. Other background steps allow three total attempts under the Processor. The initial no-section classification path also allows three total tool-free attempts.
- For local Ollama, use a placeholder API key only where the client requires a value. Do not ask users for a hosted-service key.
- Restrict the endpoint and model configuration to local processing. A local Ollama address alone does not establish that a cloud-backed model is local, so setup must use locally pulled model weights.
- Reject nonfinite or inconsistent embedding vectors rather than returning a partially indexed paper.
- Do not issue network calls when importing a module or constructing a scripted fake.
- Never log full PDFs, paper content or credentials as transport-error text.

Per-request schema and tool support will be smoke-tested against the installed Ollama version during implementation. Do not claim compatibility based solely on documentation. Thinking behavior and context settings must match the README and Modelfile and must be recorded with model evaluation results.

## Fake-client rules

Fake scripts are a mapping from step names to ordered responses or exceptions. A call consumes exactly one item from its own step queue. Exhaustion raises ScriptExhausted. Recorded calls are immutable snapshots so later mutation cannot change test evidence. Embeddings are deterministic, finite and of the declared test dimension.

Fake outputs are synthetic test fixtures only. Passing fake-model tests is not proof of live-model quality or final demo readiness.

## Error categories

| Error | Intended handling |
|---|---|
| SettingsError | Fail with the setting name and an actionable explanation |
| Validation error | Reject malformed raw data or impossible structural combinations |
| ModelError | Surface connection, timeout or service failure without hidden retries |
| InvalidToolCall | Return control to the comparison retry policy in U3 |
| ScriptExhausted | Fail a test or developer fixture explicitly rather than inventing an answer |
| NotImplementedFeature | Indicate a scaffold path is not ready and do not save anything |
| Busy | Reject a concurrent upload under the later one-job policy |
| ProcessingFailed | Report a precommit failure under U4's documented retry and recovery rules |
| ExportUnavailable | Report an export problem without rolling back a successful paper commit |

Only implement the errors and protocol seams U0 actually uses. Later-unit exceptions are specified here so interfaces can agree, not as a reason to implement their full behavior early.

## Testable properties and extension compliance

| Rule | U0 design obligation | Implementation evidence expected later |
|---|---|---|
| PBT-02 | Model and reference serialization round trips | Hypothesis-generated valid objects reconstructed from JSON |
| PBT-03 | Structural invariants and stable references | Positive identifier bounds, label-field rules and metadata preservation |
| PBT-07 | Domain-specific input generators | Valid cards, source references and all label variants, with Unicode and missing metadata cases |
| PBT-08 | Shrinking and reproducibility | Default shrinking, reproducible failure output and a fixed logged seed in the test workflow |
| PBT-09 | Hypothesis selected with pytest | Declared development dependency and a working test command |

PBT-01 and the remaining rules outside partial mode are advisory. Stateful mutation coverage is limited to meaningful example-based store contract tests at this stage. The disabled security and resiliency extensions are not re-enabled, while the existing upload, local-processing and recovery requirements remain binding.

## Concrete test scenarios

- Missing title and year survive serialization and still render unavailable.
- A model-proposed verified flag is rejected as an unknown raw field.
- A zero PDF page, malformed digest and redundant label without a target are rejected.
- A pending paper and a committed not-relevant paper never appear in comparison reads.
- A committed record returned by the fake cannot be mutated to change the saved card.
- A commit resolves every NEW reference consistently, including summary citations.
- A failed fake commit preserves the earlier tracker snapshot.
- Separate fake queues do not consume each other's responses.
- A normal app cannot produce a synthetic paper card through fallback wiring.
- A remote endpoint, invalid timeout and impossible context budget produce settings errors.
- Live-model tests stay skipped unless explicitly selected, and a skipped smoke test is reported as not run rather than passed.

## Functional-design approval

Approved by the user's response Alright continue on December 12, 2026 after the five review clarifications were synchronized. Earlier proposed-status wording describes the drafting history. This approves the design, not a code-generation plan, generated code, hardware readiness, evaluation results or human ownership assignments.

## Readability review verification additions

Check that all ten committed papers count toward the upload limit even when they are not relevant. Check redundant placement, missing saved citations, citations to not-relevant papers, mismatched source pages, duplicate chunk IDs and inconsistent dimensions between chunk and card embeddings. The fake must validate all supplied vectors together before publishing a snapshot. Repeated chunk IDs in different papers remain valid. Check that redirects do not send requests outside loopback and duplicate embedding indexes fail explicitly.

Readability changes use explicit reference traversal, guard clauses and ordinary loops. Shared public method names remain stable. Only necessary edge-case or later-unit handover notes remain in source comments and docstrings, all in lowercase.
