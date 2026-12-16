import json
from research_tracker.agent.prompts import PASSAGE_CHARS, SUMMARY_CHARS, cut
from research_tracker.agent.validation import LabelContext, SeenPassages, ref_key
from research_tracker.errors import InvalidToolCall
from research_tracker.indexer import InMemoryPassages, embed_text
from research_tracker.models import Passage, PassageRef
from research_tracker.model_client.base import ModelClient, ToolSpec
from research_tracker.settings import Settings
from research_tracker.storage.contracts import TrackerStore

MAX_QUERY_CHARS = 300
MAX_K = 3

SEARCH_SPEC = ToolSpec(
    name="search_passages",
    description=(
        "Search passages by meaning. scope 'saved' searches the saved papers that "
        "have a section. scope 'new' searches the new paper. Returns at most 3 "
        "passages."
    ),
    parameters={
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "What to look for."},
            "scope": {"type": "string", "enum": ["saved", "new"]},
            "k": {"type": "integer", "minimum": 1, "maximum": MAX_K},
        },
        "required": ["query"],
        "additionalProperties": False,
    },
)

READ_CARD_SPEC = ToolSpec(
    name="read_card",
    description=(
        "Read the full card of one saved paper: metadata, findings with their "
        "passages, methods and limitations."
    ),
    parameters={
        "type": "object",
        "properties": {"paper_id": {"type": "integer"}},
        "required": ["paper_id"],
        "additionalProperties": False,
    },
)

LIST_SECTIONS_SPEC = ToolSpec(
    name="list_sections",
    description="List every section with its summary and paper count.",
    parameters={"type": "object", "properties": {}, "additionalProperties": False},
)


def parse_arguments(arguments: str | dict | None) -> dict:
    if isinstance(arguments, dict):
        return arguments
    if arguments is None or not arguments.strip():
        return {}
    try:
        value = json.loads(arguments)
    except json.JSONDecodeError:
        raise InvalidToolCall("arguments must be a JSON object") from None
    if not isinstance(value, dict):
        raise InvalidToolCall("arguments must be a JSON object")
    return value


def check_keys(values: dict, allowed: set[str]) -> None:
    for key in values:
        if key not in allowed:
            raise InvalidToolCall(f"unknown argument {key}")


def whole_number(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def reference_dict(reference: PassageRef) -> dict:
    return {
        "paper_id": reference.paper_id,
        "chunk_id": reference.chunk_id,
        "pdf_page": reference.pdf_page,
    }


class ToolBox:
    def __init__(
        self,
        store: TrackerStore,
        new_passages: InMemoryPassages,
        client: ModelClient,
        settings: Settings,
        tracker_id: int,
    ):
        self.store = store
        self.new_passages = new_passages
        self.client = client
        self.settings = settings
        self.tracker_id = tracker_id
        sections = store.list_sections(tracker_id)
        self.sections = {section.section_id: section for section in sections}
        self.relevant_ids = set(store.relevant_paper_ids(tracker_id))
        self.context = LabelContext(
            kinds=frozenset({"new_angle", "adds_to", "redundant", "not_relevant"}),
            sections=dict(self.sections),
            relevant_ids=set(self.relevant_ids),
        )
        self.specs = [SEARCH_SPEC, READ_CARD_SPEC, LIST_SECTIONS_SPEC]
        self.seen: SeenPassages = {}
        self.retrieved: list[Passage] = []

    @property
    def seen_passages(self) -> set[PassageRef]:
        return set(self.seen.values())

    def add_reference(self, reference: PassageRef) -> None:
        reference = PassageRef(
            paper_id=reference.paper_id,
            chunk_id=reference.chunk_id,
            pdf_page=reference.pdf_page,
        )
        self.seen[ref_key(reference.paper_id, reference.chunk_id)] = reference

    def add_passage(self, passage: Passage) -> None:
        self.add_reference(passage)
        self.retrieved.append(passage)

    def call(self, name: str, arguments: str | dict | None) -> list | dict:
        values = parse_arguments(arguments)
        if name == "search_passages":
            return self.search_passages(values)
        if name == "read_card":
            return self.read_card(values)
        if name == "list_sections":
            return self.list_sections(values)
        raise InvalidToolCall("unknown tool name")

    def search_passages(self, values: dict) -> list[dict]:
        check_keys(values, {"query", "scope", "k"})
        query = values.get("query")
        if not isinstance(query, str) or not 1 <= len(query.strip()) <= MAX_QUERY_CHARS:
            raise InvalidToolCall("query must be 1 to 300 characters")
        scope = values.get("scope", "saved")
        if scope not in {"saved", "new"}:
            raise InvalidToolCall("scope must be saved or new")
        k = values.get("k", MAX_K)
        if not whole_number(k) or not 1 <= k <= MAX_K:
            raise InvalidToolCall("k must be a whole number from 1 to 3")
        vector = embed_text(query.strip(), self.client, self.settings)
        if scope == "new":
            passages = self.new_passages.search(vector, k)
        else:
            passages = self.store.search_passages(vector, set(self.relevant_ids), k)
        results = []
        for passage in passages:
            if passage.paper_id != "NEW" and passage.paper_id not in self.relevant_ids:
                continue
            self.add_passage(passage)
            results.append(
                {
                    "paper_id": passage.paper_id,
                    "display_name": passage.display_name,
                    "chunk_id": passage.chunk_id,
                    "pdf_page": passage.pdf_page,
                    "text": cut(passage.text, PASSAGE_CHARS),
                }
            )
        return results

    def read_card(self, values: dict) -> dict:
        check_keys(values, {"paper_id"})
        paper_id = values.get("paper_id")
        if not whole_number(paper_id) or paper_id not in self.relevant_ids:
            raise InvalidToolCall("paper_id must be a saved paper with a section")
        paper = self.store.get_paper(paper_id)
        if paper is None or paper.primary_section_id is None:
            raise InvalidToolCall("paper_id must be a saved paper with a section")
        card = paper.card
        findings = []
        for finding in card.findings:
            references = []
            for reference in finding.passages:
                self.add_reference(reference)
                references.append(reference_dict(reference))
            findings.append({"text": finding.text, "passages": references})
        section = self.sections.get(paper.primary_section_id)
        return {
            "paper_id": paper.paper_id,
            "display_name": paper.display_name,
            "section": section.name if section else None,
            "title": card.title,
            "authors": card.authors,
            "year": card.year,
            "findings": findings,
            "methods": card.methods,
            "limitations": card.limitations,
            "no_findings_reason": card.no_findings_reason,
        }

    def list_sections(self, values: dict) -> list[dict]:
        check_keys(values, set())
        counts = {}
        for paper in self.store.list_papers(self.tracker_id):
            if paper.primary_section_id is not None:
                section_id = paper.primary_section_id
                counts[section_id] = counts.get(section_id, 0) + 1
        results = []
        for section in self.sections.values():
            results.append(
                {
                    "section_id": section.section_id,
                    "name": section.name,
                    "summary": cut(section.summary, SUMMARY_CHARS),
                    "paper_count": counts.get(section.section_id, 0),
                }
            )
        return results
