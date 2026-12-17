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


def ready_client(models, base_url="http://127.0.0.1:11434/v1", seen=None):
    settings = load_settings(
        {
            "model_name": "chat",
            "embedding_model": "embed",
            "ollama_base_url": base_url,
        },
        env_file=None,
    )
    answer = model_response(models)

    def handle(request):
        if seen is not None:
            seen.append(request)
        return answer(request)

    http = httpx.Client(transport=httpx.MockTransport(handle))
    return OllamaClient(settings, http_client=http), settings


def test_check_ready_reports_missing_embedding_model():
    client, _ = ready_client(["chat"])
    try:
        client.check_ready()
    except OllamaUnavailable as error:
        assert str(error) == (
            "The model embed is not installed. Run: ollama pull embed"
        )
    else:
        raise AssertionError("missing embedding model was accepted")
    client.close()


def test_check_ready_accepts_latest_embedding_and_plain_chat():
    client, _ = ready_client(["chat", "embed:latest"])
    client.check_ready()
    client.close()


def test_check_ready_needs_the_exact_name_not_a_prefix():
    client, _ = ready_client(["chat-large", "embed:v2"])
    try:
        client.check_ready()
    except OllamaUnavailable as error:
        assert "The model chat is not installed" in str(error)
    else:
        raise AssertionError("a different model name was accepted")
    client.close()


def test_check_ready_asks_v1_models_and_reports_address_without_v1():
    seen = []
    client, _ = ready_client(
        ["chat", "embed"], base_url="http://localhost:5555/v1", seen=seen
    )
    client.check_ready()
    assert [(r.method, str(r.url)) for r in seen] == [
        ("GET", "http://localhost:5555/v1/models")
    ]
    client.close()

    settings = load_settings(
        {"ollama_base_url": "http://localhost:5555/v1"}, env_file=None
    )

    def fail(request):
        raise httpx.ConnectError("down")

    client = OllamaClient(
        settings, http_client=httpx.Client(transport=httpx.MockTransport(fail))
    )
    try:
        client.check_ready()
    except OllamaUnavailable as error:
        assert str(error) == (
            "Cannot reach Ollama at http://localhost:5555. Start Ollama and try again."
        )
    else:
        raise AssertionError("unreachable Ollama was accepted")
    client.close()


def test_check_ready_uses_a_3_second_timeout_for_this_call_only():
    seen = []
    client, settings = ready_client(["chat", "embed"], seen=seen)
    assert settings.timeout_seconds != 3
    client.check_ready()
    # a later call through the same client keeps the configured timeout
    client._client.models.list()
    timeouts = [request.extensions["timeout"] for request in seen]
    assert set(timeouts[0].values()) == {3}
    assert set(timeouts[1].values()) == {settings.timeout_seconds}
    client.close()


def test_check_ready_treats_a_server_error_as_unreachable():
    settings = load_settings({}, env_file=None)

    def error(request):
        return httpx.Response(500, json={"error": "boom"}, request=request)

    client = OllamaClient(
        settings, http_client=httpx.Client(transport=httpx.MockTransport(error))
    )
    try:
        client.check_ready()
    except OllamaUnavailable as error_raised:
        assert str(error_raised).startswith("Cannot reach Ollama at ")
    else:
        raise AssertionError("a server error was accepted")
    client.close()
