# Performance test instructions

## Purpose

Research Tracker is a single-user local app, so load, stress and concurrency tests do not apply. One upload runs at a time by design (the runner answers 409 while busy). Performance here means how long one paper takes on the local model, which decides whether the 5 to 7 minute demo can show a live upload.

## Requirements and constraints

- **Per-paper time**: no hard target in the requirements. Earlier measurements put one upload at about 6 to 11 minutes with thinking off (U3 follow-up 3).
- **Thinking off versus on**: SC-3 asks for both settings to be compared. Not run: the team dropped thinking-on because of hardware limits.
- **Responsiveness**: status polling must keep answering while a paper is processed. The upload route runs off the event loop, which the end-to-end test checks.
- **Error rate**: every paper either saves or fails with a plain message. Nothing is half-saved (staged commit).

## Run

The evaluation records each step's time per paper in `eval-data/timing.jsonl` and puts a timing table in `eval-data/report.md`:

```sh
RESEARCH_TRACKER_TIMEOUT_SECONDS=900 uv run python -m research_tracker.evaluate run --thinking off
```

The thinking-on comparison is not run (team decision, 2026-12-17, hardware limits).

Steps timed: `extracting`, `indexing`, `writing_card`, `comparing`, `updating_tracker`, `saving`.

## Analyze

- Sum the steps per paper for each setting, and compare against the demo length.
- Note the hardware with every result. CPU-only and GPU timings differ by several times.
- If a live upload does not fit the demo, plan to show a paper processed earlier, plus the progress display on a short paper.

## Measured results (2026-12-17, CPU-only WSL laptop)

See `build-and-test-summary.md`. One paper took about 20 minutes with thinking off (paper 1: 1224 s, of which card writing was 1118 s). The model read prompts at about 52 tokens/s and generated about 5 tokens/s. Some card batches needed more than the 180-second default timeout. A live upload does not fit the 5 to 7 minute demo on this machine.
