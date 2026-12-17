# Build and Test summary

Date: 2026-12-16 to 2026-12-17 (UTC). Machine: Amber Wang's laptop, Windows with WSL 2 (Ubuntu), 12 CPU threads, no GPU available to WSL, 15.6 GB RAM (WSL raised from the default 7.5 GB to 11 GB during testing). Ollama 0.40.22 with `research-tracker-qwen3` (qwen3:8b, `num_ctx` 8192) and `nomic-embed-text`, running on CPU only.

**Overall result:** the build and every deterministic test pass. The live-model checks (the real-paper evaluation, the 18 live-model tests and the browser upload check) are **blocked on this laptop by hardware**. They must be run on a faster teammate machine before the product can be called fully tested. Thinking-on is not run (SC-3), by the team's decision, because of the same hardware limits.

## Build status

| Item | Result |
|---|---|
| Build tool | uv (lock unchanged), Python 3.12 |
| `uv sync --locked` | Success |
| Local models | All three installed. `OllamaClient.check_ready()` passes against the real Ollama |
| App start-up | `uvicorn research_tracker.main:app` starts. `GET /` answers 200. It survived two WSL restarts and one computer crash: the tracker was intact after each, and nothing was half-saved |
| Artifacts | `.venv/`, `data/` and `eval-data/` (all git-ignored) |

## Test execution summary

### Unit, property and contract tests (deterministic)

- **Command**: `uv run pytest --hypothesis-seed=5940`
- **Result**: 720 passed, 2 skipped (real-store-only contract cases on the fake store, by design), 18 deselected (live-model tests), 0 failed. Same counts on three consecutive runs.
- **Status**: Pass.

### Integration tests

| Scenario | Result |
|---|---|
| 1. Route to store with the fake model (`test_end_to_end.py`) | Pass (in the 720) |
| 2. Store contract on the fake and real store (`tests/contracts`) | Pass: 42 passed, 2 skipped. Covers U3 follow-up 2 at the store level |
| 3. Live-model tests (`pytest -m model`, 18 tests) | **Not run**: blocked by hardware. Not started, because they compete with the evaluation for the one CPU-bound model |
| 4. Real-paper evaluation | **Blocked by hardware** (details below) |
| 5. Manual browser check (U5 Step 12) | **Partly done, upload blocked by hardware** (details below) |

### Real-paper evaluation (Scenario 4)

- Papers: five or six papers from `eval-papers/`, labelled by Amber Wang in `tests/fixtures/eval/labels.json`. `6_vaswani.pdf` (15 pages, the only "Not relevant" paper) was left out of the last attempt at Amber Wang's request, through a label copy passed with `--labels`. The committed label file still lists six papers.
- No attempt produced a report.

| Attempt | Settings | Outcome |
|---|---|---|
| 1 (2026-12-17 00:43Z) | thinking off, 180 s request timeout, WSL 7.5 GB | Stopped on purpose on paper 1: WSL was swapping, and one card step ran for 15+ minutes. WSL memory was raised to 11 GB |
| 2 (00:52Z) | thinking off, 180 s timeout, WSL 11 GB | Paper 1 **saved, label matches** (`1_kelly.pdf`: New angle, section "Social media use and adolescent mental health"). Papers 2 and 3 **failed in card writing**: each of 3 attempts hit the 180 s timeout. Paper 4 was writing its card when stopped. Stopped to raise the timeout |
| 3 (about 01:45Z) | thinking off, 86 400 s timeout | Stopped on paper 1 to drop `6_vaswani.pdf` |
| 4 (01:48Z) | thinking off, 86 400 s timeout, no Vaswani | Lost when the computer crashed during paper 1's card (last write 01:51Z) |

Measured step times (attempt 2, seconds; a failed step still logs its time):

