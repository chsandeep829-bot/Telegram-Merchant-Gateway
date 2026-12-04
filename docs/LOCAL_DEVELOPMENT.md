# Local Development

## Requirements

- Python 3.11 or newer
- Telegram bot token only if you want to run the bot
- Turso database and Backblaze B2 bucket for cloud persistence/storage
- Fake sandbox data only

## Install

```bash
git clone https://github.com/chsandeep829-bot/Telegram-Merchant-Gateway.git
cd Telegram-Merchant-Gateway
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Export the variables from `.env` into your shell or configure them in your deployment platform. Set `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN` to use Turso. If they are blank, the app uses local SQLite for development/tests.

For B2 uploads, set `B2_ENDPOINT`, `B2_REGION`, `B2_BUCKET_NAME`, `B2_KEY_ID`, and `B2_APPLICATION_KEY`. Use the endpoint displayed in the B2 bucket details and a restricted application key for a private bucket. Never commit these values.

## Run

```bash
uvicorn app:app --reload --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/docs`.

## Run the Telegram bot

```bash
export TELEGRAM_BOT_TOKEN="your-test-bot-token"
python bot.py
```

## Run tests

```bash
pytest -q
```

## Sandbox file API

- `POST /v1/sandbox/files` — multipart form field `file`; accepts PDF, PNG, JPEG, or plain text up to 5 MB. Requires merchant sandbox headers and configured B2.
- `GET /v1/sandbox/files` — lists only the authenticated merchant's uploaded file metadata.

Files are stored privately in B2. The API does not make uploaded files public and does not accept real payment credentials, card data, UPI PINs, OTPs, or financial authentication secrets.

## Important

The API's simulated order statuses are not payment confirmations. Do not connect sandbox outcomes to real fulfilment or real customer payments.
