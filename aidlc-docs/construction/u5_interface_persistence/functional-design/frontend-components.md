# U5 frontend components

Server-rendered Jinja2 pages with autoescape on, HTML `<details>` for anything that expands, and one script (`web/static/poll.js`) for uploading and progress. There is no front-end framework or build step.

## 1. Templates

```text
web/templates/
    base.html               page shell: title, stylesheet, <main>
    create_tracker.html     shown when no tracker exists
    tracker.html            the tracker page (sections 2 to 6)
    _card.html              one paper card (included per paper)
    _citation.html          one citation tag with its passage
    error.html              short error page with a link back to /
web/static/
    poll.js                 upload by fetch, status polling
    style.css               layout and quote-status styles
```

## 2. Create-tracker page (`create_tracker.html`, US-03)

| Element | Behavior |
|---|---|
| Heading and one sentence explaining what a tracker is | Static |
| Form, `POST /trackers` | One text field `question` (required, `maxlength=500`) and a "Create tracker" button |
| Errors | The route answers 400 or 409 with `error.html`; the link back returns to this form |

Validation is repeated on the server (business-rules.md §3), whatever the browser allows.

## 3. Tracker page (`tracker.html`, Q11 A)

Top to bottom:

1. **Header**: the research question; "N of 10 papers"; an "Export tracker.md" link (`GET /trackers/{id}/export`); the scope note "These assessments cover only the uploaded papers, not the research field." (NFR-6.3, U4's `SCOPE_NOTE`).
2. **Notices**: one box per interrupted paper with the FR-11.6 sentence and a "Dismiss" button (`POST /notices/{id}/dismiss`).
3. **Upload and progress area** (section 6).
4. **Overview**: the tracker overview, or "No overview yet."
5. **Coverage**: total papers, redundant papers, publication years (or "not known"), papers with unknown year, and papers per section. All numbers come from `TrackerView.coverage`.
6. **Sections**: one block per section, anchor `section-{id}`: name, "(N papers)", summary (or "No summary yet."), then its papers' cards in paper-ID order.
7. **"Not relevant or relevance unclear"**: the full card of each not-relevant paper (Q14 A), or "None."
8. **Footer note**: "PDF p. N means page N of the PDF file, which may differ from the page number printed in the paper." (FR-5.6)

An empty tracker (no papers) shows sections 1 to 3 and a single line "Upload a PDF to start." in place of sections 4 to 7.

## 4. Paper card (`_card.html`, Q12 A)

Each card is a `<details id="paper-{id}">`. It is closed by default, except the card with the highest paper ID (the newest), which is open.

**`<summary>`**: display name · label badge (U4's `label_text`, for example "Adds to Sleep and mood (contradicts)").

**Body, in order:**

| Part | Content |
|---|---|
| Metadata | Authors, joined with commas, and year. Any missing value shows "unavailable" |
| Label | The badge text again, the one-sentence reason, and the label evidence (below) |
| Related sections | Links to `#section-{id}`; omitted if none. A redundant label links to `#paper-{target}` |
| Methods, Limitations | Plain text (may read "Not stated in the paper") |
| Findings | One item per finding with its citation tags (section 5). A card with no findings shows its no-findings reason instead |
| Quotes | Each quote in a `<blockquote>` with its status and an "Open PDF at page N" link. Verified: label "Verified on PDF p. N". Not verified: U2's warning text, with a dashed border and a "Not verified" text label |
| Card note | "No quotes could be verified" when no quote is verified, in a boxed note |

**Label evidence** (US-18): the label's citations are grouped by paper. This paper comes first, then each other paper in paper-ID order, each under its display name. Each citation uses `_citation.html`.

## 5. Citation tag (`_citation.html`, Q13 A, US-16, US-17)

```html
<details class="cite">
  <summary>(Smith 2021, PDF p. 4)</summary>
  <p>…passage text…</p>
  <a href="/papers/3/pdf#page=4" target="_blank" rel="noopener">Open PDF at page 4</a>
</details>
```

**Tag text** (`citation_tag`):

- **Surname**: the part of the first author before the first comma. If there is no comma, the last word, skipping suffixes such as "Jr.", "Sr.", "II" and "III". "et al." is removed.
- **Year and surname both known**: "(Surname Year, PDF p. N)".
- **Otherwise**: "(display name, PDF p. N)". A display name over 40 characters is shortened with "…", in the tag only.

**Passage text**: from a dictionary built once per page load with U4's `cited_passages(view)` and `get_passage`. A passage that cannot be found shows U4's "Passage text unavailable."

No script is involved. The link always appears next to the passage text, so the evidence is readable even when the browser does not jump to the page (A-5).

## 6. Upload and progress (`poll.js`, Q15 A, Q16 A)

### Elements

| Element | Role |
|---|---|
| File input (`accept="application/pdf"`) and "Upload" button | Disabled while a paper is processing |
| Status line | Filename and the current step |
| Detail line | `JobStatus.detail`, for example "card batch 2 of 4" |
| Elapsed line | "Elapsed: 3 min 12 s". The "usually 6 to 11 minutes" estimate was removed on 2026-12-17, because the time depends too much on the machine (design-backpropagation-questions.md Q2) |
| Message line | Errors and results |

### State shown by the script

| Status `state` | Shown |
|---|---|
| `idle` | Upload control enabled, nothing else |
| `processing` | Upload disabled; filename; step label; detail; elapsed time |
| `done` | Handled as below |
| `failed` | `JobStatus.error` in the message line; upload enabled |

**Step labels** (a fixed map; an unknown step shows "Working"):

| `step` | Label |
|---|---|
| `indexing` | Indexing text |
| `writing_card` | Writing card |
| `comparing` | Comparing with your tracker |
| `updating_tracker` | Updating tracker |
| `saving` | Saving |

### Flow

1. **Page load.** The server puts the current `JobStatus` in the page. If it is `processing`, polling starts at once (for example after a refresh). If it is `failed`, the error is shown. Nothing else records a failure, so this is the only way the user sees it after a reload. A `done` status on load does nothing.
2. **Upload.**
   - Choosing a file and pressing Upload sends `fetch(POST /api/trackers/{id}/papers)` with the file and the `X-Requested-With: fetch` header.
   - While the request runs, the message line shows "Checking PDF…".
   - On a 202, polling starts. On any error status, `{"error"}` is shown and upload stays enabled.
3. **Polling.**
   - Every 2 seconds, `GET /api/trackers/{id}/status`.
   - The elapsed time counts on the page from when the script first saw `processing`. `JobStatus` is not changed.
4. **Finish.**
   - Only when the script saw `processing` change to `done`, it reloads the page once with `#paper-{paper_id}`, so the new card is scrolled into view and open.
   - On `processing` → `failed`, it stops polling and shows the error.
5. **Lost connection.** If a poll fails, the message line shows "Lost contact with the app. Check that it is still running in the terminal." Polling keeps trying every 2 seconds and clears the message once it gets an answer.

**Without JavaScript**, the upload does not work: the server needs the `X-Requested-With` header (403 otherwise). The README says uploading and progress need JavaScript. Everything else on the page (reading, citations, PDF links, export, dismissing notices) works without the script.

## 7. API integration points

| Component | Endpoint |
|---|---|
| Create-tracker form | `POST /trackers` (form post, 303 to `/`) |
| Tracker page | `GET /` |
| Upload (`poll.js`) | `POST /api/trackers/{tracker_id}/papers` (multipart, `X-Requested-With`) |
| Progress (`poll.js`) | `GET /api/trackers/{tracker_id}/status` |
| Citation and quote links | `GET /papers/{paper_id}/pdf#page=N` |
| Export link | `GET /trackers/{tracker_id}/export` |
| Dismiss button | `POST /notices/{notice_id}/dismiss` (form post, 303 to `/`) |

## 8. Form validation summary

| Field | Browser | Server |
|---|---|---|
| Research question | `required`, `maxlength=500` | `clean_question`; empty → 400; over 500 → 400 |
| PDF file | `accept="application/pdf"`, required | Header, size, pages, encryption, text, limit, duplicate (`check_upload`); missing file → 400 |
