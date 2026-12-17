from fastapi.testclient import TestClient
from research_tracker.main import create_app
from research_tracker.model_client.fake import FakeModelClient
from research_tracker.settings import load_settings
from tests.u5_interface_persistence.support import make_draft


def test_empty_page_and_script_escape(tmp_path):
    settings = load_settings({"data_dir": tmp_path}, env_file=None)
    app = create_app(settings, FakeModelClient())
    with TestClient(app, base_url="http://127.0.0.1") as client:
        response = client.post(
            "/trackers",
            data={"question": "<script>alert(1)</script>"},
            headers={"sec-fetch-site": "same-origin"},
            follow_redirects=False,
        )
        assert response.status_code == 303
        page = client.get("/")
        assert page.status_code == 200
        assert "<script>alert" not in page.text
        assert "&lt;script&gt;" in page.text
        assert "Upload a PDF to start." in page.text
        assert "poll.js" in page.text


def test_committed_card_page(tmp_path):
    settings = load_settings({"data_dir": tmp_path}, env_file=None)
    from research_tracker.storage.store import TrackerStore
    from tests.u5_interface_persistence.support import MemoryIndex

    index = MemoryIndex()
    store = TrackerStore(settings, passage_index=index)
    tracker_id = store.create_tracker("Question")
    store.commit(tracker_id, make_draft(name="safe"))
    store.close()

    app = create_app(settings, FakeModelClient())
    with TestClient(app, base_url="http://127.0.0.1") as client:
        page = client.get("/")
        assert page.status_code == 200
        assert "safe" in page.text
        assert "Synthetic method" in page.text
        assert "Open PDF at page 1" in page.text


# page content (frontend-components.md §3 to §5)

import re

from research_tracker.export import NO_PASSAGE, SCOPE_NOTE
from research_tracker.models import Quote
from research_tracker.quotes import (
    NO_VERIFIED_NOTE,
    NOT_FOUND_WARNING,
    TOO_SHORT_WARNING,
)
from research_tracker.storage.store import TrackerStore
from tests.u5_interface_persistence.support import MemoryIndex

FOOTER = (
    "PDF p. N means page N of the PDF file, which may differ from the page "
    "number printed in the paper."
)


def with_card(draft, **changes):
    return draft.model_copy(update={"card": draft.card.model_copy(update=changes)})


def seed(tmp_path, *drafts, index=None):
    """commit drafts through a real store (real Chroma unless index is given)."""
    settings = load_settings({"data_dir": tmp_path}, env_file=None)
    store = TrackerStore(settings, passage_index=index)
    tracker_id = store.create_tracker("Question")
    for draft in drafts:
        store.commit(tracker_id, draft)
    store.close()
    return settings


def page_for(settings):
    app = create_app(settings, FakeModelClient(), ollama_check=lambda: None)
    with TestClient(app, base_url="http://127.0.0.1") as client:
        response = client.get("/")
        assert response.status_code == 200
        return response.text


def test_create_tracker_page_form(tmp_path):
    settings = load_settings({"data_dir": tmp_path}, env_file=None)
    page = page_for(settings)
    assert 'action="/trackers"' in page
    assert 'method="post"' in page
    assert "required" in page
    assert 'maxlength="500"' in page


def test_empty_tracker_shows_header_and_upload_only(tmp_path):
    settings = seed(tmp_path)
    page = page_for(settings)
    assert "0 of 10 papers" in page
    assert 'href="/trackers/1/export"' in page
    assert SCOPE_NOTE in page
    assert 'id="pdf-file"' in page
    assert 'accept="application/pdf"' in page
    assert "Upload a PDF to start." in page
    assert "<h2>Overview</h2>" not in page
    assert "<h2>Coverage</h2>" not in page
    assert "Not relevant or relevance unclear" not in page
    assert FOOTER in page
    assert '"state": "idle"' in page or '"state":"idle"' in page


def test_tracker_page_sections_coverage_and_citations(tmp_path):
    draft = with_card(make_draft(name="one"), authors=["Smith, Jane"], year=2021)
    settings = seed(tmp_path, draft)
    page = page_for(settings)
    assert "1 of 10 papers" in page
    assert "Synthetic updated overview" in page
    assert "Total papers: 1" in page
    assert "Redundant papers: 0" in page
    assert "2021 to 2021" in page
    assert "Papers with unknown year: 0" in page
    assert 'id="section-1"' in page
    assert "Synthetic angle one (1 papers)" in page
    assert "No summary yet." in page
    assert "None." in page
    # citation tag, passage text and PDF link (US-16, US-17)
    assert "(Smith 2021, PDF p. 1)" in page
    assert '<a href="/papers/1/pdf#page=1" target="_blank" rel="noopener">' in page
    passage = make_draft().extracted.pages[0]
    assert f"<p>{passage}</p>" in page or passage[:40] in page
    assert NO_PASSAGE not in page
    assert "Smith, Jane" in page


