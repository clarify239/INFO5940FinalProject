# U0 Foundation implementation summary

## Implemented scope

The approved Foundation plan produced a Python 3.12 package at the repository root. Shared Pydantic records separate raw model proposals from application-validated quote and saved-paper records. Missing metadata remains typed. References use paper-scoped chunk identity and immutable reference records.

Settings validate local endpoints, model names, upload bounds and context reservations. The local adapter uses the OpenAI Python client with SDK retries disabled, no proxy-environment routing and no redirect fallback. Chat retains tool-call IDs and argument strings, supports schemas and rejects length-limited output. Embeddings are checked for count, index order, finiteness and consistent batch dimensions. The scripted fake consumes per-step queues and records isolated snapshots.

The storage, processing and job modules define interfaces. The test store implements committed visibility, NEW-reference resolution, source lookup, relevant-only comparison filters and independent returned snapshots. It does not implement real SQLite, files, Chroma, crash recovery or export. Unsupported file and operational methods raise explicit errors.

The app factory serves only a Jinja2-autoescaped Foundation page at GET /. It starts without a model request. It has no paper-upload or tracker-creation feature, synthetic production results or fake fallback.

## Files and traceability

The exact file inventory and executed steps are in the U0 code-generation plan. Application modules are research_tracker/models.py, errors.py, settings.py, model_client/base.py, model_client/ollama.py, model_client/fake.py, storage/contracts.py, processor.py, jobs.py and main.py, plus the Foundation template and package initializers.

Root setup includes pyproject.toml, a resolver-generated uv.lock, .python-version, Modelfile, .env.example and .gitignore. The repository CI definition runs deterministic tests with Hypothesis seed 5940. README and TechnicalDocument include setup and test commands and explicit current-feature limits.

U0 supports the contracts needed by all stories, particularly setup US-01, configuration US-02, cards US-09/US-10, comparison US-11 through US-15 and later persistence US-08/US-23. It does not complete those stories. No final product acceptance criteria are marked passed by the Foundation page.

## Design refinements recorded during implementation

The design records conservative serialized UTF-8 request budgeting, a 512-token safety reserve, reasoning_effort none or medium, explicit rejection of length-limited output, exact passage lookup, fake-store supported boundaries and the GET / only route inventory. The app disables automatic documentation routes to match that inventory. These refinements do not expand the MVP.

Requirements, stories and component contracts carry the approved page-bounded chunks, typed metadata and interface-only Foundation scope. Earlier question answers and approval history were preserved.

## Handover

After review, U1 can begin its Functional Design using the shared records and storage protocols. U2 maintains model transport after handover. U4 implements processing, job execution, coverage and export. U5 implements persistent storage and the final interface. Shared model changes require affected-unit review. Named human owners, the real evaluation collection and actual laptop readiness remain unconfirmed.

No code approval, U1 start, integrated Build and Test completion, commit or push is inferred from generating these files.

## User-requested readability revision

Split fake-store commit into concise validation, placement and reference-resolution helpers. Replaced generic recursive dictionary rewriting with explicit traversal of findings, label citations and summary citations. Expanded vector checks and endpoint validation into straightforward loops and guard clauses. Replaced cryptic label aliases with explicit fields and small variant validators. Formatted all application and test Python, shortened overly long test names and retained only necessary lowercase source notes. Public interfaces remain stable.

Regression tests also exposed the need to validate card and chunk vector dimensions together, which is now required by the business-rules refinement and exercised before fake commits publish state. The revision remains at the generated-code review gate. No commit or push occurred.

## Live Foundation verification completed

The user-started Ollama server allowed the full suite to run successfully. All 78 implemented tests passed, including four real-model probes. The verification summary records installed versions, measured timings, model context observations and remaining long-paper and later-unit limits. No implementation changes were needed for the live tests to pass. Generated-code review remains pending.
