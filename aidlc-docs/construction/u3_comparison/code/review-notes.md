# U3 Comparison review notes

- **Reviewer**: Claire Cheng (cqc6)
- **Owner**: Amber Wang
- **Review date**: 2026-12-15
- **Verdict**: Approved with follow-ups

## What was checked

- Ran `uv run pytest tests/u3_comparison --hypothesis-seed=5940` on Windows. It passed.
- Read `agent/comparison.py`, `tools.py` and `validation.py` against the U3 design. These match: the cap of 6, at most 3 tool calls per turn, 2 re-asks, the lookup rule, stubbing old tool results while their passages stay citable, and redundant labels taking the target's section.
- The tools only read from the store and refuse not-relevant papers.

## Follow-ups (recorded only; no fixes started)

1. `business-logic-model.md` step 2 says question passages are always picked, but the loop section and the code use them only when the new card has no findings. The design text should be corrected.
2. U3 is tested only with `FakeTrackerStore`. Build and Test must run `classify` against U5's real store.
3. Demo timing: one upload takes about 6 to 11 minutes with thinking off, and the demo is 5 to 7 minutes. Carry this into U4 and U5 design as a constraint.

## Source

Review content supplied by Claire Cheng in the session of 2026-12-15. Logged in full in `aidlc-docs/audit.md`.
