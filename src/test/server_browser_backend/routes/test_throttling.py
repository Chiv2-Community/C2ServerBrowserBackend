import pytest
from fastapi.testclient import TestClient

from server_browser_fastapi import runtime


@pytest.mark.parametrize(("path", "limit"), [
    ("/api/v1/servers", 5),
    ("/api/v1/auth/challenge", 5),
    ("/api/v1/auth/token", 5),
    ("/api/v1/servers/missing/heartbeat", 60),
])
def test_operation_throttles_before_validating_requests(app, monkeypatch, path, limit):
    monkeypatch.setattr(runtime, "monotonic", lambda: 59.5)
    with TestClient(app, client=("192.0.2.1", 12345)) as client:
        for _ in range(limit):
            assert client.post(path, json={}).status_code != 429
        response = client.post(path, json={})
    assert response.status_code == 429
    assert response.headers["Retry-After"] == "60"
    assert response.json()["status"] == "rate_limited"


def test_budgets_are_separate_by_operation_and_source(app):
    with TestClient(app, client=("192.0.2.1", 12345)) as client:
        for _ in range(5):
            assert client.post("/api/v1/auth/challenge", json={}).status_code == 400
        assert client.post("/api/v1/auth/challenge", json={}).status_code == 429
        assert client.post("/api/v1/auth/token", json={}).status_code == 400
        assert client.get("/api/v1/servers").status_code == 200
    with TestClient(app, client=("192.0.2.2", 12345)) as other:
        assert other.post("/api/v1/auth/challenge", json={}).status_code == 400


def test_rolling_window_canonicalizes_mapped_addresses(monkeypatch):
    now = 59.5
    monkeypatch.setattr(runtime, "monotonic", lambda: now)
    throttle = runtime.OperationThrottle(1)
    assert throttle.retry_after("192.0.2.1") is None
    now = 60
    assert throttle.retry_after("::ffff:192.0.2.1") == 60
    now = 119
    assert throttle.retry_after("192.0.2.1") == 1
    now = 119.5
    assert throttle.retry_after("192.0.2.1") is None


def test_tracking_capacity_expires_without_evicting_live_buckets(monkeypatch):
    now = 0
    monkeypatch.setattr(runtime, "monotonic", lambda: now)
    throttle = runtime.OperationThrottle(1, capacity=1)
    assert throttle.retry_after("192.0.2.1") is None
    assert throttle.retry_after("192.0.2.2") == 60
    assert throttle.retry_after("192.0.2.1") == 60
    now = 60
    assert throttle.retry_after("192.0.2.2") is None
