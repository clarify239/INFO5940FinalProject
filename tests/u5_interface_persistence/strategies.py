"""u5 generators, built on the u0 and u4 ones. lone surrogates are left out (known limitation)."""

from hypothesis import strategies as st
from research_tracker.models import Card, PaperRecord
from tests.u0_foundation.strategies import cards, classifications, names
from tests.u4_summaries_integration.strategies import (
    KINDS,
    make_record,
    make_sections,
    worlds,
)

__all__ = [
    "KINDS",
    "any_text",
    "cards",
    "classifications",
    "make_record",
    "make_sections",
    "names",
    "tagged_papers",
    "worlds",
]

# any text a browser or a model could send, except lone surrogates.
any_text = st.text(alphabet=st.characters(blacklist_categories=("Cs",)), max_size=300)


@st.composite
def tagged_papers(draw):
    """a paper whose authors, year and title are arbitrary, for citation tags."""
    card = draw(cards())
    authors = draw(st.one_of(st.none(), st.lists(any_text, min_size=1, max_size=3)))
    authors = [author for author in authors or [] if author.strip()] or None
    card = Card.model_validate(card.model_dump() | {"authors": authors})
    return PaperRecord(
        paper_id=1,
        display_name=draw(names),
        original_filename="paper.pdf",
        card=card,
        classification=draw(classifications()),
        primary_section_id=1,
    )
