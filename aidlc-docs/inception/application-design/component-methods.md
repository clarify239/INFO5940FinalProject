# Component Methods: Research Tracker

Signatures are written in Python 3.12 style. Types refer to `models.py` (see components.md). These signatures are the contracts between units. Business rules, such as what makes a classification valid or exactly how text is normalized, are defined in each unit's Functional Design. Names may be refined there, but changing a signature that crosses units needs the other unit's owner to agree.

## 1. Settings

```python
class Settings(BaseSettings):          # pydantic-settings, reads .env
    model_name: str                    # e.g. "research-tracker-qwen3" (built from the Modelfile)
    embedding_model: str               # "nomic-embed-text"
    context_length: int                # must match the Modelfile (A-4)
    thinking: bool
    data_dir: Path                     # default "data"
    ollama_base_url: str               # default "http://localhost:11434/v1"; must be localhost
    tuning: Tuning                     # chunk size, batch size, model-call cap, min quote words, min text chars, seed count

def load_settings(overrides: dict | None = None) -> Settings
    """Load and validate settings; raise SettingsError naming the bad setting. Evaluation passes data_dir override."""
```

## 2. PDF Intake

```python
class PdfRejected(Exception):
    message: str                       # plain-language, shown on the upload form

def check_upload(data: bytes, original_filename: str, store: TrackerStore,
                 tracker_id: int, settings: Settings) -> ExtractedPdf
    """Run every FR-2.2 check and the duplicate check during the request; raise PdfRejected."""

def extract_pages(data: bytes, settings: Settings) -> list[str]
    """Open with pypdf, reject encrypted or too-long PDFs, return page texts (index 0 = PDF page 1)."""

def sha256_of(data: bytes) -> str
```

## 3. Indexer

```python
def chunk_pages(pages: list[str], settings: Settings) -> list[Chunk]
    """Split pages into chunks that keep their 1-based PDF page numbers. Pure."""

def embed_chunks(chunks: list[Chunk], client: ModelClient) -> list[list[float]]
def embed_text(text: str, client: ModelClient) -> list[float]

class InMemoryPassages:
    def __init__(self, chunks: list[Chunk], embeddings: list[list[float]]) -> None
    def search(self, query_embedding: list[float], k: int) -> list[Passage]
        """Search the new paper's own chunks (used by search_passages with scope="new")."""
```

## 4. Model Client

```python
class ModelError(Exception): ...       # connection failure, timeout, HTTP error

class ModelReply(BaseModel):
    content: str | None
    tool_calls: list[ToolCall]         # name + JSON arguments; empty if none

class ModelClient(Protocol):
    def chat(self, step: str, messages: list[Message], *,
             tools: list[ToolSpec] | None = None,
             schema: type[BaseModel] | None = None) -> ModelReply
        """One model call. `step` names the pipeline step (used by the fake and by timing logs)."""
    def embed(self, texts: list[str]) -> list[list[float]]
    def check_ready(self) -> None
        """GET /v1/models with a 3-second timeout; raises if Ollama does not answer or either configured model is missing. [U5 design Q8]"""

class OllamaClient(ModelClient):
    def __init__(self, settings: Settings) -> None
        """openai.OpenAI(base_url=settings.ollama_base_url); applies thinking mode and schema as confirmed in Functional Design."""

class FakeModelClient(ModelClient):
    def __init__(self, script: dict[str, list[ModelReply | Exception]],
                 embedding: Callable[[str], list[float]] | None = None) -> None
        """Returns the next scripted reply for each step, in order; raises ScriptExhausted when a step's list runs out."""
    calls: list[tuple[str, list[Message]]]   # recorded for assertions
```

## 5. Card Writer

```python
def write_card(pages: list[str], chunks: list[Chunk], question: str,
               client: ModelClient, settings: Settings) -> Card
    """Fixed sequence of model calls -> validated Card; every quote passes through check_with_replacement.
    Raises StepFailed on invalid output (retried by the Processor). Transport errors stay ModelError."""

class StepFailed(RuntimeError): ...          # errors.py, invalid model output for a step
class OutputLimitReached(ModelError): ...    # errors.py, a reply stopped at its length limit
```

## 6. Quote Checker

```python
def normalize(text: str) -> str
    """NFKC, straight quotes and dashes, join line-break hyphenation, collapse whitespace,
    case-fold, remove hyphens between letters. Pure."""

def check_quote(quote: str, pages: list[str], pdf_page: int, min_words: int) -> QuoteStatus
    """verified | not_found | too_short. Pure."""

def check_with_replacement(quote: Quote, pages: list[str], context: str,
                           client: ModelClient, settings: Settings) -> Quote
    """If the quote fails, ask the model once for a replacement and check it the same way (FR-5.2).
    An empty context skips the request."""

def quote_warning(quote: Quote, display_name: str) -> str | None
    """The fixed "Not verified" text for a failed quote, or None. Pure."""

def card_note(card: Card) -> str | None
    """"No quotes could be verified" when no quote is verified, or None. Pure."""
```

