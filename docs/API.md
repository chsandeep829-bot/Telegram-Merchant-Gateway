# Sandbox API Reference

> Sandbox only. These routes do not move money and are not live payment endpoints.

Base URL: `http://localhost:8000`

## Authentication

Send both test credential headers from a trusted local backend or the sandbox dashboard:

```http
X-TMG-API-Key: tmg_test_example_key
X-TMG-API-Secret: tmg_secret_test_example
```

Never put a live payment-provider secret in browser JavaScript. The dashboard is for sandbox credentials only and holds them in page memory until reload or clear.

## List sandbox orders

```http
GET /v1/orders?limit=25&offset=0
```

Requires both sandbox headers. Results are scoped to the authenticated merchant. `limit` is 1–100 and `offset` is zero or greater. The response contains `items`, `total`, `limit`, `offset`, and `mode: "sandbox"`.

## Create a sandbox order

```http
POST /v1/orders
Content-Type: application/json

{
  "amount_minor": 10000,
  "currency": "INR",
  "merchant_order_id": "demo-order-1001",
  "description": "Sandbox test order"
}
```

For INR, `amount_minor` is paise. The merchant order ID must be unique per merchant. New test orders begin as `pending`.

## Retrieve an order

```http
GET /v1/orders/{order_id}
```

Only the authenticated merchant's orders can be retrieved.

## Dashboard workflow

Open `/dashboard`, enter the sandbox key and secret, then use **Create test order** to create a pending test record. The order table includes controls to simulate success or failure. The returned event is displayed locally in the event preview panel; it is not sent to a webhook URL.

## Simulate an outcome

The development-only route `POST /sandbox/orders/{order_id}/simulate?status=pending|succeeded|failed` changes a test record only. The response contains an unsigned example event; no webhook is sent. A simulated `succeeded` status is not proof of payment and must never trigger real fulfilment.

## Live-provider boundary

A future authorised business must use its contracted provider's official hosted checkout and APIs. The provider is the source of truth for payment status, refunds, disputes, and settlement. Do not collect card data, UPI PINs, OTPs, or payment passwords here.


## List simulated sandbox events

```http
GET /v1/events?limit=25&offset=0
```

Requires the merchant's sandbox headers. Results include only events belonging to the authenticated merchant. Each item contains the event ID, type, order ID, parsed event payload, creation time, `signature: null`, and `mode: "sandbox"`. Pagination follows the same 1–100 limit and non-negative offset rules as the orders endpoint.

Events are recorded only when the sandbox simulator changes a test order. They are unsigned examples, are not sent to webhook URLs, and do not represent payment confirmations.
