# U0 Foundation code-generation plan

## Approval status

The user approved the revised functional design with the response Alright continue on December 12, 2026. The user separately approved this plan with Go ahead and continue. Implementation and local verification are now recorded in the code summaries. Live-model checks remain not run. Generated-code review is pending.

## Scope and source of truth

Implement the four approved U0 functional-design documents. Establish shared contracts and a runnable Foundation status page. Do not implement ingestion, quote checking, card generation, comparison loops, summaries, coverage calculation, export, real storage or background scheduling in U0. Processor and job modules contain protocols only. The normal app never falls back to scripted data.

U0 has no primary user story. It supports US-01 through setup, US-02 through settings, US-09 and US-10 through raw and validated card contracts, US-11 through US-15 through classification contracts, US-08 and US-23 through store semantics, and US-29 through recorded model configuration. None of those user stories is marked fully implemented by Foundation alone. Traceability comes from the Inception unit-to-story map and U0-R01 through U0-R14.

Application code goes under research_tracker at the repository root. Tests go under tests. Only design, plans and generated-code summaries go under aidlc-docs. There are no unit dependencies on existing application code. Shared interfaces support sequential implementation of U1 through U5 with injected test doubles.

## Exact file inventory

### New root configuration

- pyproject.toml
- uv.lock
- .python-version
- .env.example
- Modelfile
- .github/workflows/tests.yml

### New application files

- research_tracker/__init__.py
- research_tracker/models.py
- research_tracker/errors.py
- research_tracker/settings.py
- research_tracker/model_client/__init__.py
- research_tracker/model_client/base.py
- research_tracker/model_client/ollama.py
- research_tracker/model_client/fake.py
- research_tracker/storage/__init__.py
- research_tracker/storage/contracts.py
- research_tracker/processor.py
- research_tracker/jobs.py
- research_tracker/main.py
- research_tracker/web/templates/foundation.html

### New test files and fixtures

- tests/__init__.py
- tests/conftest.py
- tests/fixtures/pages.json
- tests/fakes/__init__.py
- tests/fakes/fake_store.py
- tests/contracts/__init__.py
- tests/contracts/test_tracker_store_contract.py
- tests/u0_foundation/__init__.py
- tests/u0_foundation/strategies.py
- tests/u0_foundation/test_models.py
- tests/u0_foundation/test_model_properties.py
- tests/u0_foundation/test_settings.py
- tests/u0_foundation/test_fake_client.py
- tests/u0_foundation/test_ollama_transport.py
- tests/u0_foundation/test_scaffold.py
- tests/u0_foundation/test_model_smoke.py

### Existing files to update

- .gitignore
- README.md
- TechnicalDocument.md
- aidlc-docs/aidlc-state.md
- aidlc-docs/audit.md
- aidlc-docs/construction/plans/u0_foundation-code-generation-plan.md

### New implementation summaries

- aidlc-docs/construction/u0_foundation/code/implementation-summary.md
- aidlc-docs/construction/u0_foundation/code/verification-summary.md

Any additional file or changed contract requires a plan amendment before generating it. Empty package initializers contain no behavior. No real PDF fixtures, databases, credentials or generated papers enter git.

## Generation sequence

### Step 1 establish Python and dependency setup

- [x] Inspect the current checkout and existing files before writing. Reconcile concurrent edits rather than overwriting them.
- [x] Verify or obtain Python 3.12 and uv in the permitted environment. Report a blocked installation truthfully without substituting Python 3.14 as the supported runtime.
- [x] Create pyproject.toml and .python-version. Declare the Foundation runtime dependencies FastAPI, Uvicorn, Jinja2, Pydantic, pydantic-settings and the OpenAI Python client. Declare pytest, Hypothesis and httpx as development dependencies. Later units add pypdf and Chroma when implemented.
- [x] Generate uv.lock through the resolver and verify uv sync --locked with development dependencies. Never handwrite a purported resolved lockfile. Record resolved versions.
- [x] Configure pytest imports, strict markers and opt-in real-model selection. Default tests exclude model-marked tests. The explicit model command overrides that exclusion.
- [x] Update .gitignore for .env, .venv, data, eval-data, Python caches, test caches and local generated files without removing existing exclusions.

### Step 2 implement shared models and errors

- [x] Create models.py and errors.py from the domain-entities and business-rules artifacts. Reject extra fields. Keep raw model output separate from application-computed quote status and committed IDs.
- [x] Preserve established quote statuses verified, not_found and too_short, and relationship values agrees, contradicts, extends and unclear. Use typed missing metadata and render unavailable only at display boundaries.
- [x] Validate positive IDs and pages, 64-character lowercase SHA-256 digests, label-specific required and forbidden fields, and one or two quote proposals. Retain source-scoped references using paper ID plus chunk ID and NEW for the current draft.
- [x] Define drafts, committed records, tracker views, settings-independent timing records, job statuses and notices. Do not calculate coverage, verify quotation text or resolve real storage here.
- [x] Implement only the errors needed by U0 and protocol contracts. Keep scientific correctness, document bounds and target existence checks with their owning later units.

