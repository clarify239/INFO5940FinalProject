import re
from dataclasses import dataclass, field
from typing import Literal
from pydantic import BaseModel, ConfigDict, ValidationError, field_validator
from research_tracker.agent.prompts import REASON_CHARS, cut
from research_tracker.models import (
    Classification,
    LabelKind,
    PassageRef,
    Relationship,
    Section,
)
from research_tracker.storage.contracts import TrackerStore

ALL_KINDS = frozenset({"new_angle", "adds_to", "redundant", "not_relevant"})
FIRST_KINDS = frozenset({"new_angle", "not_relevant"})
MAX_CITATIONS = 6
MAX_RELATED = 2
MAX_NAME_WORDS = 8
MAX_NAME_CHARS = 60
FENCE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL)

SeenPassages = dict[tuple[int | str, str], PassageRef]


class InvalidOutput(ValueError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class Output(BaseModel):
    # the model may add stray keys. they are ignored, never trusted.
    model_config = ConfigDict(extra="ignore", allow_inf_nan=False)


class CitationOutput(Output):
    paper_id: int | Literal["NEW"]
    chunk_id: str

    @field_validator("paper_id", mode="before")
    @classmethod
    def digit_text(cls, value):
        if isinstance(value, str) and value.strip().isdigit():
            return int(value.strip())
        return value


class LabelOutput(Output):
    kind: LabelKind
    section_id: int | None = None
    new_section_name: str | None = None
    redundant_with_paper_id: int | None = None
    relationship: Relationship | None = None
    related_section_ids: list[int] = []
    reason: str
    citations: list[CitationOutput]

    @field_validator("related_section_ids", mode="before")
    @classmethod
    def no_related(cls, value):
        return [] if value is None else value


@dataclass
class LabelContext:
    kinds: frozenset[str]
    sections: dict[int, Section] = field(default_factory=dict)
    relevant_ids: set[int] = field(default_factory=set)


def ref_key(paper_id: int | str, chunk_id: str) -> tuple[int | str, str]:
    return (paper_id, chunk_id)


def parse_label(text: str | None) -> LabelOutput:
    text = (text or "").strip()
    fenced = FENCE.match(text)
    if fenced:
        text = fenced.group(1)
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end < start:
        raise InvalidOutput("bad_json")
    try:
        return LabelOutput.model_validate_json(text[start : end + 1])
    except ValidationError:
        raise InvalidOutput("bad_json") from None


def name_key(name: str) -> str:
    return " ".join(name.casefold().split())


def check_citations(raw: LabelOutput, seen: SeenPassages, context: LabelContext):
    keys = []
    for citation in raw.citations:
        key = ref_key(citation.paper_id, citation.chunk_id.strip())
        if key not in keys:
            keys.append(key)
    if not 1 <= len(keys) <= MAX_CITATIONS:
        raise InvalidOutput("no_citations")
    for paper_id, chunk_id in keys:
        if (paper_id, chunk_id) not in seen:
            raise InvalidOutput("unseen_citation")
        if paper_id != "NEW" and paper_id not in context.relevant_ids:
            raise InvalidOutput("unseen_citation")
    return keys


def clear_unused(raw: LabelOutput) -> dict:
    values = {
        "kind": raw.kind,
        "section_id": raw.section_id,
        "new_section_name": raw.new_section_name,
        "redundant_with_paper_id": raw.redundant_with_paper_id,
        "relationship": raw.relationship,
        "related_section_ids": list(raw.related_section_ids),
    }
    if raw.kind != "new_angle":
        values["new_section_name"] = None
    if raw.kind in {"new_angle", "not_relevant"}:
        values["section_id"] = None
    if raw.kind != "redundant":
        values["redundant_with_paper_id"] = None
    if raw.kind != "adds_to":
        values["relationship"] = None
    if raw.kind == "not_relevant":
        values["related_section_ids"] = []
    return values


def only_new_paper(keys) -> None:
    for paper_id, chunk_id in keys:
        if paper_id != "NEW":
            raise InvalidOutput("wrong_paper")


def check_section_name(name: str | None, context: LabelContext) -> str:
    name = " ".join((name or "").split())
    words = name.split()
    if not 1 <= len(words) <= MAX_NAME_WORDS or len(name) > MAX_NAME_CHARS:
        raise InvalidOutput("bad_section_name")
    for section in context.sections.values():
        if name_key(section.name) == name_key(name):
            raise InvalidOutput("bad_section_name")
    return name


def cites_paper(keys, paper_ids: set) -> bool:
    for paper_id, chunk_id in keys:
        if paper_id in paper_ids:
            return True
    return False


def check_addition(values: dict, keys, store: TrackerStore, context: LabelContext):
    section_id = values["section_id"]
    if section_id not in context.sections:
        raise InvalidOutput("bad_section")
    if values["relationship"] is None:
        raise InvalidOutput("no_relationship")
    members = set()
    for paper_id in context.relevant_ids:
        paper = store.get_paper(paper_id)
        if paper is not None and paper.primary_section_id == section_id:
            members.add(paper_id)
    if not cites_paper(keys, {"NEW"}) or not cites_paper(keys, members):
        raise InvalidOutput("missing_both_papers")


def check_redundant(values: dict, keys, store: TrackerStore, context: LabelContext):
    target_id = values["redundant_with_paper_id"]
    if target_id not in context.relevant_ids:
        raise InvalidOutput("bad_target")
    target = store.get_paper(target_id)
    if target is None or target.primary_section_id is None:
        raise InvalidOutput("bad_target")
    # the paper joins its target's section, whatever section the model named.
    values["section_id"] = target.primary_section_id
    related = []
    for section_id in values["related_section_ids"]:
        if section_id != target.primary_section_id:
            related.append(section_id)
    values["related_section_ids"] = related
    if not cites_paper(keys, {"NEW"}) or not cites_paper(keys, {target_id}):
        raise InvalidOutput("missing_both_papers")


def check_related(values: dict, context: LabelContext) -> None:
    related = values["related_section_ids"]
    if len(related) > MAX_RELATED or len(set(related)) != len(related):
        raise InvalidOutput("bad_related")
    for section_id in related:
        if section_id not in context.sections or section_id == values["section_id"]:
            raise InvalidOutput("bad_related")


def validate_classification(
    raw: LabelOutput,
    seen: SeenPassages,
    store: TrackerStore,
    context: LabelContext,
) -> Classification:
    if raw.kind not in context.kinds:
        raise InvalidOutput("wrong_kind")
    keys = check_citations(raw, seen, context)
    values = clear_unused(raw)
    if raw.kind == "new_angle":
        values["new_section_name"] = check_section_name(raw.new_section_name, context)
        only_new_paper(keys)
    elif raw.kind == "not_relevant":
        only_new_paper(keys)
    elif raw.kind == "adds_to":
        check_addition(values, keys, store, context)
    else:
        check_redundant(values, keys, store, context)
    check_related(values, context)
    reason = " ".join(raw.reason.split())
    if not reason:
        raise InvalidOutput("no_reason")
    values["reason"] = cut(reason, REASON_CHARS)
    citations = []
    for key in keys:
        citations.append(seen[key])
    values["citations"] = citations
    try:
        return Classification(**values)
    except ValidationError:
        raise InvalidOutput("bad_json") from None
