from hypothesis import given, strategies as st
from research_tracker.quotes import check_quote, normalize
from tests.u2_paper_cards.strategies import (
    any_text,
    page_with_run,
    pages_with_unique_runs,
    spaced,
    words,
)


@given(any_text)
def test_normalize_is_idempotent(text):
    once = normalize(text)
    assert normalize(once) == once


@given(any_text)
def test_normalize_has_single_inner_spaces(text):
    result = normalize(text)
    assert result == result.strip()
    assert "  " not in result
    assert result == " ".join(result.split())


@given(st.data(), st.lists(words, max_size=20))
def test_extra_whitespace_does_not_change_normalize(data, items):
    assert normalize(data.draw(spaced(items))) == normalize(" ".join(items))


@given(st.data(), page_with_run())
def test_run_from_page_is_verified(data, value):
    page_words, run = value
    page = data.draw(spaced(page_words))
    assert check_quote(" ".join(run), [page], 1, 8) == "verified"


@given(st.lists(words, max_size=7), st.integers(-5, 5))
def test_under_eight_words_is_too_short(items, page_number):
    assert check_quote(" ".join(items), ["any page"], page_number, 8) == "too_short"


@given(
    st.lists(words, min_size=8, max_size=12),
    st.integers(1, 4),
    st.one_of(st.integers(-10, 0), st.integers(5, 50)),
)
def test_page_out_of_range_is_not_found(items, page_count, page_number):
    quote = " ".join(items)
    pages = [quote] * page_count
    assert page_number < 1 or page_number > page_count
    assert check_quote(quote, pages, page_number, 8) == "not_found"


@given(st.data(), page_with_run())
def test_verified_quote_survives_whitespace_changes(data, value):
    page_words, run = value
    page = " ".join(page_words)
    assert check_quote(" ".join(run), [page], 1, 8) == "verified"
    respaced = data.draw(spaced(run))
    assert check_quote(respaced, [page], 1, 8) == "verified"


@given(st.data(), pages_with_unique_runs())
def test_quote_is_only_verified_on_its_own_page(data, value):
    pages, source, run = value
    texts = []
    for page_words in pages:
        texts.append(data.draw(spaced(page_words)))
    quote = " ".join(run)
    for number in range(1, len(texts) + 1):
        expected = "verified" if number == source else "not_found"
        assert check_quote(quote, texts, number, 8) == expected
