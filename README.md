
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

Research Tracker helps students and early-stage researchers organize papers around one research question as their reading grows. Ordinary notes describe papers one at a time. The reader has to remember how the findings relate, which angles they have already covered, and where more reading would help. Research Tracker keeps a saved, growing tracker that explains what each new paper adds to the papers already in it. We chose this problem because comparing sources and keeping a clear picture of a topic is a recurring difficulty in coursework and research.

An LLM fits this problem because a useful comparison means interpreting meaning across papers that use different terms, methods and structures. Keyword matching cannot reliably tell whether a paper opens a new angle, adds evidence to an existing one, repeats an earlier paper, or is off topic. In the product we built, the LLM reads each paper against the user's question, writes its findings, and explains how it relates to the saved papers. Every judgment cites the passages and PDF pages it relied on, so the user can check the evidence. Everything is described as coverage of the uploaded papers, never of the research field as a whole.

## 2. How LLMs Are Integrated

The app uses **Qwen3 8B** running locally in **Ollama**, through Ollama's OpenAI-compatible API, with thinking mode off. Embeddings come from `nomic-embed-text`, also through Ollama, and are stored in a local Chroma database. Nothing leaves the laptop.

When the user uploads a PDF, application code checks the file, extracts its text page by page with `pypdf`, splits it into chunks that keep their PDF page numbers, and embeds them. Then the LLM is used in three steps:

1. **Writing the paper card** (fixed pipeline). One call reads the title, authors and year. One call per batch of passages takes notes on findings relevant to the question. One final call combines the notes into a card with 0 to 5 findings, methods, limitations and 1 to 2 quotes. **Code, not the model, checks every quote** against its cited PDF page. A quote that fails gets one replacement request, and one that still fails is shown with a "Not verified" warning.
2. **Comparing and labeling** (agent with tools). The first paper gets one call that labels it **New angle** or **Not relevant or relevance unclear**. Every later paper goes through a capped tool-calling loop. The loop is seeded with up to 3 of the most similar saved cards and has 6 model calls by default. The model can use three read-only tools: search passages, read a saved card, and list sections. It must make at least one lookup before its label is accepted. It then labels the paper **New angle**, **Adds to [section]** (agrees, contradicts, extends or unclear), **Redundant with [paper]**, or **Not relevant**, with a one-sentence reason. Code rejects any label that cites a passage the model was not shown. If the loop ends without a valid label, one tool-free call asks for it.
3. **Updating the tracker.** For New angle and Adds to, the model rewrites the section summary and then the overview. Redundant and Not relevant papers make no model call.

Code handles everything else: file checks, quote checks, section counts and the year range, saving (all or nothing), and the `tracker.md` export. Paper text is always given to the model as material to read, never as instructions.

## 3. Final Scope

**Delivered.** The user can:
- create a tracker from a research question
- upload English, text-based PDFs one at a time and watch the progress
- read a cited card and a labeled reason for each paper
- open each citation in place, or open the PDF at the cited page
- see papers grouped into sections with summaries, counts per section and the publication-year range, and off-topic papers listed separately
- export the tracker as `tracker.md`
- close the app and continue later

A failed or interrupted upload saves nothing, and the page says to upload the paper again. An evaluation command measures the app against hand-labeled papers.

**Limits.** These are kept on purpose for the MVP:
- one tracker
- up to 10 papers, 20 pages and 25 MiB each
- one upload at a time
- uploading needs JavaScript
- only exact duplicate files are detected

**Out of scope:**
- scanned PDFs
- non-English papers
- editing labels or sections
- removing papers
- paper search or recommendations
- reference managers
- accounts or shared trackers
- writing a full literature review

