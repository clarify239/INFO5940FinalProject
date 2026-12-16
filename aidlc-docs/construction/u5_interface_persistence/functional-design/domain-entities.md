# U5 domain entities

**Unit**: U5 Interface and Persistence. **Owner**: Monisha Bommu (mrb359). **Reviewer**: Tianran Song (ts667).
**Sources**: `construction/plans/u5_interface_persistence-functional-design-plan.md` (Q1–Q22, follow-ups 1–3), `storage/contracts.py`, `models.py`.

## The real store class

```python
# research_tracker/storage/store.py
class TrackerStore:   # implements the TrackerStore Protocol in storage/contracts.py
    def __init__(self, settings: Settings, *, passage_index: PassageIndex | None = None) -> None
```

- **Name and module** are fixed by `component-methods.md` §12 and by U4's `evaluate.open_store`, which imports `research_tracker.storage.store.TrackerStore` and calls `TrackerStore(settings)`.
- **`settings`**: the data folder and limits come from here.
- **`passage_index`**: keyword-only and optional. When it is left out, the store opens U1's real `PassageIndex` at `data_dir/chroma`. Tests pass a fake or a failing index (business-rules.md §9). This slightly extends `component-methods.md` §12. `TrackerStore(settings)` still works unchanged.

U5 adds no new shared Pydantic types. Every value that crosses a unit boundary already exists in `models.py` (`Tracker`, `Section`, `PaperDraft`, `PaperRecord`, `Passage`, `TrackerView`, `Coverage`, `Notice`, `JobStatus`, `TimingRecord`). This document defines how U5 stores them.

## 1. Data folder layout

Everything lives under `settings.data_dir` (default `data/`, `eval-data/` for evaluation). The folder and its subfolders are created at start-up if missing.

| Path | Holds | Written by |
|---|---|---|
| `tracker.sqlite3` | All structured data (section 2) | `TrackerStore` (`storage/db.py`) |
| `chroma/` | Passage and card embeddings | U1's `PassageIndex`, called only from `TrackerStore` |
| `pdfs/{sha256}.pdf` | Uploaded PDFs, named by hash only (FR-2.4) | `commit` |
| `tracker.md` | Markdown export (FR-13) | `write_tracker_md` |
| `tracker.md.{random}.tmp` | Short-lived file while `tracker.md` is being replaced | `write_tracker_md`; leftovers removed by `cleanup_uncommitted` |
| `timing.jsonl` | One JSON line per timed step (FR-16) | `append_timing`, using U4's `format_record` |

## 2. SQLite schema (version 1)

The schema version is stored in `PRAGMA user_version` (Q7). A new, empty database is created at version 1. Any other version stops start-up with `SchemaMismatch` (business-rules.md §6). All tables are created by `storage/schema.sql`.

Paper data uses the hybrid layout (Q2 A). Columns hold only what code filters or counts on. The card and the classification are stored whole as JSON written by Pydantic (`model_dump_json`) and read back with `model_validate_json`. The `papers` table holds **committed papers only**. An in-progress commit lives in `staged_papers` (Q3 A), so `papers` has no `state` column.

### `trackers`

| Column | Type | Rules |
|---|---|---|
| `tracker_id` | INTEGER PRIMARY KEY | 1 in the MVP (one tracker) |
| `question` | TEXT NOT NULL | Cleaned and at most 500 characters (business-rules.md §3) |
| `overview` | TEXT NOT NULL DEFAULT '' | Rewritten by each commit that changes it |

### `sections`

| Column | Type | Rules |
|---|---|---|
| `section_id` | INTEGER PRIMARY KEY | One more than the highest existing ID, as in the fake store |
| `tracker_id` | INTEGER NOT NULL REFERENCES `trackers` | |
| `name` | TEXT NOT NULL | Never changed after insert (FR-8.2) |
| `summary` | TEXT NOT NULL DEFAULT '' | Rewritten by commits that update this section |

### `papers`

