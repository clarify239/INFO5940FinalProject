import threading
import pytest
from research_tracker.storage import files as files_module
from research_tracker.storage.files import Files

DIGEST = "a" * 64
OTHER = "b" * 64


@pytest.fixture
def files(tmp_path):
    store_files = Files(tmp_path / "data")
    store_files.create_folders()
    return store_files


def test_folders_and_names(files, tmp_path):
    assert files.pdf_dir.is_dir()
    assert files.pdf_path(DIGEST) == tmp_path / "data" / "pdfs" / f"{DIGEST}.pdf"
    assert files.database_path.name == "tracker.sqlite3"
    assert files.chroma_dir.name == "chroma"
    assert files.timing_log.name == "timing.jsonl"


@pytest.mark.parametrize(
    "name", ["../evil", "A" * 64, "a" * 63, "paper.pdf", f"{DIGEST}/x"]
)
def test_only_digests_name_a_pdf(files, name):
    with pytest.raises(ValueError):
        files.pdf_path(name)


def test_pdf_write_and_delete(files):
    path = files.write_pdf(DIGEST, b"%PDF-1.7 body")
    assert path.read_bytes() == b"%PDF-1.7 body"
    assert [p.name for p in files.pdf_dir.iterdir()] == [f"{DIGEST}.pdf"]
    files.delete_pdf(DIGEST)
    files.delete_pdf(DIGEST)
    assert not path.exists()


def test_a_failed_write_leaves_no_temporary_file(files, monkeypatch):
    def broken(source, target):
        raise OSError("disk full")

    monkeypatch.setattr(files_module.os, "replace", broken)
    with pytest.raises(OSError):
        files.write_pdf(DIGEST, b"%PDF-")
    with pytest.raises(OSError):
        files.write_tracker_md("# Q")
    assert list(files.pdf_dir.iterdir()) == []
    assert not list(files.data_dir.glob("tracker.md*"))


def test_tracker_md_is_replaced_whole(files):
    files.write_tracker_md("# First\n")
    files.write_tracker_md("# Second\n")
    assert files.read_tracker_md() == b"# Second\n"
    assert not list(files.data_dir.glob("*.tmp"))


def test_missing_tracker_md_reads_as_none(files):
    assert files.read_tracker_md() is None


def test_two_writers_never_collide(files):
    errors = []

    def write(text):
        try:
            for _ in range(20):
                files.write_tracker_md(text)
        except Exception as error:  # pragma: no cover - only on failure
            errors.append(error)

    writers = [threading.Thread(target=write, args=(t,)) for t in ("# A\n", "# B\n")]
    for writer in writers:
        writer.start()
    for writer in writers:
        writer.join()
    assert not errors
    assert files.read_tracker_md() in (b"# A\n", b"# B\n")
    assert not list(files.data_dir.glob("*.tmp"))


def test_leftover_temporary_files_are_removed(files):
    leftover = files.data_dir / "tracker.md.0123abcd.tmp"
    leftover.write_text("half")
    keep = files.data_dir / "notes.tmp"
    keep.write_text("not ours")
    assert files.remove_temporary_files() == [leftover]
    assert not leftover.exists() and keep.exists()


def test_only_committed_pdfs_are_kept(files):
    files.write_pdf(DIGEST, b"%PDF-")
    files.write_pdf(OTHER, b"%PDF-")
    stray = files.pdf_dir / "upload.pdf"
    stray.write_bytes(b"%PDF-")
    temporary = files.pdf_dir / f"{OTHER}.pdf.0123abcd.tmp"
    temporary.write_bytes(b"%PDF-")
    removed = files.remove_orphan_pdfs({DIGEST})
    assert {path.name for path in removed} == {
        f"{OTHER}.pdf",
        "upload.pdf",
        temporary.name,
    }
    assert [p.name for p in files.pdf_dir.iterdir()] == [f"{DIGEST}.pdf"]
    assert files.remove_orphan_pdfs({DIGEST}) == []


def test_cleanup_on_a_missing_folder_does_nothing(tmp_path):
    files = Files(tmp_path / "absent")
    assert files.remove_orphan_pdfs(set()) == []
    assert files.remove_temporary_files() == []


def test_timing_lines_are_appended(files):
    files.append_timing_line('{"step":"indexing"}')
    files.append_timing_line('{"step":"comparing"}')
    assert files.timing_log.read_text().splitlines() == [
        '{"step":"indexing"}',
        '{"step":"comparing"}',
    ]
    with pytest.raises(ValueError):
        files.append_timing_line("two\nlines")


def test_replace_retries_while_windows_reports_the_file_in_use(files, monkeypatch):
    real_replace = files_module.os.replace
    calls = []

    def busy_once(source, target):
        calls.append(target)
        if len(calls) == 1:
            raise PermissionError(13, "Access is denied")
        real_replace(source, target)

    monkeypatch.setattr(files_module.os, "replace", busy_once)
    monkeypatch.setattr(files_module, "REPLACE_WAIT_SECONDS", 0)
    files.write_tracker_md("# A\n")
    assert len(calls) == 2
    assert files.read_tracker_md() == b"# A\n"


def test_replace_gives_up_and_leaves_no_temporary_file(files, monkeypatch):
    def always_busy(source, target):
        raise PermissionError(13, "Access is denied")

    monkeypatch.setattr(files_module.os, "replace", always_busy)
    monkeypatch.setattr(files_module, "REPLACE_WAIT_SECONDS", 0)
    with pytest.raises(PermissionError):
        files.write_tracker_md("# A\n")
    assert files.remove_temporary_files() == []
