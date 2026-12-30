from pathlib import Path

import pytest

from pharmasignal.core.config import Settings, load_settings
from pharmasignal.core.errors import ConfigurationError


@pytest.fixture(autouse=True)
def clean_environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)  # ignore the developer's .env
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)


def test_defaults_to_local_provider() -> None:
    assert load_settings().llm_provider == "ollama"


def test_missing_azure_key_gives_clear_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "azure_openai")
    monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "https://example.invalid")

    with pytest.raises(ConfigurationError, match="AZURE_OPENAI_API_KEY"):
        load_settings()


def test_secret_is_masked_in_repr(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "super-secret-value")

    assert "super-secret-value" not in repr(load_settings())


def test_invalid_value_is_not_echoed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOG_LEVEL", "oops-private-value")

    with pytest.raises(ConfigurationError) as error:
        load_settings()

    assert "log_level" in str(error.value)
    assert "oops-private-value" not in str(error.value)
