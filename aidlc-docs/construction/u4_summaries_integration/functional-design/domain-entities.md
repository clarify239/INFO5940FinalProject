# U4 domain entities

Entities, shared-type changes and test helpers for U4. Answers cited as Q1 to Q24 are in `aidlc-docs/construction/plans/u4_summaries_integration-functional-design-plan.md`.

## 1. Changes to shared files

Per the U0 handover, each change to a shared file needs review from every unit that uses it. None of these is made until the design is approved.

| File | Change | Reason | Reviewers |
|---|---|---|---|
| `errors.py` | `ProcessingFailed` gets two attributes, `step: str` and `message: str`, set in its constructor. `str(error)` is the message | `component-methods.md` already gives it a step and a plain message; the class is empty now (Q13) | U5 |
| `models.py` | `JobStatus` gets `detail: str or None = None`, for example "card batch 2 of 4" | Q15 B | U5 (status route and poll script), U2 |
| `models.py` | `TimingRecord` gets `paper_label: Nonblank or None = None`, the paper's original filename | Q17 A | U5 (stores the log) |
| `cards.py` (U2) | `write_card` gets one optional keyword, `on_detail: Callable[[str], None] or None = None`. `collect_notes` calls it with "card batch N of M" before each notes batch. It is never called when it is `None`, and it never changes what `write_card` returns | Q15 B, "record as a U2 change for Amber Wang to review" | Amber Wang (U2 owner) |
| `processor.py` | `PaperProcessor.process` gets two optional keywords after `on_progress`: `on_detail` (same type as above) and `should_stop: Callable[[], bool]` (default: never). The `Protocol` stays valid for callers that pass neither | Q15 B, Q16 A | U5 |
| `settings.py` | No new setting. Summary and overview limits are module constants in `tracker_updater.py` (section 3), not tuning values | The tuning values are fixed in U0 | none |

## 2. Signature changes against `component-methods.md`

| Function | Fixed signature | Design signature | Why |
|---|---|---|---|
| `render_markdown` | `render_markdown(view)` | `render_markdown(view, passages)` where `passages` maps `(paper_id, chunk_id)` to `Passage` | Q11 A needs passage text for finding and label citations. `TrackerView` holds none, and the function must stay pure |
| (new) `cited_passages` | none | `cited_passages(view) -> list[PassageRef]`, pure, in footnote order, without duplicates | The caller (`write_tracker_md` in U5, tests, the evaluation) fetches each with `store.get_passage` and passes the result |
| `plan_update` | `plan_update(classification, card, question, store, client, settings)` | same, plus optional `kept: UpdateKeep or None = None` | Q4 A: a retry of the updating step reuses a summary that already passed its checks, so one bad field does not redo both calls |
| `PaperProcessor.process` | see section 1 | see section 1 | |

The Processor, `JobRunner`, `compute_coverage`, `classify`, and the evaluation functions keep the fixed signatures, with two exceptions that are new helpers rather than changes: `timing.py` helpers (section 6) and the evaluation `run` options (section 7).

## 3. Tracker Updater entities (`tracker_updater.py`)

| Name | Kind | Meaning |
|---|---|---|
| `SUMMARY_MAX_CHARS` | constant, 600 | Longest accepted section summary (Q7 A) |
| `OVERVIEW_MAX_CHARS` | constant, 900 | Longest accepted overview (Q7 A) |
| `SUMMARY_VIEW_CHARS` | constant, 300 | A section's summary is cut to this when shown to the overview call (Q5 A) |
| `UpdateKeep` | small mutable class | Holds `summary: str or None`. `plan_update` fills it after the summary passes its checks and reads it on a rerun. One `UpdateKeep` lives for one paper, created by the Processor |
| `TrackerUpdate` (existing) | model | Output. `citations` is always empty (Q6 A). `section_summary` is the summary the store keeps for the target section |

How each label fills `TrackerUpdate`:

| Label | `new_section` | `updated_section_id` | `section_summary` | `overview` | Model calls |
|---|---|---|---|---|---|
| New angle | the classification's `new_section_name` | none | new summary | new overview | 2 |
| Adds to | none | `section_id` | rewritten summary | new overview | 2 |
| Redundant | none | `section_id` | the section's current summary, unchanged | the tracker's current overview, unchanged | 0 |
| Not relevant | none | none | empty | the tracker's current overview, unchanged | 0 |

The Redundant row is an interpretation, see `business-rules.md` section 1.

## 4. Coverage entities (`coverage.py`)

`Coverage` already exists in `models.py` and is not changed. Fields: `section_counts` (every section ID, so a section with no papers has count 0), `redundant_count`, `total_count`, `earliest_year`, `latest_year`, `unknown_year_count`.

## 5. Markdown entities (`export.py`)

