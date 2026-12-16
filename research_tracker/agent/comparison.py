import json
from dataclasses import dataclass, field
from research_tracker.agent import prompts
from research_tracker.agent.tools import ToolBox
from research_tracker.agent.validation import (
    FIRST_KINDS,
    InvalidOutput,
    LabelContext,
    LabelOutput,
    SeenPassages,
    parse_label,
    ref_key,
    validate_classification,
)
from research_tracker.errors import ComparisonFailed, InvalidToolCall, ModelError
from research_tracker.indexer import InMemoryPassages, embed_text
from research_tracker.models import (
    Card,
    Classification,
    PaperRecord,
    Passage,
    PassageRef,
    Section,
)
from research_tracker.model_client.base import (
    Message,
    ModelClient,
    ToolCall,
    chat_payload,
    estimate_tokens,
)
from research_tracker.quotes import source_block
from research_tracker.settings import Settings
from research_tracker.storage.contracts import TrackerStore

STEP = "comparing"
QUESTION_PASSAGES = 2
RESERVE_BYTES = 3000
MAX_TOOL_CALLS = 3
MAX_REASKS = 2
FAILED_MESSAGE = (
    "The paper could not be compared with your tracker. Try uploading it again."
)


@dataclass
class Evidence:
    seeds: list[PaperRecord]
    question_passages: list[Passage]
    retrieved: list[Passage]
    context: LabelContext
    store: TrackerStore


@dataclass
class ToolResult:
    index: int
    stub: str


@dataclass
class LoopState:
    messages: list[Message]
    calls: int = 0
    failures: int = 0
    looked_up: bool = False
    results: list[ToolResult] = field(default_factory=list)


def tokens(messages: list[Message], settings: Settings, tools=None, schema=None) -> int:
    return estimate_tokens(chat_payload(settings, messages, tools, schema))


def fits(messages, settings, tools=None, schema=None, reserve_bytes=0) -> bool:
    used = tokens(messages, settings, tools, schema) + reserve_bytes // 2
    return used <= settings.input_budget


def card_references(card: Card) -> list[PassageRef]:
    references = []
    for finding in card.findings:
        references.extend(finding.passages)
    return references


def add_references(seen: SeenPassages, references) -> None:
    for reference in references:
        plain = PassageRef(
            paper_id=reference.paper_id,
            chunk_id=reference.chunk_id,
            pdf_page=reference.pdf_page,
        )
        seen[ref_key(plain.paper_id, plain.chunk_id)] = plain


def closest_passages(
    question: str,
    new_passages: InMemoryPassages,
    client: ModelClient,
    settings: Settings,
) -> list[Passage]:
    try:
        vector = embed_text(question, client, settings)
    except ModelError:
        raise ComparisonFailed(FAILED_MESSAGE) from None
    return new_passages.search(vector, QUESTION_PASSAGES)


def seed_views(seeds: list[PaperRecord], sections: dict[int, Section]) -> list[str]:
    views = []
    for paper in seeds:
        section = sections.get(paper.primary_section_id)
        name = section.name if section else "unavailable"
        views.append(prompts.seed_view(paper, name))
    return views


def ask_label(
    messages: list[Message],
    seen: SeenPassages,
    store: TrackerStore,
    context: LabelContext,
    client: ModelClient,
    settings: Settings,
) -> Classification:
    # a failed attempt repeats the same messages, never the comparison loop.
    for attempt in range(settings.final_attempts):
        try:
            reply = client.chat(STEP, messages, schema=LabelOutput)
            raw = parse_label(reply.content)
            return validate_classification(raw, seen, store, context)
        except (ModelError, InvalidOutput):
            continue
    raise ComparisonFailed(FAILED_MESSAGE)


def classify_first(
    card: Card,
    new_passages: InMemoryPassages,
    question: str,
    client: ModelClient,
    settings: Settings,
) -> Classification:
    question_passages = closest_passages(question, new_passages, client, settings)
    seen: SeenPassages = {}
    add_references(seen, card_references(card))
    add_references(seen, question_passages)
    messages = prompts.first_messages(question, card, question_passages)
    context = LabelContext(kinds=FIRST_KINDS)
    # single-paper labels never look up saved papers, so no store is needed.
    return ask_label(messages, seen, None, context, client, settings)


def first_loop_messages(
    card: Card,
    seeds: list[PaperRecord],
    tools: ToolBox,
    question: str,
    question_passages: list[Passage],
    settings: Settings,
) -> tuple[list[Message], list[PaperRecord]]:
    sections = list(tools.sections.values())
    kept = list(seeds)
    while True:
        views = seed_views(kept, tools.sections)
        messages = prompts.loop_messages(
            question, card, sections, views, question_passages
        )
        if fits(messages, settings, tools.specs, reserve_bytes=RESERVE_BYTES):
            return messages, kept
        if len(kept) <= 1:
            break
        # the least similar seed goes first.
        kept = kept[:-1]
    if fits(messages, settings, tools.specs):
        return messages, kept
    raise ComparisonFailed(FAILED_MESSAGE)


def trim(state: LoopState, tools: ToolBox, settings: Settings) -> bool:
    while not fits(state.messages, settings, tools.specs):
        if not state.results:
            return False
        result = state.results.pop(0)
        old = state.messages[result.index]
        state.messages[result.index] = Message(
            role="tool", tool_call_id=old.tool_call_id, content=result.stub
        )
    return True


