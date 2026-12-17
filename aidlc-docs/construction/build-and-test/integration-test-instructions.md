# Integration test instructions

## Purpose

Check that the units work together with the real store, real Chroma and the real local model: PDF intake (U1), cards (U2), comparison (U3), summaries, coverage, export and the evaluation (U4), and the web app and persistence (U5).

## Scenarios

### Scenario 1: Route to store with the fake model (automated)

- **What**: upload, status polling, restart, export, PDF serving, interrupted-job notice and a third upload, through the real routes, SQLite and Chroma.
- **Run**: `uv run pytest tests/u5_interface_persistence/test_end_to_end.py --hypothesis-seed=5940`
- **Expected**: 1 passed.

### Scenario 2: Contract tests on both stores (automated)

- **What**: every `TrackerStore` contract case against the fake and the real store. U3's `classify` reads only through this contract, which covers U3 follow-up 2 at the store level. The real-paper evaluation (Scenario 4) covers it end to end.
- **Run**: `uv run pytest tests/contracts --hypothesis-seed=5940`
- **Expected**: 42 passed, 2 skipped.

### Scenario 3: Live model checks (needs Ollama)

- **What**: the 18 `model`-marked tests (U0 smoke, U1 embeddings, U2 cards, U3 comparison, U4 pipeline and jobs).
- **Setup**: Ollama running with the three models (build-instructions.md step 3). Do not run this during an evaluation run: both use the same model.
- **Run**: `uv run pytest -m model --hypothesis-seed=5940`
- **Expected**: 18 passed.

### Scenario 4: Real-paper evaluation (needs Ollama)

- **What**: the six labelled papers in `eval-papers/` (git-ignored), processed in label-file order through the real Processor, runner and store in `eval-data/`. The run reports label agreement (80% target), coverage consistency, quote and `tracker.md` consistency, and timing.
- **Labels**: `tests/fixtures/eval/labels.json`, written by Amber Wang.
- **Run (thinking off)**:

  ```sh
  RESEARCH_TRACKER_TIMEOUT_SECONDS=900 uv run python -m research_tracker.evaluate run --thinking off
  ```

  On a CPU-only machine the default 180-second request timeout is too short for some card batches, so raise it for the run. A rerun archives the previous `report.md`, `quote-checklist.md` and `timing.jsonl` as `*.previous*`. The thinking-on run (SC-3) is not part of this Build and Test: the team dropped it on 2026-12-17 because of hardware limits.
- **Manual follow-up**: open each link in `eval-data/quote-checklist.md`, tick "found" or "not found", then run `uv run python -m research_tracker.evaluate score-checklist`.
- **Known limit**: `5_kelly_copy.pdf` is byte-identical to `1_kelly.pdf`. The upload check rejects it as a duplicate, so its "redundant" label cannot be reached with this paper set.
- **Cleanup**: none needed. `eval-data/` is cleared at the start of each run and never touches `data/`.

### Scenario 5: Manual browser check (U5 Step 12)

- **Setup**: Ollama running. `uv run uvicorn research_tracker.main:app --host 127.0.0.1 --port 8000` on an empty data folder. Open http://localhost:8000.
- **Steps**:
  1. create a tracker
  2. upload a PDF and watch the progress steps
  3. refresh during processing
  4. check the finished card
  5. open a citation, then its PDF link
  6. export `tracker.md`
  7. stop and restart the app while a paper is processing, then dismiss the notice
  8. upload a related paper and check that its label evidence is grouped by paper
- **Expected**: each step behaves as frontend-components.md describes. Record each step's result in the build-and-test summary.
- **Logs**: run uvicorn with its output saved to a file outside the scratch folder, so a failure's cause survives a restart.
