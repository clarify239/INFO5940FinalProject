import pytest
from research_tracker.quotes import check_quote

PAGES = [
    "Students who reviewed their notes weekly scored higher on the final exam. "
    "The study design was simple and the results were clear.",
    "The experi-\nment used a self-\nreport survey of ﬁfty “active” "
    "learners. Scores fell by -5% over the eight week trial period.",
    "Notes taken by hand were longer than notes typed on a laptop "
    "during every lecture we observed.",
]
QUOTE = "Students who reviewed their notes weekly scored higher"


def check(quote, page):
    return check_quote(quote, PAGES, page, 8)


def test_seven_words_is_too_short():
    assert check("Students who reviewed their notes weekly scored", 1) == "too_short"


def test_eight_words_is_verified():
    assert check(QUOTE, 1) == "verified"


def test_empty_quote_is_too_short():
    assert check("", 1) == "too_short"
    assert check("   ", 1) == "too_short"


def test_too_short_is_checked_before_page_range():
    assert check("too short", 99) == "too_short"


def test_line_break_hyphenation():
    assert check("The experiment used a self-report survey of fifty", 2) == "verified"


def test_ligature_curly_quotes_and_case():
    assert check('used a SELF-REPORT survey of fifty "active" learners', 2) == (
        "verified"
    )


def test_quote_across_page_break_is_not_found():
    quote = "notes typed on a laptop during every lecture we observed. Students who"
    assert check(quote, 3) == "not_found"
    assert check(quote, 1) == "not_found"


def test_right_quote_on_wrong_page():
    assert check(QUOTE, 2) == "not_found"
    assert check(QUOTE, 3) == "not_found"


@pytest.mark.parametrize("page", [0, -1, 4, 100])
def test_page_out_of_range(page):
    assert check(QUOTE, page) == "not_found"


def test_minus_sign_must_match():
    assert check("Scores fell by -5% over the eight week trial period", 2) == (
        "verified"
    )
    assert check("Scores fell by 5% over the eight week trial period", 2) == (
        "not_found"
    )


def test_partial_word_does_not_match():
    assert check("The study design was simple and the result", 1) == "not_found"
    assert check("The study design was simple and the results", 1) == "verified"


def test_whitespace_differences_ignored():
    assert check("Students  who\nreviewed their\tnotes weekly scored higher", 1) == (
        "verified"
    )