## 7. Comparison Agent

`ComparisonFailed` lives in `errors.py`. `InvalidOutput`, `LabelOutput`, `LabelContext` and the lenient parser live in `agent/validation.py` (U3 design).

```python
class ComparisonFailed(StepFailed): ...           # errors.py. the Processor never reruns the comparing step

def classify(card: Card, new_passages: InMemoryPassages, card_embedding: list[float],
             question: str, store: TrackerStore, client: ModelClient,
             settings: Settings) -> Classification
    """FR-6.0 single call if there are no sections; otherwise the capped loop, then the final tool-free call.
    Raises ComparisonFailed."""

def classify_first(card: Card, new_passages: InMemoryPassages, question: str,
                   client: ModelClient, settings: Settings) -> Classification
    """New angle or Not relevant, citing the new paper only (FR-6.0). At most 3 attempts."""

def run_loop(card: Card, seeds: list[PaperRecord], tools: ToolBox, question: str,
             client: ModelClient, settings: Settings,
             question_passages: list[Passage] | None = None) -> Classification | None
    """Model calls up to the cap; a failed turn is re-asked up to 2 times, each counting toward the cap.
    A label is accepted only after at least one tool lookup (U3 live-check decision).
    Returns None if the loop ends without a valid label."""

def final_call(card: Card, evidence: Evidence, question: str,
               client: ModelClient, settings: Settings) -> Classification
    """Tool-free call; retried up to 2 more times with the same evidence (FR-6.4)."""

def validate_classification(raw: LabelOutput, seen: SeenPassages,
                            store: TrackerStore, context: LabelContext) -> Classification
    """Label kind, existing relevant targets, retrieved-only citations, both-paper rule. Raises InvalidOutput."""
```

## 8. Agent Tools

The model sees these three tools (names, arguments and results are part of the contract between the agent and storage units):

| Tool | Arguments | Returns |
|---|---|---|
| `search_passages` | `query: str` (1 to 300 characters), `scope: "saved" \| "new"` (default `"saved"`), `k: int` (1 to 3, default 3) | list of `{paper_id, display_name, chunk_id, pdf_page, text}`, text cut to 600 characters |
| `read_card` | `paper_id: int` | `{paper_id, display_name, section, title, authors, year, findings, methods, limitations, no_findings_reason}` (no quotes) |
| `list_sections` | none | list of `{section_id, name, summary, paper_count}`, summary cut to 300 characters |

```python
class ToolBox:
    def __init__(self, store: TrackerStore, new_passages: InMemoryPassages,
                 client: ModelClient, settings: Settings, tracker_id: int) -> None
    specs: list[ToolSpec]                         # JSON schemas passed to the model (Q7)
    seen_passages: set[PassageRef]                # every passage returned, for citation checks (FR-6.5)
    def call(self, name: str, arguments: str | dict) -> list | dict
        """Run one tool; unknown tool or bad arguments raise InvalidToolCall. Read-only.
        Saved-scope results come only from committed papers that have a primary section."""
```

## 9. Tracker Updater

```python
def plan_update(classification: Classification, card: Card, question: str,
                store: TrackerStore, client: ModelClient, settings: Settings,
                kept: UpdateKeep | None = None) -> TrackerUpdate
    """Pick the new or existing section, rewrite its summary (in batches) and the overview; never rename a section. Redundant and not-relevant labels make no model call and keep the summary and overview. Reads the single tracker with store.get_tracker(). `kept` lets a rerun reuse a summary that already passed its checks."""
```

## 10. Coverage

```python
def compute_coverage(papers: list[PaperRecord], sections: list[Section]) -> Coverage
    """Primary-section counts, redundant count, total, year range, unknown-year count. Pure."""
```

## 11. Markdown Exporter

```python
def render_markdown(view: TrackerView, passages: dict[tuple[int, str], PassageRecord]) -> str
def cited_passages(view: TrackerView) -> list[PassageRef]         # which passages the caller must fetch for the footnotes
    """tracker.md text with numbered footnotes in order of first use; unverified quotes marked Not verified. Pure, no model call."""
```

## 12. Storage

