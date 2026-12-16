from collections.abc import Callable
from hashlib import sha256
from pydantic import BaseModel, ValidationError
from research_tracker.errors import OutputLimitReached, StepFailed
from research_tracker.models import (
    Card,
    CardOutput,
    Chunk,
    Metadata,
    PassageRef,
    RawQuote,
    Record,
)
from research_tracker.model_client.base import (
    Message,
    ModelClient,
    chat_payload,
    estimate_tokens,
)
from research_tracker.quotes import (
    SOURCE_RULE,
    check_with_replacement,
    replacement_messages,
    source_block,
)
from research_tracker.settings import Settings

NOT_STATED = "Not stated in the paper"
FINDING_BYTES = 240
METHOD_BYTES = 200
LIMITATION_BYTES = 200
QUOTE_BYTES = 300
METADATA_BYTES = 6000
IDS_PER_FINDING = 3
FULL_CAP = 2
REDUCED_CAP = 1
MAX_FINDINGS = 5


class MetadataOutput(Metadata):
    pass


class NoteFinding(Record):
    text: str
    chunk_ids: list[str]


class NoteQuote(Record):
    text: str
    pdf_page: int


class BatchNotes(Record):
    batch_code: str
    findings: list[NoteFinding]
    method_note: str
    limitation_note: str
    quote_candidates: list[NoteQuote]


class SynthesisFinding(Record):
    text: str
    chunk_ids: list[str]


class SynthesisOutput(Record):
    findings: list[SynthesisFinding]
    methods: str
    limitations: str
    quotes: list[NoteQuote]
    no_findings_reason: str | None = None


def shorten(text: str, limit: int) -> str:
    text = " ".join(text.split())
    data = text.encode("utf-8")
    if len(data) <= limit:
        return text
    cut = data[:limit].decode("utf-8", errors="ignore")
    if text[len(cut)] != " " and " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return cut.strip()


def fits(messages: list[Message], schema: type[BaseModel], settings: Settings) -> bool:
    payload = chat_payload(settings, messages, schema=schema)
    return estimate_tokens(payload) <= settings.input_budget


def ask(
    client: ModelClient,
    step: str,
    messages: list[Message],
    schema: type[BaseModel],
):
    reply = client.chat(step, messages, schema=schema)
    try:
        return schema.model_validate_json(reply.content or "")
    except ValidationError:
        raise StepFailed(
            f"The model returned invalid output while writing the card ({step})."
        ) from None


def metadata_messages(text: str) -> list[Message]:
    instruction = (
        "Below is the first page of a research paper. Return its title, its "
        "authors as a list of names, and its publication year. Use null for any "
        "value the page does not clearly state. Do not guess."
    )
    return [
        Message(role="system", content=SOURCE_RULE),
        Message(role="user", content=instruction + "\n\n" + source_block(text)),
    ]


def first_page_messages(pages: list[str], chunks: list[Chunk]) -> list[Message]:
    # title, authors and year sit at the top, and a short request cannot be cut.
    text = shorten(pages[chunks[0].pdf_page - 1], METADATA_BYTES)
    return metadata_messages(text)


def batch_code(batch: list[Chunk]) -> str:
    ids = []
    for chunk in batch:
        ids.append(chunk.chunk_id)
    return sha256(" ".join(ids).encode("utf-8")).hexdigest()[:6]


def notes_messages(
    question: str, batch: list[Chunk], cap: int, settings: Settings
) -> list[Message]:
    passages = []
    for chunk in batch:
        label = f"[chunk {chunk.chunk_id}, PDF page {chunk.pdf_page}]"
        passages.append(label + "\n" + chunk.text)
    instruction = (
        "Research question:\n"
        + source_block(question)
        + "\n\nRead the paper passages below. Each passage starts with its chunk ID "
        "and PDF page. Return:\n"
        "- batch_code: the check code from the first line of the system message, "
        "copied exactly.\n"
        f"- findings: at most {cap} findings from these passages that are relevant "
        "to the research question. Each is one sentence with the chunk IDs that "
        "support it. Use an empty list if none are relevant.\n"
        "- method_note: one sentence on the methods described here, or an empty "
        "string.\n"
        "- limitation_note: one sentence on limitations stated here, or an empty "
        "string.\n"
        f"- quote_candidates: at most one passage of at least "
        f"{settings.min_quote_words} words copied word for word from one passage, "
        "with that passage's PDF page. Use an empty list if there is none.\n\n"
        "Passages:\n" + source_block("\n\n".join(passages))
    )
    # the code goes first because ollama cuts an over-long prompt from the start.
    system = f"Check code: {batch_code(batch)}\n" + SOURCE_RULE
    return [
        Message(role="system", content=system),
        Message(role="user", content=instruction),
    ]


