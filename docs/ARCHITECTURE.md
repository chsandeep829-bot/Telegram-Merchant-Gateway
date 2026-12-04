# Architecture

## Scope

This design describes a Telegram-first **sandbox merchant integration platform**. It does not itself process or settle real payments.

## Logical components

1. **Telegram bot** — merchant help, sandbox account setup, test-key rotation, and status summaries.
2. **Merchant API** — authenticated test order creation and retrieval.
3. **Sandbox simulator** — deterministic test outcomes; disabled outside development/test.
4. **Webhook dispatcher** — signed, retryable test events.
5. **Persistence layer** — merchant profiles, credential hashes, orders, webhook endpoints, event attempts, and audit records.
6. **Operations/admin interface** — restricted support and system-health functions.

## Request flow

```text
Merchant backend
    |
    | test API key + order request
    v
Merchant API -----> Authentication / rate limit
    |
    v
Sandbox order store
    |
    v
Sandbox simulator
    |
    v
Webhook dispatcher -----> Merchant test webhook
    |
    v
Merchant verifies signature and fetches order
```

## Suggested data model

### merchants

- `id` — opaque internal identifier
- `telegram_user_id` — Telegram account identifier
- `display_name`
- `status` — active, suspended, closed
- `created_at`

### api_credentials

- `id`
- `merchant_id`
- `key_prefix` — safe lookup prefix
- `secret_hash` — store a hash, not the raw secret
- `mode` — sandbox only
- `revoked_at`
- `created_at`

Show a newly generated secret only once. Store a one-way hash for verification where possible; encrypt only when a documented use case requires later retrieval.

### orders

- `id`
- `merchant_id`
- `merchant_order_id`
- `amount_minor`
- `currency`
- `status`
- `mode` — sandbox
- `created_at`
- `updated_at`

Add a unique constraint on (`merchant_id`, `merchant_order_id`).

### webhook_deliveries

- `id`
- `merchant_id`
- `order_id`
- `event_id`
- `attempt_number`
- `response_code`
- `next_attempt_at`
- `delivered_at`

## State model

```text
pending ---> succeeded
   |
   +-------> failed
```

Only the sandbox simulator may change test order state. State transitions must be validated, timestamped, and audited. Webhook delivery status is separate from order status.

## Reliability

- Use an outbox table so order-state changes and event creation are committed together.
- Retry transient webhook failures with bounded exponential backoff.
- Use unique event IDs and idempotent receivers.
- Apply per-merchant rate limits.
- Keep audit logs for credential creation, rotation, revocation, and administrative actions.

## Future authorised-provider adapter

If the project is later operated by an appropriately authorised entity, a separate adapter may connect to a contracted, authorised payment provider. The provider's hosted checkout and official server-to-server APIs must remain the source of truth. Do not build an in-house money custody, pooling, routing, or settlement layer as part of this prototype.
