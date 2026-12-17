# Requirements: Research Tracker (MVP)

**Status**: Approved during Inception. **Updated 2026-12-17** after Construction and Build and Test, so that it describes what was built; see Section 11 for the list of changes.
**MVP deadline**: 2026-12-16
**Sources**: `VisionDocument.md` (V), `TechnicalDocument.md` (T), `README.md` (R), `requirement-verification-questions.md` (Q1–Q20), `requirement-clarification-questions.md` (CQ1–CQ8)

Each requirement names its source in brackets so it can be traced back to a document or answer.

## 1. Intent Analysis

| Item | Assessment |
|---|---|
| User request | "Using AI-DLC, I want to start a new project. Please read the vision document and the technical environment document, then begin the AI-DLC workflow." |
| Request type | New Project (greenfield) |
| Request clarity | Clear. The vision's open questions are now resolved through two rounds of answers |
| Scope estimate | System-wide: PDF ingestion, LLM agent, retrieval, persistence, web interface, evaluation |
| Complexity estimate | Complex: multi-step LLM agent with tool calls, three local data stores that must stay consistent, background processing |
| Requirements depth | Comprehensive (traceability to sources) |

## 2. Product Summary

Research Tracker is a locally run web app for one student working on one research question. Each uploaded paper becomes a cited paper card. An LLM agent (Qwen3 8B through Ollama) then compares the paper with the papers already saved and labels it as a new angle, an addition to an existing section, redundant with an earlier paper, or not relevant. Every label has a reason and evidence. Code, not the model, checks every quote against its cited PDF page. The tracker persists across sessions and is exported to a readable `tracker.md` from committed data. All assessments describe only the uploaded collection, never the research field as a whole. [V §1]

## 3. Key Decisions

| Topic | Decision | Source |
|---|---|---|
| Interface | Local web page (FastAPI + Jinja2) | T §1 |
| Trackers | One tracker per installation; `tracker_id` kept in data model and endpoints for later expansion | Q8 |
| Sections per paper | One primary section; optional secondary "related sections" (display-only links), assigned at upload only | Q1, CQ1 |
| Redundant vs adds | Redundant only when there is no new population, method, condition or independent dataset | Q2 |
| Agent design | Fixed pipeline for cards; capped tool-calling loop (6–8 model calls; 6 by default) for comparison and classification | Q3, U3 design |
| Cap reached | One final tool-free call for a label; invalid output follows failure rules | CQ4 |
| Section edits | Names fixed once created; section summaries and overview rewritten after New angle and Adds to labels only | Q4, U4 design Q2 and Q3 |
| Failed quotes | One retry, then shown with a "Not verified" warning; a card with no verified quote is still saved, with a card-level note | Q5, CQ2 |
| Paper display name | Extracted title, falling back to the original upload filename | CQ3 |
| Citations | Inline expandable tags on the web page; numbered footnotes in `tracker.md` | Q6 |
| Evidence view | Cited passage plus a link that opens the stored PDF at the cited page | Q7 |
| Removing papers | Not in MVP | Q9 |
| `tracker.md` | Regenerated after commit with recovery on the next start-up or successful upload if generation fails. Export downloads the current file | Q10 |
| Processing | Background with step-by-step progress; new uploads blocked while one is processing | Q11, CQ5 |
| Failures | Retry a failing step twice; if it still fails, save nothing | Q13 |
| Speed | No fixed target; time every step and report | Q12, CQ7 |
| Model settings | Model name, context length and thinking mode in `.env`; smaller chunks and batches by default; thinking off, chosen after testing | Q14, Q16, [Build and Test decision 2026-12-17] |
| Context size | Applied through a Modelfile in the repository | CQ8 |
| Embeddings | `nomic-embed-text` through Ollama, stored in Chroma | Q15 |
| Evaluation | Script in MVP, using its own `eval-data/` folder | Q17, CQ6 |
| Extensions | Security: off. Property-based testing: partial. Resiliency: off | Q18–Q20 |

## 4. Users and Context

- **Primary users**: undergraduate and graduate students writing literature reviews or research papers; early-stage researchers and research assistants exploring a new topic. [V §4]
- **Usage context**: one user, one research question, one laptop, no accounts, no network access beyond the laptop. [V §4, T §2]
- **Core journey**: create a tracker from a question → upload papers one at a time → read cards, labels and reasons → inspect evidence → see counts and year range → close the app and continue another day. [V §5]

## 5. Functional Requirements

### FR-1 Tracker setup

