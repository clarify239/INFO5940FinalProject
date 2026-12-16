import pytest
from research_tracker.settings import load_settings
from research_tracker.errors import SettingsError


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com:443/v1",
        "http://0.0.0.0:11434/v1",
        "http://localhost/v1",
        "http://user:secret@localhost:11434/v1",
        "http://localhost:11434/v1?x=1",
        "http://localhost:0/v1",
    ],
)
def test_invalid_endpoint(url):
    with pytest.raises(SettingsError):
        load_settings({"ollama_base_url": url}, env_file=None)


@pytest.mark.parametrize(
    "values",
    [
        {"timeout_seconds": 0},
        {"context_length": 1000},
        {"output_tokens": 9000},
        {"comparison_cap": 5},
        {"max_papers": 11},
        {"max_pdf_pages": 21},
        {"model_name": "qwen3:cloud"},
        {"embedding_input_bytes": 2049},
        {"embedding_input_bytes": 1000},
        {"seed_count": 0},
        {"seed_count": 4},
    ],
)
def test_invalid_budgets_and_limits(values):
    with pytest.raises(SettingsError):
        load_settings(values, env_file=None)


def test_seed_count_default_and_bounds():
    assert load_settings(env_file=None).seed_count == 3
    for value in (1, 2, 3):
        assert load_settings({"seed_count": value}, env_file=None).seed_count == value


def test_precedence_and_no_network(monkeypatch, tmp_path):
    env = tmp_path / "settings.env"
    env.write_text("RESEARCH_TRACKER_OUTPUT_TOKENS=1000\n")
    monkeypatch.setenv("RESEARCH_TRACKER_OUTPUT_TOKENS", "1200")
    config = load_settings({"output_tokens": 1400}, env_file=env)
    assert config.output_tokens == 1400 and config.input_budget == 6280
    assert config.comparison_max_attempts == 9


def test_does_not_create_data_directory(tmp_path):
    directory = tmp_path / "data"
    load_settings({"data_dir": directory}, env_file=None)
    assert not directory.exists()


def test_bad_secret_not_in_error():
    with pytest.raises(SettingsError) as error:
        load_settings(
            {"ollama_base_url": "http://user:TOPSECRET@example.com:80/v1"},
            env_file=None,
        )
    assert "TOPSECRET" not in str(error.value)


@pytest.mark.parametrize(
    "values",
    [
        {"chunk_bytes": 3},
        {"chunk_bytes": 1201},
        {"chunk_overlap": 300},
        {"embedding_batch": 9},
        {"max_results": 11},
        {"min_text_chars": 0},
    ],
)
def test_invalid_retrieval_settings(values):
    with pytest.raises(SettingsError):
        load_settings(values, env_file=None)
