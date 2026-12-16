"""the only module that runs sql. every value goes through ? placeholders."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
import sqlite3
import threading
from research_tracker.errors import SchemaMismatch
from research_tracker.models import (
    Card,
    Classification,
    Notice,
    PaperRecord,
    Section,
    Tracker,
)

SCHEMA_VERSION = 1
SCHEMA_FILE = Path(__file__).with_name("schema.sql")
BUSY_TIMEOUT_MS = 5000


class Database:
    """one sqlite connection per thread, so the worker never shares the web thread's."""

    def __init__(self, path: Path | str) -> None:
        self.path = str(path)
        self._local = threading.local()
        self._lock = threading.Lock()
        self._connections: list[sqlite3.Connection] = []
        self._prepare()

    def connection(self) -> sqlite3.Connection:
        connection = getattr(self._local, "connection", None)
        if connection is None:
            connection = self._open()
            self._local.connection = connection
        return connection

    def _open(self) -> sqlite3.Connection:
        # autocommit mode, so transactions are only the ones transaction() starts.
        connection = sqlite3.connect(
            self.path, isolation_level=None, check_same_thread=False
        )
        connection.row_factory = sqlite3.Row
        connection.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA journal_mode = WAL")
        with self._lock:
            self._connections.append(connection)
        return connection

    def _prepare(self) -> None:
        connection = self.connection()
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        tables = connection.execute(
            "SELECT count(*) FROM sqlite_master WHERE type = 'table'"
        ).fetchone()[0]
        if version == 0 and tables == 0:
            # one transaction, so a crash here leaves an empty file that is rebuilt.
            schema = SCHEMA_FILE.read_text(encoding="utf-8")
            connection.executescript(f"BEGIN;\n{schema}\nCOMMIT;")
            version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version != SCHEMA_VERSION:
            raise SchemaMismatch()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        connection = self.connection()
        connection.execute("BEGIN IMMEDIATE")
        try:
            yield connection
        except BaseException:
            connection.execute("ROLLBACK")
            raise
        connection.execute("COMMIT")

    def execute(self, sql: str, parameters: tuple | dict = ()) -> sqlite3.Cursor:
        return self.connection().execute(sql, parameters)

    def close(self) -> None:
        with self._lock:
            connections = self._connections
            self._connections = []
        for connection in connections:
            connection.close()
        self._local = threading.local()


def tracker_from_row(row: sqlite3.Row) -> Tracker:
    return Tracker(
        tracker_id=row["tracker_id"], question=row["question"], overview=row["overview"]
    )


def section_from_row(row: sqlite3.Row) -> Section:
    return Section(
        section_id=row["section_id"], name=row["name"], summary=row["summary"]
    )


def notice_from_row(row: sqlite3.Row) -> Notice:
    return Notice(notice_id=row["job_id"], original_filename=row["original_filename"])


def paper_row(record: PaperRecord, tracker_id: int, sha256: str) -> dict:
    """column values for a papers row. kind and year are copies for filtering only."""
    return {
        "paper_id": record.paper_id,
        "tracker_id": tracker_id,
        "sha256": sha256,
        "original_filename": record.original_filename,
        "display_name": record.display_name,
        "kind": record.classification.kind,
        "primary_section_id": record.primary_section_id,
        "year": record.card.year,
        "card_json": record.card.model_dump_json(),
        "classification_json": record.classification.model_dump_json(),
    }


INSERT_PAPER = """
INSERT INTO papers (
    paper_id, tracker_id, sha256, original_filename, display_name, kind,
    primary_section_id, year, card_json, classification_json
) VALUES (
    :paper_id, :tracker_id, :sha256, :original_filename, :display_name, :kind,
    :primary_section_id, :year, :card_json, :classification_json
)
"""


def paper_from_row(row: sqlite3.Row) -> PaperRecord:
    # the json is the source of truth. the kind and year columns are only copies.
    return PaperRecord(
        paper_id=row["paper_id"],
        display_name=row["display_name"],
        original_filename=row["original_filename"],
        card=Card.model_validate_json(row["card_json"]),
        classification=Classification.model_validate_json(row["classification_json"]),
        primary_section_id=row["primary_section_id"],
    )
