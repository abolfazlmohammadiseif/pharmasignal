from unittest.mock import Mock

import pytest

from pharmasignal import __main__ as cli
from pharmasignal.core.config import Settings
from pharmasignal.core.errors import ConfigurationError


def test_run_returns_2_on_invalid_configuration(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def broken_settings() -> Settings:  # fake
        raise ConfigurationError("Invalid configuration: boom")

    configure = Mock()  # mock
    monkeypatch.setattr(cli, "load_settings", broken_settings)
    monkeypatch.setattr(cli, "configure_logging", configure)

    assert cli.run() == 2
    assert "boom" in capsys.readouterr().err
    configure.assert_not_called()


def test_run_configures_logging(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = Settings.model_construct(
        app_env="test", log_level="INFO", llm_provider="ollama", azure_openai_api_key=None
    )
    configure = Mock()
    monkeypatch.setattr(cli, "load_settings", lambda: settings)
    monkeypatch.setattr(cli, "configure_logging", configure)

    assert cli.run() == 0
    configure.assert_called_once_with("INFO")
