"""the evaluation command. it runs labeled papers through the real pipeline."""

import argparse
import logging
import shutil
import sys
from pathlib import Path
from research_tracker.errors import ProcessingFailed, SettingsError
from research_tracker.evaluate.checklist import (
    DEFAULT_BASE_URL,
    check_base_url,
    score_checklist,
    write_checklist,
)
from research_tracker.evaluate.checks import count_check, stored_quote_check
from research_tracker.evaluate.labels import (
    LabelFileError,
    label_agreement,
    load_labels,
)
from research_tracker.evaluate.report import (
    EvalReport,
    PaperOutcome,
    render_checklist_result,
    render_report,
    timing_summary,
)
from research_tracker.pdf_intake import PdfRejected, check_upload
from research_tracker.processor import Processor
from research_tracker.settings import Settings, load_settings
from research_tracker.timing import TIMING_LOG_NAME, configuration_of, timed

EVAL_FOLDER = "eval-data"
DEFAULT_LABELS = Path("tests/fixtures/eval/labels.json")
DEFAULT_PAPERS = Path("eval-papers")
CHECKLIST_NAME = "quote-checklist.md"
REPORT_NAME = "report.md"
PRESERVED_EVAL_FILES = (REPORT_NAME, TIMING_LOG_NAME, CHECKLIST_NAME)

log = logging.getLogger(__name__)

__all__ = ["EvaluationError", "main", "run"]


class EvaluationError(RuntimeError):
    """a plain message for a problem that stops the evaluation run."""


def settings_record(settings: Settings) -> dict[str, str | int | float | bool]:
    record = {"model_name": settings.model_name}
    record.update(configuration_of(settings))
    return record


def check_papers_exist(labels, papers_dir: Path) -> None:
    for entry in labels.papers:
        if not (papers_dir / entry.filename).is_file():
            raise EvaluationError(
                f"The paper {entry.filename} named in the label file is not in "
                f"the folder {papers_dir}."
            )


def clear_eval_folder(settings: Settings) -> Path:
    folder = settings.data_dir
    if folder.name != EVAL_FOLDER:
        raise EvaluationError(
            f"The evaluation only uses a folder named {EVAL_FOLDER}, "
            f"not {folder}. Your real data folder was not touched."
        )
    preserved = {}
    if folder.exists():
        names = {path.name for path in folder.iterdir() if path.is_file()}
        for path in folder.iterdir():
            if not path.is_file():
                continue
            name = path.name
            if is_archived_eval_file(name):
                preserved[name] = path.read_bytes()
        for name in PRESERVED_EVAL_FILES:
            path = folder / name
            if path.is_file():
                preserved[archive_name(name, names)] = path.read_bytes()
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    for name, data in preserved.items():
        (folder / name).write_bytes(data)
    return folder


def archive_name(name: str, existing: set[str]) -> str:
    path = Path(name)
    candidate = f"{path.stem}.previous{path.suffix}"
    number = 2
    while candidate in existing:
        candidate = f"{path.stem}.previous-{number}{path.suffix}"
        number += 1
    return candidate


def is_archived_eval_file(name: str) -> bool:
    for original in PRESERVED_EVAL_FILES:
        path = Path(original)
        prefix = path.stem + ".previous"
        if name == prefix + path.suffix:
            return True
        if name.startswith(prefix + "-") and name.endswith(path.suffix):
            number = name[len(prefix) + 1 : -len(path.suffix)]
            if number.isdigit():
                return True
    return False


def process_paper(store, processor, tracker_id, entry, papers_dir, settings):
    name = entry.filename
    try:
        data = (papers_dir / name).read_bytes()
        with timed(store, "extracting", settings, name):
            extracted = check_upload(data, name, store, tracker_id, settings)
        record = processor.process(tracker_id, extracted)
    except PdfRejected as error:
        return PaperOutcome(filename=name, status="failed", failure=error.message)
    except ProcessingFailed as error:
        return PaperOutcome(filename=name, status="failed", failure=error.message)
    except Exception:
        log.exception("paper %s failed in an unexpected way", name)
        return PaperOutcome(
            filename=name,
            status="failed",
            failure="Something went wrong while processing this paper.",
        )
    return PaperOutcome(filename=name, status="saved", paper_id=record.paper_id)


