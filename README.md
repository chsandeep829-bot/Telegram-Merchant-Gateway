# Telegram Merchant Gateway (TMG)

A Telegram-first merchant-management and developer integration project. The implementation is a **sandbox-only prototype**; it is not a bank, payment processor, payment aggregator, escrow service, or wallet.

## Stack

- FastAPI + Telegram bot
- **Turso (libSQL)** for merchants, credential hashes, sandbox orders, events, and file metadata
- **Backblaze B2** (S3-compatible API) for private sandbox test-file storage
- Local SQLite fallback for tests and development when Turso credentials are not set

## Implemented

- Telegram bot commands for sandbox merchant registration and test credential rotation/revocation.
- Merchant-authenticated sandbox order creation, lookup, and listing.
- Simulated order events and merchant-scoped event history.
- Private B2 uploads for PDF, PNG, JPEG, and plain-text test assets (5 MB maximum).
- Merchant-scoped sandbox file metadata listing.
- Responsive sandbox dashboard, API tests, and GitHub Actions workflow.

## Configuration

Copy `.env.example` to `.env` and set:

- `TURSO_DATABASE_URL`, `TURSO_AUTH_TOKEN`
- `B2_ENDPOINT`, `B2_REGION`, `B2_BUCKET_NAME`, `B2_KEY_ID`, `B2_APPLICATION_KEY`
- `TELEGRAM_BOT_TOKEN` when running the bot

Keep all secrets in deployment environment settings or GitHub Secrets. Use a private B2 bucket and a bucket-restricted application key. Never commit secret values.

See [Local development](docs/LOCAL_DEVELOPMENT.md), [API reference](docs/API.md), [Architecture](docs/ARCHITECTURE.md), and [Security](docs/SECURITY.md).

## Run

```bash
pip install -r requirements.txt
uvicorn app:app --reload --host 127.0.0.1 --port 8000
```

Dashboard: `/dashboard`; interactive API docs: `/docs`.

## Safety boundary

Issuing API keys does not make a bot an authorised payment gateway. This project does not accept, pool, hold, transfer, route, or settle real customer money. Any future live-payment integration requires appropriately authorised business operations and an authorised provider. Never store card data, UPI PINs, passwords, OTPs, or payment authentication secrets.

A simulated `succeeded` status is never evidence that money moved and must not trigger real fulfilment.
