import json
from pathlib import Path
from pydantic import ValidationError, model_validator
from research_tracker.models import (
    LabelKind,
    Nonblank,
    PaperRecord,
    Record,
    Relationship,
)

TARGET_RATE = 0.8


class LabelFileError(ValueError):
    """a plain message about a problem in the team's label file."""


class ExpectedLabel(Record):
    filename: Nonblank
    kind: LabelKind
    relationship: Relationship | None = None
    with_filename: Nonblank | None = None
    note: str | None = None


class LabelFile(Record):
    question: Nonblank
    papers: list[ExpectedLabel]

    @model_validator(mode="after")
    def check_entries(self):
        if not 1 <= len(self.papers) <= 10:
            raise ValueError("the file must list 1 to 10 papers")
        earlier = []
        for number, entry in enumerate(self.papers, start=1):
            where = f"paper {number} ({entry.filename})"
            if not entry.filename.lower().endswith(".pdf"):
                raise ValueError(f"{where}: the filename must end in .pdf")
            if entry.filename in earlier:
                raise ValueError(f"{where}: the filename is listed twice")
            if entry.relationship is not None and entry.kind != "adds_to":
                raise ValueError(f"{where}: only adds_to papers have a relationship")
            if entry.with_filename is not None:
                if entry.kind not in ("adds_to", "redundant"):
                    raise ValueError(f"{where}: with_filename is not allowed here")
                if entry.with_filename not in earlier:
                    raise ValueError(
                        f"{where}: with_filename must name an earlier paper in the file"
                    )
            if entry.kind == "redundant" and entry.with_filename is None:
                raise ValueError(f"{where}: a redundant paper needs with_filename")
            earlier.append(entry.filename)
        return self


def load_labels(path: Path) -> LabelFile:
    if not path.exists():
        raise LabelFileError(f"The label file {path} does not exist.")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise LabelFileError(f"The label file {path} cannot be read: {error}") from None
    try:
        return LabelFile.model_validate(data)
    except ValidationError as error:
        first = error.errors()[0]
        reason = first["msg"].removeprefix("Value error, ")
        place = ".".join(str(part) for part in first["loc"])
        if place and not reason.startswith("paper"):
            reason = f"{place}: {reason}"
        raise LabelFileError(f"The label file has a problem. {reason}") from None


class LabelRow(Record):
    filename: Nonblank
    expected_kind: LabelKind
    actual_kind: LabelKind | None = None
    match: bool
    notes: list[str]


class LabelResult(Record):
    rows: list[LabelRow]
    matched: int
    total: int
    rate: float
    meets_target: bool


def label_agreement(
    labels: list[ExpectedLabel], papers: list[PaperRecord]
) -> LabelResult:
    by_file = {}
    names = {}
    for paper in papers:
        by_file[paper.original_filename] = paper
        names[paper.paper_id] = paper.original_filename
    rows = []
    for expected in labels:
        paper = by_file.get(expected.filename)
        if paper is None:
            notes = ["The paper was not saved."]
            rows.append(
                LabelRow(
                    filename=expected.filename,
                    expected_kind=expected.kind,
                    match=False,
                    notes=notes,
                )
            )
            continue
        actual = paper.classification
        notes = []
        if expected.relationship and actual.relationship != expected.relationship:
            notes.append(
                f"relationship: expected {expected.relationship}, "
                f"app said {actual.relationship}"
            )
        if expected.kind == "redundant" and actual.kind == "redundant":
            target = names.get(actual.redundant_with_paper_id, "an unknown paper")
            if target != expected.with_filename:
                notes.append(
                    f"redundant target: expected {expected.with_filename}, "
                    f"app said {target}"
                )
        rows.append(
            LabelRow(
                filename=expected.filename,
                expected_kind=expected.kind,
                actual_kind=actual.kind,
                match=actual.kind == expected.kind,
                notes=notes,
            )
        )
    matched = sum(1 for row in rows if row.match)
    total = len(rows)
    rate = matched / total if total else 0.0
    return LabelResult(
        rows=rows,
        matched=matched,
        total=total,
        rate=rate,
        meets_target=total > 0 and rate >= TARGET_RATE,
    )
