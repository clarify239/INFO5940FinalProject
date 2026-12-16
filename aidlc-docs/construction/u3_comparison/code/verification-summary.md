# U3 Comparison verification summary

All results below are from real runs on 2026-12-15 on this checkout. Ollama 0.40.22 ran from `~/.local/ollama` on 127.0.0.1:11434 with `research-tracker-qwen3` (qwen3:8b, `num_ctx 8192`) and `nomic-embed-text`. It had stopped since the U2 session and was restarted.

## Deterministic tests

| Command | Result |
|---|---|
| `uv run pytest tests/u3_comparison --hypothesis-seed=5940` | 109 passed, 6 deselected (live) |
| `uv run pytest --hypothesis-seed=5940` | 337 passed, 17 deselected (live) |

| File | Covers |
|---|---|
| `test_validation.py` | Every label rule and reason code, redundant section from the target, related-section rules, reason cutting, lenient parser cases |
| `test_tools.py` | Result fields, relevant-only results, scope separation, text cutting, every `InvalidToolCall` case running nothing |
| `test_prompts.py` | Identical criteria in every path, no quotes in views, no paper text in system messages, marker removal, cutting, re-ask wording, the lookup instruction |
| `test_first_paper.py` | Path choice, allowed labels, new-paper-only citations, 3 attempts, same messages on retry, question passages, no tools |
| `test_loop.py` | Seeds and the fit check, counting, re-asks and reset, the tool-call limit, trimming and citable stubs, the lookup rule, thinking setting |
| `test_final_call.py` | Runs only without a label, evidence order and budget, citable set, retries, cap + 3 worst case |
| `test_validation_properties.py` | Advisory property: validation never accepts a citation outside the citable set (300 examples, about 7% accepted) |

## Live checks (`model` marker)

Command: `uv run pytest -m model tests/u3_comparison/test_model_comparison.py -s`

| Check | First run | After Step 8a |
|---|---|---|
| 1. Structured tool calls | Off passed. On failed 4 of 4: the model labeled instead of calling a tool | Rewritten to test format only. Off and on both passed (`search_passages`) |
| 2. Classification JSON in text, 10 runs | Off 0 of 10 messy. On 1 of 10 (missing `citations` key). Both passed | Not rerun: unaffected by the change |
| 3. Full `classify` | Off and on passed, 1 call each, no lookup | Off and on passed: 3 calls, 1 tool turn, `adds_to` section 1 |

Request times from the Ollama log for the final check 3 runs (mapping inferred from run order): thinking off about 30 s, 6 s and 13 s; thinking on about 52 s, 1 min 40 s and 59 s.

## Other checks

- `uvx ruff format` applied to the new files. `uvx ruff check` is clean apart from import sorting, which the project does not enforce.
- `git diff --check` is clean. Source files use escapes, not literal ellipsis or dash characters. No semicolon statements.

## Not verified

- Label agreement with manual labels (SC-3). Needs the U4 evaluation and the team's labels.
- Behavior on real papers and with several sections. The live fixture has one saved paper.
- The real `TrackerStore` (U5). Tests use `FakeTrackerStore`.
