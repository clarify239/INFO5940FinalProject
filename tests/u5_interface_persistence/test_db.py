import sqlite3
import threading
import pytest
from research_tracker.errors import SchemaMismatch
from research_tracker.storage.db import Database, paper_from_row, paper_row
from tests.u5_interface_persistence.strategies import make_record

TABLES = {"trackers", "sections", "papers", "pages", "staged_papers", "jobs"}


def tables(database):
    rows = database.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    return {row["name"] for row in rows} - {"sqlite_sequence"}


def test_new_database_gets_every_table_at_version_one(tmp_path):
    database = Database(tmp_path / "tracker.sqlite3")
    assert tables(database) == TABLES
    assert database.execute("PRAGMA user_version").fetchone()[0] == 1
    database.close()


def test_reopening_keeps_the_data(tmp_path):
    path = tmp_path / "tracker.sqlite3"
    database = Database(path)
    database.execute("INSERT INTO trackers (question) VALUES (?)", ("Q?",))
    database.close()
    again = Database(path)
    assert again.execute("SELECT question FROM trackers").fetchone()[0] == "Q?"
    again.close()


def test_other_version_stops_with_the_message(tmp_path):
    path = tmp_path / "tracker.sqlite3"
    Database(path).close()
    connection = sqlite3.connect(path)
    connection.execute("PRAGMA user_version = 2")
    connection.close()
    with pytest.raises(SchemaMismatch) as error:
        Database(path)
    assert error.value.message == (
        "Data folder uses an older format; delete data/ to start over."
    )


def test_unversioned_tables_count_as_another_format(tmp_path):
    path = tmp_path / "tracker.sqlite3"
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE notes (text TEXT)")
    connection.close()
    with pytest.raises(SchemaMismatch):
        Database(path)


def test_each_thread_gets_its_own_connection(tmp_path):
    database = Database(tmp_path / "tracker.sqlite3")
    mine = database.connection()
    assert database.connection() is mine
    seen = []
    worker = threading.Thread(target=lambda: seen.append(database.connection()))
    worker.start()
    worker.join()
    assert seen[0] is not mine
    database.close()


def test_pragmas_are_set(tmp_path):
    database = Database(tmp_path / "tracker.sqlite3")
    assert database.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    assert database.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    assert database.execute("PRAGMA busy_timeout").fetchone()[0] == 5000
    database.close()


def test_foreign_keys_are_enforced(tmp_path):
    database = Database(tmp_path / "tracker.sqlite3")
    with pytest.raises(sqlite3.IntegrityError):
        database.execute(
            "INSERT INTO sections (tracker_id, name) VALUES (?, ?)", (9, "S")
        )
    database.close()


def test_a_failed_transaction_leaves_nothing(tmp_path):
    database = Database(tmp_path / "tracker.sqlite3")
    with pytest.raises(RuntimeError):
        with database.transaction() as connection:
            connection.execute("INSERT INTO trackers (question) VALUES (?)", ("Q?",))
            raise RuntimeError("stop")
    assert database.execute("SELECT count(*) FROM trackers").fetchone()[0] == 0
    with database.transaction() as connection:
        connection.execute("INSERT INTO trackers (question) VALUES (?)", ("Q?",))
    assert database.execute("SELECT count(*) FROM trackers").fetchone()[0] == 1
    database.close()


def test_text_is_stored_as_data_not_sql(tmp_path):
    database = Database(tmp_path / "tracker.sqlite3")
    question = "x'); DROP TABLE papers; --"
    database.execute("INSERT INTO trackers (question) VALUES (?)", (question,))
    assert database.execute("SELECT question FROM trackers").fetchone()[0] == question
    assert "papers" in tables(database)
    database.close()


def test_unknown_kind_is_rejected(tmp_path):
    database = Database(tmp_path / "tracker.sqlite3")
    database.execute("INSERT INTO trackers (question) VALUES (?)", ("Q?",))
    row = paper_row(make_record(1, "not_relevant", 1), 1, "a" * 64) | {"kind": "x"}
    with pytest.raises(sqlite3.IntegrityError):
        database.execute(
            "INSERT INTO papers VALUES (:paper_id, :tracker_id, :sha256, "
            ":original_filename, :display_name, :kind, :primary_section_id, :year, "
            ":card_json, :classification_json)",
            row,
        )
    database.close()


def test_paper_row_round_trip_example(tmp_path):
    from research_tracker.storage.db import INSERT_PAPER

    database = Database(tmp_path / "tracker.sqlite3")
    database.execute("INSERT INTO trackers (question) VALUES (?)", ("Q?",))
    database.execute(
        "INSERT INTO sections (tracker_id, name) VALUES (?, ?)", (1, "Section 1")
    )
    record = make_record(1, "adds_to", 1, year=None)
    database.execute(INSERT_PAPER, paper_row(record, 1, "a" * 64))
    row = database.execute("SELECT * FROM papers").fetchone()
    assert paper_from_row(row) == record
    assert row["kind"] == "adds_to" and row["year"] is None
    database.close()
