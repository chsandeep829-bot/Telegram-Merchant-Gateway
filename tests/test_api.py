import pytest
from fastapi.testclient import TestClient

import app as tmg


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(tmg, "DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("TMG_ENABLE_SIMULATOR", "true")
    tmg.init_db()
    return TestClient(tmg.app)


def merchant_headers(user_id="telegram-test-user"):
    merchant_id = tmg.register_merchant(user_id, "Test Merchant")
    api_key, api_secret = tmg.issue_credentials(merchant_id)
    return merchant_id, {"X-TMG-API-Key": api_key, "X-TMG-API-Secret": api_secret}


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["mode"] == "sandbox"


def test_dashboard_is_served(client):
    response = client.get("/dashboard")
    assert response.status_code == 200
    assert "Merchant Sandbox" in response.text


def test_create_and_get_order(client):
    _, headers = merchant_headers()
    created = client.post("/v1/orders", headers=headers, json={
        "amount_minor": 1250, "currency": "INR",
        "merchant_order_id": "test-100", "description": "Sandbox fixture",
    })
    assert created.status_code == 201
    order = created.json()
    assert order["status"] == "pending" and order["mode"] == "sandbox"
    fetched = client.get(f"/v1/orders/{order['id']}", headers=headers)
    assert fetched.status_code == 200
    assert fetched.json()["merchant_order_id"] == "test-100"


def test_list_orders_is_scoped_to_authenticated_merchant(client):
    _, first = merchant_headers("merchant-one")
    _, second = merchant_headers("merchant-two")
    payload = {"amount_minor": 100, "currency": "INR", "merchant_order_id": "private-order"}
    assert client.post("/v1/orders", headers=first, json=payload).status_code == 201
    listed = client.get("/v1/orders", headers=second)
    assert listed.status_code == 200 and listed.json()["total"] == 0
    own = client.get("/v1/orders", headers=first)
    assert own.json()["total"] == 1
    assert own.json()["items"][0]["merchant_order_id"] == "private-order"


def test_list_orders_pagination_validation(client):
    _, headers = merchant_headers()
    assert client.get("/v1/orders?limit=0", headers=headers).status_code == 422
    assert client.get("/v1/orders?limit=101", headers=headers).status_code == 422


def test_duplicate_merchant_order_id_is_rejected(client):
    _, headers = merchant_headers()
    payload = {"amount_minor": 100, "currency": "INR", "merchant_order_id": "same-id"}
    assert client.post("/v1/orders", headers=headers, json=payload).status_code == 201
    assert client.post("/v1/orders", headers=headers, json=payload).status_code == 409


def test_invalid_credentials_are_rejected(client):
    response = client.post("/v1/orders", headers={
        "X-TMG-API-Key": "wrong", "X-TMG-API-Secret": "wrong"
    }, json={"amount_minor": 100, "currency": "INR", "merchant_order_id": "x"})
    assert response.status_code == 401


def test_simulator_changes_only_test_order(client):
    _, headers = merchant_headers()
    created = client.post("/v1/orders", headers=headers, json={
        "amount_minor": 500, "currency": "INR", "merchant_order_id": "sim-1"
    }).json()
    simulated = client.post(f"/sandbox/orders/{created['id']}/simulate",
                            params={"status": "succeeded"}, headers=headers)
    assert simulated.status_code == 200
    assert simulated.json()["event"]["mode"] == "sandbox"
    assert simulated.json()["signature"] is None
    fetched = client.get(f"/v1/orders/{created['id']}", headers=headers)
    assert fetched.json()["status"] == "succeeded"


def test_rotating_credentials_invalidates_previous_pair(client):
    merchant_id, old_headers = merchant_headers()
    tmg.issue_credentials(merchant_id)
    response = client.post("/v1/orders", headers=old_headers, json={
        "amount_minor": 100, "currency": "INR", "merchant_order_id": "old-key"
    })
    assert response.status_code == 401



def test_simulated_events_are_persisted_and_listed(client):
    _, headers = merchant_headers("event-owner")
    order = client.post("/v1/orders", headers=headers, json={
        "amount_minor": 725, "currency": "INR", "merchant_order_id": "event-order"
    }).json()
    simulated = client.post(
        f"/sandbox/orders/{order['id']}/simulate",
        params={"status": "succeeded"}, headers=headers
    )
    assert simulated.status_code == 200
    event_id = simulated.json()["event"]["id"]

    listed = client.get("/v1/events", headers=headers)
    assert listed.status_code == 200
    body = listed.json()
    assert body["mode"] == "sandbox"
    assert body["total"] == 1
    assert body["items"][0]["id"] == event_id
    assert body["items"][0]["signature"] is None
    assert body["items"][0]["event"]["data"]["status"] == "succeeded"


def test_event_history_is_scoped_to_authenticated_merchant(client):
    _, first = merchant_headers("event-merchant-one")
    _, second = merchant_headers("event-merchant-two")
    order = client.post("/v1/orders", headers=first, json={
        "amount_minor": 100, "currency": "INR", "merchant_order_id": "private-event"
    }).json()
    client.post(
        f"/sandbox/orders/{order['id']}/simulate",
        params={"status": "failed"}, headers=first
    )

    first_events = client.get("/v1/events", headers=first).json()
    second_events = client.get("/v1/events", headers=second).json()
    assert first_events["total"] == 1
    assert second_events["total"] == 0
    assert second_events["items"] == []


def test_event_history_pagination_validation(client):
    _, headers = merchant_headers()
    assert client.get("/v1/events?limit=0", headers=headers).status_code == 422
    assert client.get("/v1/events?limit=101", headers=headers).status_code == 422
