# Build and Test summary

Date: 2026-12-16 to 2026-12-17 (UTC). Two machines were used. (1) Amber Wang's laptop, Windows with WSL 2 (Ubuntu), 12 CPU threads, no GPU available to WSL, 15.6 GB RAM (WSL raised from the default 7.5 GB to 11 GB during testing). Ollama 0.40.22 with `research-tracker-qwen3` (qwen3:8b, `num_ctx` 8192) and `nomic-embed-text`, running on CPU only. (2) A computer with an NVIDIA RTX 5070 Ti GPU that Claire Cheng (cqc6) borrowed from a friend, running `research-tracker-qwen3` on qwen3:8b, the model in the committed `Modelfile`.

**Overall result:** the build and every deterministic test pass. On the laptop, the live-model checks were blocked by hardware. On the GPU machine, Claire Cheng ran the real-paper evaluation on all six papers with thinking off. **4 of 5 labelled papers matched the manual labels (80%), which meets the SC-3 target exactly.** The sixth paper, the duplicate, was correctly rejected before labelling. The manual browser check passed every step there, end to end. The 18 live-model tests were not run. Thinking-on is not run, by the team's decision.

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
| 3. Live-model tests (`pytest -m model`, 18 tests) | **Not run** on either machine |
| 4. Real-paper evaluation | Laptop: blocked by hardware. GPU machine: **done, 4 of 5 labels correct (80%)** (details below) |
| 5. Manual browser check (U5 Step 12) | Laptop: upload blocked by hardware. GPU machine: **every step passed** (details below) |

### Real-paper evaluation on the GPU machine (Scenario 4, result of record)

Run by Claire Cheng (cqc6) on 2026-12-17, on a borrowed computer with an RTX 5070 Ti. Settings: `research-tracker-qwen3` (qwen3:8b), thinking off, all six papers in `eval-papers/`, and the committed `tests/fixtures/eval/labels.json`. The results below come from the team's account of the run. The run's `report.md`, quote checklist and timing log were not copied into this checkout.

| Paper | Manual label | App's label | Match |
|---|---|---|---|
| 1_kelly.pdf (Kelly 2019) | New angle | New angle | Yes |
| 2_riehm.pdf (Riehm 2019) | Adds to (agrees) | Adds to | Yes |
| 3_coyne.pdf (Coyne 2020) | Adds to (contradicts) | Adds to | Yes |
| 4_scott.pdf (Scott 2019) | New angle | Adds to | **No** |
| 5_kelly_copy.pdf | Redundant (with 1_kelly) | Rejected at upload as a duplicate | Excluded (known set issue: the file is byte-identical to 1_kelly.pdf) |
| 6_vaswani.pdf (Vaswani 2017) | Not relevant | Not relevant | Yes |

- **SC-3 (primary labels)**: 4 of 5 labelled papers match, which is 80%. That meets the "at least 80%" target, with no margin: one more miss would fail it. SC-3 compares primary labels only. The agrees/contradicts relationship for Riehm and Coyne was not reported.
- **Not-relevant path**: works on a real paper (Vaswani).
- **Redundant path**: still not reached on real papers, because the duplicate is rejected first. That rejection is correct behavior.
- **Not reported from this run**: step times, quote-checklist scoring (SC-2), and the coverage and `tracker.md` consistency checks (SC-5 at evaluation level). The run's `report.md`, quote checklist and timing log stayed on the borrowed computer and can no longer be accessed, so these results are permanently unavailable. SC-5 is still covered by unit tests.
- **Fresh setup check**: done on the GPU computer before the run (setup from a clean checkout, following the README).
- **Teammate laptops**: every teammate's laptop was blocked by hardware for live-model use, according to the team. The GPU computer is the only machine where the full product ran. The direction to run the product on each teammate's laptop could not be met. The deterministic tests do not need the model.

The laptop attempts below are kept as history. They show the hardware limit, not a code fault.

