from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from pharmasignal.api.main import create_app
from pharmasignal.core.config import Settings
from pharmasignal.core.errors import ExternalServiceError
from pharmasignal.data.repository import InMemoryDocumentRepository
from pharmasignal.data.schemas import Document

BODY = {"source": "manual", "text": "Patient developed a rash."}


def make_settings() -> Settings:
    return Settings.model_construct(app_env="test", log_level="INFO")


class FailingRepository(InMemoryDocumentRepository):
    def __init__(self, error: Exception) -> None:
        super().__init__()
        self.error = error

    async def page(self, limit: int, offset: int) -> tuple[list[Document], int]:
        raise self.error


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(create_app(make_settings())) as test_client:
        yield test_client


def test_health_returns_request_id(client: TestClient) -> None:
    response = client.get("/v1/health")

    assert response.json() == {"status": "ok"}
    assert response.headers["x-request-id"]


def test_valid_request_id_is_echoed(client: TestClient) -> None:
    response = client.get("/v1/health", headers={"x-request-id": "abc-123"})

    assert response.headers["x-request-id"] == "abc-123"


@pytest.mark.parametrize("bad_id", ["has space", "x" * 65])
def test_unsafe_request_id_is_replaced(client: TestClient, bad_id: str) -> None:
    response = client.get("/v1/health", headers={"x-request-id": bad_id})

    assert response.headers["x-request-id"] != bad_id


def test_create_then_get(client: TestClient) -> None:
    created = client.post("/v1/documents", json=BODY)
    fetched = client.get(created.headers["location"])

    assert created.status_code == 201
    assert fetched.json() == created.json()


def test_same_idempotency_key_creates_one_document(client: TestClient) -> None:
    headers = {"Idempotency-Key": "k1"}

    first = client.post("/v1/documents", json=BODY, headers=headers)
    second = client.post("/v1/documents", json=BODY, headers=headers)

    assert (first.status_code, second.status_code) == (201, 200)
    assert first.json() == second.json()
    assert client.get("/v1/documents").json()["total"] == 1


def test_reused_key_with_other_body_conflicts(client: TestClient) -> None:
    headers = {"Idempotency-Key": "k1"}
    client.post("/v1/documents", json=BODY, headers=headers)

    response = client.post("/v1/documents", json={**BODY, "text": "Other"}, headers=headers)

    assert response.status_code == 409
    assert response.json()["code"] == "conflict"


def test_validation_error_is_a_problem_without_input(client: TestClient) -> None:
    response = client.post("/v1/documents", json={**BODY, "source": "private-value"})

    assert response.status_code == 422
    assert response.headers["content-type"] == "application/problem+json"
    assert "private-value" not in response.text


def test_unknown_document_is_404(client: TestClient) -> None:
    response = client.get("/v1/documents/missing")

    assert response.status_code == 404
    assert response.json()["code"] == "not_found"


def test_pagination(client: TestClient) -> None:
    for number in range(3):
        client.post("/v1/documents", json={**BODY, "text": f"text {number}"})

    page = client.get("/v1/documents", params={"limit": 2, "offset": 2}).json()

    assert page["total"] == 3
    assert [item["text"] for item in page["items"]] == ["text 2"]


def test_retryable_dependency_failure_is_503() -> None:
    repository = FailingRepository(ExternalServiceError("db", "host-secret", retryable=True))

    with TestClient(create_app(make_settings(), repository)) as client:
        response = client.get("/v1/documents")

    assert response.status_code == 503
    assert "host-secret" not in response.text


def test_unexpected_error_is_500_without_details() -> None:
    repository = FailingRepository(RuntimeError("internal-detail"))

    with TestClient(create_app(make_settings(), repository)) as client:
        response = client.get("/v1/documents")

    assert response.status_code == 500
    assert response.headers["x-request-id"]
    assert "internal-detail" not in response.text


def test_openapi_documents_all_routes(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]

    assert set(paths) == {
        "/v1/health",
        "/v1/health/ready",
        "/v1/documents",
        "/v1/documents/{document_id}",
    }
