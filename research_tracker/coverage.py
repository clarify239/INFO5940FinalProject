from research_tracker.models import Coverage, PaperRecord, Section


def compute_coverage(papers: list[PaperRecord], sections: list[Section]) -> Coverage:
    counts = {}
    for section in sections:
        counts[section.section_id] = 0
    redundant = 0
    unknown = 0
    years = []
    for paper in papers:
        section_id = paper.primary_section_id
        if section_id is not None:
            if section_id not in counts:
                raise ValueError("a paper names a section that does not exist")
            counts[section_id] += 1
        if paper.classification.kind == "redundant":
            redundant += 1
        if paper.card.year is None:
            unknown += 1
        else:
            years.append(paper.card.year)
    return Coverage(
        section_counts=counts,
        redundant_count=redundant,
        total_count=len(papers),
        earliest_year=min(years) if years else None,
        latest_year=max(years) if years else None,
        unknown_year_count=unknown,
    )
