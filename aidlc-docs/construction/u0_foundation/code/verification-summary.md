# U0 Foundation verification summary


## Successful complete Foundation test run

After the user started the downloaded terminal Ollama server, verified API version 0.40.22. Downloaded qwen3:8b and nomic-embed-text and created research-tracker-qwen3 from the repository Modelfile. The custom chat model reports 8.2B parameters, Q4_K_M quantization and num_ctx 8192. The embedding model reports 137M parameters and F16 quantization. All model weights remain outside the repository under /tmp/research-tracker-models.

Ran uv run pytest -m '' --hypothesis-seed=5940 --junitxml=/tmp/research-tracker-u0-results.xml --durations=6 -q. Actual result was 78 passed and one dependency deprecation warning in 24.01 seconds. This selects every implemented test, including all four live-model tests. The earlier four connection failures were real and are now superseded by this successful run.

| Live capability | Measured test-call duration | Result |
|---|---|---|
| Chat | 6.59 seconds | Passed |
| Embeddings | 9.43 seconds | Passed |
| Structured output | 0.80 seconds | Passed |
| Tool call and result exchange | 5.90 seconds | Passed |

These durations include model-loading effects and test work. They are not full-paper latency measurements or a benchmark across laptops. Ollama reported an 8192-token loaded chat context and approximately 6.19 GB loaded chat allocation. The loaded embedding runner reported a 2048-token context and approximately 336 MB allocation. U1 must size embedding chunks for the actual embedding context separately from the chat context and verify long-input behavior. This run used short capability probes and does not establish long-input truncation behavior.

All implemented Foundation tests passed. This does not establish real PDF ingestion, scientific-label accuracy, actual persistent crash recovery, fresh-laptop setup, later-unit integration or integrated Build and Test. Those features or acceptance activities remain pending. The Starlette TestClient deprecation warning remains visible. No test was removed, weakened or replaced with a fake to make live tests pass.

The temporary XML test report, Ollama binary, download archive and model weights are outside the repository. Removed generated test and coverage caches again. Active agent rules, source, lockfile, tests, synthetic fixtures and required AI-DLC records are retained. No commit or push occurred.

## Full-suite attempt including live Ollama

The user requested every implemented test, including the live-model tests. Downloaded the official Ollama 0.40.22 terminal distribution outside the repository. Its CLI executed, but ollama serve failed because it must create /Users/nicolelin/.ollama/id_ed25519 and that directory is outside this session's permitted writable roots. No home-directory override, sandbox bypass or hosted-model substitution was used. Model weights were not downloaded and no server started.

Ran uv run pytest -m '' --hypothesis-seed=5940 -q --tb=no. Actual result was 74 passed and four failed. All four failures are the live capability tests with no reachable local server. These supersede the earlier not-run status for the current attempt. Live chat, embeddings, schemas and tool exchange remain unverified until the user starts Ollama in their own terminal and the local weights are installed.

Repository cleanup removed aws-aidlc-rule-details after byte-for-byte comparison with the active .aidlc-rule-details tree and removed aws-aidlc-rules/core-workflow.md after comparison with AGENTS.md. No installed agent rule was removed. Required AI-DLC records and test fixtures were retained. Deleted generated coverage and test cache files. Runtime binaries, installation archives and prospective model storage are outside the repository. The ignored virtual environment is local tooling and is not part of git submission. No commit or push occurred.

## Latest readability revision results

The subsequent user code-review request was implemented without approving the unit. The revised suite passed 74 tests with four live-model tests deselected. The seeded command used Hypothesis seed 5940. A separate temporary pytest-cov run passed the same 74 tests and measured 91 percent line coverage across research_tracker and tests/fakes/fake_store.py. This is line coverage, not proof that every behavior is correct. Protocol-only modules that are not imported during runtime tests are included in that denominator. Some exception branches, lazy-client lifecycle paths and unsupported fake methods also remain unexecuted.

The added tests cover total paper limits including not-relevant papers, redundant placement, invalid saved citations, source mismatches, duplicate chunk identity, vector-dimension consistency, reference resolution in summary updates, explicit unavailable operations, blocked redirects and duplicate embedding indexes.