- **FR-1.1** When no tracker exists, the app shows a "create tracker" page asking for a research question. [Q8]
- **FR-1.2** Creating a tracker saves the question with an empty overview and no sections. [V §2]
- **FR-1.3** When a tracker exists, the app opens straight to it. Only one tracker is supported. [Q8]
- **FR-1.4** The data model and API paths include a tracker ID so that several trackers can be added later without a redesign. [Q8]
- **FR-1.5** The question is cleaned before it is saved: control characters become spaces and surrounding whitespace is trimmed. An empty question is rejected with "Enter a research question." and one over 500 characters with "Keep the question under 500 characters." [U5 design Q10, Q18]

### FR-2 Upload and validation

- **FR-2.1** The user uploads one PDF at a time. [V §2]
- **FR-2.2** The app rejects, with a clear error message and nothing saved:
  - files that do not start with `%PDF-` [T §5]
  - files over 25 MiB [T §6, U1 design]
  - encrypted PDFs [T §5]
  - PDFs over 20 pages [V §2, T §5]
  - PDFs with too little extractable text (for example scanned or image-only PDFs): fewer than 100 non-whitespace characters across all pages [V §2, U1 design]
  - uploads when the tracker already holds 10 papers [V §2]

  All of these checks, including text extraction with `pypdf`, run during the upload request, before any background work starts. A rejected upload gets its error immediately on the upload form, as in the endpoint example in T §6. [T §6, text-check timing decision]
- **FR-2.3** Identical PDFs are detected by SHA-256 hash before any model call and rejected with a "This PDF is already in the tracker" message. Detecting different files or versions of the same paper is out of scope. [V §2]
- **FR-2.4** Stored PDFs are named by their SHA-256 hash, never by the user's filename. The original filename is saved in the database for display only. [T §5, CQ3]
- **FR-2.5** While a paper is processing, the server rejects any new upload with a message such as "Wait until the current paper finishes." The page also disables uploading, but the server check is the one that counts. [CQ5]
- **FR-2.6** The upload filename is cleaned before it is saved or shown: only its last path part is kept, control characters become spaces, it is trimmed and cut to 200 characters, and an empty result becomes `upload.pdf`. It is never used as a path. [U5 design Q10]
- **FR-2.7** After the checks in FR-2.2 and FR-2.3 pass, the app checks once (3-second limit) that Ollama answers and that both configured models are installed. If not, the upload is refused with a message naming the missing piece and how to fix it, for example "Cannot reach Ollama at http://localhost:11434. Start Ollama and try again." or "The model research-tracker-qwen3 is not installed. Run: ollama create research-tracker-qwen3 -f Modelfile". Nothing is saved. [U5 design Q8, US-01]
- **FR-2.8** Uploads must be sent by the tracker page's script (it adds a request header the server requires), so uploading and progress need JavaScript. Reading the tracker, citations, PDF links, export and dismissing notices work without it. [U5 design Q18]

### FR-3 Text extraction and chunking

- **FR-3.1** Text is extracted with `pypdf`, page by page, keeping 1-based PDF page numbers. [T §1, V §2]
- **FR-3.2** Extracted text is split into chunks. Each chunk belongs to exactly one PDF page and records its 1-based page number and text offsets. Long pages may produce multiple chunks. Chunk IDs are unique within a paper and retrieval uses paper ID plus chunk ID. [V §2]
- **FR-3.3** Default chunk and batch sizes are kept small so model calls stay short and memory use stays low. [Q14] Settled in design: chunks of at most 1200 UTF-8 bytes within one page, with up to 40 characters of overlap; embedding requests of up to 8 spans, each input at most 2048 bytes; card note batches sized to fit the context at an estimate of 2 bytes per token, each carrying a check code, and split in half and redone if the reply shows the request was cut short. [U1 design, U2 live-check decision]
- **FR-3.4** Each chunk is embedded with `nomic-embed-text` through Ollama and stored in Chroma with its paper and page references. [Q15, T §2]

### FR-4 Paper cards

- **FR-4.1** A fixed pipeline (no model-chosen tool calls) turns the chunks into a paper card. The model never receives the whole paper collection in one prompt. [Q3, V §2] The pipeline is one call for title, authors and year (reading at most the first 6000 bytes of page 1), one notes call per batch of passages, and one call that combines the notes. [U2 design]
- **FR-4.2** A card contains:
  - title, authors and year, each displayed as "unavailable" when missing or uncertain. Internally missing metadata uses typed null values rather than mixing display strings with numeric years
  - 0 to 5 findings relevant to the research question, each with references to supporting source passages. A card with no findings carries a short reason instead [U2 design Q3]
  - methods
  - limitations. Methods and limitations are written as "Not stated in the paper" when the paper does not state them [U2 design CQ3]
  - 1–2 supporting quotes, each with a PDF page number [V §2]