| Column | Type | Rules |
|---|---|---|
| `paper_id` | INTEGER PRIMARY KEY | Chosen by `commit` (business-rules.md §1), never `AUTOINCREMENT` |
| `tracker_id` | INTEGER NOT NULL REFERENCES `trackers` | |
| `sha256` | TEXT NOT NULL | 64 lowercase hex characters |
| `original_filename` | TEXT NOT NULL | Cleaned filename (Q10), display only, never a path |
| `display_name` | TEXT NOT NULL | Card title, else the original filename |
| `kind` | TEXT NOT NULL CHECK (`kind` IN ('new_angle','adds_to','redundant','not_relevant')) | Copy of `classification.kind` |
| `primary_section_id` | INTEGER NULL REFERENCES `sections` | NULL only for not-relevant papers |
| `year` | INTEGER NULL | Copy of `card.year` |
| `card_json` | TEXT NOT NULL | `Card` as JSON |
| `classification_json` | TEXT NOT NULL | `Classification` as JSON, with `NEW` references already resolved to this paper's ID |
| | UNIQUE (`tracker_id`, `sha256`) | Second guard behind duplicate detection (FR-2.3) |

### `pages`

| Column | Type | Rules |
|---|---|---|
| `paper_id` | INTEGER NOT NULL REFERENCES `papers` ON DELETE CASCADE | |
| `pdf_page` | INTEGER NOT NULL | 1-based |
| `text` | TEXT NOT NULL | Extracted page text, for `get_pages` and the evaluation's stored-data check |
| | PRIMARY KEY (`paper_id`, `pdf_page`) | |

### `staged_papers` (Q3 A)

| Column | Type | Rules |
|---|---|---|
| `paper_id` | INTEGER PRIMARY KEY | The ID this commit reserved |
| `tracker_id` | INTEGER NOT NULL | |
| `sha256` | TEXT NOT NULL | Which PDF file the commit may have written |
| `staged_at` | TEXT NOT NULL | ISO 8601 time, for logs only |

A row exists only while a commit is between its first write and its final transaction, or after a crash in that window. It is never read by anything except `commit` (ID choice) and `cleanup_uncommitted`.

### `jobs` (Q6 A)

| Column | Type | Rules |
|---|---|---|
| `job_id` | INTEGER PRIMARY KEY AUTOINCREMENT | Also the notice ID |
| `tracker_id` | INTEGER NOT NULL | |
| `sha256` | TEXT NOT NULL | |
| `original_filename` | TEXT NOT NULL | Cleaned filename, shown in the notice |
| `state` | TEXT NOT NULL CHECK (`state` IN ('open','interrupted')) | `open` while processing; `interrupted` after start-up cleanup |
| `started_at` | TEXT NOT NULL | ISO 8601 |

Job IDs may use `AUTOINCREMENT`, because no rule asks for job IDs to be reused.

### What is not stored

- `TrackerUpdate.citations` are checked during `commit` (they must resolve, like every citation) but not saved. Nothing reads them back, and the fake store does the same.
- Embeddings are stored only in Chroma, never in SQLite.
- PDF bytes are stored only as files, never in SQLite.

## 3. Mapping between models and rows

| Model | Built from |
|---|---|
| `Tracker` | one `trackers` row |
| `Section` | one `sections` row |
| `PaperRecord` | one `papers` row: `paper_id`, `display_name`, `original_filename`, `primary_section_id`, plus `Card.model_validate_json(card_json)` and `Classification.model_validate_json(classification_json)` |
| `Notice` | one `jobs` row in state `interrupted`: `notice_id = job_id`, `original_filename` |
| `TrackerView` | built by the shared pure function `build_tracker_view` (business-logic-model.md §4) |

`kind` and `year` are copies used only for SQL filtering. The JSON is the source of truth when a `PaperRecord` is built. A property test checks the copies always match the JSON (business-rules.md §9).

## 4. Shared pure functions (Q19)

To stop the fake store and the real store from drifting apart, the rules both must follow move out of `tests/fakes/fake_store.py` into `research_tracker/storage/rules.py`, and both stores call them:

| Function | Purpose |
|---|---|
| `place(classification, update, sections) -> (primary_section_id, sections)` | New section, existing-section update, or no section; rejects mismatches between label and update |
| `check_targets(classification, primary, sections, papers)` | Secondary sections exist; a redundant target is a committed relevant paper in the same section |
| `resolve_refs(refs, paper_id, chunks, lookup)` | Turns `NEW` references into the new paper ID and checks that saved references resolve to committed relevant evidence |
| `display_name(card, original_filename) -> str` | Title, else filename |
| `build_tracker_view(tracker, sections, papers, notices) -> TrackerView` | Splits papers into relevant and not relevant (each in paper-ID order), sections in ID order, coverage from U4's `compute_coverage` |
| `clean_filename(raw) -> str`, `clean_question(raw) -> str` | Input cleaning (business-rules.md §3) |
| `citation_tag(paper, pdf_page) -> str` | The short tag text (frontend-components.md §5) |
