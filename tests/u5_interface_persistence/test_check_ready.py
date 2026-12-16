import httpx
from research_tracker.errors import OllamaUnavailable
from research_tracker.model_client.fake import FakeModelClient
from research_tracker.model_client.ollama import OllamaClient
from research_tracker.settings import load_settings


def model_response(model_ids):
    def handle(request):
        return httpx.Response(
            200,
            json={
                "object": "list",
                "data": [{"id": name, "object": "model"} for name in model_ids],
            },
            request=request,
        )

    return handle


def test_check_ready_accepts_latest_names():
    settings = load_settings(
        {
            "model_name": "chat",
            "embedding_model": "embed",
            "ollama_base_url": "http://127.0.0.1:11434/v1",
        },
        env_file=None,
    )
    http = httpx.Client(
        transport=httpx.MockTransport(model_response(["chat:latest", "embed"]))
    )
    client = OllamaClient(settings, http_client=http)
    client.check_ready()
    client.close()


def test_check_ready_reports_missing_chat():
    settings = load_settings(
        {"model_name": "chat", "embedding_model": "embed"}, env_file=None
    )
    http = httpx.Client(transport=httpx.MockTransport(model_response(["embed"])))
    client = OllamaClient(settings, http_client=http)
    try:
        client.check_ready()
    except OllamaUnavailable as error:
        assert "chat" in str(error)
        assert "ollama create chat" in str(error)
    else:
        raise AssertionError("missing chat model was accepted")
    client.close()


def test_check_ready_reports_connection_failure():
    settings = load_settings(
        {"ollama_base_url": "http://localhost:11434/v1"}, env_file=None
    )

    def fail(request):
        raise httpx.ConnectError("down")

    http = httpx.Client(transport=httpx.MockTransport(fail))
    client = OllamaClient(settings, http_client=http)
    try:
        client.check_ready()
    except OllamaUnavailable as error:
        assert "Cannot reach Ollama at http://localhost:11434" in str(error)
    else:
        raise AssertionError("unreachable Ollama was accepted")
    client.close()


def test_fake_check_ready_can_be_scripted():
    fake = FakeModelClient()
    fake.check_ready()
    failing = FakeModelClient(
        ready_error=OllamaUnavailable("Cannot reach Ollama at http://localhost:11434")
    )
    try:
        failing.check_ready()
    except OllamaUnavailable:
        pass
    else:
        raise AssertionError("scripted fake readiness failure was accepted")