- **FR-4.3** A paper's display name is its title, or the original upload filename when the title is "unavailable." [CQ3]
- **FR-4.4** Once saved, a card and its citations are never changed by later uploads. [V §2]

### FR-5 Quote verification

- **FR-5.1** Code checks that each quote appears on its cited PDF page, after joining words split by line-break hyphenation and collapsing whitespace. [V §2, T §6]
- **FR-5.2** If a quote fails, the model is asked once for a replacement quote, which is checked the same way. [Q5]
- **FR-5.3** A quote that still fails is kept on the card with a clear warning: "Not verified: not found on PDF page N of [display name]." It is never shown as verified. [Q5]
- **FR-5.4** If no quote on a card is verified, the card is still saved, with a visible card-level note: "No quotes could be verified." This is a warning, not a processing failure. [CQ2]
- **FR-5.5** Verification confirms only where a quote is located, not whether it is interpreted correctly. The interface does not claim otherwise. [V §2]
- **FR-5.6** Citations use 1-based PDF page numbers labeled "PDF page" (or "PDF p." in short tags). These may differ from page numbers printed in the paper. [V §2]
- **FR-5.7** A quote must be long enough to identify one passage: at least 8 words after normalization (default, confirmed in design). A shorter quote counts as failing verification. It goes through the same retry as FR-5.2, and if it still fails it shows the warning "Not verified: quote too short to locate reliably." This stops short, common phrases such as "the results" from being marked verified just because they appear on almost every page. [SC-2 review]

### FR-6 Comparison agent

- **FR-6.0** If the tracker has no sections yet (including when it holds only not-relevant papers), the comparison loop is skipped. One model call, with tools turned off, labels the paper either **New angle** (which starts the first section, with a broad section name per FR-8.2) or **Not relevant or relevance unclear**. It uses the same written relevance criteria as the comparison loop, so a paper's label does not depend on upload order. The reason cites passages from the new paper only. Invalid output is handled as a failed step (FR-11): the call is tried at most 3 times with the same input. [U3 design]
- **FR-6.1** After the card is written, a tool-calling loop compares the new paper with the saved collection. The loop is seeded with the most similar existing cards. Only papers that have a primary section are comparison targets. Not-relevant papers are never used as seeds. Up to 3 seeds are used (setting `seed_count`), dropping the least similar if the first request would not fit. [Q3, stories review, U3 design]
- **FR-6.2** Tools available to the model are read-only lookups of data already in the app: search passages, read a saved card, list sections. All three return only papers that have a primary section (and their passages), so the model never sees not-relevant papers. A label or citation that references a not-relevant paper is invalid output (FR-11). The model cannot touch files, run commands or use the internet. [T §5, Q3, stories review]
- **FR-6.3** The loop stops after a fixed cap on model calls (between 6 and 8; 6 by default [U3 design]). At most 3 tool calls are run per turn. Every model call in the loop counts once toward the cap, whether it returns one tool call, several, none, or invalid output. An invalid turn (for example a malformed tool call or an unknown tool) is re-asked with a short correction, up to 2 times, and each re-ask counts toward the cap. If the turn is still invalid after its re-asks, the loop ends and the final tool-free call (FR-6.4) follows. A label in the loop is accepted only after at least one tool lookup has run; an earlier label is an invalid turn and is re-asked. [Q3, application design follow-up 1, U3 live-check decision]
- **FR-6.4** If the loop ends without a valid classification (the cap is reached, or a turn stays invalid after its re-asks), the app makes one more model call with tools turned off, asking for the classification from the evidence gathered so far. If that call's output is invalid, or the call fails, only this final call is retried, up to 2 more times, with the same evidence. The loop is not run again. If it still fails, the comparison step fails and nothing is saved (FR-11.2). The worst case for the comparison step is therefore the cap plus 3 model calls. [CQ4, application design follow-up 1]
- **FR-6.5** Passages cited in a classification must come from tool results or the seeded cards. Citations to passages the model did not retrieve are rejected as invalid output. [Q3]
- **FR-6.6** Existing cards are compared in small batches, not all at once. [V §2] In practice the model sees the seeds and whatever its tools return. When the request grows past the budget, the oldest tool results are replaced with short stubs, and their passages stay citable. [U3 design]
- **FR-6.7** Agreement or contradiction is assessed only when claims are comparable in methods, populations and conditions. Otherwise the relationship is "unclear." [V §2, V §7]

