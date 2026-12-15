from hypothesis import strategies as st
from research_tracker.models import Card, Classification, Finding, PassageRef, Quote

names = st.text(
    alphabet=st.characters(blacklist_categories=("Cs", "Cc", "Zs", "Zl", "Zp")),
    min_size=1,
    max_size=30,
).filter(lambda s: bool(s.strip()))
references = st.builds(
    PassageRef,
    paper_id=st.one_of(st.just("NEW"), st.integers(1, 100)),
    chunk_id=st.sampled_from(["p1-c1", "page-α", "页面-2"]),
    pdf_page=st.integers(1, 20),
)


@st.composite
def cards(draw):
    ref = draw(references)
    findings = []
    reason = draw(names)
    if draw(st.booleans()):
        findings = [Finding(text=draw(names), passages=[ref])]
        reason = None
    return Card(
        title=draw(st.one_of(st.none(), names)),
        authors=draw(st.one_of(st.none(), st.lists(names, min_size=1, max_size=3))),
        year=draw(st.one_of(st.none(), st.integers(1000, 9999))),
        methods=draw(names),
        limitations=draw(names),
        findings=findings,
        no_findings_reason=reason,
        quotes=[
            Quote(
                text=draw(names),
                pdf_page=ref.pdf_page,
                status=draw(st.sampled_from(["verified", "not_found", "too_short"])),
            )
        ],
    )


@st.composite
def classifications(draw):
    kind = draw(st.sampled_from(["new_angle", "adds_to", "redundant", "not_relevant"]))
    values = {"kind": kind, "reason": draw(names), "citations": [draw(references)]}
    if kind == "new_angle":
        values["new_section_name"] = draw(names)
    elif kind == "adds_to":
        values.update(
            section_id=1,
            relationship=draw(
                st.sampled_from(["agrees", "contradicts", "extends", "unclear"])
            ),
            related_section_ids=[2],
        )
    elif kind == "redundant":
        values.update(section_id=1, redundant_with_paper_id=2)
    return Classification(**values)
