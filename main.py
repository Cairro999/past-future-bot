from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters

from bot.config import TELEGRAM_BOT_TOKEN, ALLOWED_USER_IDS
from bot.handlers import (
    start, set_past, set_future, set_now, onboard, cancel, capsule,
    memory_cmd, export_cmd, story_cmd, contrast_cmd, recall_cmd, mood_cmd,
    spend_cmd, handle_message, handle_photo,
)
from bot.scheduler import scheduler_loop
from bot.storage import get_known_user_ids


async def post_init(app):
    """Scheduler background + sinyal online (monitoring sederhana)."""
    app.create_task(scheduler_loop(app))
    try:
        # Kabari user pertama bahwa bot baru saja online/restart (tanda deploy/crash)
        for uid in get_known_user_ids(limit=1):
            await app.bot.send_message(chat_id=uid, text="🟢 Bot online. Semua sistem berjalan normal.")
    except Exception:
        pass


def main():
    app = ApplicationBuilder().token(TELEGRAM_BOT_TOKEN).post_init(post_init).build()

    # Whitelist: kalau ALLOWED_USER_IDS diisi, hanya user itu yang dilayani
    user_filter = filters.User(user_id=ALLOWED_USER_IDS) if ALLOWED_USER_IDS else filters.ALL

    app.add_handler(CommandHandler("start", start, filters=user_filter))
    app.add_handler(CommandHandler("past", set_past, filters=user_filter))
    app.add_handler(CommandHandler("future", set_future, filters=user_filter))
    app.add_handler(CommandHandler("now", set_now, filters=user_filter))
    app.add_handler(CommandHandler("onboard", onboard, filters=user_filter))
    app.add_handler(CommandHandler("cancel", cancel, filters=user_filter))
    app.add_handler(CommandHandler("capsule", capsule, filters=user_filter))
    app.add_handler(CommandHandler("memory", memory_cmd, filters=user_filter))
    app.add_handler(CommandHandler("export", export_cmd, filters=user_filter))
    app.add_handler(CommandHandler("story", story_cmd, filters=user_filter))
    app.add_handler(CommandHandler("contrast", contrast_cmd, filters=user_filter))
    app.add_handler(CommandHandler("recall", recall_cmd, filters=user_filter))
    app.add_handler(CommandHandler("mood", mood_cmd, filters=user_filter))
    app.add_handler(CommandHandler("spend", spend_cmd, filters=user_filter))
    app.add_handler(MessageHandler(user_filter & filters.PHOTO, handle_photo))
    app.add_handler(MessageHandler(user_filter & filters.TEXT & ~filters.COMMAND, handle_message))

    print("Bot sedang berjalan... Tekan Ctrl+C untuk berhenti.")
    app.run_polling()


if __name__ == "__main__":
    main()