### FR-7 Classification

- **FR-7.1** Each paper gets exactly one primary label:
  - **New angle**: starts a new section for a subtopic, method or viewpoint not covered by existing sections.
  - **Adds to [section]**: adds evidence to an existing section, with a relationship of agrees, contradicts, extends or unclear. Independent evidence for an existing finding counts as an addition.
  - **Redundant with [paper]**: repeats an existing paper's relevant findings with no new population, method, condition or independent dataset. The paper is placed in the referenced paper's section and kept.
  - **Not relevant or relevance unclear**: no established connection to the research question. [V §2, Q2]
- **FR-7.2** Each relevant paper has one primary section. It may also list up to 2 secondary "related sections," which are display-only links to sections that exist at upload time. [Q1, CQ1, U3 design Q12]
- **FR-7.3** Secondary sections are assigned only at upload. Earlier papers never gain links to sections created later. [CQ1]
- **FR-7.4** Every label has a one-sentence reason (cut at a word boundary after 300 characters) and 1 to 6 references to the passages it relied on [U3 design]. A cross-paper label (adds to, redundant) cites evidence from both papers. Single-paper labels (new angle, not relevant) cite only the new paper, since there is no second paper to cite. [V §2]
- **FR-7.5** Labels describe overlap within the uploaded collection, not a paper's overall value or the state of the field. [V §2]
- **FR-7.6** Labels and sections cannot be edited by the user in the MVP. [V §3]

### FR-8 Tracker updates

- **FR-8.1** After a paper is classified, the app adds its card, creates or updates its section, and rewrites the short overview. [V §2] Only **New angle** and **Adds to** rewrite text: the section's summary, then the overview (two model calls). **Redundant** and **Not relevant** papers make no model call, and the summaries and overview stay as they were; only the code-computed counts change. [U4 design Q2 and Q3, confirmed by Amber Wang 2026-12-17]
- **FR-8.2** Section names are fixed once created. The prompt asks for broad section names so sections do not end up too narrow. A new name is 1 to 8 words, at most 60 characters, and different from every existing name. [Q4, U3 design Q11]
- **FR-8.3** Section summaries and the overview may be rewritten, so they can reflect agreeing and contradicting findings. [Q4] A summary is at most 600 characters and the overview at most 900, as plain text with no lists, headings or JSON. They never state counts or years, which code computes. [U4 design Q7]
- **FR-8.4** Not-relevant papers are listed in a separate "Not relevant or relevance unclear" group with their reason. [V §2]
- **FR-8.5** Papers cannot be removed in the MVP. [Q9]

### FR-9 Coverage counts

- **FR-9.1** Paper count per section, using primary sections only. [V §2, Q1]
- **FR-9.2** Redundant papers count toward their assigned section. The number of redundant papers is also shown separately. [V §2]
- **FR-9.3** Not-relevant papers are left out of section counts but included in the total paper count. [V §2]
- **FR-9.4** Earliest and latest known publication years across the saved collection. Papers whose year is unavailable are counted and shown separately. [V §2]
- **FR-9.5** Counts are computed by code from saved data, never by the model. [R §2]

### FR-10 Background processing and progress

- **FR-10.1** The upload request returns immediately after validation, and processing continues in the background. [Q11]
- **FR-10.2** The page shows the current step: indexing text (chunking and embedding), writing card, comparing, updating tracker. It shows the result or the error when processing ends. [Q11] It also shows finer progress such as "card batch 3 of 9" and the elapsed time, and on success it moves to the new card. [U4 design §12, U5 design]
- **FR-10.3** Only one paper is processed at a time (see FR-2.5). [CQ5]

### FR-11 Failure handling

