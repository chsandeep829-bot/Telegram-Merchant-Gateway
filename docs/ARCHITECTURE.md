# Architecture

## Scope

This is a Telegram-first **sandbox merchant integration platform**. It does not process, collect, hold, route, or settle real payments.

## Services

- **Telegram bot:** sandbox merchant registration and test credential management.
- **FastAPI:** merchant-authenticated sandbox order, event, and test-file APIs.
- **Turso (libSQL):** persistent merchant, credential-hash, order, event, and file-metadata database.
- **Backblaze B2:** private S3-compatible object storage for small non-payment sandbox test assets.
- **SQLite fallback:** local development and automated tests only when Turso variables are absent.

## Data boundaries

Turso stores structured records and B2 stores file bytes. B2 object keys are merchant-scoped and are never accepted from callers. The API currently supports PDF, PNG, JPEG, and plain-text test assets up to 5 MB. The bucket should remain private and use a bucket-restricted application key with only the required read/write permissions.

## Request flow

```text
Telegram Bot -> FastAPI -> Turso
Merchant Sandbox API -> FastAPI -> Turso
Sandbox file upload -> FastAPI -> private Backblaze B2
```

## Future authorised-provider adapter

A live-payment product requires an appropriately authorised business and contracted authorised provider. The provider's hosted checkout and official server-to-server APIs must remain the source of truth. Do not build an in-house money custody, pooling, routing, or settlement layer in this prototype.
