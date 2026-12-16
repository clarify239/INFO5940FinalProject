from hypothesis import given, settings, strategies as st
from research_tracker.models import PaperRecord
from research_tracker.storage.db import (
    INSERT_PAPER,
    Database,
    paper_from_row,
    paper_row,
)
from tests.u5_interface_persistence.strategies import cards, classifications, names

SETTINGS = settings(max_examples=100, derandomize=False, deadline=None)


@st.composite
def records(draw):
    label = draw(classifications())
    primary = None if label.kind == "not_relevant" else 1
    return PaperRecord(
        paper_id=draw(st.integers(1, 10_000)),
        display_name=draw(names),
        original_filename=draw(names),
        card=draw(cards()),
        classification=label,
        primary_section_id=primary,
    )


def fresh_database():
    database = Database(":memory:")
    database.execute("INSERT INTO trackers (question) VALUES (?)", ("Q?",))
    for name in ("One", "Two"):
        database.execute(
            "INSERT INTO sections (tracker_id, name) VALUES (?, ?)", (1, name)
        )
    return database


@SETTINGS
@given(records())
def test_paper_record_survives_a_row_round_trip(record):
    # pbt-02: what is saved is what comes back.
    database = fresh_database()
    database.execute(INSERT_PAPER, paper_row(record, 1, "f" * 64))
    row = database.execute("SELECT * FROM papers").fetchone()
    assert paper_from_row(row) == record
    database.close()


@SETTINGS
@given(records())
def test_kind_and_year_columns_always_match_the_json(record):
    # pbt-03: the filter columns never disagree with the stored card and label.
    database = fresh_database()
    database.execute(INSERT_PAPER, paper_row(record, 1, "f" * 64))
    row = database.execute("SELECT * FROM papers").fetchone()
    saved = paper_from_row(row)
    assert row["kind"] == saved.classification.kind
    assert row["year"] == saved.card.year
    database.close()