- **FR-11.1** A failing background step (badly formatted model output, a model or embedding error, or an Ollama timeout) is retried up to 2 more times. The comparison step is the exception. Inside its loop, a failed turn (invalid output, a model error or a timeout) is re-asked under FR-6.3, and only its final tool-free call is retried, under FR-6.4. The whole comparison step is never rerun. Text extraction problems are not retried. Extraction happens during the upload request, and its problems are immediate rejections under FR-2.2, because the same file always gives the same text. [Q13, text-check timing decision]
- **FR-11.2** If a processing step still fails or the save fails before the SQLite transaction commits, the paper is not added. Partial PDF and Chroma writes are removed and existing tracker content and Markdown stay intact. The page reports the failure and allows another upload. The SQLite commit establishes that the paper is saved. [Q13, application design Q4]
- **FR-11.3** After a failure before commit, the user can upload the same PDF again because its hash was not committed. [CQ2, Q13]
- **FR-11.4** On start-up, partial paper data without a committed SQLite row is removed. Any committed paper remains saved. [Q13, CQ5, application design Q4]
- **FR-11.5** Quote verification failures are warnings, not processing failures (see FR-5.4). [CQ2]
- **FR-11.6** When the start-up cleanup in FR-11.4 removes an interrupted paper, the tracker page shows a notice: "[original filename] was still processing when the app closed, so it was not saved. Upload it again to retry." The notice stays until the user dismisses it. The original filename is used because the title may not have been extracted yet. The temporary "processing" record that holds the filename is deleted once the notice is dismissed, so nothing about the paper remains. [Story plan clarification Q2] This also applies to a paper stopped because the app was closing. [U5 design F1]
- **FR-11.7** A processing failure is shown as a fixed sentence for the failed step that tells the user to upload the paper again, for example "The paper could not be turned into a card. Upload it again to retry." No model output, paper text or stack trace is shown; the cause goes to the terminal log. [U4 design §4, U5 design §8]

### FR-12 Inspection view and citations

- **FR-12.1** The tracker page shows the overview, sections with their summaries and counts, each paper's card, its label and reason, secondary related sections, and the not-relevant group. [V §2, V §5]
- **FR-12.2** Citations on the page are short inline tags. Each shows the first author's surname and year when both are available, or the display name otherwise, plus "PDF p. N," for example "(Smith 2021, PDF p. 4)." Clicking a tag expands the cited passage. [Q6, CQ3]
- **FR-12.3** For each label and quote, the user can see the cited passage text, its PDF page, and a link that opens the stored PDF at that page in the browser's PDF viewer. [Q7]
- **FR-12.4** PDFs are served through a route that looks them up by paper ID, never by a file path supplied in the request. [Q7, T §5]
- **FR-12.5** Unverified quotes and the "No quotes could be verified" note are visibly different from verified quotes. [Q5, CQ2]

### FR-13 Markdown export

- **FR-13.1** `tracker.md` is regenerated from saved data after commit without a model call. If regeneration fails, the committed paper stays saved. The next start-up or successful upload regenerates the Markdown from saved data. [Q10, approved application design services] It is also regenerated at every start-up and on every export request. [U5 design Q17]
- **FR-13.2** It contains the question, the overview, the sections with summaries and counts, the cards, labels and reasons, the not-relevant group, the coverage counts, and the year range. [V §2]
- **FR-13.3** Citations in `tracker.md` are numbered footnotes ([1], [2], …). Each footnote gives the paper's display name, the PDF page and the quoted passage, and marks unverified quotes. [Q6]
- **FR-13.4** An "Export" action downloads the current `tracker.md`. [Q10] If regenerating it fails, the last saved file is downloaded; if there is none, the page says "The summary could not be exported. Try again." [U5 design §8]

### FR-14 Persistence

- **FR-14.1** Cards, sections, labels, reasons, citations, passages, embeddings and PDFs persist on local disk across restarts. Users never upload earlier papers again. [V §2]
- **FR-14.2** Structured data is stored in SQLite, passages and embeddings in Chroma, and PDFs and `tracker.md` in the data folder. [T §2]
- **FR-14.3** Saving and reopening the tracker, then adding a paper, never loses or alters earlier cards or sections (apart from the rewrites allowed by FR-8.3). [V §6]
- **FR-14.4** The database records its format version. A data folder in any other format stops start-up with "Data folder uses an older format; delete data/ to start over." There are no migrations in the MVP. [U5 design Q7]

### FR-15 Configuration and setup

- **FR-15.1** These settings are read from `.env`:
  - the Ollama model name
  - the context length (used by the app to size chunks and batches)
  - thinking mode on or off
  - the data folder (default `data/`) [Q14, Q16, CQ6]

  Settings use the `RESEARCH_TRACKER_` prefix (for example `RESEARCH_TRACKER_DATA_DIR`). `.env` also holds the request timeout (default 180 seconds; raise it, for example to 900, on CPU-only machines) and the tuning values, each kept within fixed bounds. Thinking mode is **off** by default, and off is the setting the team chose after testing: it was fast enough and accurate enough. [U0 design, [Build and Test decision 2026-12-17]]
