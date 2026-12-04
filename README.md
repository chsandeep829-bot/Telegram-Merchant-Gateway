# Telegram Merchant Gateway (TMG)

A Telegram-first merchant-management and payment-integration project. This repository begins as a **sandbox-only reference implementation and documentation base**. It is not a bank, payment processor, payment aggregator, escrow service, or wallet, and it does not collect, hold, route, or settle real customer funds.

## Project goals

- Manage merchant test accounts through a Telegram bot.
- Issue revocable, test-mode API credentials.
- Create simulated payment orders and track their lifecycle.
- Demonstrate signed sandbox webhook delivery and verification.
- Document how an authorised payment provider can be integrated through its official hosted checkout and APIs.
- Keep merchant secrets out of source control and Telegram messages.

## Safety and compliance boundary

This repository is for learning, local development, and sandbox testing only. Issuing API keys does not make a bot an authorised payment gateway. Do not use this project to accept, pool, hold, transfer, or settle real customer money. Any future live-payment service requires appropriately authorised business operations and qualified adult legal/compliance oversight. Use a contracted authorised payment provider's official hosted checkout, APIs, onboarding, KYC, settlement, and dispute processes. Never store card data, UPI PINs, passwords, OTPs, or payment authentication secrets.

## Planned components

| Component | Responsibility |
| --- | --- |
| Telegram bot | Merchant onboarding, help, sandbox key management |
| Merchant API | Test-mode order creation and status lookup |
| Sandbox simulator | Clearly-labelled simulated outcomes |
| Webhook dispatcher | Signed test events |
| Database | Merchant profiles, test orders, webhook attempts |
| Documentation | API contract, setup, architecture, security |

## Repository layout

```text
.
├── README.md
├── .env.example
├── .gitignore
└── docs/
    ├── API.md
    ├── ARCHITECTURE.md
    └── SECURITY.md
```

## Documentation

- [API reference](docs/API.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Security](docs/SECURITY.md)

## Planned sandbox lifecycle

1. Create a sandbox merchant profile.
2. Issue a test API key and secret once.
3. Create a test order using the sandbox API.
4. The simulator marks the order `succeeded`, `failed`, or `pending`.
5. A webhook dispatcher sends a signed test event.
6. The merchant verifies the signature and fetches the test order status.

A sandbox event is never evidence that money moved.

## Configuration

Copy `.env.example` to `.env` for local development and use fake test values only. Never commit `.env`, bot tokens, API secrets, private keys, or production credentials.

## Status

**Documentation scaffold — implementation not yet present.** No live payment processing is provided.

## Contributing

Keep contributions within sandbox scope, test state transitions and signature verification, and never include real personal or payment data in fixtures or screenshots.
