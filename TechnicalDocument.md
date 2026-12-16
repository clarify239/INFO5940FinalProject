# Technical Environment: Research Tracker

## 1. Language, package manager, and framework

All application code is written in Python 3.12. Our package manager is uv, and the application is served as a local web app built on FastAPI (served by Uvicorn).

- **Language:** Python 3.12. Can install with uv (`uv python install 3.12`)
- **Package manager:** Dependencies will be declared in `pyproject.toml` and pinned in `uv.lock`, and both files will be committed to the GitHub repo. Setup is `uv sync`, commands run through `uv run`
- **Framework:** One process serves the API endpoints and the local web page. The page uses Jinja2, which lets us write the HTML layout for a paper card once and reuse it for every paper in the tracker, inserting each paper's own title, authors and quotes

We call the LLM model with the `openai` Python library, pointed at Ollama, and read PDF text with `pypdf`. Passage embeddings are also made through Ollama, using `nomic-embed-text`, and then stored in Chroma.

## 2. Cloud provider and deployment model

There is no cloud provider: the app is deployed locally on each user's laptop, and no request leaves the machine.

- **Research Tracker web app (FastAPI + Uvicorn):** runs on the user's laptop at `127.0.0.1:8000` (Uvicorn's default port)
- **Qwen3 8B and `nomic-embed-text` via Ollama:** both run on the user's laptop, reached at `http://localhost:11434/v1` (OpenAI-compatible API). Qwen3 writes the cards and classifications, and `nomic-embed-text` turns passages into embeddings for search
- **Saved data:** the SQLite database (paper cards, sections, quotes), the Chroma vector database (passage embeddings), uploaded PDFs and exported `tracker.md` live on local disk in the project's `data/` folder.

To install, a user clones the repository, runs `ollama pull qwen3:8b`, `ollama pull nomic-embed-text`, `ollama create research-tracker-qwen3 -f Modelfile` and `uv sync --locked`, then starts the app with `uv run uvicorn research_tracker.main:app`. There is no hosting or account system. A repository test workflow runs deterministic Foundation and property-based tests. It does not deploy the app.

## 3. Test framework

Tests use pytest, run with `uv run pytest`, and must pass before a pull request is merged.

We have two kinds of tests:

- **Unit tests** use a fake model (a stand in for Qwen3 that returns answers we wrote in advance) so they are fast and give the same result every time
- **Model tests** use the real Qwen3 model to check it actually works with our prompts. They are slow, so they only run when you ask

To test endpoints (like the PDF upload), unit tests use FastAPI's `TestClient`. It sends a request to the app the way a browser would, without starting the server, and checks the response.

## 4. Prohibited libraries

The libraries and approaches below are prohibited for this project.

| Prohibited library or approach | Reason | Recommended alternative |
|---|---|---|
| LangChain and LlamaIndex | Their abstractions obscure prompts and tool calls during debugging. Extra dependencies and frequent changes add maintenance work. | Call Qwen3 through Ollama's OpenAI-compatible API and use project Python functions to manage each step. |
| Hosted LLM APIs such as `anthropic` and `google-genai` | A third-party server would process requests and paper data. | Run Qwen3 locally with Ollama. |
| PyPDF2 | PyPDF2 was superseded by the actively maintained pypdf. | Use pypdf. |
| PyMuPDF | The team chose to avoid an additional licensing review. | Use pypdf. |
| Pytesseract and other OCR libraries | Scanned PDFs are outside the MVP scope. | Reject PDFs with too little extractable text and show a clear error. |
| Pickle or shelve for tracker storage | Loading tampered data can run code. Rewriting a serialized tracker file can lose prior data if interrupted. | Store structured tracker data in SQLite and use transactions for atomic updates. |

## 5. Security Basics

The main risks are an exposed local server and hostile PDF uploads. The following lists ways we will try to reduce risks:

