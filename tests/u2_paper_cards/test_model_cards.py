import json
import pytest
from research_tracker.cards import BatchNotes, notes_messages
from research_tracker.model_client.base import Message, chat_payload, estimate_tokens
from research_tracker.model_client.ollama import OllamaClient
from research_tracker.models import Chunk
from research_tracker.settings import load_settings

pytestmark = pytest.mark.model

PASSAGE = (
    "Students who reviewed their notes weekly scored higher on the final exam "
    "than students who reviewed them only once. We surveyed two hundred "
    "students across four courses during one semester."
)
FILLER = (
    "In Table 3, accuracy rose from 71.4% (n = 212) to 78.9% (p < 0.01) "
    "across 4 cohorts, while recall stayed near 0.62 for 2019-2021. "
)


def live_client(thinking):
    settings = load_settings({"thinking": thinking})
    return OllamaClient(settings), settings


@pytest.mark.parametrize("thinking", [False, True])
def test_schema_output_without_thinking_text(thinking):
    client, settings = live_client(thinking)
    chunk = Chunk(
        chunk_id="p1-c1",
        pdf_page=1,
        text=PASSAGE,
        start_offset=0,
        end_offset=len(PASSAGE),
    )
    messages = notes_messages("Does reviewing notes help?", [chunk], 2, settings)
    reply = client.chat("card_notes", messages, schema=BatchNotes)
    client.close()
    assert reply.content is not None
    assert "<think>" not in reply.content
    BatchNotes.model_validate_json(reply.content)


PROSE = (
    "Students who reviewed their notes weekly scored higher on the final exam "
    "than students who reviewed them only once. "
)


def long_messages(settings, filler):
    opening = "The code word is HERON. Remember it.\n"
    closing = "\nWhat is the code word? Reply with only the code word."
    body = ""
    while True:
        content = opening + body + filler + closing
        messages = [Message(role="user", content=content)]
        if estimate_tokens(chat_payload(settings, messages)) > settings.input_budget:
            break
        body += filler
    return [Message(role="user", content=opening + body + closing)]


def test_estimate_is_at_least_reported_prompt_tokens():
    client, settings = live_client(False)
    # dense table-like text, short enough that ollama cannot truncate it.
    messages = [Message(role="user", content=FILLER * 24 + "Reply with ok.")]
    payload = chat_payload(settings, messages)
    # usage is not part of ModelReply, so this check calls the sdk directly.
    response = client._client.chat.completions.create(**payload)
    client.close()
    reported = response.usage.prompt_tokens
    print(json.dumps({"estimate": estimate_tokens(payload), "reported": reported}))
    assert reported <= estimate_tokens(payload)


def test_context_size_keeps_the_start_of_a_long_request():
    client, settings = live_client(False)
    reply = client.chat("context_check", long_messages(settings, PROSE))
    client.close()
    assert reply.content and "heron" in reply.content.lower()