def result_stub(name: str, result) -> str:
    if name == "list_sections":
        return "[earlier result removed: section list]"
    if name == "read_card":
        return (
            f"[earlier result removed: card of paper {result['paper_id']} "
            f"({result['display_name']})]"
        )
    labels = []
    for item in result:
        labels.append(f"{item['paper_id']}/{item['chunk_id']}")
    if not labels:
        return "[earlier result removed: no passages]"
    return "[earlier result removed: passages " + ", ".join(labels) + "]"


def run_tools(calls: list[ToolCall], tools: ToolBox, state: LoopState) -> bool:
    failed = False
    for number, call in enumerate(calls):
        stub = None
        if number >= MAX_TOOL_CALLS:
            content = "Error: too many tool calls in one turn. The tool was not run."
            failed = True
        else:
            try:
                result = tools.call(call.name, call.arguments)
                content = source_block(json.dumps(result, ensure_ascii=False))
                stub = result_stub(call.name, result)
                state.looked_up = True
            except InvalidToolCall as error:
                content = f"Error: {error}. The tool was not run."
                failed = True
            except ModelError:
                content = "Error: the search could not run."
                failed = True
        state.messages.append(
            Message(role="tool", tool_call_id=call.id, content=content)
        )
        if stub is not None:
            state.results.append(ToolResult(len(state.messages) - 1, stub))
    return failed


def failed_turn(state: LoopState) -> bool:
    state.failures += 1
    return state.failures > MAX_REASKS


def run_loop(
    card: Card,
    seeds: list[PaperRecord],
    tools: ToolBox,
    question: str,
    client: ModelClient,
    settings: Settings,
    question_passages: list[Passage] | None = None,
) -> Classification | None:
    question_passages = question_passages or []
    messages, kept = first_loop_messages(
        card, seeds, tools, question, question_passages, settings
    )
    add_references(tools.seen, card_references(card))
    add_references(tools.seen, question_passages)
    for paper in kept:
        add_references(tools.seen, card_references(paper.card))
    state = LoopState(messages=messages)
    while state.calls < settings.comparison_cap:
        if not trim(state, tools, settings):
            return None
        state.calls += 1
        try:
            reply = client.chat(STEP, state.messages, tools=tools.specs)
        except ModelError:
            if failed_turn(state):
                return None
            state.messages.append(Message(role="user", content=prompts.reask(None)))
            continue
        if reply.tool_calls:
            state.messages.append(
                Message(role="assistant", tool_calls=reply.tool_calls)
            )
            if run_tools(reply.tool_calls, tools, state):
                if failed_turn(state):
                    return None
            else:
                state.failures = 0
            continue
        try:
            # a loop label counts only after at least one lookup has run.
            if not state.looked_up:
                raise InvalidOutput("no_lookup")
            raw = parse_label(reply.content)
            return validate_classification(raw, tools.seen, tools.store, tools.context)
        except InvalidOutput as error:
            if failed_turn(state):
                return None
            state.messages.append(
                Message(role="assistant", content=reply.content or "")
            )
            state.messages.append(
                Message(role="user", content=prompts.reask(error.code))
            )
    return None


def final_call(
    card: Card,
    evidence: Evidence,
    question: str,
    client: ModelClient,
    settings: Settings,
) -> Classification:
    sections = list(evidence.context.sections.values())
    views = seed_views(evidence.seeds, evidence.context.sections)
    shown = []
    keys = set()
    for passage in reversed(evidence.retrieved):
        key = ref_key(passage.paper_id, passage.chunk_id)
        if key in keys:
            continue
        trial = prompts.final_messages(
            question,
            card,
            sections,
            views,
            evidence.question_passages,
            shown + [passage],
        )
        if not fits(trial, settings, schema=LabelOutput):
            break
        shown.append(passage)
        keys.add(key)
    messages = prompts.final_messages(
        question, card, sections, views, evidence.question_passages, shown
    )
    if not fits(messages, settings, schema=LabelOutput):
        raise ComparisonFailed(FAILED_MESSAGE)
    seen: SeenPassages = {}
    add_references(seen, card_references(card))
    add_references(seen, evidence.question_passages)
    add_references(seen, shown)
    for paper in evidence.seeds:
        add_references(seen, card_references(paper.card))
    return ask_label(messages, seen, evidence.store, evidence.context, client, settings)


def classify(
    card: Card,
    new_passages: InMemoryPassages,
    card_embedding: list[float],
    question: str,
    store: TrackerStore,
    client: ModelClient,
    settings: Settings,
) -> Classification:
    tracker = store.get_tracker()
    if tracker is None:
        raise ComparisonFailed(FAILED_MESSAGE)
    if not store.list_sections(tracker.tracker_id):
        return classify_first(card, new_passages, question, client, settings)
    tools = ToolBox(store, new_passages, client, settings, tracker.tracker_id)
    seeds = store.similar_cards(
        card_embedding, set(tools.relevant_ids), settings.seed_count
    )
    question_passages = []
    if not card.findings:
        question_passages = closest_passages(question, new_passages, client, settings)
    label = run_loop(card, seeds, tools, question, client, settings, question_passages)
    if label is not None:
        return label
    _, kept = first_loop_messages(
        card, seeds, tools, question, question_passages, settings
    )
    evidence = Evidence(
        seeds=kept,
        question_passages=question_passages,
        retrieved=list(tools.retrieved),
        context=tools.context,
        store=store,
    )
    return final_call(card, evidence, question, client, settings)