### Real-paper evaluation on the laptop (Scenario 4, blocked)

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

**GPU machine (result of record):** every step passed, according to the team. The steps were upload, progress, refresh during processing, citations, the PDF link, export, notice dismissal and US-18 grouping. The product was tested end to end, which covers the SC-1 demo flow.

**Laptop (history):**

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
- **Windows CI**: configured (`continue-on-error: true`), so a Windows failure does not turn the run red. Checked on 2026-12-17: the job passed at `6e3d265` and **failed 2 tests from `b31ef82` to `85ed2a2`**:
  - `test_routes.py::test_export_falls_back_to_the_last_saved_file` was a test bug. `write_text` writes `\r\n` on Windows. The test now writes bytes.
  - `test_files.py::test_two_writers_never_collide` was a real Windows bug. `os.replace` gives "Access is denied" when another thread is replacing `tracker.md`, or when the file is open, for example during an export download. The fix in `research_tracker/storage/files.py` makes `tracker.md` writes take turns behind one lock and retries a busy replace up to 5 times. Two tests were added for the retry. It has no effect on requirements or stories: the saved content and the error handling are the same.
  - After the fix, Linux gives 722 passed, 2 skipped and 18 deselected. The Windows result is not yet known: it must be checked after the fix is pushed.

## Not run

- **Thinking-on run and the SC-3 thinking off/on comparison**: not run. Amber Wang decided this on 2026-12-17 because of the hardware limits above. After the GPU run, the team accepted thinking off as the product's mode: it was fast enough and gave enough accuracy, with 80% label agreement. That speed judgment is the team's; no step times were kept. This closes the U4 follow-up that asked for an off/on comparison.
- **The 18 live-model tests** (`pytest -m model`): not run on either machine. The team accepted this at approval.
- **Quote checklist (SC-2) and the evaluation-level coverage checks**: no results were recorded from the GPU run, and the run's files can no longer be accessed. SC-2 has no recorded result.

## Model choice

During the laptop attempts, qwen3:4b was tried briefly in place of qwen3:8b. The result of record uses **qwen3:8b**, as planned. The committed `Modelfile` and README still use qwen3:8b, so no requirements change is needed (FR-15.2, FR-15.4, US-01).

## Overall status

- **Build**: Success.
- **Deterministic tests**: Pass (720 passed).
- **Real-paper evaluation (GPU machine)**: 4 of 5 labels correct (80%), which meets SC-3.
- **Manual browser check (GPU machine)**: every step passed.
- **Live-model tests**: not run.
- **On a CPU-only laptop**: live uploads are too slow for the demo. Process the demo tracker beforehand on a GPU machine.
- **Ready for Operations**: not applicable. Operations is not required for this project. The work stops after Build and Test.

## Approval

Build and Test approved on 2026-12-17 by Amber Wang (answer A to Question 7 in `plans/build-and-test-gpu-run-questions.md`). The checks that were not run stay listed as not run. This ends the workflow, because Operations is not required.

## Rerunning the live checks (reference)

On a machine with a GPU, or a faster CPU and at least 16 GB of memory free for WSL or Linux:

```sh
uv sync --locked
ollama pull qwen3:8b && ollama pull nomic-embed-text && ollama create research-tracker-qwen3 -f Modelfile
# copy the six PDFs into eval-papers/ (outside git)
RESEARCH_TRACKER_TIMEOUT_SECONDS=900 uv run python -m research_tracker.evaluate run --thinking off
uv run python -m research_tracker.evaluate score-checklist      # after ticking eval-data/quote-checklist.md
uv run pytest -m model --hypothesis-seed=5940                   # not while an evaluation is running
uv run uvicorn research_tracker.main:app --host 127.0.0.1 --port 8000   # browser check, Scenario 5
```

To skip Vaswani, pass `--labels` with a copy of the label file that leaves it out.
