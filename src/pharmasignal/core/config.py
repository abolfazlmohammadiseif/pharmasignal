"""Typed application settings loaded from the environment and .env."""

from typing import Literal, Self

from pydantic import SecretStr, ValidationError, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from pharmasignal.core.errors import ConfigurationError


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
        frozen=True,
    )

    app_env: Literal["dev", "test", "prod"] = "dev"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    llm_provider: Literal["ollama", "azure_openai"] = "ollama"
    ollama_base_url: str = "http://localhost:11434"
    azure_openai_endpoint: str | None = None
    azure_openai_api_key: SecretStr | None = None
    database_url: SecretStr | None = None
    openfda_api_key: SecretStr | None = None
    ncbi_api_key: SecretStr | None = None
    ncbi_email: str | None = None

    @model_validator(mode="after")
    def check_provider_settings(self) -> Self:
        if self.llm_provider != "azure_openai":
            return self
        required = {
            "AZURE_OPENAI_ENDPOINT": self.azure_openai_endpoint,
            "AZURE_OPENAI_API_KEY": self.azure_openai_api_key,
        }
        missing = [name for name, value in required.items() if not value]
        if missing:
            raise ValueError(f"missing for azure_openai: {', '.join(missing)}")
        return self


def load_settings() -> Settings:
    """Load settings, raising an error that never echoes input values."""
    try:
        return Settings()
    except ValidationError as exc:
        problems = "; ".join(
            f"{'.'.join(map(str, error['loc'])) or 'settings'}: {error['msg']}"
            for error in exc.errors(include_input=False, include_url=False)
        )
        raise ConfigurationError(f"Invalid configuration: {problems}") from None
