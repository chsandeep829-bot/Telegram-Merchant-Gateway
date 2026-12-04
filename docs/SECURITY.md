# Security and Compliance Guardrails

## Sandbox-only operation

The current project scope is local development and sandbox testing. It must not collect, hold, pool, transfer, or settle real customer funds. A Telegram bot or API credential system does not grant payment-system authorisation.

Any future live-payment service requires appropriate legal and regulatory review, qualified adult oversight, and a contract with an authorised provider. Do not bypass provider onboarding, KYC, age checks, or regulatory controls.

## Secrets

- Never commit `.env`, Telegram bot tokens, API secrets, private keys, or database credentials.
- Never ask merchants to send secrets in Telegram chats.
- Display a generated test secret once; provide rotation and revocation.
- Store credential hashes where practical and protect any encryption key separately.
- Use environment variables or a dedicated secret manager in deployments.
- Rotate any credential that may have been exposed.

## Payment data

Never collect or store:
- UPI PINs or OTPs
- Card security codes or full card data
- Banking passwords
- Provider dashboard passwords
- Authentication factors or recovery codes

Use provider-hosted checkout pages for any future authorised integration. Do not proxy sensitive payment authentication data through this project.

## API security

- Require HTTPS outside local development.
- Validate request schemas and amount bounds.
- Use constant-time signature comparison for webhook signatures.
- Verify webhook signatures against the exact raw request body.
- Enforce idempotency for order creation and event handling.
- Rate-limit authentication and order endpoints.
- Avoid leaking whether a credential prefix belongs to a valid merchant.
- Redact secrets and personal data from logs.

## Telegram bot security

- Restrict administrative commands to configured Telegram user IDs.
- Do not treat a Telegram username as a strong identity credential.
- Do not expose full API secrets in bot messages after initial creation.
- Provide credential revocation and session-safe admin actions.
- Keep bot tokens in deployment secrets, never in source control.

## Test data and privacy

Use synthetic merchant names, test emails, and fake order references. Do not use real customer transaction records, bank notifications, phone numbers, or identity documents in fixtures or screenshots.

## Incident response

If a secret is exposed:
1. Revoke it immediately.
2. Rotate the affected credential.
3. Review access and audit logs.
4. Remove the secret from current code and history where possible.
5. Notify affected project maintainers.

## Regulatory reading

For India, consult current RBI directions and obtain qualified legal/compliance advice before any real-money payment activity. Documentation links should be checked for the latest applicable versions before launch.
