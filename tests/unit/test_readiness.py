from fastapi.testclient import TestClient

from pharmasignal.api.main import create_app
from pharmasignal.core.config import Settings
from pharmasignal.core.errors import ExternalServiceError
from pharmasignal.data.repository import InMemoryDocumentRepository


class DownRepository(InMemoryDocumentRepository):
    async def ping(self) -> None:
        raise ExternalServiceError("database", "unavailable", retryable=True)


def make_settings() -> Settings:
    return Settings.model_construct(app_env="test", log_level="INFO")


def test_ready_when_storage_answers() -> None:
    with TestClient(create_app(make_settings())) as client:
        assert client.get("/v1/health/ready").status_code == 200


def test_not_ready_when_storage_is_down() -> None:
    with TestClient(create_app(make_settings(), DownRepository())) as client:
        assert client.get("/v1/health/ready").status_code == 503
        assert client.get("/v1/health").status_code == 200
