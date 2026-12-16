"""the paper processor. one paper goes from extracted text to a committed record."""

import logging
from typing import Callable, Protocol
from research_tracker.agent.comparison import classify
from research_tracker.cards import write_card
from research_tracker.errors import (
    ComparisonFailed,
    ModelError,
    ProcessingFailed,
    StepFailed,
)
from research_tracker.indexer import (
    InMemoryPassages,
    chunk_pages,
    embed_chunks,
    embed_text,
)
from research_tracker.model_client.base import ModelClient
from research_tracker.models import Card, ExtractedPdf, PaperDraft, PaperRecord
from research_tracker.settings import Settings
from research_tracker.timing import timed
from research_tracker.tracker_updater import UpdateKeep, plan_update

ProgressCallback = Callable[[str], None]
DetailCallback = Callable[[str], None]
StopCheck = Callable[[], bool]

log = logging.getLogger(__name__)

TRY_AGAIN = " Upload it again to retry."
MESSAGES = {
    "indexing": "The paper's text could not be prepared for search." + TRY_AGAIN,
    "writing_card": "The paper could not be turned into a card." + TRY_AGAIN,
    "comparing": "The paper could not be compared with your tracker." + TRY_AGAIN,
    "updating_tracker": "The tracker summary could not be updated." + TRY_AGAIN,
    "saving": "The paper could not be saved." + TRY_AGAIN,
}
STOPPED = (
    "The app was closing before the paper was finished, so it was not saved."
    + TRY_AGAIN
)


class PaperProcessor(Protocol):
    def process(
        self,
        tracker_id: int,
        extracted: ExtractedPdf,
        on_progress: ProgressCallback = lambda step: None,
        on_detail: DetailCallback = lambda text: None,
        should_stop: StopCheck = lambda: False,
    ) -> PaperRecord: ...


def card_embedding_text(card: Card) -> str:
    parts = []
    if card.title:
        parts.append(card.title)
    for finding in card.findings:
        parts.append(finding.text)
    parts.append(card.methods)
    return "\n\n".join(parts)


class Processor:
    def __init__(self, store, client: ModelClient, settings: Settings) -> None:
        self.store = store
        self.client = client
        self.settings = settings

    def process(
        self,
        tracker_id: int,
        extracted: ExtractedPdf,
        on_progress: ProgressCallback = lambda step: None,
        on_detail: DetailCallback = lambda text: None,
        should_stop: StopCheck = lambda: False,
    ) -> PaperRecord:
        tracker = self.store.get_tracker_by_id(tracker_id)
        if tracker is None:
            raise ValueError("the tracker does not exist")
        question = tracker.question
        label = extracted.original_filename
        settings = self.settings
        client = self.client
        keep = UpdateKeep()

        def step(name, work, retries):
            if should_stop():
                raise ProcessingFailed(name, STOPPED)
            on_progress(name)
            on_detail("")
            return self.run_step(name, label, work, retries)

        def index():
            chunks = chunk_pages(extracted.pages, settings)
            return chunks, embed_chunks(chunks, client, settings)

        chunks, chunk_embeddings = step("indexing", index, settings.step_retries)

        def make_card():
            card = write_card(
                extracted.pages, chunks, question, client, settings, on_detail
            )
            return card, embed_text(card_embedding_text(card), client, settings)

        card, card_embedding = step("writing_card", make_card, settings.step_retries)

        def compare():
            found = InMemoryPassages(chunks, chunk_embeddings)
            return classify(
                card, found, card_embedding, question, self.store, client, settings
            )

        classification = step("comparing", compare, 0)

        def update():
            return plan_update(
                classification, card, question, self.store, client, settings, keep
            )

        tracker_update = step("updating_tracker", update, settings.step_retries)
        draft = PaperDraft(
            extracted=extracted,
            chunks=chunks,
            chunk_embeddings=chunk_embeddings,
            card_embedding=card_embedding,
            card=card,
            classification=classification,
            tracker_update=tracker_update,
        )
        if should_stop():
            raise ProcessingFailed("saving", STOPPED)
        record = self.save(tracker_id, draft)
        try:
            self.store.write_tracker_md(tracker_id)
        except Exception:
            # the paper is saved. the file is rewritten at the next start or upload.
            log.warning("tracker.md could not be written after a commit", exc_info=True)
        return record

    def run_step(self, name: str, label: str, work, retries: int):
        message = MESSAGES[name]
        with timed(self.store, name, self.settings, label):
            for attempt in range(retries + 1):
                try:
                    return work()
                except ComparisonFailed as error:
                    log.warning("the comparing step failed: %s", error)
                    raise ProcessingFailed(name, str(error) or message) from None
                except (StepFailed, ModelError) as error:
                    log.warning(
                        "step %s failed (attempt %d): %s", name, attempt + 1, error
                    )
        raise ProcessingFailed(name, message)

    def save(self, tracker_id: int, draft: PaperDraft) -> PaperRecord:
        try:
            return self.store.commit(tracker_id, draft)
        except Exception:
            # commit removes its own partial writes before it raises.
            log.warning("the commit failed", exc_info=True)
            raise ProcessingFailed("saving", MESSAGES["saving"]) from None