def test_missing_passage_shows_unavailable(tmp_path):
    # committed with an in-memory index, then opened with real Chroma, so the
    # passage cannot be found
    settings = seed(tmp_path, make_draft(name="lost"), index=MemoryIndex())
    page = page_for(settings)
    assert NO_PASSAGE in page
    assert "Open PDF at page 1" in page


def test_unknown_metadata_shows_unavailable(tmp_path):
    draft = with_card(make_draft(name="bare"), authors=None, year=None)
    settings = seed(tmp_path, draft)
    page = page_for(settings)
    assert "<strong>Authors:</strong> unavailable" in page
    assert "<strong>Year:</strong> unavailable" in page
    assert "not known" in page
    assert "Papers with unknown year: 1" in page
    assert "(bare, PDF p. 1)" in page


def test_quote_statuses_and_no_verified_note(tmp_path):
    verified = make_draft(name="good")
    settings_dir = tmp_path
    not_verified = with_card(
        make_draft(name="bad", kind="adds_to", section_id=1, target=1),
        quotes=[
            Quote(
                text="A sentence that is not in the paper.",
                pdf_page=2,
                status="not_found",
            ),
            Quote(text="Short.", pdf_page=1, status="too_short"),
        ],
    )
    settings = seed(settings_dir, verified, not_verified)
    page = page_for(settings)
    good, bad = page.split('<details id="paper-2"', 1)
    assert "Verified on PDF p. 1" in good
    assert NO_VERIFIED_NOTE not in good
    assert bad.count('<p class="quote-status">Not verified</p>') == 2
    assert NOT_FOUND_WARNING.format(page=2, name="bad") in bad
    assert TOO_SHORT_WARNING in bad
    assert 'class="unverified"' in bad
    assert NO_VERIFIED_NOTE in bad
    assert '<a href="/papers/2/pdf#page=2">Open PDF at page 2</a>' in bad


def test_only_the_newest_card_is_open(tmp_path):
    first = make_draft(name="first")
    second = make_draft(name="second", kind="adds_to", section_id=1, target=1)
    settings = seed(tmp_path, first, second)
    page = page_for(settings)
    opening = dict(re.findall(r'<details id="paper-(\d+)"\s*([^>]*)>', page))
    assert opening == {"1": "", "2": "open"}
    assert "Synthetic angle first (2 papers)" in page
    assert page.index('id="paper-1"') < page.index('id="paper-2"')


def test_card_text_is_escaped(tmp_path):
    hostile = "<img src=x onerror=alert(1)>"
    draft = with_card(
        make_draft(name="hostile"),
        title=hostile,
        methods=hostile,
        limitations=hostile,
    )
    settings = seed(tmp_path, draft)
    page = page_for(settings)
    assert hostile not in page
    assert "&lt;img src=x onerror=alert(1)&gt;" in page


# label evidence grouped by paper (frontend-components.md §4, US-18)

from types import SimpleNamespace

from hypothesis import given, settings as hypothesis_settings, strategies as st

from research_tracker.models import PassageRef
from research_tracker.web.views import group_evidence


def labelled(paper_id, refs):
    return SimpleNamespace(
        paper_id=paper_id, classification=SimpleNamespace(citations=refs)
    )


def ref(paper_id, chunk="p1-c1", page=1):
    return PassageRef(paper_id=paper_id, chunk_id=chunk, pdf_page=page)


def test_group_evidence_puts_this_paper_first_then_by_id():
    refs = [ref(5), ref(3, "p2-c1", 2), ref(1), ref(3), ref(5, "p3-c1", 3)]
    names = {1: "Alpha", 3: "This one", 5: "Echo"}
    groups = group_evidence(labelled(3, refs), names)
    assert [(paper_id, name) for paper_id, name, _ in groups] == [
        (3, "This one"),
        (1, "Alpha"),
        (5, "Echo"),
    ]
    assert groups[0][2] == [ref(3, "p2-c1", 2), ref(3)]
    assert groups[2][2] == [ref(5), ref(5, "p3-c1", 3)]


