# U1 PDF and retrieval verification

## Readability revision verification

After the requested cleanup, all 133 tests passed again in 17.70 seconds, including all seven live-model checks. Syntax, punctuation, lowercase-note and whitespace checks also passed. No public behavior changed.

## Latest full-suite result

On December 13, verified the user-started Ollama 0.40.22 server, restored the planned weights outside the repository and recreated research-tracker-qwen3 with context 8192. Ran the full suite from /Users/nicolelin/INFO5940FinalProject using the locked Python 3.12 environment.

Result was 133 passed in 28.98 seconds, with no warnings or deselected tests. This includes all 126 deterministic tests and seven actual local-model tests. The three U1 live checks passed for bounded ASCII/Unicode embeddings with explicit no-truncation probes and synthetic PDF extraction through real embeddings and Chroma retrieval.

The successful terminal-server run supersedes the earlier restricted-server inference failures. No application code or test assertion was changed to obtain this result. Weights, runtime tools and the XML test report remain outside the repository.

Full-paper quality, scientific ranking evaluation, later units and integrated Build and Test remain pending. U1 generated-code approval is the next gate.

## Earlier verification attempts

| Check | Result |
|---|---|
| uv sync --locked | Passed with pypdf 7.3.1 and Chroma 1.5.9 |
| Final seeded deterministic suite | 126 passed, seven model tests deselected, no warnings, 3.13 seconds |
| Real local Chroma tests | Passed, including filters, refusal, repeatable deletion and a separate-process persistence check |
| Full suite with the sandbox-started default Ollama server | 126 passed and six model tests failed before the additional live PDF integration test was added |
| Full suite with temporary CPU-only model aliases | 126 passed and seven model tests failed |
| Live failure cause | Ollama runner could not initialize Metal command queues or allocate GPU buffers in this restricted session |

The initial deterministic run passed 126 tests but emitted 22 Chroma legacy embedding-function warnings. Implementing and registering the supported embedding-function configuration protocol removed those warnings. No test or warning was suppressed. The final deterministic run is the current result.

The temporary CPU aliases used the same underlying Qwen and nomic weights. Their runners still attempted Metal initialization and failed. The aliases were removed, and the server started by the agent was stopped. Repository default model names and the Modelfile were not changed. U0's earlier successful live run remains historical evidence, not a claim that the current U1 live checks passed.

## Coverage of behavior

Tests cover unreadable or invalid PDFs, encryption including empty passwords, zero and excessive pages, inclusive size and page bounds, low text, missing/full trackers, exact duplicate hashes, unchanged state and retrying uncommitted uploads. Generated PDFs and databases remain temporary.

Property tests cover Unicode byte limits, exact source slices, page identity, forward progress, source coverage, deterministic chunk IDs and JSON round trips. Embedding tests cover batching and order, failed later batches, dimension mismatch, bounded long-text aggregation and empty text. Search tests cover cosine ordering, ties, NEW identity, invalid vectors and count limits.

Chroma tests use actual local collections. They cover paper filters, empty allowlists, exact IDs, display names, automatic-embedding refusal, telemetry settings, duplicate protection, preflight validation, repeatable deletion and reopening in another Python process.

The three U1 model tests failed during the earlier restricted-server attempts and passed in the latest terminal-server run. They cover bounded ASCII/Unicode embeddings with an explicit no-truncation native probe, plus synthetic PDF extraction through real embeddings and local search. Full-paper extraction quality, semantic ranking quality and later-unit integration remain unverified.

## Reproduction

With local Ollama and the configured weights running outside the restricted agent session, run the complete suite from the project root.

```sh
uv sync --locked
uv run pytest -m "" --hypothesis-seed=5940
```

The live checks have succeeded. Mark U1 complete only after generated-code approval. Integrated Build and Test remains a separate stage after U1 through U5.

## PBT evidence

PBT-02, PBT-03 and PBT-07 are implemented by chunk round-trip and Unicode source-property tests with reusable strategies. PBT-08 retains shrinking and the existing logged CI seed 5940. PBT-09 uses the existing Hypothesis and pytest setup. These local tests passed. Remote CI execution was not performed. Other PBT rules remain advisory and the security and resiliency extensions remain disabled.

## Transfer verification

The incremental patch applies cleanly to the original repository. Applied it to a temporary copy and verified 126 deterministic tests passed with seven live tests deselected. Empty package markers are included in the transfer. Current source, tests and product input documents pass the punctuation check. Upstream rules and historical audit quotations remain unchanged.
