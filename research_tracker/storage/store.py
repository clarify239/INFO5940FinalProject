"""the real tracker store: sqlite, files and u1's chroma index behind one class."""

from datetime import datetime, timezone
import logging
from pathlib import Path
import threading
from research_tracker.export import cited_passages, render_markdown
from research_tracker.models import (
    Notice,
    PaperDraft,
    PaperRecord,
    Passage,
    Section,
    TimingRecord,
    Tracker,
    TrackerView,
)
from research_tracker.settings import Settings
from research_tracker.storage import rules
from research_tracker.storage.contracts import PassageIndex
from research_tracker.storage.db import (
    INSERT_PAPER,
    Database,
    notice_from_row,
    paper_from_row,
    paper_row,
    section_from_row,
    tracker_from_row,
)
from research_tracker.storage.files import Files
from research_tracker.timing import format_record

log = logging.getLogger(__name__)


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def copy_draft(draft: PaperDraft) -> PaperDraft:
    # the pdf bytes are left out of ordinary serialization, so carry them over.
    data = draft.model_dump()
    data["extracted"]["data"] = draft.extracted.data
    return PaperDraft.model_validate(data)


class TrackerStore:
    def __init__(
        self, settings: Settings, *, passage_index: PassageIndex | None = None
    ) -> None:
        self.settings = settings
        self.files = Files(settings.data_dir)
        self.files.create_folders()
        self.db = Database(self.files.database_path)
        if passage_index is None:
            from research_tracker.storage.passages import PassageIndex as ChromaIndex

            passage_index = ChromaIndex(self.files.chroma_dir)
        self.index = passage_index
        # only one commit or cleanup runs at a time, so a chosen paper id stays free.
        self._commit_lock = threading.Lock()

    def close(self) -> None:
        self.db.close()

    # tracker

    def create_tracker(self, question: str) -> int:
        with self.db.transaction() as connection:
            if connection.execute("SELECT 1 FROM trackers").fetchone():
                raise ValueError("only one tracker is supported")
            cursor = connection.execute(
                "INSERT INTO trackers (question) VALUES (?)", (question,)
            )
            return cursor.lastrowid

    def get_tracker(self) -> Tracker | None:
        row = self.db.execute(
            "SELECT * FROM trackers ORDER BY tracker_id LIMIT 1"
        ).fetchone()
        return tracker_from_row(row) if row else None

    def get_tracker_by_id(self, tracker_id: int) -> Tracker | None:
        row = self.db.execute(
            "SELECT * FROM trackers WHERE tracker_id = ?", (tracker_id,)
        ).fetchone()
        return tracker_from_row(row) if row else None

    def _require(self, tracker_id: int) -> Tracker:
        tracker = self.get_tracker_by_id(tracker_id)
        if tracker is None:
            raise ValueError("tracker does not exist")
        return tracker

    # committed reads

    def paper_count(self, tracker_id: int) -> int:
        self._require(tracker_id)
        return self.db.execute(
            "SELECT count(*) FROM papers WHERE tracker_id = ?", (tracker_id,)
        ).fetchone()[0]

    def paper_exists(self, tracker_id: int, sha256: str) -> bool:
        self._require(tracker_id)
        row = self.db.execute(
            "SELECT 1 FROM papers WHERE tracker_id = ? AND sha256 = ?",
            (tracker_id, sha256),
        ).fetchone()
        return row is not None

    def list_sections(self, tracker_id: int) -> list[Section]:
        self._require(tracker_id)
        rows = self.db.execute(
            "SELECT * FROM sections WHERE tracker_id = ? ORDER BY section_id",
            (tracker_id,),
        )
        return [section_from_row(row) for row in rows]

    def list_papers(self, tracker_id: int) -> list[PaperRecord]:
        self._require(tracker_id)
        rows = self.db.execute(
            "SELECT * FROM papers WHERE tracker_id = ? ORDER BY paper_id",
            (tracker_id,),
        )
        return [paper_from_row(row) for row in rows]

    def get_paper(self, paper_id: int) -> PaperRecord | None:
        row = self.db.execute(
            "SELECT * FROM papers WHERE paper_id = ?", (paper_id,)
        ).fetchone()
        return paper_from_row(row) if row else None

    def get_pages(self, paper_id: int) -> list[str]:
        if self.get_paper(paper_id) is None:
            raise ValueError("paper does not exist")
        rows = self.db.execute(
            "SELECT text FROM pages WHERE paper_id = ? ORDER BY pdf_page", (paper_id,)
        )
        return [row["text"] for row in rows]

    def relevant_paper_ids(self, tracker_id: int) -> set[int]:
        self._require(tracker_id)
        rows = self.db.execute(
            "SELECT paper_id FROM papers "
            "WHERE tracker_id = ? AND primary_section_id IS NOT NULL",
            (tracker_id,),
        )
        return {row["paper_id"] for row in rows}

    def _all_relevant_ids(self) -> set[int]:
        rows = self.db.execute(
            "SELECT paper_id FROM papers WHERE primary_section_id IS NOT NULL"
        )
        return {row["paper_id"] for row in rows}

    def similar_cards(
        self, embedding: list[float], allowed: set[int], k: int
    ) -> list[PaperRecord]:
        eligible = self._all_relevant_ids() & set(allowed)
        if k < 1 or not eligible:
            return []
        paper_ids = self.index.similar_paper_ids(embedding, eligible, k)
        return [self.get_paper(paper_id) for paper_id in paper_ids]

    def search_passages(
        self, embedding: list[float], allowed: set[int], k: int
    ) -> list[Passage]:
        eligible = self._all_relevant_ids() & set(allowed)
        if k < 1 or not eligible:
            return []
        return self.index.search(embedding, eligible, k)

    def get_passage(self, paper_id: int, chunk_id: str) -> Passage | None:
        if self.get_paper(paper_id) is None:
            return None
        return self.index.get_passage(paper_id, chunk_id)

    def list_notices(self, tracker_id: int) -> list[Notice]:
        rows = self.db.execute(
            "SELECT * FROM jobs WHERE tracker_id = ? AND state = 'interrupted' "
            "ORDER BY job_id",
            (tracker_id,),
        )
        return [notice_from_row(row) for row in rows]

    def tracker_view(self, tracker_id: int) -> TrackerView:
        tracker = self._require(tracker_id)
        return rules.build_tracker_view(
            tracker,
            self.list_sections(tracker_id),
            self.list_papers(tracker_id),
            self.list_notices(tracker_id),
        )

    def pdf_path(self, paper_id: int) -> Path | None:
        row = self.db.execute(
            "SELECT sha256 FROM papers WHERE paper_id = ?", (paper_id,)
        ).fetchone()
        if row is None:
            return None
        path = self.files.pdf_path(row["sha256"])
        if not path.is_file():
            log.warning(
                "the pdf for paper %s is missing from the data folder", paper_id
            )
            return None
        return path

    # the all-or-nothing save

    def _next_paper_id(self) -> int:
        row = self.db.execute(
            "SELECT max(paper_id) FROM ("
            "SELECT paper_id FROM papers UNION ALL SELECT paper_id FROM staged_papers)"
        ).fetchone()
        return (row[0] or 0) + 1

    def commit(self, tracker_id: int, draft: PaperDraft) -> PaperRecord:
        with self._commit_lock:
            return self._commit(tracker_id, draft)

    def _commit(self, tracker_id: int, draft: PaperDraft) -> PaperRecord:
        # 1. check everything before writing anything.
        self._require(tracker_id)
        draft = copy_draft(draft)
        sha256 = draft.extracted.sha256
        if self.paper_count(tracker_id) >= self.settings.max_papers:
            raise ValueError("paper limit reached")
        if self.paper_exists(tracker_id, sha256):
            raise ValueError("duplicate PDF")
        chunks = rules.check_chunks(draft)
        saved_sections = {s.section_id: s for s in self.list_sections(tracker_id)}
        papers = {p.paper_id: p for p in self.list_papers(tracker_id)}
        sections = dict(saved_sections)
        primary = rules.place(draft.classification, draft.tracker_update, sections)
        rules.check_targets(draft.classification, primary, saved_sections, papers)
        paper_id = self._next_paper_id()
        draft = rules.resolve_draft(draft, paper_id, chunks, self.get_passage, papers)
        record = PaperRecord(
            paper_id=paper_id,
            display_name=rules.display_name(
                draft.card, draft.extracted.original_filename
            ),
            original_filename=draft.extracted.original_filename,
            card=draft.card,
            classification=draft.classification,
            primary_section_id=primary,
        )
        # 2. reserve the id, so start-up cleanup can find anything written below.
        with self.db.transaction() as connection:
            connection.execute(
                "INSERT INTO staged_papers (paper_id, tracker_id, sha256, staged_at) "
                "VALUES (?, ?, ?, ?)",
                (paper_id, tracker_id, sha256, now()),
            )
        try:
            # 3. files and chroma, then 4. one transaction that publishes the paper.
            self.files.write_pdf(sha256, draft.extracted.data)
            self.index.add_paper(
                paper_id,
                draft.chunks,
                draft.chunk_embeddings,
                draft.card_embedding,
                display_name=record.display_name,
            )
            self._save_rows(tracker_id, draft, record, sections, saved_sections)
        except BaseException:
            self._undo(paper_id, sha256)
            raise
        return record

    def _save_rows(
        self,
        tracker_id: int,
        draft: PaperDraft,
        record: PaperRecord,
        sections: dict[int, Section],
        saved_sections: dict[int, Section],
    ) -> None:
        """the commit point. tests replace this to fail inside the final transaction."""
        primary = record.primary_section_id
        with self.db.transaction() as connection:
            if primary is not None and primary not in saved_sections:
                section = sections[primary]
                connection.execute(
                    "INSERT INTO sections (section_id, tracker_id, name, summary) "
                    "VALUES (?, ?, ?, ?)",
                    (primary, tracker_id, section.name, section.summary),
                )
            elif primary is not None:
                connection.execute(
                    "UPDATE sections SET summary = ? WHERE section_id = ?",
                    (sections[primary].summary, primary),
                )
            connection.execute(
                INSERT_PAPER, paper_row(record, tracker_id, draft.extracted.sha256)
            )
            connection.executemany(
                "INSERT INTO pages (paper_id, pdf_page, text) VALUES (?, ?, ?)",
                [
                    (record.paper_id, number, text)
                    for number, text in enumerate(draft.extracted.pages, start=1)
                ],
            )
            connection.execute(
                "UPDATE trackers SET overview = ? WHERE tracker_id = ?",
                (draft.tracker_update.overview, tracker_id),
            )
            connection.execute(
                "DELETE FROM staged_papers WHERE paper_id = ?", (record.paper_id,)
            )

    def _undo(self, paper_id: int, sha256: str) -> None:
        """remove this commit's writes. the staged row goes only if all of them went."""
        cleaned = True
        try:
            self.files.delete_pdf(sha256)
        except Exception:
            cleaned = False
            log.warning("could not remove the pdf of a failed save", exc_info=True)
        try:
            self.index.delete_paper(paper_id)
        except Exception:
            cleaned = False
            log.warning(
                "could not remove index entries of a failed save", exc_info=True
            )
        if not cleaned:
            log.warning("paper id %s stays reserved until the next start", paper_id)
            return
        try:
            self.db.execute("DELETE FROM staged_papers WHERE paper_id = ?", (paper_id,))
        except Exception:
            log.warning("could not release paper id %s", paper_id, exc_info=True)

    # start-up recovery

    def cleanup_uncommitted(self) -> list[Notice]:
        with self._commit_lock:
            committed = {
                row["sha256"] for row in self.db.execute("SELECT sha256 FROM papers")
            }
            staged = self.db.execute("SELECT * FROM staged_papers").fetchall()
            for row in staged:
                self._clean_staged(row["paper_id"], row["sha256"], committed)
            self.files.remove_orphan_pdfs(committed)
            self.files.remove_temporary_files()
            self.db.execute(
                "UPDATE jobs SET state = 'interrupted' WHERE state = 'open'"
            )
            rows = self.db.execute(
                "SELECT * FROM jobs WHERE state = 'interrupted' ORDER BY job_id"
            )
            return [notice_from_row(row) for row in rows]

    def _clean_staged(self, paper_id: int, sha256: str, committed: set[str]) -> None:
        try:
            self.index.delete_paper(paper_id)
            if sha256 not in committed:
                self.files.delete_pdf(sha256)
        except Exception:
            log.warning("could not clean staged paper %s", paper_id, exc_info=True)
            return
        self.db.execute("DELETE FROM staged_papers WHERE paper_id = ?", (paper_id,))

    # jobs, notices, timing, export

    def start_job(self, tracker_id: int, sha256: str, original_filename: str) -> int:
        self._require(tracker_id)
        cursor = self.db.execute(
            "INSERT INTO jobs (tracker_id, sha256, original_filename, state, "
            "started_at) VALUES (?, ?, ?, 'open', ?)",
            (tracker_id, sha256, original_filename, now()),
        )
        return cursor.lastrowid

    def finish_job(self, job_id: int) -> None:
        self.db.execute("DELETE FROM jobs WHERE job_id = ?", (job_id,))

    def dismiss_notice(self, notice_id: int) -> None:
        self.db.execute(
            "DELETE FROM jobs WHERE job_id = ? AND state = 'interrupted'", (notice_id,)
        )

    def append_timing(self, record: TimingRecord) -> None:
        self.files.append_timing_line(format_record(record))

    def write_tracker_md(self, tracker_id: int) -> Path:
        view = self.tracker_view(tracker_id)
        passages = {}
        for ref in cited_passages(view):
            key = (ref.paper_id, ref.chunk_id)
            if key not in passages:
                passages[key] = self.get_passage(ref.paper_id, ref.chunk_id)
        return self.files.write_tracker_md(render_markdown(view, passages))
