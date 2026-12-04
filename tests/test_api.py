import hashlib
import os

import pytest
from fastapi.testclient import TestClient

import app as tmg


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(tmg, "DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("TMG_ENABLE_SIMULATOR", "true")
    tmg.init_db()
    return TestClient(tmg.app)


def merchant_headers():
    merchant_id = tmg.register_merchant("telegram-test-user", "Test Merchant")
    api_key, api_secret = tmg.issue_credentials(merchant_id)
    return merchant_id, {
        "X-TMG-API-Key": api_key,
        "X-TMG-API-Secret": api_secret,
    }


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["mode"] == "sandbox"


def test_create_and_get_order(client):
    _, headers = merchant_headers()
    created = client.post(
        "/v1/orders",
        headers=headers,
        json={
            "amount_minor": 1250,
            "currency": "INR",
            "merchant_order_id": "test-100",
            "description": "Sandbox fixture",
        },
    )
    assert created.status_code == 201
    order = created.json()
    assert order["status"] == "pending"
    assert order["mode"] == "sandbox"

    fetched = client.get(f"/v1/orders/{order['id']}", headers=headers)
    assert fetched.status_code == 200
    assert fetched.json()["merchant_order_id"] == "test-100"


def test_duplicate_merchant_order_id_is_rejected(client):
    _, headers = merchant_headers()
    payload = {"amount_minor": 100, "currency": "INR", "merchant_order_id": "same-id"}
    assert client.post("/v1/orders", headers=headers, json=payload).status_code == 201
    assert client.post("/v1/orders", headers=headers, json=payload).status_code == 409


def test_invalid_credentials_are_rejected(client):
    response = client.post(
        "/v1/orders",
        headers={"X-TMG-API-Key": "wrong", "X-TMG-API-Secret": "wrong"},
        json={"amount_minor": 100, "currency": "INR", "merchant_order_id": "x"},
    )
    assert response.status_code == 401


def test_simulator_changes_only_test_order(client):
    _, headers = merchant_headers()
    created = client.post(
        "/v1/orders", headers=headers,
        json={"amount_minor": 500, "currency": "INR", "merchant_order_id": "sim-1"},
    ).json()
    simulated = client.post(
        f"/sandbox/orders/{created['id']}/simulate",
        params={"status": "succeeded"},
        headers=headers,
    )
    assert simulated.status_code == 200
    assert simulated.json()["event"]["mode"] == "sandbox"
    assert simulated.json()["signature"] is None
    fetched = client.get(f"/v1/orders/{created['id']}", headers=headers)
    assert fetched.json()["status"] == "succeeded"


def test_rotating_credentials_invalidates_previous_pair(client):
    merchant_id, old_headers = merchant_headers()
    tmg.issue_credentials(merchant_id)
    response = client.post(
        "/v1/orders",
        headers=old_headers,
        json={"amount_minor": 100, "currency": "INR", "merchant_order_id": "old-key"},
    )
    assert response.status_code == 401
