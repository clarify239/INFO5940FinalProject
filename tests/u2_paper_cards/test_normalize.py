import pytest
from research_tracker.quotes import normalize


def test_line_break_hyphen_is_joined():
    assert normalize("the experi-\nment showed") == "the experiment showed"


def test_line_break_hyphen_with_spaces_and_windows_breaks():
    assert normalize("experi-  \r\n  ment") == "experiment"


def test_compound_split_at_line_break_matches_hyphenated_form():
    assert normalize("self-\nreport") == normalize("self-report") == "selfreport"


def test_chained_compound():
    assert normalize("state-of-the-art") == "stateoftheart"


def test_ligature_and_curly_quotes():
    assert normalize("\ufb01nding \u201cit\u2019s\u201d") == 'finding "it\'s"'


def test_case_folding():
    assert normalize("The RESULTS") == "the results"


def test_soft_hyphen_removed():
    assert normalize("exam\u00adple") == "example"


@pytest.mark.parametrize(
    "text, expected",
    [
        ("fell by -5%", "fell by -5%"),
        ("fell by \u22125%", "fell by -5%"),
        ("from 1990\u20132000", "from 1990-2000"),
        ("results \u2014 however", "results - however"),
        ("COVID-19 cases", "covid-19 cases"),
    ],
)
def test_minus_signs_ranges_and_dashes_kept(text, expected):
    assert normalize(text) == expected


def test_whitespace_collapsed_and_stripped():
    assert normalize("  one\t\ttwo \n three  ") == "one two three"


def test_empty_text():
    assert normalize("") == ""
