from typing import Annotated, Literal, Self
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictInt,
    StringConstraints,
    field_validator,
    model_validator,
)

PositiveID = Annotated[StrictInt, Field(gt=0)]
Nonblank = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Digest = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
PaperIdentity = PositiveID | Literal["NEW"]
QuoteStatus = Literal["verified", "not_found", "too_short"]
LabelKind = Literal["new_angle", "adds_to", "redundant", "not_relevant"]
Relationship = Literal["agrees", "contradicts", "extends", "unclear"]


class Record(BaseModel):
    model_config = ConfigDict(
        extra="forbid", validate_assignment=True, allow_inf_nan=False
    )


class ExtractedPdf(Record):
    sha256: Digest
    original_filename: Nonblank
    data: bytes = Field(exclude=True)
    pages: list[str] = Field(min_length=1)


class Chunk(Record):
    chunk_id: Nonblank
    pdf_page: PositiveID
    text: str
    start_offset: Annotated[StrictInt, Field(ge=0)]
    end_offset: Annotated[StrictInt, Field(ge=0)]

    @model_validator(mode="after")
    def valid_span(self) -> Self:
        if (
            self.end_offset < self.start_offset
            or len(self.text) != self.end_offset - self.start_offset
        ):
            raise ValueError("chunk offsets must describe its text length")
        return self


class PassageRef(Record):
    model_config = ConfigDict(extra="forbid", frozen=True)
    paper_id: PaperIdentity
    chunk_id: Nonblank
    pdf_page: PositiveID


class Passage(PassageRef):
    display_name: Nonblank
    text: str


class RawQuote(Record):
    text: Nonblank
    pdf_page: PositiveID


class Quote(RawQuote):
    status: QuoteStatus
    replaced: bool = False


class Finding(Record):
    text: Nonblank
    passages: list[PassageRef] = Field(min_length=1)


class Metadata(Record):
    title: Nonblank | None = None
    authors: list[Nonblank] | None = None
    year: Annotated[StrictInt, Field(ge=1000, le=9999)] | None = None

    @field_validator("title", "authors", "year", mode="before")
    @classmethod
    def missing_metadata(cls, value):
        if isinstance(value, str) and (
            not value.strip() or value.strip().lower() == "unavailable"
        ):
            return None
        if value == []:
            return None
        return value


class CardBody(Metadata):
    methods: Nonblank
    limitations: Nonblank
    findings: list[Finding] = Field(max_length=5)
    no_findings_reason: Nonblank | None = None

    @field_validator("methods", "limitations")
    @classmethod
    def stated_text(cls, value: str) -> str:
        if value.lower() == "unavailable":
            raise ValueError("write 'Not stated in the paper' instead of unavailable")
        return value

    @model_validator(mode="after")
    def findings_or_reason(self) -> Self:
        if not self.findings and self.no_findings_reason is None:
            raise ValueError("a card with no findings needs a reason")
        if self.findings and self.no_findings_reason is not None:
            raise ValueError("a card with findings cannot have a no-findings reason")
        return self


class CardOutput(CardBody):
    quotes: list[RawQuote] = Field(min_length=1, max_length=2)


class Card(CardBody):
    quotes: list[Quote] = Field(min_length=1, max_length=2)