- **FR-15.2** The repository includes an Ollama Modelfile that builds the default model from `qwen3:8b` with the required context size. Setup instructions add the matching `ollama create` command. [CQ8]
- **FR-15.3** Switching to a smaller fallback model (for example `qwen3:4b`) requires only changing `.env` and creating that model with a Modelfile. No code changes are needed. [Q14, CQ8]
- **FR-15.4** Setup is: clone the repository, `ollama pull qwen3:8b`, `ollama pull nomic-embed-text`, `ollama create` from the Modelfile, `uv sync --locked`, `cp .env.example .env`, then `uv run uvicorn research_tracker.main:app --host 127.0.0.1 --port 8000`. [T §2, Q15, CQ8, U5 design §11]

### FR-16 Step timing

- **FR-16.1** The app logs how long each step takes (text extraction during the upload request, then indexing, writing card, comparing, updating tracker in the background) on every upload. [CQ7]
- **FR-16.2** Timing logs stay on the local disk, in `timing.jsonl` in the data folder. A timing write that fails never fails the paper. [T §2, U4 design]

### FR-17 Evaluation script

- **FR-17.1** A command-line script (for example `uv run python -m research_tracker.evaluate`) runs the labeled test papers through the same processing pipeline as the web app. [Q17] The commands are `evaluate run [--labels PATH] [--papers DIR] [--thinking on|off] [--report PATH] [--base-url URL]` and `evaluate score-checklist [PATH]`. The papers are not committed: they go in the git-ignored `eval-papers/` folder or the `--papers` folder. [U4 design Q18 to Q22]
- **FR-17.2** The script uses its own `eval-data/` folder, cleared at the start of each run, and never touches the user's `data/` folder. `eval-data/` is listed in `.gitignore`. [CQ6] Before clearing, the previous report, quote checklist and timing log are archived in the new folder as `*.previous*` files, so a hand-ticked checklist or an earlier report is not lost. [U4 review item 1]
- **FR-17.3** The script reports:
  - primary-label agreement with the team's manual labels
  - the stored-data quote check (FR-17.7)
  - whether section counts and the year range match the saved collection
  - a per-step timing summary from the logs [Q17, V §6, CQ7]

  Only the primary kind is scored. Relationship and redundant-target differences are listed but not scored; a different section on an Adds to label is not listed (accepted limitation). A failed or rejected paper counts as a non-match, and one failed paper does not stop the run. [U4 design Q19 and Q20, U4 review items 2 and 3]
- **FR-17.4** Results can be opened in the web app by setting the data folder in `.env` to `eval-data/`. [CQ6]
- **FR-17.5** The format of the team's manual label file is decided in design. Settled: a JSON file (default `tests/fixtures/eval/labels.json`) with the question and, per paper in upload order, its filename, kind, and the relationship or earlier paper where the kind uses one. [U4 design Q18]
- **FR-17.6** The script writes a quote checklist to `eval-data/`, listing every quote marked verified. Each entry has the paper's display name, the quote, its PDF page, and a link that opens the stored PDF at that page. A team member opens each link, confirms by eye whether the quote is on that page, and marks it found or not found. The script then reads the completed checklist and reports SC-2 from those marks. The person, not the app's own code, is what makes SC-2 an independent check. [SC-2 review]
- **FR-17.7** The script re-reads each quote, its PDF page and its verified flag from the saved database and from `tracker.md`, not from the pipeline's in-memory results, and checks them against the stored page text. It reports any quote whose shown flag, page or text differs from what is stored, or that fails the check. This catches wiring bugs, such as a replacement quote shown without being rechecked or the wrong page being displayed. [SC-2 review]
- **FR-17.8** `--thinking on|off` overrides the `.env` thinking setting for one run, and the report states the setting used. [U4 design Q21]

## 6. Non-Functional Requirements

### NFR-1 Security and privacy

The Security Baseline extension is off. The security rules from the technical document still apply as requirements. [Q18, T §5]