### Step 3 implement validated settings and local model configuration

- [x] Create settings.py and .env.example with defaults, selected environment-file loading and explicit override precedence. No environment read or model request occurs as an import side effect.
- [x] Validate loopback endpoint with an explicit port, positive timeout and context values, output reservation and approved upload limits. Reject credentials in URLs and remote endpoints. Do not log private environment values.
- [x] Define the six-attempt comparison-loop default and separate final-call allowance of three. Configuration may retain the approved six-to-eight loop range, but any nondefault loop cap must report its total cap plus three. No retries are executed by Settings or the transport.
- [x] Create Modelfile based on qwen3:8b with an 8192-token context. The application model name is research-tracker-qwen3. Keep nomic-embed-text separate and thinking off initially.
- [x] Keep the 2048-token output cap and 180-second per-request timeout provisional. Validate that the input budget leaves the output reserve and a safety margin. U1 and U3 own batch and history management. No silent source truncation is permitted.

### Step 4 implement model protocol and clients

- [x] Create model_client/base.py for messages, assistant tool calls, tool-result IDs, tool schemas, replies and chat/embed operations. Preserve original tool argument JSON without executing it.
- [x] Implement the real adapter in model_client/ollama.py using the configured local OpenAI-compatible endpoint. Map connection, timeout and service errors to sanitized ModelError instances. Disable SDK retries and issue one transport request per application call.
- [x] Support schema-constrained output, tool calls, thinking configuration and explicit output allowance against the installed API. Verify supported request fields through primary documentation before implementation. If a compatibility issue changes the design, amend the design and plan first.
- [x] Reject malformed, nonfinite, inconsistent or incomplete embedding batches. Preserve input ordering.
- [x] Implement per-step scripted queues, explicit script exhaustion and immutable call snapshots in fake.py. Use deterministic finite embeddings with a declared dimension. Keep the fake out of normal app wiring.

### Step 5 implement interfaces and the in-memory store double

- [x] Create storage/contracts.py with the TrackerStore and PassageIndex protocols from component-methods.md. Reference shared domain types rather than importing SQLite or Chroma.
- [x] Create processor.py and jobs.py as protocols matching the agreed public methods. Do not implement scheduling, step retries or a synthetic pipeline.
- [x] Implement tests/fakes/fake_store.py with the methods needed for shared contract tests. Support ID allocation, committed-only reads, relevant-only comparison reads, source-scoped passage lookup, snapshot isolation, NEW resolution and injected precommit failure.
- [x] Validate and construct a complete candidate state before replacing the fake's committed state. Failed commits leave earlier records unchanged. Fake behavior establishes visibility semantics only, not crash recovery or real files.
- [x] Keep methods requiring later export, file handling or operational persistence explicit and unavailable rather than returning a synthetic success. Document those unsupported fake methods in its class contract.

### Step 6 implement the status page

- [x] Create main.py with create_app and app, configured dependency injection and no network or database work on import. GET / displays the Foundation page without Ollama availability.
- [x] Create foundation.html with Jinja2 autoescaping, a clear implementation-stage message and nonsecret setup guidance. Do not create an upload form or show generated paper results.
- [x] Expose only GET / in the Foundation app. Processing and tracker endpoints remain absent until their owning units are implemented. Document the expected 404 behavior in tests.

### Step 7 implement meaningful deterministic verification

- [x] Create shared fixtures and pages.json with synthetic page text, clearly separated from actual evaluation papers. Store helpers return independent state per test.
- [x] Test metadata preservation, raw-field rejection, label variants, page and digest bounds, source identity and NEW handling in test_models.py.
- [x] Create reusable domain-specific Hypothesis strategies. Test JSON round trips, stable hashable references and structural invariants in test_model_properties.py, including missing metadata and Unicode. Leave shrinking enabled.
- [x] Test valid and invalid settings, override precedence, context reservation, hard limits and network-free construction in test_settings.py.
- [x] Test step-local scripts, explicit exhaustion, error propagation, deterministic embeddings and immutable call records in test_fake_client.py.
- [x] Test the real adapter with an injected mocked HTTP transport in test_ollama_transport.py. Assert actual request fields, one-attempt behavior, tool-call IDs, sanitized failures and embedding validation without requiring Ollama.
- [x] Build reusable store contract tests against a factory. Check committed visibility, filtering of not-relevant papers, paper-scoped chunk identity, all NEW references, unchanged prior cards and failed-commit snapshots. U5 must later run applicable contracts against its real store.
- [x] Test scaffold response, HTML escaping, missing processing endpoints and absence of fake fallback or model calls in test_scaffold.py. Tests must not treat a status page as a finished research workflow.

### Step 8 verify installed local model capabilities separately