**Outcome.** All six units are built, reviewed and tested. On a GPU laptop the app labeled 4 of 5 hand-labeled papers correctly (80%, our target). See [Test results](#test-results) for what was and was not tested. On CPU-only laptops one paper takes about 20 minutes, so we recommend a GPU.

## 4. How We Worked Together

We followed **AI-DLC v1.0.1** in one shared workflow, recorded in `aidlc-docs/`. We wrote the requirements, user stories, application design and unit plan together. We then built six units in order, U0 to U5. Each unit's design, code and review were finished before the next one started, with one person driving at a time. Every unit had an owner and a reviewer:

| Unit | Owner | Reviewer |
|---|---|---|
| U0 Foundation | Nicole Lin | Whole team |
| U1 PDF and retrieval | Nicole Lin | Amber Wang |
| U2 Paper cards | Amber Wang | Claire Cheng |
| U3 Comparison | Amber Wang | Claire Cheng |
| U4 Summaries, export and evaluation | Claire Cheng | Amber Wang |
| U5 Interface and persistence | Monisha Bommu (built with Tianran Song) | Tianran Song (design), Amber Wang (code) |

For integration testing, Amber Wang wrote the evaluation labels and Claire Cheng reviewed them. Our own laptops were too slow for the local model, so Claire Cheng ran the real-paper evaluation and the browser check on a borrowed GPU laptop. We used Claude Code and ChatGPT Codex as coding agents. Each unit's design and code were approved before the next unit started, and every decision is logged in `aidlc-docs/audit.md`.

We met on Zoom or by phone once a week. In the week before the December 16 deadline we met every day.

## 5. How to Run the Product

### Install

Install Git, Python 3.12, [uv](https://docs.astral.sh/uv/getting-started/installation/) and [Ollama](https://ollama.com/download), then clone this repository and run the commands below inside it. A machine with a GPU is strongly recommended. On a CPU-only laptop one paper takes about 20 minutes.

### Set up the LLM

Start Ollama's local server. In the cloned repository, download the models and create the configured chat model from the repository's `Modelfile`, which sets the 8192-token context:

```sh
ollama pull qwen3:8b
ollama pull nomic-embed-text
ollama create research-tracker-qwen3 -f Modelfile
ollama list
```

### Settings

No API key is needed: everything runs locally. Copy the example settings file. `.env` is git-ignored.

```sh
cp .env.example .env
```

| Setting in `.env` | Default | When to change it |
|---|---|---|
| `RESEARCH_TRACKER_MODEL_NAME` | `research-tracker-qwen3` | To use a smaller fallback model, for example one built from `qwen3:4b` with its own Modelfile |
| `RESEARCH_TRACKER_CONTEXT_LENGTH` | `8192` | Only together with the Modelfile; the two must match |
| `RESEARCH_TRACKER_THINKING` | `false` | Off is the setting we chose and tested |
| `RESEARCH_TRACKER_TIMEOUT_SECONDS` | `180` | Raise it, for example to `900`, on a CPU-only laptop |
| `RESEARCH_TRACKER_DATA_DIR` | `data` | To keep a separate tracker, or set it to `eval-data` to view evaluation results |
| `RESEARCH_TRACKER_OLLAMA_BASE_URL` | `http://localhost:11434/v1` | Must stay on localhost |

The other values in `.env.example` are tuning limits and can stay as they are.

### Start the app

```sh
uv python install 3.12
uv sync --locked
uv run uvicorn research_tracker.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000, enter a research question, and upload PDFs. Stop the server with Ctrl+C. The tracker's PDFs, database and `tracker.md` stay in the data folder.

### Run the tests

The default command runs the deterministic tests with a fake model, so it needs no Ollama:

```sh
uv run pytest --hypothesis-seed=5940
```

The live-model tests need Ollama running with both models:

```sh
uv run pytest -m model --hypothesis-seed=5940
```

The evaluation command and the per-unit test commands are described in the library sections below.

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

## Technical details

The sections below describe each part of the code for developers.

### Model limits

The context is 8192 tokens with a maximum output of 2048 and a 512-token safety margin. The adapter bounds requests by UTF-8 byte length and rejects oversized ones. The comparison loop allows six model calls by default, then up to three final attempts. The embedding runner has a 2048-token context, separate from the chat model's, and U1's chunk limits allow for this. The four smoke tests (`uv run pytest -m model tests/u0_foundation/test_model_smoke.py`) cover chat, embeddings, schema output and tool exchange.

### PDF and retrieval library

U1 uses pypdf for page-by-page extraction and local Chroma for passages and supplied embedding vectors. The new library checks file size, page count, encryption, extractable text and exact-file duplicates. It preserves page references, limits chunks to 1200 UTF-8 bytes with up to 40 characters of overlap and embeds at most eight spans per request. These defaults account for the embedding runner's observed 2048-token context.

Run the deterministic PDF and index checks with the command below. Tests generate synthetic PDFs and temporary databases, without downloading papers.

```sh
uv run pytest tests/u1_pdf_retrieval --hypothesis-seed=5940
```

### Paper cards library

U2 writes a cited card for each paper and checks its quotes in code. A card is written with a fixed sequence of model calls: one for the title, authors and year, one notes call per batch of passages, and one call that combines the notes. Each quote must have at least 8 words and appear on its cited PDF page after normalization. A failed quote gets one replacement request, and quotes that still fail are kept with a "Not verified" warning.

Chat requests are budgeted at 2 UTF-8 bytes per token, which covers the densest text measured with Qwen3. Ollama silently cuts the start of an over-long prompt, so each notes call carries a check code that the model must copy back. A batch that comes back cut short is split in half and redone. Embedding inputs have their own limit, `RESEARCH_TRACKER_EMBEDDING_INPUT_BYTES` (2048 by default).

Run the deterministic card and quote checks with the command below. The live checks need a running Ollama and are run with `-m model`.

```sh
uv run pytest tests/u2_paper_cards --hypothesis-seed=5940
```

### Comparison library

U3 gives each paper one label with evidence. With no sections yet, one call labels the first paper "New angle" or "Not relevant or relevance unclear". Otherwise a capped tool loop compares the new card with the most similar saved cards (`RESEARCH_TRACKER_SEED_COUNT`, 3 by default). The model must make at least one read-only lookup (search passages, read a saved card or list sections) before its label is accepted. A loop that ends without a label is followed by one tool-free call, tried at most three times. Code checks every label: each citation must be a passage the model was shown, and Adds to and Redundant labels must cite both papers. Not-relevant papers are never shown to the comparison model.

```sh
uv run pytest tests/u3_comparison --hypothesis-seed=5940
uv run pytest -m model tests/u3_comparison/test_model_comparison.py
```

### Summaries, export and evaluation library

U4 turns a classified paper into a saved update. A new angle or Adds to label rewrites the section summary and then the overview (two model calls, each at most 600 and 900 characters of plain text). Redundant and Not relevant papers make no summary or overview call. `Processor` runs indexing, writing the card, comparing and updating the tracker, retries a failed step up to two more times (the comparison keeps U3's own retries), saves the paper in one commit, and then writes `tracker.md`. `ThreadedJobRunner` runs one paper at a time and refuses a second upload while one is running. Each step is timed into `timing.jsonl` in the data folder.

```sh
uv run pytest tests/u4_summaries_integration --hypothesis-seed=5940
uv run pytest -m model tests/u4_summaries_integration/test_model_pipeline.py
```

The evaluation command runs a team-labeled paper set through U5's real pipeline and persistence implementation in `eval-data/` (cleared at the start of each run, so it never touches `data/`). Previous `report.md`, `quote-checklist.md` and `timing.jsonl` files are archived as `*.previous*` before a run, so an earlier report or a hand-ticked checklist is kept. The papers stay out of git: put them in `eval-papers/` (git-ignored) or pass `--papers DIR`. The label file defaults to `tests/fixtures/eval/labels.json`, which the team writes. `tests/fixtures/eval/labels.example.json` shows the format.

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
