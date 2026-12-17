
# Research Tracker

## Team Members

- Nicole Lin (njl55)
- Monisha Bommu (mrb359)
- Claire Cheng (cqc6)
- Amber Wang (aw896)
- Tianran Song (ts667)

**Coding agent(s):** Claude Code, ChatGPT Codex  
**Development methodology:** AI-Driven Development Lifecycle (AI-DLC), v1.0.1  
**Model:** Qwen3 8B  
**Runtime/provider:** Ollama, running locally  
**API:** [Ollama's OpenAI-compatible API](https://docs.ollama.com/openai)

## 1. Problem and Rationale for Using LLMs

Research Tracker helps students and early-stage researchers organize papers around a research question as their reading develops. Existing notes often describe papers individually, leaving readers to manually remember how findings relate, which perspectives they have covered, and where additional reading would help. Our product maintains a persistent, evolving research tracker that explains what each newly added paper contributes to the collection. We chose this problem because comparing sources and maintaining a coherent picture of a topic are recurring challenges in coursework and research for both students and faculty.

LLMs are appropriate for this problem because useful comparisons require interpreting meaning across papers that may use different terminology, methods, and structures. Keyword matching alone cannot reliably determine whether a paper introduces a new perspective, provides additional evidence, or challenges an earlier finding. The LLM will extract findings relevant to the user’s research question and explain relationships between sources. Its assessments will include supporting passages and page references so users can inspect the evidence. The tracker will distinguish uncertainty from supported conclusions and describe coverage within the uploaded collection rather than claiming to represent the entire research literature.

## 2. Planned LLM Integration

Research Tracker will use Qwen3 8B, running locally through Ollama and accessed through its OpenAI-compatible API. After a user uploads a paper, application code will extract its text, preserve PDF page numbers, and divide it into manageable chunks. The agent will process these chunks to create a structured paper card containing publication information, relevant findings, methods, limitations, and one or two supporting quotations with page references. It will compare the new card with existing paper cards in small batches, retrieving original passages when needed to assess relationships without loading the entire collection into one prompt. The agent will classify the paper as introducing a new angle, adding to an existing section, or substantially overlapping with an earlier paper. For additions, it will explain whether comparable findings agree, contradict, or extend earlier work, or indicate that the relationship is unclear. The comparison agent uses read-only tools to search passages, read saved cards, and list sections. The application saves the tracker updates and maintains the summary across sessions. Application code will handle PDF extraction, quotation and page-reference checks, storage, and counts, while the LLM will handle semantic interpretation and comparison.

## 3. Project Scope and Feasibility

By the December 16 deadline, our MVP will support creating a tracker from a research question, uploading English text-based PDFs individually, generating cited paper cards, classifying contributions, and updating a saved `tracker.md` summary. The MVP will support up to 10 papers per tracker and 20 PDF pages per paper. Users will be able to reopen their tracker across sessions and inspect the evidence behind classifications. The product will show paper counts by section and the publication-year range of the collection. We will keep automated paper discovery, scanned-PDF processing, reference-manager integrations, and collaborative editing out of scope. This scope combines document processing, evidence retrieval, cross-paper reasoning, and persistent state into a complete workflow. We will evaluate it using a small, manually reviewed paper collection, checking citation accuracy, classification quality, and whether saved updates preserve previous information.

## 4. Collaboration Plan

Our team will meet once every 2–4 days on Zoom to review progress, resolve design questions, and approve AI-DLC outputs. Between meetings, we will communicate through Slack and track tasks and decisions in GitHub issues and the project repository. We will divide implementation across five primary areas: PDF processing and retrieval, paper-card generation, comparison and classification, tracker summaries and coverage, and interface development and persistence. Each area will have one primary owner and a teammate who reviews its changes. We will agree on shared data formats and tool interfaces before implementation, use sample inputs to support isolated testing within the shared sequential AI-DLC workflow, and share responsibility for integration, evaluation, and documentation. We will review workloads regularly and redistribute tasks as needed.



## Current implementation

All six units are complete and reviewed:
- U0: foundation
- U1: PDF and retrieval
- U2: paper cards
- U3: comparison
- U4: summaries, export and evaluation
- U5: interface and persistence

U5 adds the SQLite and file store, the tracker pages, the PDF and export routes, job progress and recovery at start-up. Integrated Build and Test is done. See [Test results](#test-results) below. The full record is in `aidlc-docs/construction/build-and-test/build-and-test-summary.md`.

## Test results

**Deterministic tests:** `uv run pytest --hypothesis-seed=5940` gives 722 passed, 2 skipped and 18 deselected. The 18 deselected tests need a live model. The count was 720 at Build and Test; 2 tests were added with the Windows fix below.

**Evaluation with real papers:** Claire Cheng ran it on a borrowed laptop with an NVIDIA RTX 5070 Ti GPU. The run used Qwen3 8B with thinking off and the six papers labelled by the team. Labels were reviewed by Claire Cheng.

| Paper | Team label | App label | Match |
|---|---|---|---|
| Kelly 2019 | New angle | New angle | Yes |
| Riehm 2019 | Adds to | Adds to | Yes |
| Coyne 2020 | Adds to | Adds to | Yes |
| Scott 2019 | New angle | Adds to | No |
| Kelly 2019 (exact copy) | Redundant | Rejected at upload as a duplicate | Not scored |
| Vaswani 2017 | Not relevant | Not relevant | Yes |

- **Labels:** 4 of 5 papers matched (80%). This meets the target of at least 80%, with no margin.
- **Duplicate:** the copy is byte-identical to Kelly 2019, so the upload check rejects it before any labelling. A near-duplicate paper would be needed to test the Redundant label on real papers.
- **Browser check:** every step passed on the same laptop. The steps were upload, progress, refreshing during processing, citations, the PDF link, export, dismissing notices, and evidence grouped by paper. The fresh setup check was also done there.

**Thinking mode:** thinking stays off. The team judged it fast and accurate enough, so thinking on was not run for comparison.

**Hardware:** every teammate's laptop is CPU-only and too slow for live model work. On one of them a single paper took about 20 minutes, and card calls went past the 180-second timeout. Use a machine with a GPU. For the demo, process a tracker beforehand. On a slow machine, raise `RESEARCH_TRACKER_TIMEOUT_SECONDS`, for example to 900.

**Not done:**
- The 18 live-model tests were not run.
- The quote checklist (verified quotes against their PDF pages) has no recorded result. The evaluation's report, checklist and timing files stayed on the borrowed laptop.
- Windows CI failed 2 tests from commit `b31ef82` onwards: a test that compared line endings, and a real Windows problem where two writes of `tracker.md` at once, or a write during an export download, gave "Access is denied". Both are fixed: the writes now take turns, and a busy file is retried briefly. The Linux tests pass. Windows CI must be checked again after the fix is pushed.

## Install and run the app

Install Git, Python 3.12 and [uv](https://docs.astral.sh/uv/getting-started/installation/). Run these commands in the cloned repository.

```sh
uv python install 3.12
uv sync --locked
cp .env.example .env
uv run uvicorn research_tracker.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. Creating a tracker and reading saved cards do not call Ollama. Uploading a PDF checks Ollama once and needs JavaScript for progress. Stop the server with Ctrl+C.

The app stores one tracker under `RESEARCH_TRACKER_DATA_DIR` or `data/` by default. PDFs, SQLite data and `tracker.md` stay in that local folder. A fresh setup should use a new data folder or an empty `data/`.

## Set up the local models

Install [Ollama](https://ollama.com/download) and start its local server. In another terminal, download the local weights and create the configured chat model.

```sh
ollama pull qwen3:8b
ollama pull nomic-embed-text
ollama create research-tracker-qwen3 -f Modelfile
ollama list
```

No hosted API key is needed. The adapter supplies a placeholder value required by the Python SDK. Keep Ollama on its default loopback interface. Do not use cloud model variants. Set configuration in .env, which git ignores. Only the local OpenAI-compatible endpoint at http://localhost:11434/v1 is used.

The initial context is 8192 tokens with a maximum output of 2048 and a 512-token safety margin. The adapter conservatively bounds serialized input by UTF-8 byte length and rejects oversized requests. This is not an exact tokenizer. Model context must match the Modelfile. If you change it in .env, update Modelfile and recreate the custom model. Thinking is off by default, which is the setting the team chose after testing. The request timeout is 180 seconds by default. That is enough on a GPU but too short on a CPU-only laptop (see [Test results](#test-results)). The comparison loop allows six model calls by default, then up to three final attempts.

## Run tests

The default command runs deterministic tests with mocked transport and synthetic fixtures. It excludes tests requiring Ollama.

```sh
uv run pytest
uv run pytest --hypothesis-seed=5940
```

The CI workflow runs the same deterministic suite with logged Hypothesis seed 5940. Hypothesis shrinking remains enabled. If a property test fails, retain its minimal example and rerun with the recorded seed.

After local weights are installed and Ollama is running, explicitly select capability smoke tests. This overrides the default marker exclusion. A missing or incompatible model fails these requested tests rather than silently passing.

```sh
uv run pytest -m model tests/u0_foundation/test_model_smoke.py
```

The four smoke tests cover chat, embeddings, schema output and tool exchange. All four passed against local Ollama 0.40.22 using the configured models. They do not measure classification accuracy.

The embedding runner has a 2048-token context, separate from the chat model's 8192-token context. U1's chunk limits allow for this.

## PDF and retrieval library

U1 uses pypdf for page-by-page extraction and local Chroma for passages and supplied embedding vectors. The new library checks file size, page count, encryption, extractable text and exact-file duplicates. It preserves page references, limits chunks to 1200 UTF-8 bytes with up to 40 characters of overlap and embeds at most eight spans per request. These defaults account for the embedding runner's observed 2048-token context.

Run the deterministic PDF and index checks with the command below. Tests generate synthetic PDFs and temporary databases, without downloading papers.

```sh
uv run pytest tests/u1_pdf_retrieval --hypothesis-seed=5940
```

## Paper cards library

U2 writes a cited card for each paper and checks its quotes in code. A card is written with a fixed sequence of model calls: one for the title, authors and year, one notes call per batch of passages, and one call that combines the notes. Each quote must have at least 8 words and appear on its cited PDF page after normalization. A failed quote gets one replacement request, and quotes that still fail are kept with a "Not verified" warning.

Chat requests are budgeted at 2 UTF-8 bytes per token, which covers the densest text measured with Qwen3. Ollama silently cuts the start of an over-long prompt, so each notes call carries a check code that the model must copy back. A batch that comes back cut short is split in half and redone. Embedding inputs have their own limit, `RESEARCH_TRACKER_EMBEDDING_INPUT_BYTES` (2048 by default).

Run the deterministic card and quote checks with the command below. The live checks need a running Ollama and are run with `-m model`.

```sh
uv run pytest tests/u2_paper_cards --hypothesis-seed=5940
```

## Comparison library

U3 gives each paper one label with evidence. With no sections yet, one call labels the first paper "New angle" or "Not relevant or relevance unclear". Otherwise a capped tool loop compares the new card with the most similar saved cards (`RESEARCH_TRACKER_SEED_COUNT`, 3 by default). The model must make at least one read-only lookup (search passages, read a saved card or list sections) before its label is accepted. A loop that ends without a label is followed by one tool-free call, tried at most three times. Code checks every label: each citation must be a passage the model was shown, and Adds to and Redundant labels must cite both papers. Not-relevant papers are never shown to the comparison model.

```sh
uv run pytest tests/u3_comparison --hypothesis-seed=5940
uv run pytest -m model tests/u3_comparison/test_model_comparison.py
```

## Summaries, export and evaluation library

U4 turns a classified paper into a saved update. A new angle or Adds to label rewrites the section summary and then the overview (two model calls, each at most 600 and 900 characters of plain text). Redundant and Not relevant papers make no summary or overview call. `Processor` runs indexing, writing the card, comparing and updating the tracker, retries a failed step up to two more times (the comparison keeps U3's own retries), saves the paper in one commit, and then writes `tracker.md`. `ThreadedJobRunner` runs one paper at a time and refuses a second upload while one is running. Each step is timed into `timing.jsonl` in the data folder.

```sh
uv run pytest tests/u4_summaries_integration --hypothesis-seed=5940
uv run pytest -m model tests/u4_summaries_integration/test_model_pipeline.py
```

The evaluation command runs a team-labeled paper set through U5's real pipeline and persistence implementation in `eval-data/` (cleared at the start of each run, so it never touches `data/`). Previous `report.md`, `quote-checklist.md` and `timing.jsonl` files are archived as `*.previous*` before a run; this preserves the thinking-off/on comparison and hand-ticked checklist. The papers stay out of git: put them in `eval-papers/` (git-ignored) or pass `--papers DIR`. The label file defaults to `tests/fixtures/eval/labels.json`, which the team writes. `tests/fixtures/eval/labels.example.json` shows the format.

```sh
uv run python -m research_tracker.evaluate run [--labels PATH] [--papers DIR] [--thinking on|off] [--report PATH] [--base-url URL]
uv run python -m research_tracker.evaluate score-checklist [PATH]
```

The report states the settings used, which papers saved or failed, label agreement against the 80% target, whether the section counts and year range match the saved papers, whether the saved quotes match `tracker.md`, and a timing table. The run also writes `eval-data/quote-checklist.md` with one link per verified quote. Tick each quote after opening its PDF page, then run `score-checklist`.

To run every test, including the live-model tests, start Ollama with both configured models available and run the following.

```sh
uv run pytest -m "" --hypothesis-seed=5940
```

See [Test results](#test-results) for the current counts and the evaluation outcome.
