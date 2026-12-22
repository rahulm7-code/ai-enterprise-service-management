"""Check the first public API contract without external services."""

from fastapi.testclient import TestClient

from app.main import app


def test_health_returns_expected_contract() -> None:
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "serviceflow-api",
        "version": "0.1.0",
    }


def test_openapi_documents_health_endpoint() -> None:
    with TestClient(app) as client:
        response = client.get("/openapi.json")

    assert response.status_code == 200
    schema = response.json()
    assert schema["info"]["title"] == "ServiceFlow AI"
    assert "/health" in schema["paths"]
    assert "get" in schema["paths"]["/health"]
