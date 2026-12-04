"""Telegram bot for sandbox merchant registration and test credentials."""
import os
import logging

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

from app import issue_credentials, merchant_for_telegram, register_merchant, revoke_credentials

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)


async def private_only(update: Update) -> bool:
    if update.effective_chat and update.effective_chat.type == "private":
        return True
    if update.message:
        await update.message.reply_text("For safety, use this command in a private chat with the bot.")
    return False


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await private_only(update):
        return
    await update.message.reply_text(
        "Welcome to Telegram Merchant Gateway (TMG) Sandbox.\n\n"
        "This bot creates test accounts and simulated API credentials only. "
        "It does not accept payments or move money.\n\n"
        "Commands:\n/register - create or find your sandbox merchant\n"
        "/credentials - rotate and display a new test key pair once\n"
        "/revoke - revoke your active test credentials\n"
        "/help - show help"
    )


async def register(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await private_only(update):
        return
    user = update.effective_user
    merchant_id = register_merchant(str(user.id), user.full_name or "Telegram merchant")
    await update.message.reply_text(
        f"Sandbox merchant ready.\nMerchant ID: {merchant_id}\n"
        "Use /credentials to generate a test API key and secret. "
        "Keep the secret private; it is shown only once."
    )


async def credentials(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await private_only(update):
        return
    user = update.effective_user
    merchant = merchant_for_telegram(str(user.id))
    if merchant is None:
        await update.message.reply_text("Please run /register first.")
        return
    api_key, api_secret = issue_credentials(merchant["id"])
    await update.message.reply_text(
        "NEW SANDBOX CREDENTIALS — shown once\n\n"
        f"API KEY:\n{api_key}\n\nAPI SECRET:\n{api_secret}\n\n"
        "Use these only in your local sandbox backend. Never publish or share the secret. "
        "Generating a new pair revokes the previous active pair."
    )


async def revoke(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await private_only(update):
        return
    merchant = merchant_for_telegram(str(update.effective_user.id))
    if merchant is None:
        await update.message.reply_text("No sandbox merchant found. Use /register first.")
        return
    revoke_credentials(merchant["id"])
    await update.message.reply_text("All active sandbox credentials have been revoked.")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await start(update, context)


def main():
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise RuntimeError("Set TELEGRAM_BOT_TOKEN in the environment.")
    application = Application.builder().token(token).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("register", register))
    application.add_handler(CommandHandler("credentials", credentials))
    application.add_handler(CommandHandler("revoke", revoke))
    application.add_handler(CommandHandler("help", help_command))
    application.run_polling()


if __name__ == "__main__":
    main()