| Paper | Extracting | Indexing | Writing card | Comparing | Updating tracker | Outcome |
|---|---|---|---|---|---|---|
| 1_kelly (10 pp.) | 0.5 | 25.6 | 1117.6 | 35.7 | 44.8 | Saved, label correct |
| 2_riehm (8 pp.) | 0.3 | 25.9 | 708.4 | — | — | Failed: 180 s timeout ×3 |
| 3_coyne (9 pp.) | 2.8 | 100.6 | 541.3 | — | — | Failed: 180 s timeout ×3 |
| 4_scott (9 pp.) | 0.8 | 128.4 | 165.2 | — | — | Stopped by the operator |

- Model speed on this CPU: prompt reading about 52 tokens/s, generation about 5 tokens/s. Successful card-batch calls took 1 to 2 min 40 s each. Some batches need more than 180 s.
- **Label agreement**: 1 of 1 saved paper correct. This is not enough to judge the 80% target.
- **Coverage, quote and `tracker.md` consistency**: not reported (no finished run).
- **Quote checklist** (`score-checklist`): not done (no finished run).
- **Known set issue**: `5_kelly_copy.pdf` is byte-identical to `1_kelly.pdf`. The upload check rejects it as a duplicate, so its "redundant" label cannot be reached. Use a near-duplicate paper to test Redundant.
- **Not-relevant path**: not covered on real papers once Vaswani was dropped. Still covered by the fake-model tests.

### Manual browser check (Scenario 5)

| Step | Result |
|---|---|
| Create a tracker | Pass (question saved, page shows "0 of 10 papers", scope note, upload area) |
| Upload and watch progress | Ran twice; both uploads failed during card writing and saved nothing (after 44.6 s and after 505.4 s). The app log with the first cause was lost in a WSL restart; the second ran while WSL was swapping at 7.5 GB |
| Refresh during processing, citation, PDF link, export, notice dismissal, US-18 grouping in the browser | **Not done**: blocked, because no upload finished on this laptop |

### Performance

| Measure | Result | Target or constraint |
|---|---|---|
| One paper, thinking off | About 20 minutes when it succeeds (paper 1: 1224 s) | Demo is 5 to 7 minutes |
| Request timeout | 180 s default is too short on this CPU | Raise `RESEARCH_TRACKER_TIMEOUT_SECONDS` on slow machines |
| Status polling during processing | Covered by the end-to-end test | Must stay responsive |
| Half-saved papers after failures, stops, restarts and a crash | None seen | None allowed |

A live upload cannot fit the demo on this laptop. Show a tracker processed beforehand, and use a fast machine if a live upload is wanted.

### Additional tests

- **Contract tests**: Pass (above).
- **Security tests**: the Security Baseline extension is off. The TechnicalDocument §5 rules are covered by route tests: loopback host, upload header, same-origin, escaping, and no stack traces sent. Pass.
- **End-to-end (fake model)**: Pass.
- **Windows CI**: configured (`continue-on-error: true`). It runs after a push; not observed in this session.

## Not run, by decision

- **Thinking-on run and the SC-3 thinking off/on comparison**: not run, by Amber Wang's decision (2026-12-17), because of the hardware limits above.

## Overall status

- **Build**: Success.
- **Deterministic tests**: Pass (720 passed).
- **Live-model evaluation, live-model tests, browser upload check**: Blocked by hardware on this laptop.
- **Ready for Operations**: not applicable. Operations is not required for this project. The work stops after Build and Test.

## Next steps (hand-off)

On a teammate machine with a GPU, or a faster CPU and at least 16 GB of memory free for WSL or Linux:

```sh
uv sync --locked
ollama pull qwen3:8b && ollama pull nomic-embed-text && ollama create research-tracker-qwen3 -f Modelfile
# copy the six PDFs into eval-papers/ (outside git)
RESEARCH_TRACKER_TIMEOUT_SECONDS=900 uv run python -m research_tracker.evaluate run --thinking off
uv run python -m research_tracker.evaluate score-checklist      # after ticking eval-data/quote-checklist.md
uv run pytest -m model --hypothesis-seed=5940                   # not while an evaluation is running
uv run uvicorn research_tracker.main:app --host 127.0.0.1 --port 8000   # browser check, Scenario 5
```

To skip Vaswani, pass `--labels` with a copy of the label file that leaves it out. Record the results in this file and in `audit.md`. The teammate who runs them is not named yet.
