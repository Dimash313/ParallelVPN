from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from parallel_api.app import create_app


def test_public_liveness_is_explicitly_synthetic() -> None:
    with TestClient(create_app()) as client:
        response = client.get("/healthz")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/json"
    assert response.json() == {"status": "ok", "mode": "synthetic"}


@pytest.mark.parametrize("path", ["/", "/accounts", "/admin", "/docs", "/openapi.json"])
def test_product_routes_are_not_implemented(path: str) -> None:
    with TestClient(create_app()) as client:
        assert client.get(path).status_code == 404


def test_health_rejects_mutation() -> None:
    with TestClient(create_app()) as client:
        assert client.post("/healthz", json={"status": "active"}).status_code == 405


def test_concurrent_repeated_health_checks_are_stateless() -> None:
    with TestClient(create_app()) as client, ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(pool.map(lambda _: client.get("/healthz"), range(20)))
    assert all(r.status_code == 200 for r in responses)
    assert all(r.json() == {"status": "ok", "mode": "synthetic"} for r in responses)