| Name | Meaning |
|---|---|
| `Footnote` | `number`, `display_name`, `pdf_page`, `text`, `warning: str or None`. Internal to the renderer |
| Footnote key | A passage citation is keyed by `(paper_id, chunk_id)`. A quote is keyed by `(paper_id, "quote", index in card.quotes)` |
| Fixed coverage lines | A list: `- Total papers: N`, `- Redundant papers: N`, `- Publication years: A to B` (or `not known`), `- Papers with unknown year: N`, then `- Papers per section:` with one nested line `  - {section name}: N` per section, in section ID order. The evaluation's count check reads these lines, so their wording is part of the contract with U5 and the evaluation |

## 6. Timing entities (`timing.py`)

| Name | Meaning |
|---|---|
| `TIMING_LOG_NAME` | `"timing.jsonl"`, the file name under `settings.data_dir` |
| `STEPS` | `extracting`, `indexing`, `writing_card`, `comparing`, `updating_tracker` |
| `format_record(record) -> str` | One JSON line for a `TimingRecord` (no newline inside). U5's store calls this from `append_timing` |
| `read_records(path) -> tuple[list[TimingRecord], int]` | Reads the log and returns the records and the number of lines skipped. A line that does not parse is skipped and counted, never fatal. A missing file reads as empty |
| `timed(store, step, settings, paper_label)` | Context manager. Appends one record with the step's total elapsed seconds, including its retries. A failure to append is logged and ignored, so timing never fails a paper |
| `configuration_of(settings) -> dict` | `thinking`, `context_length`, `comparison_cap`, `seed_count`, `chunk_bytes`, `embedding_model`, with the model name carried in `model_name` |

The upload route (U5) and the evaluation record `extracting` themselves, because `check_upload` runs in the request, before the Processor (Q17 A, `services.md`).

## 7. Evaluation entities (`evaluate/`)

| Name | Fields | Meaning |
|---|---|---|
| `ExpectedLabel` | `filename`, `kind` (the four `LabelKind` values), `relationship: Relationship or None`, `with_filename: str or None`, `note: str or None` | One team label (Q18 A) |
| `LabelFile` | `question: Nonblank`, `papers: list[ExpectedLabel]` (1 to 10, in upload order) | The whole label file |
| `PaperOutcome` | `filename`, `status: "saved" or "failed"`, `paper_id: int or None`, `failure: str or None` | What happened to each paper in the run |
| `LabelRow` | `filename`, `expected_kind`, `actual_kind or None`, `match: bool`, `notes: list[str]` | One row of `LabelResult`. Notes list differences in section, relationship or redundant target, which are not scored (Q19 A) |
| `LabelResult` | `rows`, `matched`, `total`, `rate`, `meets_target` (rate >= 0.8) | SC-3 |
| `CountResult` | `checks: list[CountCheck]`, `ok: bool`. `CountCheck` has `name`, `expected`, `shown_in_view`, `shown_in_markdown`, `ok` | SC-5 |
| `ChecklistResult` | `found`, `not_found`, `unmarked`, `total`, `complete: bool` | SC-2. `complete` is true only when `total > 0` and `found == total` |
| `QuoteMismatch` | `paper_id`, `display_name`, `quote_index`, `kind` (one of `flag_differs`, `page_differs`, `text_differs`, `missing_in_markdown`, `recheck_failed`), `detail` | FR-17.7 |
| `TimingSummary` | `per_step: dict[str, StepStats]` (`count`, `average`, `longest`), `per_paper: dict[str, float]`, `skipped_lines` | US-28 |
| `EvalReport` | `settings: dict`, `outcomes`, `labels`, `counts`, `quotes`, `checklist_path`, `timing` | Everything `render_report` prints |

Label file example (valid):

```json
{
  "question": "How does sleep affect memory?",
  "papers": [
    {"filename": "a.pdf", "kind": "new_angle"},
    {"filename": "b.pdf", "kind": "adds_to", "relationship": "agrees"},
    {"filename": "c.pdf", "kind": "redundant", "with_filename": "a.pdf"},
    {"filename": "d.pdf", "kind": "not_relevant"}
  ]
}
```

## 8. Test doubles

`FakeTrackerStore` supports commit and the committed reads, but its `tracker_view`, `write_tracker_md`, `cleanup_uncommitted`, `start_job`, `finish_job`, `list_notices`, `dismiss_notice` and `append_timing` raise `NotImplementedFeature`. U4 does not edit the U0 fake. Instead `tests/u4_summaries_integration/support.py` defines `RecordingStore(FakeTrackerStore)`, which adds:

- job records and a notice list in memory,
- `append_timing` that keeps the records in a list,
- `tracker_view` built with U4's own `compute_coverage`,
- `write_tracker_md` that writes `render_markdown` output to a temporary folder,
- switches to make `commit` or `write_tracker_md` fail on demand.

This helper is a reference for U5's real store, whose contract tests are the real check.

## 9. Files U4 creates

`research_tracker/tracker_updater.py`, `coverage.py`, `export.py`, `timing.py`, `processor.py` (implementation), `jobs.py` (implementation), `research_tracker/evaluate/` (`__init__.py`, `__main__.py`, `labels.py`, `checklist.py`, `stored_check.py`, `report.py`), `tests/u4_summaries_integration/`.
