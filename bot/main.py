"""Portfolio bot — main entry point."""
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters

from bot.config import load_bot_config
from bot.handlers import (
    start_handler, refresh_handler, networth_handler,
    xirr_handler, allocation_handler, tax_handler,
)
from bot.file_handler import file_handler, menu_reply_handler
from bot.scheduler import register_jobs

logging.basicConfig(
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    level=logging.INFO,
)


def main():
    config = load_bot_config()
    token = config["bot_token"]
    if not token or token.startswith("REPLACE"):
        print("[ERROR] Set PORTFOLIO_BOT_TOKEN env var or update config/settings.yaml")
        sys.exit(1)
    app = (
        ApplicationBuilder()
        .token(token)
        .read_timeout(30)
        .write_timeout(30)
        .connect_timeout(15)
        .build()
    )
    app.add_handler(CommandHandler("start", start_handler))
    app.add_handler(CommandHandler("refresh", refresh_handler))
    app.add_handler(CommandHandler("networth", networth_handler))
    app.add_handler(CommandHandler("xirr", xirr_handler))
    app.add_handler(CommandHandler("allocation", allocation_handler))
    app.add_handler(CommandHandler("tax", tax_handler))
    app.add_handler(MessageHandler(filters.Document.ALL, file_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, menu_reply_handler))
    register_jobs(app)
    print("[INFO] Bot starting (long-polling)...")
    app.run_polling()


if __name__ == "__main__":
    main()