def render_notes(all_notes: list[BatchNotes]) -> str:
    lines = []
    for number, notes in enumerate(all_notes, start=1):
        lines.append(f"Batch {number}")
        for finding in notes.findings:
            ids = ", ".join(finding.chunk_ids)
            lines.append(f"- Finding [{ids}]: {finding.text}")
        if notes.method_note:
            lines.append(f"- Method: {notes.method_note}")
        if notes.limitation_note:
            lines.append(f"- Limitation: {notes.limitation_note}")
        for quote in notes.quote_candidates:
            lines.append(f"- Candidate quote, PDF page {quote.pdf_page}: {quote.text}")
    return "\n".join(lines)


def synthesis_messages(
    question: str, all_notes: list[BatchNotes], settings: Settings
) -> list[Message]:
    instruction = (
        "Research question:\n"
        + source_block(question)
        + "\n\nBelow are notes taken from every part of one research paper. Write "
        "the paper card. Return:\n"
        f"- findings: at most {MAX_FINDINGS} findings relevant to the research "
        "question, each one or two sentences, each citing chunk IDs from the "
        "notes. Use an empty list if nothing in the paper is relevant.\n"
        "- no_findings_reason: when findings is empty, one short sentence saying "
        "why. Otherwise null.\n"
        "- methods: a short summary of the methods. Write exactly "
        f'"{NOT_STATED}" if the notes do not describe them.\n'
        "- limitations: a short summary of the limitations. Write exactly "
        f'"{NOT_STATED}" if the notes do not state any.\n'
        "- quotes: one or two candidate quotes from the notes, copied exactly, "
        f"each at least {settings.min_quote_words} words, each with its PDF page.\n\n"
        "Notes:\n" + source_block(render_notes(all_notes))
    )
    return [
        Message(role="system", content=SOURCE_RULE),
        Message(role="user", content=instruction),
    ]


def plan_batches(
    chunks: list[Chunk], question: str, settings: Settings
) -> list[list[Chunk]]:
    batches = []
    current = []
    for chunk in chunks:
        trial = current + [chunk]
        if fits(
            notes_messages(question, trial, FULL_CAP, settings), BatchNotes, settings
        ):
            current = trial
            continue
        if not current:
            raise StepFailed("A passage is too long for one model request.")
        batches.append(current)
        current = [chunk]
        if not fits(
            notes_messages(question, current, FULL_CAP, settings), BatchNotes, settings
        ):
            raise StepFailed("A passage is too long for one model request.")
    if current:
        batches.append(current)
    return batches


def worst_case_notes(batch: list[Chunk], cap: int) -> BatchNotes:
    longest = sorted(batch, key=lambda chunk: len(chunk.chunk_id), reverse=True)
    ids = []
    for chunk in longest[:IDS_PER_FINDING]:
        ids.append(chunk.chunk_id)
    findings = []
    for _ in range(cap):
        findings.append(NoteFinding(text="x" * FINDING_BYTES, chunk_ids=ids))
    quote = NoteQuote(text="x" * QUOTE_BYTES, pdf_page=batch[-1].pdf_page)
    return BatchNotes(
        batch_code="x" * 6,
        findings=findings,
        method_note="x" * METHOD_BYTES,
        limitation_note="x" * LIMITATION_BYTES,
        quote_candidates=[quote],
    )


def choose_cap(batches: list[list[Chunk]], question: str, settings: Settings) -> int:
    for cap in (FULL_CAP, REDUCED_CAP):
        notes = []
        for batch in batches:
            notes.append(worst_case_notes(batch, cap))
        if fits(
            synthesis_messages(question, notes, settings), SynthesisOutput, settings
        ):
            return cap
    raise StepFailed(
        "This paper is too dense to summarize within the model's request limit."
    )


def clean_notes(notes: BatchNotes, batch: list[Chunk], cap: int) -> BatchNotes:
    valid_ids = set()
    for chunk in batch:
        valid_ids.add(chunk.chunk_id)
    findings = []
    for finding in notes.findings:
        if len(findings) == cap:
            break
        ids = []
        for chunk_id in finding.chunk_ids:
            if chunk_id in valid_ids and chunk_id not in ids:
                ids.append(chunk_id)
        text = shorten(finding.text, FINDING_BYTES)
        if ids and text:
            findings.append(NoteFinding(text=text, chunk_ids=ids[:IDS_PER_FINDING]))
    quotes = []
    for quote in notes.quote_candidates[:1]:
        text = shorten(quote.text, QUOTE_BYTES)
        if text:
            quotes.append(NoteQuote(text=text, pdf_page=quote.pdf_page))
    return BatchNotes(
        batch_code=notes.batch_code,
        findings=findings,
        method_note=shorten(notes.method_note, METHOD_BYTES),
        limitation_note=shorten(notes.limitation_note, LIMITATION_BYTES),
        quote_candidates=quotes,
    )


def request_notes(
    client: ModelClient,
    question: str,
    batch: list[Chunk],
    cap: int,
    settings: Settings,
) -> BatchNotes | None:
    messages = notes_messages(question, batch, cap, settings)
    try:
        notes = ask(client, "card_notes", messages, BatchNotes)
    except OutputLimitReached:
        return None
    if notes.batch_code.strip() != batch_code(batch):
        return None
    return clean_notes(notes, batch, cap)


