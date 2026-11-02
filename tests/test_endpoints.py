import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("/", {"message": "Welcome to the AUI DevOps application!"}),
        ("/healthcheck", {"status": "ok"}),
        ("/version", {"version": "0.1.0"}),
    ],
)
def test_get_endpoints(client, path, expected):
    response = client.get(path)
    assert response.status_code == 200
    assert response.json() == expected


@pytest.mark.parametrize(
    "payload",
    [
        {"message": "hello", "nested": {"items": [1, True, None]}},
        {},
        ["hello", 42],
        "hello",
        42,
        False,
    ],
)
def test_echo_returns_received_json(client, payload):
    response = client.post("/echo", json=payload)
    assert response.status_code == 200
    assert response.json() == payload


def test_echo_rejects_invalid_json(client):
    response = client.post(
        "/echo", content="{invalid", headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 422


def test_echo_returns_json_null(client):
    response = client.post(
        "/echo", content="null", headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 200
    assert response.json() is None