- **NFR-1.1** Uvicorn binds to `127.0.0.1` only. Ollama keeps its localhost default. Chroma telemetry is off (`anonymized_telemetry=False`).
- **NFR-1.2** No request leaves the laptop. The only model and embedding calls go to local Ollama.
- **NFR-1.3** Paper text is always given to the model as material to read, never as instructions. Tools are read-only lookups of uploaded content.
- **NFR-1.4** Jinja2 autoescaping stays on. Paper text and model output are never rendered as HTML. `tracker.md` is only sent as a file download, never shown as a web page. [U4 review item 10]
- **NFR-1.5** All SQL uses `?` placeholders.
- **NFR-1.6** `.env`, `data/` and `eval-data/` are in `.gitignore`.
- **NFR-1.7** Upload checks follow FR-2.2 and FR-2.4.
- **NFR-1.8** Requests whose `Host` is not `127.0.0.1` or `localhost` are refused. Uploads need the page's request header, and other form posts must come from the same origin. The app runs with debug off, and no error response contains a stack trace or paper text. [U5 design §8]

### NFR-2 Performance

- **NFR-2.1** There is no fixed time target per paper for the MVP. Step times are measured (FR-16) on each teammate's laptop and reported. A target may be set later. [Q12] Outcome: every teammate's laptop is CPU-only and too slow for live model work, so the real-paper run used a borrowed GPU machine, and the demo shows a tracker processed beforehand. The measured times are in the Build and Test summary. [Build and Test decision 2026-12-17]
- **NFR-2.2** Model calls are kept small through chunking and batched comparison, so they fit within the configured context length. [Q14, V §7]

### NFR-3 Reliability and data integrity

- **NFR-3.1** Processing a paper is all-or-nothing across SQLite, Chroma and the PDF folder (FR-11.2, FR-11.4).
- **NFR-3.2** Earlier cards and citations are never modified after they are saved (FR-4.4).
- **NFR-3.3** Structured data is not stored with pickle or shelve. [T §4]
- **NFR-3.4** `tracker.md` is replaced in one step and is never left half-written. Writes take turns, and a write that finds the file busy (as Windows reports during a download) is retried briefly. [U5 design R5.2, Windows CI fix 2026-12-17]

### NFR-4 Testability

- **NFR-4.1** Tests use pytest and run with `uv run pytest`. They must pass before a pull request is merged. [T §3]
- **NFR-4.2** Unit tests use a fake model with pre-written answers, so results are fast and repeatable. Endpoint tests use FastAPI's `TestClient`. [T §3]
- **NFR-4.3** Model tests use the real Qwen3 and run only when asked for (for example with a pytest marker). [T §3]
- **NFR-4.4** Property-based tests (Partial mode: rules PBT-02, PBT-03, PBT-07, PBT-08 and PBT-09 are blocking) cover the pure functions: quote normalization and verification, chunking with page references, coverage counts, and any serialization round-trips. Property tests use Hypothesis as a dev dependency. [Q19]
- **NFR-4.5** Model behavior is checked through the fake-model unit tests and the evaluation script, not property tests. [Q19]
- **NFR-4.6** Quote verification has hand-written unit tests for hard cases, separate from the property tests and from the evaluation script. These include:
  - quotes below the minimum length
  - common short phrases
  - words with real hyphens (for example "self-report") next to words split by a line-break hyphen
  - quotes that run across a page break
  - the right quote on the wrong page
  - an empty quote, and page numbers out of range
  - a replacement quote, which is checked again after FR-5.2 [SC-2 review]

### NFR-5 Maintainability

- **NFR-5.1** No LangChain, LlamaIndex, hosted LLM SDKs, PyPDF2, PyMuPDF, OCR libraries, or pickle/shelve for tracker data. [T §4]
- **NFR-5.2** Prompts and the tool-call loop are plain Python functions the team writes, so they can be read and debugged. [T §4]
- **NFR-5.3** Python 3.12. Dependencies are declared in `pyproject.toml` and locked in `uv.lock`, both committed. [T §1]

### NFR-6 Usability

- **NFR-6.1** Error messages say what went wrong and what to do, for example "This PDF has too little extractable text; scanned PDFs are not supported."
- **NFR-6.2** Progress (FR-10.2) is visible during processing, which may take minutes.
- **NFR-6.3** The interface says that assessments cover only the uploaded papers. [V §1]

## 7. Out of Scope for the MVP

Imbalance notes and reading suggestions; manual editing of sections and labels; removing papers; scanned or image-only PDFs; non-English and non-PDF files; academic database search and paper recommendations; reference-manager integrations; accounts, cloud sync and shared trackers; multiple trackers in the interface; an upload queue; an in-app thinking-mode toggle; and generating a full literature review. [V §3, Q8, Q9, CQ5, Q16]

## 8. Success Criteria

