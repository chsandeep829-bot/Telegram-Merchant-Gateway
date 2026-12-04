# Local Development

## Requirements

- Python 3.11 or newer
- A Telegram bot token created through Telegram's official BotFather (optional; needed only to run the bot)
- Fake test data only

## Install

```bash
git clone https://github.com/chsandeep829-bot/Telegram-Merchant-Gateway.git
cd Telegram-Merchant-Gateway
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Set `TELEGRAM_BOT_TOKEN` only in your local environment if you want to run the bot. Do not commit it.

## Run the API

```bash
uvicorn app:app --reload --host 127.0.0.1 --port 8000
```

Open the interactive sandbox API docs at `http://127.0.0.1:8000/docs`.

## Run the Telegram bot

In a second terminal, with the same virtual environment and database path:

```bash
export TELEGRAM_BOT_TOKEN="your-test-bot-token"
python bot.py
```

Open a private chat with your bot and use `/start`, `/register`, and `/credentials`. The bot issues test credentials only.

## Run tests

```bash
pytest -q
```

## Test an order

Use the API key and secret returned once by the bot:

```bash
curl -X POST http://127.0.0.1:8000/v1/orders \
  -H "X-TMG-API-Key: YOUR_TEST_KEY" \
  -H "X-TMG-API-Secret: YOUR_TEST_SECRET" \
  -H "Content-Type: application/json" \
  -d '{"amount_minor":1250,"currency":"INR","merchant_order_id":"demo-001"}'
```

Then retrieve the order using `GET /v1/orders/{order_id}`. To demonstrate state transitions, call the sandbox-only `POST /sandbox/orders/{order_id}/simulate?status=succeeded` endpoint.

**Important:** simulated statuses are not payment confirmations. Do not connect this sandbox to real fulfilment, real customer payments, or real funds.