- **Network Exposure:** Uvicorn binds to `127.0.0.1` (reachable only from whichever laptop the app is running on), Ollama keeps its default localhost setting (never `0.0.0.0` which listens to all network interfaces), and Chroma's anonymous usage reporting, which sends stats to Chroma's company over the internet, is off (`anonymized_telemetry=False`). This way the app and model only accept connections from the user's own laptop, so others on the same Wi-Fi can't open the app or use the model.
- **Uploads:** `%PDF-` is the marker at the very start of every real PDF file's contents. Checking this ensures the application only accepts real PDFs. We will reject encrypted PDFs and any PDF over 20 pages. PDFs are saved under its SHA-256 hash instead of the user's filename to prevent path manipulation
- **Prompt Injection:** A paper could contain hidden text and malicious instructions. So paper text is always given to Qwen3 as material to read and never as instructions. Qwen3 can only look up papers already uploaded in the app. It cannot touch files, execute commands, or use the internet
- **Rendering:** a paper (or Qwen3's output) could contain web code such as `<script>`. If the page displayed it as-is, the browser would run that code inside our app. Jinja2's autoescaping stays on so such text is shown as plain text, never run.
- **Database:** to prevent SQL injection (text being saved gets run as a database command), all text is passed to SQLite through `?` placeholders, so it is always stored as plain data.
- **Secrets in git:** Any API keys, secrets etc. are placed in `.env`. `.env` and `data/` are listed under `.gitignore` so secrets and papers are never committed

## 6. Examples

### Typical endpoint

`POST /api/trackers/{tracker_id}/papers` validates and extracts one multipart PDF during the request, then queues background processing. The example uses illustrative application dependencies. The client receives HTTP 202 with the processing status and polls `GET /api/trackers/{tracker_id}/status` for the outcome. The finished card appears on the tracker page.

```python
from fastapi import APIRouter, Depends, UploadFile

from research_tracker.web.dependencies import get_job_runner, get_upload_service
from research_tracker.web.models import JobStatus

router = APIRouter()


@router.post("/api/trackers/{tracker_id}/papers", status_code=202, response_model=JobStatus)
def upload_paper(
    tracker_id: int,
    file: UploadFile,
    uploads=Depends(get_upload_service),
    jobs=Depends(get_job_runner),
) -> JobStatus:
    # The upload service checks tracker, size, format, duplicates and paper limits.
    extracted = uploads.check_and_extract(tracker_id, file)
    jobs.submit(tracker_id, extracted)
    return JobStatus(
        state="processing",
        step=None,
        original_filename=extracted.original_filename,
        error=None,
        paper_id=None,
    )
```

### Typical function

`verify_quote` checks that a quote the model gives really appears on the PDF page it cites.

```python
import re

_HYPHEN_BREAK = re.compile(r"(\w)-\s*\n\s*(\w)")
_WHITESPACE = re.compile(r"\s+")


def normalize(text: str) -> str:
    """Join words split by line-break hyphenation, then collapse whitespace."""
    text = _HYPHEN_BREAK.sub(r"\1\2", text)
    return _WHITESPACE.sub(" ", text).strip()


def verify_quote(quote: str, pages: list[str], pdf_page: int) -> bool:
    """Return True if the quote appears on the 1-based PDF page."""
    if not 1 <= pdf_page <= len(pages):
        return False
    needle = normalize(quote)
    return bool(needle) and needle in normalize(pages[pdf_page - 1])
```

### Typical test

```python
import pytest

from research_tracker.quotes import verify_quote

PAGES = [
    "Abstract\nWe surveyed 1,200 adolescents aged 13 to 17.",
    "Heavy social media use was associ-\nated with higher depressive\nsymptoms in girls.",
]


def test_quote_matches_across_hyphenated_line_break():
    assert verify_quote("associated with higher depressive symptoms", PAGES, pdf_page=2)


def test_quote_on_wrong_page_is_not_verified():
    assert not verify_quote("associated with higher depressive symptoms", PAGES, pdf_page=1)


@pytest.mark.parametrize("pdf_page", [0, 3])
def test_out_of_range_page_is_not_verified(pdf_page):
    assert not verify_quote("We surveyed", PAGES, pdf_page=pdf_page)
```

## U0 implementation environment

The supported Python version is 3.12, pinned in .python-version. The uv resolver generated uv.lock and uv sync --locked installed the resolved environment. Foundation runtime dependencies are FastAPI, Uvicorn, Jinja2, Pydantic, pydantic-settings and the OpenAI Python client. pytest, Hypothesis and httpx are development dependencies. U1 adds pypdf 7.3.1 and Chroma 1.5.9 to the locked environment.

Run uv run uvicorn research_tracker.main:app --host 127.0.0.1 --port 8000 for the current status page. Run uv run pytest for deterministic tests or uv run pytest --hypothesis-seed=5940 for the CI seed. To explicitly run local-model capability tests, use uv run pytest -m model tests/u0_foundation/test_model_smoke.py. These opt-in tests require local Ollama and weights.

Setup includes ollama pull qwen3:8b, ollama pull nomic-embed-text and ollama create research-tracker-qwen3 -f Modelfile. The application uses the custom model name so the configured 8192-token context is applied. .env.example documents settings. The initial output cap is 2048 and the timeout is 180 seconds per request. The 512-token safety reserve leaves an input ceiling of 5632 estimated tokens. U2 estimates tokens as serialized UTF-8 bytes divided by 2, which covers the densest text measured with Qwen3 (2.11 bytes per token for table-like text). Embedding inputs have a separate 2048-byte limit. U1 and U3 batch sources and bound tool history without silent truncation. U3 measures every comparison request before sending it and replaces the oldest tool results with short stubs when the history grows too large. Thinking defaults off using reasoning_effort none. The U3 live checks for comparison ran with thinking off and on; run them with uv run pytest -m model tests/u3_comparison/test_model_comparison.py.

The real adapter makes one attempt per call, disables SDK retries and proxy environment use, rejects length-limited output and sanitizes errors. U3 owns its comparison budget and U4 must not retry the complete comparison step. The in-memory test store demonstrates committed visibility, not disk crash recovery. The four live-model smoke tests passed. Full-product evaluation and fresh-laptop setup remain pending.

Primary API reference is https://docs.ollama.com/api/openai-compatibility.

## Verified Foundation model compatibility

On December 12, the user-started terminal server ran Ollama 0.40.22. The complete U0 suite passed 78 tests including actual chat, embeddings, schema output and tool exchange with Qwen3 8B Q4_K_M and nomic-embed-text F16. The custom chat model used context 8192. The loaded embedding runner reported context 2048, so U1 must size embedding chunks separately and verify long-input behavior. Short capability probes do not establish paper-processing performance or classification quality. Fresh-laptop setup and full-product evaluation remain pending. See the U0 verification summary for measured timings and the earlier failed connection attempt.

## U1 PDF and retrieval

PDF checks and extraction run without model calls or saved writes. The default minimum text threshold is 100 non-whitespace characters across the PDF. Each source-preserving chunk belongs to one page, has exact character offsets and contains at most 1200 UTF-8 bytes. Adjacent chunks overlap by up to 40 source characters. Embeddings run in batches of eight. Longer cards and queries use normalized mean vectors over bounded spans instead of dropping trailing text.

The local Chroma index uses cosine distance, precomputed vectors and metadata-filtered paper allowlists. Its registered embedding function refuses automatic document and query embedding. Telemetry is disabled. Exact lookups use paper ID plus chunk ID. Staged index writes are not a committed tracker. U5 owns SQLite visibility and interrupted-write recovery.

U1 library tests cover PDF rejection, source mapping, embeddings and retrieval. Its upload interface remains part of U5. The full U0/U1 suite passed 133 tests with local Ollama 0.40.22, including all seven live-model checks. See the U1 verification summary for results and remaining product-level limits.

## U2 paper cards

Cards are written by a fixed pipeline: a metadata call on the first page, one notes call per budget-sized batch of chunks, and one synthesis call. Notes are capped per batch so the synthesis call always fits. Each notes prompt starts with a check code derived from the batch's chunk IDs. A missing or wrong code, or a reply that stops at its length limit, splits the batch and redoes both halves. A card has 0 to 5 findings, each citing real chunks of the paper, or a reason when it has none. Methods and limitations are required and read "Not stated in the paper" when absent. Invalid output raises StepFailed, which U4 retries.

Quotes are checked in code against their cited page only, after NFKC normalization, straight quotes and dashes, joining line-break hyphens, collapsing whitespace, case-folding and removing hyphens between letters. Minus signs and number ranges must still match. A quote under 8 words is too short. One replacement request is made per failed quote. Paper text and the question are placed in marked source blocks, and thinking mode is set only through reasoning_effort.

The U2 live checks passed with local Ollama 0.40.22: schema output with thinking off and on, the context size and the ÷ 2 estimate. See the U2 verification summary for results.