```python
class SchemaMismatch(Exception): ...           # "Data folder uses an older format; delete data/ to start over."

class TrackerStore:
    def __init__(self, settings: Settings, *, passage_index: PassageIndex | None = None) -> None
        """Opens SQLite (per-thread connections), Chroma (telemetry off) and the file folder under settings.data_dir."""

    # Tracker
    def create_tracker(self, question: str) -> int
    def get_tracker(self) -> Tracker | None                     # one tracker in the MVP
    def get_tracker_by_id(self, tracker_id: int) -> Tracker | None

    # Committed reads (only committed papers are ever returned)
    def paper_count(self, tracker_id: int) -> int
    def paper_exists(self, tracker_id: int, sha256: str) -> bool
    def list_sections(self, tracker_id: int) -> list[Section]
    def list_papers(self, tracker_id: int) -> list[PaperRecord]
    def get_paper(self, paper_id: int) -> PaperRecord | None
    def get_pages(self, paper_id: int) -> list[str]             # stored page text, for checks (FR-17.7)
    def relevant_paper_ids(self, tracker_id: int) -> set[int]   # committed and has a primary section
    def similar_cards(self, embedding: list[float], allowed: set[int], k: int) -> list[PaperRecord]
    def search_passages(self, embedding: list[float], allowed: set[int], k: int) -> list[Passage]
    def tracker_view(self, tracker_id: int) -> TrackerView
    def pdf_path(self, paper_id: int) -> Path | None            # by ID only (FR-12.4)

    # All-or-nothing save (Q4)
    def commit(self, tracker_id: int, draft: PaperDraft) -> PaperRecord
        """Write PDF file and Chroma entries, then one SQLite transaction that saves all rows and marks the paper committed."""
    def write_tracker_md(self, tracker_id: int) -> Path          # render_markdown(tracker_view) -> file
    def cleanup_uncommitted(self) -> list[Notice]
        """Start-up: delete files and Chroma entries with no committed paper; turn leftover job records into notices."""

    # Processing-job record and notices (saved outside the paper's commit, FR-11.6)
    def start_job(self, tracker_id: int, sha256: str, original_filename: str) -> int
    def finish_job(self, job_id: int) -> None                    # on success or failure; not on the STOPPED failure [U5 design F1]
    def list_notices(self, tracker_id: int) -> list[Notice]
    def dismiss_notice(self, notice_id: int) -> None             # deletes the record entirely

    # Timing log
    def append_timing(self, record: TimingRecord) -> None
```

```python
# storage/rules.py, shared by TrackerStore and the test store [U5 design]
def clean_filename(raw: str) -> str      # last path part, control characters to spaces, trimmed, at most 200 characters, else "upload.pdf"
def clean_question(raw: str) -> str      # control characters to spaces, trimmed; the route rejects empty or over 500 characters
# storage/db.py: SCHEMA_VERSION = 1; any other PRAGMA user_version raises SchemaMismatch at start-up
```

## 13. Paper Processor (service)

```python
class ProcessingFailed(Exception):
    step: str
    message: str                       # plain-language, shown on the page, ends with "Upload it again to retry."

STOPPED: str                              # fixed message for a paper stopped by shutdown [U4 design §4]

ProgressCallback = Callable[[str], None]   # receives "indexing" | "writing_card" | "comparing" | "updating_tracker"

class Processor:                          # implements the PaperProcessor protocol in processor.py
    def __init__(self, store: TrackerStore, client: ModelClient, settings: Settings) -> None
    def process(self, tracker_id: int, extracted: ExtractedPdf,
                on_progress: ProgressCallback = lambda step: None,
                on_detail: Callable[[str], None] = lambda text: None,
                should_stop: Callable[[], bool] = lambda: False) -> PaperRecord
        """Run all steps with retries, commit, write tracker.md; raise ProcessingFailed with nothing saved."""
```

## 14. Job Runner

```python
class Busy(Exception): ...             # "Wait until the current paper finishes."

class ThreadedJobRunner:                  # implements the JobRunner protocol in jobs.py
    def __init__(self, processor: PaperProcessor, store: TrackerStore) -> None
    def start(self) -> None                         # starts the worker thread
    def stop(self, timeout: float) -> None          # on app shutdown
    def submit(self, tracker_id: int, extracted: ExtractedPdf) -> None
        """Raise Busy if a paper is processing; otherwise save the job record and hand it to the worker."""
    def status(self) -> JobStatus                   # read by the polling endpoint
    def is_busy(self) -> bool
```

## 15. Web (HTTP routes)

