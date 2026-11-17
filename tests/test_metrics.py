from fastapi.testclient import TestClient
from prometheus_client.parser import text_string_to_metric_families

from app.main import app


def samples(client):
    response = client.get("/metrics")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    return [sample for family in text_string_to_metric_families(response.text) for sample in family.samples]


def test_metrics_count_requests_and_latency_without_sensitive_labels():
    with TestClient(app) as client:
        before = samples(client)
        client.post("/echo?token=secret", json={"password": "secret"})
        client.post("/echo", content="{invalid", headers={"Content-Type": "application/json"})
        client.get("/unknown-sensitive-path")
        after = samples(client)
        def value(items, name, labels):
            return sum(s.value for s in items if s.name == name and s.labels == labels)
        labels = {"method": "POST", "route": "/echo", "status": "200"}
        assert value(after, "aui_http_requests_total", labels) - value(before, "aui_http_requests_total", labels) == 1
        assert value(after, "aui_http_requests_total", {**labels, "status": "422"}) >= 1
        assert value(after, "aui_http_request_duration_seconds_count", {"method": "POST", "route": "/echo"}) >= 2
        assert value(after, "aui_http_requests_total", {"method": "GET", "route": "unmatched", "status": "404"}) >= 1
        assert not any("secret" in str(s.labels) or "unknown-sensitive" in str(s.labels) or s.labels.get("route") == "/metrics" for s in after)
        assert "process_resident_memory_bytes" in {s.name for s in after}
        assert client.get("/openapi.json").json()["paths"].get("/metrics") is None
