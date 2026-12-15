from hypothesis import strategies as st

any_text = st.text(alphabet=st.characters(blacklist_categories=("Cs",)), max_size=80)
words = st.text(
    alphabet=st.characters(whitelist_categories=("Ll", "Lu", "Nd")),
    min_size=1,
    max_size=8,
)
separators = st.sampled_from([" ", "  ", "\n", "\t", " \n ", "\r\n"])


@st.composite
def spaced(draw, items):
    text = items[0] if items else ""
    for item in items[1:]:
        text += draw(separators) + item
    return text


@st.composite
def page_with_run(draw):
    page_words = draw(st.lists(words, min_size=8, max_size=40))
    length = draw(st.integers(8, len(page_words)))
    start = draw(st.integers(0, len(page_words) - length))
    return page_words, page_words[start : start + length]


@st.composite
def pages_with_unique_runs(draw):
    count = draw(st.integers(2, 4))
    pages = []
    for number in range(1, count + 1):
        tag = f"q{number}z"
        page_words = []
        for word in draw(st.lists(words, min_size=8, max_size=20)):
            page_words.append(word + tag)
        pages.append(page_words)
    source = draw(st.integers(1, count))
    page_words = pages[source - 1]
    length = draw(st.integers(8, len(page_words)))
    start = draw(st.integers(0, len(page_words) - length))
    return pages, source, page_words[start : start + length]