Python token and AST checks confirmed that every source/test comment and docstring is lowercase and that no nested comprehension remains. Temporary Black formatting passed. The updated app started again and returned HTTP 200 on loopback. git diff --check passed. The project dependencies and lockfile were not changed by the temporary formatting and coverage tools.

Four live-model checks are still not run because local Ollama is unavailable. The dependency TestClient deprecation warning remains visible. Real PDF parsing, persistent recovery, full-model evaluation and later-unit integration are not part of these Foundation results. Earlier test results below are retained as implementation history.

## Actual environment

Verified on December 12, 2026 in the writable INFO5940FinalProject-publish checkout. The agent installed uv 0.13.15 under /tmp/research-tracker-tools and downloaded CPython 3.12.16 under /tmp/research-tracker-python. A user-bin symlink could not be created because that directory is outside the permitted write scope. The downloaded interpreter itself worked and uv used it successfully. No system-wide installation was claimed.

The resolver generated uv.lock. uv sync --locked succeeded. Resolved principal versions include FastAPI 0.168.0, Starlette 1.10.0, Pydantic 2.14.4, pydantic-settings 2.16.4, OpenAI 2.54.0, pytest 9.2.0, Hypothesis 6.173.2, httpx 0.29.0 and Uvicorn 0.56.0. The lock records the full environment.

The agent prefixed uv commands with UV_PYTHON_INSTALL_DIR=/tmp/research-tracker-python and UV_CACHE_DIR=/tmp/research-tracker-uv-cache and used /tmp/research-tracker-tools/bin/uv. README commands use a normal user-installed uv.

## Results

| Check | Actual result |
|---|---|
| uv sync --locked | Passed |
| uv run pytest --hypothesis-seed=5940 -q | 61 passed, 4 deselected after the final route-scope correction |
| uv run pytest -q | 61 passed, 4 deselected before the final route-scope correction. That correction was then covered by the seeded full suite |
| Real local server startup | Passed on 127.0.0.1 port 18764 with HTTP 200 and the Foundation message. Server shut down cleanly |
| Python syntax and store-protocol method inventory | Passed. The fake has every declared TrackerStore method, including explicit unsupported methods |
| git diff --check | Passed |
| Ignore rules for .env, .venv, data and eval-data | Passed |
| Live Ollama capability tests | Not run. Ollama CLI was absent from PATH and the local endpoint connection failed |
| GitHub-hosted CI execution | Not run. Workflow created locally, no commit or push performed |
| Fresh teammate laptop installation | Not run |
| Integrated Build and Test and real-paper evaluation | Not run. Later units are not implemented |

Both test selections emitted one dependency deprecation warning from Starlette indicating that its current httpx TestClient backend is deprecated. The tests passed. No failure or warning was hidden, and the implementation retains the approved httpx test dependency.

## What tests establish

Tests cover raw-field rejection, label structural rules, missing metadata, source identity, JSON round trips, immutable references, settings bounds and overrides, fake-script exhaustion, saved snapshots, NEW resolution, relevant-only reads, failed commits, native tool IDs, schema request fields, one-attempt errors and timeouts, embedding order and validation, HTML escaping and absent processing endpoints.

The default selection deselects four explicit model tests. Deselected does not mean passed. Synthetic tests and mocked transport cannot establish installed Ollama compatibility, scientific correctness, paper-label accuracy or real database recovery.

## PBT compliance

| Rule | Implementation and local evidence |
|---|---|
| PBT-02 | Card, classification and reference JSON round trips passed |
| PBT-03 | Generated structural invariants and stable paper-scoped references passed |
| PBT-07 | Reusable domain strategies cover labels, missing metadata, constrained IDs and Unicode |
| PBT-08 | Shrinking remains enabled. Seed 5940 was used locally and is logged in the CI definition. Remote CI execution remains pending |
| PBT-09 | Hypothesis is locked as a development dependency and its pytest tests passed |

Other PBT rules are advisory under the recorded partial mode. Security and resiliency extensions remain disabled. Existing local-processing and data-protection requirements were retained.

## Remaining acceptance work

Review the generated Foundation code. Install and verify local Ollama weights before model-dependent implementation is accepted. Measure context memory, latency and the 180-second request timeout on the demo laptop. Verify both chat and embedding model capabilities using the opt-in smoke command. Full-product evaluation, independent human quote checks, per-teammate setup and integrated Build and Test remain later work.
