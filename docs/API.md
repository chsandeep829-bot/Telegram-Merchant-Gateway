# Sandbox API Reference

> **Sandbox only.** The routes below describe a planned test interface. They are not live payment endpoints and must never be used to represent a real transfer of money.

Base URL: `http://localhost:8000/v1`

## Authentication

Sandbox requests identify a test merchant using a test API key:

```http
Authorization: Bearer tmg_test_example_key
Content-Type: application/json
```

The API secret is used only by the merchant's backend to authenticate/sign supported requests. Never put an API secret in browser JavaScript, a mobile app, a Telegram message, or a public repository. Credentials should be revocable and shown only once at creation.

## Create a sandbox order

```http
POST /v1/orders
```

Example request:

```json
{
  "amount_minor": 10000,
  "currency": "INR",
  "merchant_order_id": "demo-order-1001",
  "description": "Sandbox test order",
  "webhook_url": "https://merchant.example.test/webhooks/tmg"
}
```

- `amount_minor` is an integer in the currency's minor unit (for INR, paise).
- `currency` is an ISO 4217 currency code.
- `merchant_order_id` must be unique within the merchant account.
- `webhook_url` must be an HTTPS endpoint in deployed test environments. Local development may use a local test receiver.

Example response:

```json
{
  "id": "ord_test_01JEXAMPLE",
  "merchant_order_id": "demo-order-1001",
  "amount_minor": 10000,
  "currency": "INR",
  "status": "pending",
  "mode": "sandbox",
  "created_at": "2026-12-04T12:00:00Z"
}
```

## Retrieve an order

```http
GET /v1/orders/{order_id}
```

The response contains the current sandbox status and immutable order identifiers.

## Simulate an outcome

A development-only simulator may transition a test order to one of:

- `succeeded`
- `failed`
- `pending`

The simulator must be disabled outside local/test environments. A simulated `succeeded` status is not proof of payment and must not trigger delivery of real goods or services.

## Webhook event format

Example test event:

```json
{
  "id": "evt_test_01JEXAMPLE",
  "type": "order.succeeded",
  "created_at": "2026-12-04T12:00:10Z",
  "data": {
    "order_id": "ord_test_01JEXAMPLE",
    "merchant_order_id": "demo-order-1001",
    "status": "succeeded",
    "amount_minor": 10000,
    "currency": "INR",
    "mode": "sandbox"
  }
}
```

For sandbox demonstrations, sign the exact raw request body with HMAC-SHA256 using the merchant's sandbox webhook secret. Send the signature in a header such as `X-TMG-Signature: sha256=<hex>`. Receivers must compare signatures using a constant-time comparison and reject invalid or missing signatures.

Webhook consumers should be idempotent: store the event ID and ignore duplicate deliveries. They should also retrieve the order from the API before applying any consequential action.

## Error response

```json
{
  "error": {
    "code": "invalid_request",
    "message": "amount_minor must be a positive integer",
    "request_id": "req_test_123"
  }
}
```

## Planned error codes

| Code | Meaning |
| --- | --- |
| `invalid_request` | Request fields are invalid |
| `authentication_failed` | Test credential is missing or invalid |
| `resource_not_found` | Sandbox order does not exist |
| `duplicate_order` | Merchant order ID already exists |
| `rate_limited` | Sandbox request limit exceeded |
| `internal_error` | Unexpected server error |

## Live-provider integration boundary

A future authorised integration must use the contracted provider's official API and hosted checkout. The provider—not this sandbox simulator—must be the source of truth for payment status, refunds, disputes, and settlement. Do not accept card numbers, UPI PINs, OTPs, or payment passwords through this API.
