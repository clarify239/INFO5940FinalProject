"""files under the data folder: pdfs by hash, tracker.md and the timing log."""

from pathlib import Path
import os
import re
import secrets
import threading
import time
from research_tracker.timing import TIMING_LOG_NAME

SHA256 = re.compile(r"^[0-9a-f]{64}$")
TRACKER_MD = "tracker.md"
PDF_FOLDER = "pdfs"
CHROMA_FOLDER = "chroma"
DATABASE_FILE = "tracker.sqlite3"
# windows refuses to replace a file that another thread is replacing or reading.
REPLACE_ATTEMPTS = 5
REPLACE_WAIT_SECONDS = 0.05


def check_digest(sha256: str) -> str:
    # a pdf name is only ever a hash, never text from the upload.
    if not SHA256.fullmatch(sha256):
        raise ValueError("a stored pdf is named by its sha256 digest")
    return sha256


def write_replacing(target: Path, data: bytes) -> None:
    """write through a unique temporary file, then replace the target in one step."""
    temporary = target.with_name(f"{target.name}.{secrets.token_hex(8)}.tmp")
    try:
        with temporary.open("xb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        replace_with_retry(temporary, target)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def replace_with_retry(source: Path, target: Path) -> None:
    """os.replace, retried briefly when windows says the target is in use."""
    for attempt in range(REPLACE_ATTEMPTS):
        try:
            os.replace(source, target)
            return
        except PermissionError:
            if attempt == REPLACE_ATTEMPTS - 1:
                raise
            time.sleep(REPLACE_WAIT_SECONDS * (attempt + 1))


class Files:
    def __init__(self, data_dir: Path) -> None:
        self.data_dir = Path(data_dir)
        self.pdf_dir = self.data_dir / PDF_FOLDER
        self.chroma_dir = self.data_dir / CHROMA_FOLDER
        self.database_path = self.data_dir / DATABASE_FILE
        self.tracker_md = self.data_dir / TRACKER_MD
        self.timing_log = self.data_dir / TIMING_LOG_NAME
        self._tracker_md_lock = threading.Lock()

    def create_folders(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.pdf_dir.mkdir(exist_ok=True)

    def pdf_path(self, sha256: str) -> Path:
        return self.pdf_dir / f"{check_digest(sha256)}.pdf"

    def write_pdf(self, sha256: str, data: bytes) -> Path:
        path = self.pdf_path(sha256)
        write_replacing(path, data)
        return path

    def delete_pdf(self, sha256: str) -> None:
        self.pdf_path(sha256).unlink(missing_ok=True)

    def remove_orphan_pdfs(self, committed: set[str]) -> list[Path]:
        """delete every file in pdfs/ that is not {sha256}.pdf of a committed paper."""
        keep = {f"{digest}.pdf" for digest in committed}
        removed = []
        if not self.pdf_dir.is_dir():
            return removed
        for path in sorted(self.pdf_dir.iterdir()):
            if path.is_file() and path.name not in keep:
                path.unlink(missing_ok=True)
                removed.append(path)
        return removed

    def write_tracker_md(self, text: str) -> Path:
        with self._tracker_md_lock:
            write_replacing(self.tracker_md, text.encode("utf-8"))
        return self.tracker_md

    def read_tracker_md(self) -> bytes | None:
        try:
            return self.tracker_md.read_bytes()
        except FileNotFoundError:
            return None

    def remove_temporary_files(self) -> list[Path]:
        removed = []
        if not self.data_dir.is_dir():
            return removed
        for path in sorted(self.data_dir.glob(f"{TRACKER_MD}.*.tmp")):
            path.unlink(missing_ok=True)
            removed.append(path)
        return removed

    def append_timing_line(self, line: str) -> None:
        if "\n" in line or "\r" in line:
            raise ValueError("a timing record must be one line")
        with self.timing_log.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(line + "\n")