- [x] Create opt-in test_model_smoke.py for chat, embeddings, schema output and a tool-call/result exchange. Assert meaningful response structure and tool-call identifier continuity.
- [x] Check actual Ollama availability and locally installed model identities. If available, run smoke tests and record model versions, hardware where known and exact results. If unavailable, record not run with the reason. Do not silently pass or replace these tests with a fake.
- [x] Distinguish capability smoke tests from scientific-label evaluation. No independent paper labels or final accuracy claim is produced by U0.

### Step 9 add reproducible test automation and setup instructions

- [x] Create .github/workflows/tests.yml for Python 3.12, locked uv dependency installation and deterministic tests including Hypothesis with a fixed logged seed of 5940. Exclude live-model tests. This is test automation, not deployment.
- [x] Update README.md and TechnicalDocument.md with actual setup commands, local model pull/create steps, app start, deterministic tests, explicit live-model tests and current Foundation-only status. Preserve roster and existing product scope.
- [x] Explain that model weights and packages require downloads during setup, while paper inference stays local. Replace the no-build-pipeline statement with a distinction between test automation and deployment.
- [x] Document provisional context/output/timeout values and the required later laptop measurements. Do not state that installation commands worked unless verified.

### Step 10 run Foundation checks and prepare review evidence

- [x] Run uv sync --locked and uv run pytest with Hypothesis seed 5940. Report actual command outcomes and test counts. Run the default command too if its selection differs from the explicit seeded command.
- [x] Run the status-page test through TestClient and start the local app briefly if the environment supports it. Confirm loopback startup and no automatic request to Ollama.
- [x] Run explicit live-model tests only when their prerequisites are present. Record unavailable checks as not run and keep model readiness open.
- [x] Check git diff --check, file inventory, prohibited dependencies and absence of generated private data or secrets in new tracked content. Resolve failures through the design-first workflow.
- [x] Write implementation-summary.md and verification-summary.md with actual files, story support, contract handover, commands, results, skipped checks and remaining limits. Keep integrated Build and Test pending until U1 through U5 are complete.
- [x] Update this plan's executed checkboxes, audit and state accurately. Present generated code for a separate review. Do not start U1 or mark U0 complete before that review. Do not commit or push without authorization.

## PBT compliance plan

| Rule | Planning coverage | Evidence required during implementation |
|---|---|---|
| PBT-02 | Covered by Steps 2 and 7 | Domain model and reference JSON round trips |
| PBT-03 | Covered by Steps 2 and 7 | Structural invariants across generated valid domain data |
| PBT-07 | Covered by Step 7 | Reusable constrained domain strategies with missing values and Unicode |
| PBT-08 | Covered by Steps 7, 9 and 10 | Enabled shrinking, reproducible failure instructions and fixed logged CI seed |
| PBT-09 | Covered by Steps 1 and 7 | Hypothesis dependency and pytest integration |

Other PBT rules remain advisory under the recorded partial configuration. Security and resiliency extensions remain disabled. This is planning coverage rather than evidence that any test passed.

## Handover and deferred implementation

U2 maintains the model client after Foundation review. U5 maintains settings and project setup. U1 implements the actual passage index. U4 implements processing and jobs. Shared models need review by affected units when changed. Named human owners remain unconfirmed and are not inferred from this approval.

No database schema, migration, cloud deployment, real PDF extraction or evaluation collection is generated in U0. All real persistence and interrupted-write cleanup belongs to U5. Coverage calculation belongs to U4. Human paper labels, actual laptop setup and full-product acceptance remain pending.

## Next gate

Request Changes to revise this plan, or Continue to Next Stage to approve this numbered file and generation sequence. Approval of this plan authorizes U0 code generation only. Generated code and test results require a later review before U1 starts.

## Generation completed for code review

The planned files were generated and the local deterministic suite passed. Conditional live-model checks were recorded as not run because prerequisites are absent. Generation completion is not unit acceptance. The next gate is review of generated code and the verification summary, not another approval of this already approved plan.

## Approved review correction scope

The user requested lowercase necessary comments, concise function names and simple readable code. Revise existing application and test Python files, especially the fake-store commit and client serialization. Add boundary coverage in existing tests for untested Foundation branches. Use a temporary formatter without adding a runtime or project development dependency. Rerun deterministic tests and the loopback startup check. Record actual results, outstanding live-model checks and code-review status in existing summaries, state and audit. No new product feature or new application path is authorized by this cleanup.

## Readability correction completed

The requested cleanup is implemented in existing planned files. Lowercase-note and nested-comprehension checks passed, 74 seeded tests passed and four model tests remained deselected. A temporary coverage run reported 91 percent line coverage. Loopback startup and formatting checks passed. The later-unit contracts remain stable. This revision does not claim exhaustive testing and still requires generated-code review.

## Submission cleanup and full-suite verification

At the user's request, selected every implemented test including live-model checks. Recorded actual failures when Ollama could not initialize in the sandbox. Removed only verified redundant rule-download trees and generated caches, retaining the installed agent rules and all required records. No application contract or product feature changed. The next action is a terminal server start outside the sandbox, followed by model installation and rerunning the same live tests.