def collect_notes(
    batches: list[list[Chunk]],
    question: str,
    client: ModelClient,
    settings: Settings,
    on_detail: Callable[[str], None] | None = None,
) -> list[BatchNotes]:
    pending = list(batches)
    done_batches = []
    done_notes = []
    while pending:
        batch = pending.pop(0)
        if on_detail is not None:
            total = len(done_batches) + 1 + len(pending)
            on_detail(f"card batch {len(done_batches) + 1} of {total}")
        cap = choose_cap(done_batches + [batch] + pending, question, settings)
        notes = request_notes(client, question, batch, cap, settings)
        if notes is None:
            # the request was cut short, so redo each half of the batch.
            if len(batch) == 1:
                raise StepFailed("A passage could not be read without being cut short.")
            middle = len(batch) // 2
            pending = [batch[:middle], batch[middle:]] + pending
            continue
        done_batches.append(batch)
        done_notes.append(notes)
    final_cap = choose_cap(done_batches, question, settings)
    result = []
    for batch, notes in zip(done_batches, done_notes):
        result.append(clean_notes(notes, batch, final_cap))
    return result


def build_findings(output: SynthesisOutput, chunks_by_id: dict[str, Chunk]) -> list:
    findings = []
    for item in output.findings:
        references = []
        used = set()
        for chunk_id in item.chunk_ids:
            chunk = chunks_by_id.get(chunk_id)
            if chunk is None or chunk_id in used:
                continue
            used.add(chunk_id)
            references.append(
                PassageRef(paper_id="NEW", chunk_id=chunk_id, pdf_page=chunk.pdf_page)
            )
        if not references:
            raise StepFailed("A card finding has no valid source passage.")
        findings.append({"text": item.text, "passages": references})
    return findings


def build_card_output(
    metadata: MetadataOutput,
    output: SynthesisOutput,
    chunks_by_id: dict[str, Chunk],
) -> CardOutput:
    findings = build_findings(output, chunks_by_id)
    reason = output.no_findings_reason
    if reason is not None and not reason.strip():
        reason = None
    quotes = []
    for quote in output.quotes:
        quotes.append({"text": quote.text, "pdf_page": quote.pdf_page})
    try:
        return CardOutput(
            title=metadata.title,
            authors=metadata.authors,
            year=metadata.year,
            methods=output.methods,
            limitations=output.limitations,
            findings=findings,
            no_findings_reason=reason,
            quotes=quotes,
        )
    except ValidationError:
        raise StepFailed(
            "The model's card is missing required content or has the wrong shape."
        ) from None


def replacement_context(
    quote: RawQuote,
    pages: list[str],
    chunks_by_id: dict[str, Chunk],
    card: CardOutput,
    settings: Settings,
) -> str:
    if 1 <= quote.pdf_page <= len(pages):
        return f"PDF page {quote.pdf_page}:\n{pages[quote.pdf_page - 1]}"
    parts = []
    for finding in card.findings:
        for reference in finding.passages:
            chunk = chunks_by_id[reference.chunk_id]
            part = f"PDF page {chunk.pdf_page}:\n{chunk.text}"
            if part in parts:
                continue
            trial = "\n\n".join(parts + [part])
            messages = replacement_messages(
                quote, "not_found", trial, settings.min_quote_words
            )
            if not fits(messages, RawQuote, settings):
                return "\n\n".join(parts)
            parts.append(part)
    return "\n\n".join(parts)


def write_card(
    pages: list[str],
    chunks: list[Chunk],
    question: str,
    client: ModelClient,
    settings: Settings,
    on_detail: Callable[[str], None] | None = None,
) -> Card:
    if not chunks:
        raise StepFailed("The paper has no text passages to write a card from.")
    chunks_by_id = {}
    for chunk in chunks:
        chunks_by_id[chunk.chunk_id] = chunk
    metadata = ask(
        client,
        "card_metadata",
        first_page_messages(pages, chunks),
        MetadataOutput,
    )
    batches = plan_batches(chunks, question, settings)
    all_notes = collect_notes(batches, question, client, settings, on_detail)
    messages = synthesis_messages(question, all_notes, settings)
    if not fits(messages, SynthesisOutput, settings):
        raise StepFailed(
            "This paper is too dense to summarize within the model's request limit."
        )
    output = ask(client, "card_synthesis", messages, SynthesisOutput)
    card_output = build_card_output(metadata, output, chunks_by_id)
    quotes = []
    for raw in card_output.quotes:
        context = replacement_context(raw, pages, chunks_by_id, card_output, settings)
        quotes.append(check_with_replacement(raw, pages, context, client, settings))
    values = card_output.model_dump(exclude={"quotes"})
    return Card(**values, quotes=quotes)
