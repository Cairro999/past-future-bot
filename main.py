from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters

from bot.config import TELEGRAM_BOT_TOKEN
from bot.handlers import (
    start, set_past, set_future, set_now, onboard, cancel, capsule,
    handle_message, handle_photo,
)
from bot.scheduler import scheduler_loop


async def post_init(app):
    """Jalankan scheduler loop sebagai task background saat bot start."""
    app.create_task(scheduler_loop(app))


def main():
    app = ApplicationBuilder().token(TELEGRAM_BOT_TOKEN).post_init(post_init).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("past", set_past))
    app.add_handler(CommandHandler("future", set_future))
    app.add_handler(CommandHandler("now", set_now))
    app.add_handler(CommandHandler("onboard", onboard))
    app.add_handler(CommandHandler("cancel", cancel))
    app.add_handler(CommandHandler("capsule", capsule))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    print("Bot sedang berjalan... Tekan Ctrl+C untuk berhenti.")
    app.run_polling()


if __name__ == "__main__":
    main()
