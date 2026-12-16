# U2 Paper Cards review notes

- **Reviewer**: Claire Cheng (cqc6)
- **Owner**: Amber Wang
- **Review date**: 2026-12-15
- **Verdict**: Approved with follow-ups

## What was checked

- Ran `uv run pytest --hypothesis-seed=5940` on Windows. All U2 tests passed. The full suite gave 224 passed and 1 failed. The failure is U1's `test_preflight_is_read_only` (Chroma "Nothing found on disk"). The reviewer will report it separately; it is not a U2 finding.
- Read `cards.py` and `quotes.py` against `business-rules.md` and `business-logic-model.md`. The code matches the design.
- Tried `check_quote` by hand with a hyphen across a line break, a ligature, the wrong page, an out-of-range page, a quote under 8 words and a changed word. Each gave the expected status.
- The U2 plan files have no blank answers and no unchecked steps.

## Follow-ups (recorded only; no fixes started)

1. Split-and-redo is tested only with the fake model. Build and Test should report whether any batch was split on real papers.
2. A paper with no relevant findings must still return 1 to 2 quotes, which will likely show "Not verified". This is acceptable, but expect it in the demo.
3. The README "Current implementation" section and the status line in `aidlc-state.md` are out of date (U1 "under review", 133 tests).
   - **Resolved 2026-12-15**: the README "Current implementation" section and the `aidlc-state.md` status line now reflect U0 to U3 complete and 337 passed, 17 deselected.

## Source

Review content supplied by Claire Cheng in the session of 2026-12-15. Logged in full in `aidlc-docs/audit.md`.
