# Telegram Merchant Gateway (TMG)

A Telegram-first merchant-management and payment-integration project. The current implementation is a **sandbox-only prototype**. It is not a bank, payment processor, payment aggregator, escrow service, or wallet, and it does not collect, hold, route, or settle real customer funds.

## What is implemented

- Telegram bot commands for sandbox merchant registration and test credential rotation/revocation.
- FastAPI backend with merchant-authenticated test order creation, lookup, and merchant-scoped order listing.
- Responsive merchant sandbox dashboard at `/dashboard` with order search and simulated-status summary.
- SQLite persistence for merchants, credentials, and sandbox orders.
- Development-only order status simulator.
- API tests and GitHub Actions test workflow.
- Dockerfile for packaging the sandbox API.

## Safety and compliance boundary

This repository is for learning, local development, and sandbox testing only. Issuing API keys does not make a bot an authorised payment gateway. Do not use this project to accept, pool, hold, transfer, or settle real customer money. Any future live-payment service requires appropriately authorised business operations and qualified adult legal/compliance oversight. Use a contracted authorised payment provider's official hosted checkout, APIs, onboarding, KYC, settlement, and dispute processes. Never store card data, UPI PINs, passwords, OTPs, or payment authentication secrets.

## Documentation

- [API reference](docs/API.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Security](docs/SECURITY.md)
- [Local development guide](docs/LOCAL_DEVELOPMENT.md)

## Quick start

Requirements: Python 3.11+.

```bash
git clone https://github.com/chsandeep829-bot/Telegram-Merchant-Gateway.git
cd Telegram-Merchant-Gateway
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app:app --reload --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/dashboard` for the merchant sandbox dashboard, or `http://127.0.0.1:8000/docs` for the API documentation.

Run the Telegram bot separately after setting `TELEGRAM_BOT_TOKEN` in your local environment:

```bash
python bot.py
```

In a private chat with the bot, use `/start`, `/register`, and `/credentials`. The bot displays a newly generated test secret once. Keep it private. Generating a new pair revokes the previous active pair.

## Test suite

```bash
pytest -q
```

GitHub Actions runs the sandbox API tests on pushes and pull requests to `main`.

## Sandbox API

Merchant API requests use `X-TMG-API-Key` and `X-TMG-API-Secret` headers. Create test orders through `POST /v1/orders`, then retrieve them through `GET /v1/orders/{order_id}`. The development-only simulator is documented in [API.md](docs/API.md).

A simulated `succeeded` status is never evidence that money moved and must not trigger real fulfilment.

## Repository layout

```text
.
├── app.py
├── bot.py
├── dashboard.html
├── requirements.txt
├── Dockerfile
├── tests/test_api.py
├── .env.example
├── .gitignore
└── docs/
    ├── API.md
    ├── ARCHITECTURE.md
    ├── SECURITY.md
    └── LOCAL_DEVELOPMENT.md
```

## Status

**Sandbox prototype — not production-ready and not connected to a live payment provider.** The test simulator returns simulated states only. No outbound webhook delivery or real-money processing is implemented.

## Contributing

Keep contributions within sandbox scope, add tests for state transitions and authentication, and never include real personal or payment data in fixtures or screenshots.