def test_group_evidence_with_only_other_papers_and_unknown_name():
    groups = group_evidence(labelled(4, [ref(2), ref(9)]), {2: "Beta"})
    assert [(paper_id, name) for paper_id, name, _ in groups] == [
        (2, "Beta"),
        (9, "Paper 9"),
    ]


@hypothesis_settings(deadline=None)
@given(
    own=st.integers(1, 6),
    refs=st.lists(
        st.builds(
            ref,
            st.integers(1, 6),
            st.sampled_from(["p1-c1", "p2-c1", "p3-c2"]),
            st.integers(1, 3),
        ),
        min_size=1,
        max_size=12,
    ),
)
def test_group_evidence_partitions_citations(own, refs):
    groups = group_evidence(labelled(own, refs), {})
    ids = [paper_id for paper_id, _, _ in groups]
    # each paper appears once; this paper first if cited, the rest ascending
    assert len(ids) == len(set(ids))
    others = [paper_id for paper_id in ids if paper_id != own]
    assert others == sorted(others)
    if own in ids:
        assert ids[0] == own
    # every citation lands in its own paper's group, in the original order
    for paper_id, _, group in groups:
        assert group == [r for r in refs if r.paper_id == paper_id]
    assert sum(len(group) for _, _, group in groups) == len(refs)


def evidence_of(page, paper_id):
    """the label-evidence block of one card."""
    card = page.split(f'<details id="paper-{paper_id}"', 1)[1]
    return card.split('class="label-evidence"', 1)[1].split("<h3>Findings</h3>", 1)[0]


def test_card_shows_label_evidence_grouped_by_paper(tmp_path):
    first = with_card(make_draft(name="first"), authors=["Ames, A."], year=2019)
    second = with_card(
        make_draft(name="second", kind="adds_to", section_id=1, target=1),
        authors=["Baker, B."],
        year=2020,
    )
    third = make_draft(name="third", kind="adds_to", section_id=1, target=1)
    # cite paper 2, then this paper, then paper 1: the page must show this
    # paper's group first, then papers 1 and 2 in ID order
    citations = [
        PassageRef(paper_id=2, chunk_id="p1-c1", pdf_page=1),
        PassageRef(paper_id="NEW", chunk_id="p1-c1", pdf_page=1),
        PassageRef(paper_id=1, chunk_id="p1-c1", pdf_page=1),
    ]
    third = third.model_copy(
        update={
            "classification": third.classification.model_copy(
                update={"citations": citations}
            ),
            "card": third.card.model_copy(
                update={"authors": ["Cole, C."], "year": 2021}
            ),
        }
    )
    settings = seed(tmp_path, first, second, third)
    page = page_for(settings)

    evidence = evidence_of(page, 3)
    headings = re.findall(
        r'<div class="evidence-group" data-paper-id="(\d+)">\s*<h4>([^<]*)</h4>',
        evidence,
    )
    assert headings == [
        ("3", "third (this paper)"),
        ("1", "first"),
        ("2", "second"),
    ]
    groups = evidence.split('<div class="evidence-group"')[1:]
    assert "(Cole 2021, PDF p. 1)" in groups[0]
    assert "/papers/3/pdf#page=1" in groups[0]
    assert "(Ames 2019, PDF p. 1)" in groups[1]
    assert "/papers/1/pdf#page=1" in groups[1]
    assert "(Baker 2020, PDF p. 1)" in groups[2]
    assert "/papers/2/pdf#page=1" in groups[2]
    passage = make_draft().extracted.pages[0][:40]
    assert all(passage in group for group in groups)

    # an "Adds to" label shows both papers' passages, grouped (US-18 criterion 2)
    evidence = evidence_of(page, 2)
    headings = re.findall(r'data-paper-id="(\d+)">\s*<h4>([^<]*)</h4>', evidence)
    assert headings == [("2", "second (this paper)"), ("1", "first")]

    # a new-angle label citing only itself has a single group
    evidence = evidence_of(page, 1)
    headings = re.findall(r'data-paper-id="(\d+)">\s*<h4>([^<]*)</h4>', evidence)
    assert headings == [("1", "first (this paper)")]


def test_evidence_group_names_are_escaped(tmp_path):
    hostile = "<b>bold</b>"
    settings = seed(tmp_path, with_card(make_draft(name="x"), title=hostile))
    evidence = evidence_of(page_for(settings), 1)
    assert "<h4>&lt;b&gt;bold&lt;/b&gt; (this paper)</h4>" in evidence
