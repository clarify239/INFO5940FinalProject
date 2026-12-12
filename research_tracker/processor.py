"""processing contract only. u4 implements the actual pipeline."""

from typing import Callable, Protocol
from research_tracker.models import ExtractedPdf, PaperRecord
from research_tracker.errors import ProcessingFailed

ProgressCallback = Callable[[str], None]


class PaperProcessor(Protocol):
    def process(
        self,
        tracker_id: int,
        extracted: ExtractedPdf,
        on_progress: ProgressCallback = lambda step: None,
    ) -> PaperRecord: ...