class ClassificationOutput(Record):
    kind: LabelKind
    section_id: PositiveID | None = None
    new_section_name: Nonblank | None = None
    redundant_with_paper_id: PositiveID | None = None
    relationship: Relationship | None = None
    related_section_ids: list[PositiveID] = Field(default_factory=list)
    reason: Nonblank
    citations: list[PassageRef] = Field(min_length=1)

    @model_validator(mode="after")
    def label_shape(self) -> Self:
        if self.kind == "new_angle":
            self._check_new()
        elif self.kind == "adds_to":
            self._check_addition()
        elif self.kind == "redundant":
            self._check_redundant()
        else:
            self._check_unrelated()
        if len(set(self.related_section_ids)) != len(self.related_section_ids):
            raise ValueError("secondary sections must be distinct")
        if self.section_id in self.related_section_ids:
            raise ValueError("secondary sections must differ from the primary")
        return self

    def _check_new(self):
        if self.new_section_name is None:
            raise ValueError("new angle requires a new-section name")
        if self.section_id is not None or self.redundant_with_paper_id is not None:
            raise ValueError("new angle cannot target an existing section or paper")
        if self.relationship is not None:
            raise ValueError("new angle cannot have an addition relationship")

    def _check_addition(self):
        if self.section_id is None or self.relationship is None:
            raise ValueError("addition requires an existing section and relationship")
        if (
            self.new_section_name is not None
            or self.redundant_with_paper_id is not None
        ):
            raise ValueError(
                "addition cannot create a section or name a redundant target"
            )

    def _check_redundant(self):
        if self.section_id is None or self.redundant_with_paper_id is None:
            raise ValueError("redundancy requires a section and target paper")
        if self.new_section_name is not None or self.relationship is not None:
            raise ValueError(
                "redundancy cannot create a section or have an addition relationship"
            )

    def _check_unrelated(self):
        if self.section_id is not None or self.new_section_name is not None:
            raise ValueError("not-relevant papers have no section")
        if self.redundant_with_paper_id is not None or self.relationship is not None:
            raise ValueError("not-relevant papers have no target or relationship")
        if self.related_section_ids:
            raise ValueError("not-relevant papers have no secondary sections")


class Classification(ClassificationOutput):
    """construct only after owner validates retrieved evidence and store targets."""


class Section(Record):
    section_id: PositiveID
    name: Nonblank
    summary: str = ""


class Tracker(Record):
    tracker_id: PositiveID
    question: Nonblank
    overview: str = ""


class TrackerUpdate(Record):
    new_section: Nonblank | None = None
    updated_section_id: PositiveID | None = None
    section_summary: str = ""
    overview: str
    citations: list[PassageRef] = Field(default_factory=list)

    @model_validator(mode="after")
    def one_target(self) -> Self:
        if self.new_section is not None and self.updated_section_id is not None:
            raise ValueError("cannot create and update a section together")
        return self


class PaperDraft(Record):
    extracted: ExtractedPdf
    chunks: list[Chunk]
    chunk_embeddings: list[list[float]]
    card_embedding: list[float]
    card: Card
    classification: Classification
    tracker_update: TrackerUpdate


class PaperRecord(Record):
    paper_id: PositiveID
    display_name: Nonblank
    original_filename: Nonblank
    card: Card
    classification: Classification
    primary_section_id: PositiveID | None


class Coverage(Record):
    section_counts: dict[int, Annotated[StrictInt, Field(ge=0)]] = Field(
        default_factory=dict
    )
    redundant_count: Annotated[StrictInt, Field(ge=0)] = 0
    total_count: Annotated[StrictInt, Field(ge=0)] = 0
    earliest_year: int | None = None
    latest_year: int | None = None
    unknown_year_count: Annotated[StrictInt, Field(ge=0)] = 0


class Notice(Record):
    notice_id: PositiveID
    original_filename: Nonblank


class JobStatus(Record):
    state: Literal["idle", "processing", "done", "failed"] = "idle"
    step: str | None = None
    original_filename: str | None = None
    error: str | None = None
    paper_id: PositiveID | None = None
    detail: str | None = None


class TrackerView(Record):
    tracker: Tracker
    sections: list[Section]
    papers: list[PaperRecord]
    not_relevant: list[PaperRecord]
    coverage: Coverage
    notices: list[Notice]


class TimingRecord(Record):
    step: Nonblank
    elapsed_seconds: Annotated[float, Field(ge=0)]
    model_name: Nonblank
    configuration: dict[str, str | int | float | bool]
    paper_label: Nonblank | None = None
