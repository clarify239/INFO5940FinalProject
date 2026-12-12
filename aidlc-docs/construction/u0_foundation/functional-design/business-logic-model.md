# U0 Foundation business logic model

## Review status and next gate

This is a concrete functional design for review, not code-generation approval. U0 is not complete until its separate code plan, generated implementation, tests and review are complete. No code or model result is claimed here.

## What Foundation delivers

A small Python package with shared domain records, validated settings, the real Ollama transport seam, scripted test doubles, storage protocols, reusable contract tests and an honest web scaffold. Later units replace explicit seams without redoing the shared contracts.

The normal app shows a Foundation status page until the actual processing and storage units exist. U0 tests exercise shared contracts individually with small injected fixtures. U0 does not implement or demonstrate an end-to-end processing pipeline.

## Module responsibilities

| Module or area | U0 responsibility | Later owner |
|---|---|---|
| models.py | Domain records, raw-output schemas and structural validators | Shared contract review |
| settings.py | Typed configuration and startup validation | U5 |
| model_client/base.py | Chat, embeddings, messages, replies and tool-call protocol | U2 |
| model_client/ollama.py | Local real transport and explicit errors | U2 |
| model_client/fake.py | Deterministic per-step responses and embeddings | U2 |
| storage/contracts.py | Store and passage-index protocols, with no concrete database dependencies | U5 and U1 respectively |
| tests/fakes/fake_store.py | Behaviorally meaningful in-memory store | U5 |
| tests/contracts/ | Reusable store semantics tested against a factory | U5 |
| processor.py | Processing interface only. Pipeline orchestration is implemented in U4 | U4 |
| jobs.py | Job interface only. Scheduling and execution are implemented in U4 | U4 |
| main.py and one template | App factory and Foundation status page | U5 |
| Project setup | Python version, dependency lock, setup examples, test configuration and git exclusions | U5 |

U0 does not add placeholder implementations that later units could mistake for real ingestion, evaluation, persistence or comparison.

## Construction sequence

1. Review and approve this functional design.
2. Produce a numbered U0 code-generation plan naming every intended file and verification step.
3. Review and approve that plan.
4. Generate the approved files in order and update its checkboxes as work completes.
5. Run Foundation tests, report exact results and document any unavailable live-model checks.
6. Review the generated code and summaries before approving U0.
7. Continue the same workflow with U1 Functional Design.

The final assignment requires one driver and sequential completion. The old parallel schedule is historical. No stage approval is inferred from a general instruction to finish the project.

## Settings and application startup

1. Load defaults, then the selected environment file, then explicit test or evaluation overrides.
2. Validate paths, endpoint, model identity, positive budgets and the approved hard limits.
3. Construct dependency objects without contacting Ollama on import.
4. Serve the local Foundation page through the app factory.
5. Return an explicit unavailable response for processing paths that need unfinished units.

The standard startup command will target research_tracker.main:app. The app factory also accepts injected settings and model clients for tests. The command line binds to the loopback address. A missing Ollama server does not prevent viewing the Foundation page and must produce an actionable error when a real model operation is attempted.

## Real model boundary

Chat and embedding calls use the same injected protocol and the OpenAI Python client pointed at local Ollama. Message history preserves assistant tool calls and matching tool-result IDs. The owning component supplies the step name for fake scripts, timing and retry accounting.

Model-output schema checks and tool-result validation are separate concerns. The client transports responses without automatic SDK or transport retries. U2 validates cards and U3 owns comparison validation and its complete request budget. The U4 Processor may retry other failing background steps twice, but must never retry the whole comparison step. Every comparison request attempt consumes the U3 budget, including malformed responses, timeouts and model errors.

A Modelfile builds the custom local chat model from Qwen3 8B with the same context setting as the application. The embedding model is pulled separately. The setup does not substitute hosted inference. Explicit smoke tests will verify chat, embeddings, structured output and tool-call exchange against the actual installed versions.

## Draft and committed record flow

The domain distinguishes a PaperDraft from a PaperRecord. A draft has no committed-paper identity. It can carry NEW source references. A commit validates the complete draft and resolves those references before exposing the new paper through committed reads.

U5 implements persistence across SQLite, PDF files and Chroma without claiming a shared transaction across those systems. SQLite commit establishes that a paper is saved. Committed reads and comparison retrieval expose only committed paper IDs, so staged data remains invisible. Before commit, failure leaves earlier committed content unchanged and removes partial file and index writes. At startup, U5 removes orphan data without committed SQLite rows and records an interrupted-upload notice. Its design must specify staging identifiers, write order and idempotent cleanup, including recovery if cleanup is interrupted. A Markdown export failure after commit preserves the saved paper and permits export regeneration. U0 tests only the visibility contract with an in-memory fake, not real crash recovery.

## Model and store fake flow

1. A test supplies explicit scripted responses, sample pages and a temporary in-memory store.
2. Tests exercise model, settings and store contracts independently. No processing sequence or pipeline orchestration is implemented in U0.
3. Each fake model call records its step and request snapshot and consumes one response.
4. A valid synthetic draft can be committed by the fake store for a contract test.
5. Missing step implementations or exhausted scripts fail explicitly.
6. Tests assert actual state transitions and records, not just a success string.