def run(
    labels_path: Path,
    papers_dir: Path,
    settings: Settings,
    client,
    store=None,
    base_url: str = DEFAULT_BASE_URL,
) -> EvalReport:
    labels = load_labels(labels_path)
    check_papers_exist(labels, papers_dir)
    try:
        check_base_url(base_url)
    except ValueError as error:
        raise EvaluationError(str(error)) from None
    folder = clear_eval_folder(settings)
    if store is None:
        store = open_store(settings)
    tracker_id = store.create_tracker(labels.question)
    processor = Processor(store, client, settings)
    outcomes = []
    for entry in labels.papers:
        outcomes.append(
            process_paper(store, processor, tracker_id, entry, papers_dir, settings)
        )
    try:
        tracker_md = store.write_tracker_md(tracker_id)
    except Exception as error:
        raise EvaluationError(f"tracker.md could not be written: {error}") from None
    checklist = folder / CHECKLIST_NAME
    entries = write_checklist(store, tracker_id, checklist, base_url)
    return EvalReport(
        settings=settings_record(settings),
        outcomes=outcomes,
        labels=label_agreement(labels.papers, store.list_papers(tracker_id)),
        counts=count_check(store, tracker_id, tracker_md),
        quotes=stored_quote_check(
            store, tracker_id, tracker_md, settings.min_quote_words
        ),
        checklist_path=str(checklist),
        checklist_entries=entries,
        timing=timing_summary(folder / TIMING_LOG_NAME),
    )


def open_store(settings: Settings):
    try:
        from research_tracker.storage.store import TrackerStore
    except ImportError:
        raise EvaluationError(
            "The saved-data store is not built yet (it comes with the interface "
            "and persistence unit), so the evaluation cannot run on real data yet."
        ) from None
    return TrackerStore(settings)


def parser() -> argparse.ArgumentParser:
    main_parser = argparse.ArgumentParser(prog="research_tracker.evaluate")
    commands = main_parser.add_subparsers(dest="command", required=True)
    run_parser = commands.add_parser("run", help="run the labeled papers")
    run_parser.add_argument("--labels", type=Path, default=DEFAULT_LABELS)
    run_parser.add_argument("--papers", type=Path, default=DEFAULT_PAPERS)
    run_parser.add_argument("--thinking", choices=["on", "off"])
    run_parser.add_argument("--report", type=Path)
    run_parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    check_parser = commands.add_parser("score-checklist", help="score a checklist")
    check_parser.add_argument(
        "path", nargs="?", type=Path, default=Path(EVAL_FOLDER) / CHECKLIST_NAME
    )
    return main_parser


def main(argv: list[str]) -> int:
    args = parser().parse_args(argv)
    try:
        if args.command == "score-checklist":
            if not args.path.exists():
                raise EvaluationError(f"The checklist {args.path} does not exist.")
            print(render_checklist_result(score_checklist(args.path)), end="")
            return 0
        overrides = {"data_dir": EVAL_FOLDER}
        if args.thinking is not None:
            overrides["thinking"] = args.thinking == "on"
        settings = load_settings(overrides)
        from research_tracker.model_client.ollama import OllamaClient

        report = run(
            args.labels,
            args.papers,
            settings,
            OllamaClient(settings),
            base_url=args.base_url,
        )
        text = render_report(report)
        target = args.report or settings.data_dir / REPORT_NAME
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        print(text, end="")
        return 0
    except (EvaluationError, LabelFileError, SettingsError) as error:
        print(str(error), file=sys.stderr)
        return 2