These are measured on a manually labeled test set of up to 10 papers on one question, including redundant and contradicting pairs. [V §6] An exact copy of a saved PDF is rejected at upload (FR-2.3), so a redundant pair must be two different files, for example a near-duplicate paper. [Build and Test decision 2026-12-17]

| # | Criterion | Checked by |
|---|---|---|
| SC-1 | End-to-end demo: create a tracker, add papers, inspect evidence, reopen it, add another paper | Manual demo |
| SC-2 | 100% of quotes shown as verified are confirmed by a team member to appear on their cited PDF page | Manual checklist generated by the evaluation script (FR-17.6). Supported by the stored-data check (FR-17.7) and quote unit tests (NFR-4.6) |
| SC-3 | At least 80% of primary labels match the team's manual labels. Measured with thinking off, the team's chosen setting; the planned thinking off/on comparison was not run [Build and Test decision 2026-12-17] | Evaluation script |
| SC-4 | No earlier cards or sections lost after saving, reopening and adding a paper | Unit tests and the demo |
| SC-5 | Section counts and year range match the saved collection exactly | Unit tests and evaluation script |

## 9. Assumptions and Items for Later Stages

- **A-1** The language is not detected automatically. Users are told the app supports English papers only. [V §2]
- **A-2** The exact comparison model call cap (6–8), chunk size, batch size, the "too little text" threshold, the minimum quote length (default 8 words) and the context size in the Modelfile are set during design and tuned with the evaluation script. **Settled:** cap 6, chunk 1200 bytes, embedding batch 8, text threshold 100 characters, minimum quote 8 words, context 8192 tokens (2048 output, 512 margin). They were not tuned further: one evaluation run, on a borrowed GPU machine, met SC-3 with these values. [U0 to U3 designs, Build and Test]
- **A-3** Thinking mode is applied through whichever mechanism Ollama's OpenAI-compatible API supports for Qwen3 (an API option or Qwen3's `/think` and `/no_think` prompt switch). This is confirmed during design. [Q16] **Settled:** the API option `reasoning_effort`, `none` when off and `medium` when on, so paper text cannot switch it. [U0 and U2 designs]
- **A-4** The context length in `.env` must match the context size built into the Modelfile. The setup instructions say so, and a fallback model needs its own Modelfile. [CQ8]
- **A-5** Opening a PDF at a cited page relies on the browser's built-in PDF viewer. Some browsers (notably Safari) may not jump to the page. The cited passage is always shown next to the link, so evidence stays readable. [Q7]
- **A-6** The publication-year range covers all saved papers, including not-relevant ones, following the vision's wording "across the saved collection." [V §2]

## 10. Extension Configuration

| Extension | Status | Effect |
|---|---|---|
| Security Baseline | Off | The technical document's security rules (NFR-1) still apply |
| Property-Based Testing | Partial | PBT-02, PBT-03, PBT-07, PBT-08 and PBT-09 are blocking; other PBT rules are advisory |
| Resiliency Baseline | Off | Failure handling is covered by FR-11 and NFR-3 |

## 11. Changes after Design (2026-12-17)

Edits made in place above, carried up from the unit designs and Build and Test. Each edited item names its source in brackets. The full list, with the design file each change came from, is `construction/design-backpropagation-inventory.md`.

| Change | Items |
|---|---|
| Redundant and Not relevant papers no longer rewrite summaries or the overview | FR-8.1, Key Decisions |
| Values that were left to design are now set | FR-2.2, FR-3.3, FR-4.1, FR-6.0, FR-6.1, FR-6.3, FR-6.6, FR-7.2, FR-7.4, FR-8.2, FR-8.3, FR-16.2, FR-17.5, A-2, A-3 |
| New rules from the U5 interface and persistence design | FR-1.5, FR-2.6, FR-2.7, FR-2.8, FR-11.7, FR-14.4, NFR-1.8 |
| `tracker.md` regeneration, export fallback and safe replacement | FR-13.1, FR-13.4, NFR-1.4, NFR-3.4 |
| Progress detail, the stop-at-shutdown notice | FR-10.2, FR-11.6 |
| Evaluation command, archiving, scoring and thinking override | FR-17.1, FR-17.2, FR-17.3, FR-17.8 |
| Setup and settings | FR-15.1, FR-15.4 |
| Decisions made after Build and Test: thinking off, the GPU machine and a pre-processed demo, no thinking off/on comparison, redundant pairs need two different files | Key Decisions, FR-15.1, NFR-2.1, Section 8, SC-3 |

The MVP scope (Section 7) is unchanged.
