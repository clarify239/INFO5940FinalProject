from hypothesis import strategies as st

page_text = st.text(
    alphabet=st.characters(blacklist_categories=("Cs",)), min_size=0, max_size=2500
)
pages = st.lists(page_text, min_size=0, max_size=5)