| Method and path | Purpose | Success | Errors |
|---|---|---|---|
| `GET /` | Create-tracker page if none exists, otherwise the tracker page | 200 HTML | — |
| `POST /trackers` | Create the tracker from the form's question | 303 to `/` | 400 empty question or over 500 characters; 409 tracker exists; 403 failed same-origin check |
| `POST /api/trackers/{tracker_id}/papers` | Upload one PDF; checks run in the request | 202 with `JobStatus` | 400, 413, 422 `PdfRejected`; 409 duplicate; 409 busy; 404 tracker; 403 missing `X-Requested-With`; 503 Ollama or a model not ready [U5 design §7, §8] |
| `GET /api/trackers/{tracker_id}/status` | Current `JobStatus` for polling | 200 JSON | 404 tracker |
| `GET /papers/{paper_id}/pdf` | Serve the stored PDF by ID (link adds `#page=N`) | 200 PDF | 404 unknown ID |
| `GET /trackers/{tracker_id}/export` | Regenerate, then download `tracker.md`; falls back to the last saved file [U5 design Q17] | 200 Markdown attachment | 404 tracker; 503 nothing could be exported |
| `POST /notices/{notice_id}/dismiss` | Dismiss an interrupted-paper notice | 303 to `/`, even if already dismissed or unknown (U5 business-logic-model.md §8) | 403 failed same-origin check |

Unknown routes and bad path IDs answer 404 "Not found." Errors are JSON `{"error": message}` under `/api/` and a short HTML page elsewhere. A `Host` other than 127.0.0.1 or localhost gets 400 [U5 design §8].

`web/views.py` `group_evidence(paper, names)` groups a label's citations by paper, this paper first (US-18) [U5 design].

The technical document illustrates the same HTTP 202 response. Clients poll the status endpoint and read the finished card on the tracker page.

```python
def create_app(settings: Settings | None = None, client: ModelClient | None = None,
              ollama_check: Callable[[], None] | None = None) -> FastAPI
    """Start-up order: settings -> schema check -> cleanup_uncommitted -> write_tracker_md -> JobRunner.start.
    Tests pass a FakeModelClient and a temporary data_dir."""
```

## 16. Evaluation

```python
def main(argv: list[str]) -> int
    """`run [--labels PATH] [--papers DIR] [--thinking on|off] [--report PATH] [--base-url URL]` or `score-checklist [PATH]`. Papers default to the git-ignored eval-papers/."""

def run(labels_path: Path, papers_dir: Path, settings: Settings, client: ModelClient,
        store: TrackerStore | None = None, base_url: str = "http://127.0.0.1:8000") -> EvalReport
    """Archive the previous report, checklist and timing log as *.previous*, clear eval-data/, create the tracker,
    process papers in label-file order via PaperProcessor (a failed or erroring paper is recorded and the run continues),
    then build the report. [U4 review items 1 and 2]"""

def label_agreement(labels: list[ExpectedLabel], papers: list[PaperRecord]) -> LabelResult      # SC-3
def count_check(store: TrackerStore, tracker_id: int, tracker_md: Path | None = None) -> CountResult                            # SC-5
def write_checklist(store: TrackerStore, tracker_id: int, path: Path, base_url: str = ...) -> int                # FR-17.6
def score_checklist(path: Path) -> ChecklistResult                                               # SC-2
def stored_quote_check(store: TrackerStore, tracker_id: int, tracker_md: Path) -> list[QuoteMismatch]  # FR-17.7
def timing_summary(timing_log: Path) -> TimingSummary                                            # FR-16, US-28
def render_report(report: EvalReport) -> str                                                     # includes settings used (US-29)
```

## December 12 approved Foundation refinement

The revised U0 functional design is approved. Shared protocols live in storage/contracts.py. Raw model output is distinct from application-validated records and cannot declare verification or committed identity. Chunks are page bounded and identified by paper ID plus a paper-local chunk ID. Missing metadata uses typed nulls internally and unavailable display text. Processor and Job Runner are interfaces only in U0, with execution implemented in U4. Earlier parallel schedules and synthetic pipeline sketches are historical and superseded by sequential U0 through U5 construction. Public user stories and final component responsibilities remain unchanged.

## U0 implemented interface details

PassageIndex and TrackerStore protocols are in storage/contracts.py. PassageIndex defines add_paper, delete_paper, search and similar_paper_ids. TrackerStore adds get_passage(paper_id, chunk_id) for exact source lookup. The Processor and Job Runner protocols were implemented in U4 as `Processor` (processor.py) and `ThreadedJobRunner` (jobs.py). See the U0 domain-entities artifact for fake-store supported methods and explicit unavailable boundaries.

## Approved U1 contract refinement

PassageIndex.add_paper accepts an optional display_name keyword. PassageIndex.get_passage takes a paper ID and paper-local chunk ID for exact retrieval. U5 must authorize committed identity before exposing exact lookups. U1 uses the shared ModelClient and returns source-preserving page-bounded chunks.