The final product demo cannot use these fixtures as evidence of LLM behavior.

## Meaningful verification boundaries

| Verification | Can establish | Cannot establish |
|---|---|---|
| Model-schema tests | Shape and structural rules | Scientific correctness |
| Fake-client tests | Call ordering, accounting and errors | Installed model compatibility |
| Fake-store contract tests | Intended read and commit semantics | Real SQLite, file and Chroma crash behavior |
| Model smoke tests | A particular installed model call works | Paper-label quality on the evaluation collection |
| Later live-paper evaluation | Measured quality on a stated collection | General research accuracy across topics |

## Packaging and tests

The application package sits at the repository root under research_tracker. Unit tests remain grouped by the existing unit names. Foundation tests include domain validation, fake clients, settings, store contracts and the scaffold page. Opt-in model tests are separately marked and excluded from the default command.

The dependency lock and development dependencies are created during code generation, using Python 3.12. A small repository test workflow is proposed for deterministic Foundation tests and property-test reproducibility. It is not deployment or cloud hosting. If added, update the technical environment's statement about having no build pipeline so it distinguishes test automation from deployment.

No actual setup command is described as tested until it has been run. uv and Ollama were not found on the current execution PATH, and hardware RAM is unconfirmed. Installing dependencies and model weights requires network access during setup. Runtime paper processing remains local.

## Upstream impact assessment

| Existing artifact | Design refinement to carry back after approval |
|---|---|
| components.md | Replace metadata value-or-unavailable unions with typed missing values and distinguish raw model output from validated records |
| component-methods.md | Add storage/contracts.py and explicit incomplete-feature errors without changing the public user workflow |
| requirements FR-3.2 | Narrow the allowed chunk implementation to a single PDF page per chunk, while preserving all page references and text |
| requirements FR-4 and stories US-09 | Clarify that unavailable is display text and metadata is typed internally |
| unit-of-work.md | Preserve the five existing long-lived units and the shared Foundation handover. Named allocation remains proposed until accepted |
| TechnicalDocument.md | Add the actual setup commands, test dependencies and test-automation description when implemented |
| README.md | Add verified setup, model and test instructions as implementation lands |

These are compatible implementation refinements unless review identifies a behavioral conflict. Do not rewrite historical team answers as though these details were already decided during Inception.

## Deferred factual checks

- Actual demo-laptop memory and Ollama installation
- Installed API behavior and model versions
- Real-paper collection and independent manual labels
- Team acceptance of the proposed named owners and reviewers

Hardware and live-model compatibility checks must be completed before accepting model-dependent implementation. Paper labels must be supplied independently before reporting evaluation results. Owner names are not made factual by this design draft.

## Primary technical references

- [Pydantic model validation and serialization](https://docs.pydantic.dev/latest/concepts/models/)
- [Pydantic union validation](https://docs.pydantic.dev/latest/concepts/unions/)
- [Ollama OpenAI-compatible API](https://docs.ollama.com/api/openai-compatibility)

Documentation was checked during design. It does not substitute for testing the versions installed during code generation.

## Functional-design approval

Approved by the user's response Alright continue on December 12, 2026 after the five review clarifications were synchronized. Earlier proposed-status wording describes the drafting history. This approves the design, not a code-generation plan, generated code, hardware readiness, evaluation results or human ownership assignments.

## Transport refinements during approved code generation

The local adapter uses reasoning_effort none for thinking off and medium for thinking on, subject to the opt-in installed-version smoke tests. API documentation is https://docs.ollama.com/api/openai-compatibility. Runtime requests reject output terminated by a length limit rather than accepting an incomplete card. The adapter has no retry or redirect fallback, ignores proxy environment variables and sanitizes transport errors.

Use a conservative UTF-8 serialized-request byte ceiling against the input budget until later units add batching and tokenizer-aware budgeting. This is deliberately conservative and not an exact tokenizer claim. Settings reserve 512 tokens for additional safety beyond the configured output allowance. The adapter must reject an oversized request rather than truncate it. Embedding input uses a conservative per-text ceiling and embedding indexes must form exactly the requested input order.

The Foundation page exposes only GET /. Later endpoint paths return the framework's ordinary not-found response until U5 implements them. Typed metadata keeps positive four-digit years from 1000 through 9999. Existing component enums define quote statuses verified, not_found and too_short and relationship values agrees, contradicts, extends and unclear. No new model-quality or persistence guarantee is introduced.

## Readability revision requested during code review

Use short descriptive helper names, ordinary loops and guard clauses. Avoid recursive generic record rewriting, nested comprehensions and compressed statements. Resolve references by explicitly visiting findings, classification citations and tracker-update citations. Keep public cross-unit method names stable where they already describe their contracts. Keep comments and docstrings lowercase and only where an edge case or later-unit handover needs explanation. Apply the same readability standard to tests. No user behavior or unit scope changes.
