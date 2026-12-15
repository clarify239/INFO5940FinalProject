# U2 Paper Cards verification summary

## Environment

- Session machine: Linux on ARM64 (WSL), 7 GB of RAM, no GPU, Python 3.12.3.
- uv 0.13.15, installed in `~/.local/bin` with the user's permission. `uv sync --locked` succeeded.
- Ollama 0.40.22, installed without root in `~/.local/ollama` with the user's permission. Models: `research-tracker-qwen3` (built from the Modelfile: qwen3:8b with `num_ctx 8192`) and `nomic-embed-text`. With the chat model loaded, memory was nearly full.

## Deterministic suite

Command: `uv run pytest --hypothesis-seed=5940`

Result: **225 passed, 11 deselected** (live-model tests). The U2 folder alone has 81 passing deterministic tests. The last one, added after review, checks that a very long, dense first page gives a metadata request under 8192 bytes.

The baseline before U2 was 126 passed. The new tests cover the card rules in U0, the settings, the ÷ 2 boundary, the embedding limit, `OutputLimitReached`, every NFR-4.6 hard case, every replacement outcome, the card pipeline and validation, caps, prompt safety, the display texts and split-and-redo.

The 8 property tests (PBT-03) also passed one extra ad hoc run at 2000 examples each, with random seeds.

## Live model checks

Command: `uv run pytest -m model --hypothesis-seed=5940`

Result: **11 passed** in 162 s (7 U0 and U1, 4 U2).

| U2 check | Result | Time |
|---|---|---|
| Schema output, thinking off | Passed. Valid JSON, no thinking text | 15.7 s |
| Schema output, thinking on | Passed. Valid JSON, no thinking text | 44.7 s |
| Context size (A-4) | Passed. A near-limit prose request kept its first line | 35.7 s |
| ÷ 2 estimate | Passed. Table-like text: estimate 1641, reported 1556 | 29.7 s |

## Earlier failed attempts

- The first live run used the design's ÷ 3 estimate. A near-limit request of table-like text was really 8232 tokens, and Ollama cut it to 4098 without an error. Measured ratios were 5.5 bytes per token for prose and 2.11 for table-like text. Implementation stopped and the user chose ÷ 2 plus check codes and split-and-redo.
- In that first run, the estimate test passed falsely because it read the token count after truncation, and the context test depended on the estimate. Both were corrected so each checks one thing.
- The previous session ended while the Ollama server was running. It was restarted and the checks were rerun.

## Static checks

- Python files compile.
- `uvx ruff format --check research_tracker tests`: 52 files already formatted. The six new U2 files were formatted.
- `git diff --check`: clean.
- No semicolons or literal en or em dashes in Python source. Dash characters in `quotes.py` and the tests are written as escape sequences.
- Five comments were added, all lowercase and each explaining a non-obvious choice.

## Not established

- Card quality on real papers, timing on teammates' laptops and SC-2 by the manual checklist. These belong to U4's evaluation and to Build and Test.
- A live run of split-and-redo on a truly over-long request. The logic is covered by fake-model tests only.
- The live checks were not rerun after the metadata input limit was added. The change affects only the metadata request text, which the live checks do not use.
