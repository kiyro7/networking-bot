import os
from dotenv import load_dotenv
from fastapi import FastAPI
from pymongo import MongoClient
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from db_services.db_service import get_all_tags, get_all_users, initialize_tags, reset_database
from bot.bot import *
from bot.buttons import *
from document_schemas.tags_schema import *

# FastAPI-приложение
app = FastAPI()


@app.get("/users")
def get_users():
    all_users = get_all_users()
    return all_users


@app.get("/tags")
def get_users():
    tags = get_all_tags()
    return {TAGS_TAGS_FIELD: tags}


# Запуск Telegram-бота при старте FastAPI
@app.on_event("startup")
async def start_bot():
    if os.getenv("RUN_MAIN") != "true":
        return
    global telegram_app
    telegram_app = ApplicationBuilder().token(os.getenv("TELEGRAM_TOKEN")).build()

    conv_handler = ConversationHandler(
        entry_points=[
                CommandHandler("register", register),
                MessageHandler(filters.Regex(f"^{BTN_REGISTER}$"), register),
                MessageHandler(filters.Regex(f"^{BTN_REDO_FORM}$"), register)
            ],
        states={
            NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, name_received)],
            AGE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, age_received),
                CommandHandler("skip", skip_age),
            ],
            OCCUPATION: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, occupation_received),
                CommandHandler("skip", skip_occupation),
            ],
            TAGS: [
                CallbackQueryHandler(handle_tag_selection),
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_special_buttons)
            ],
            GOAL: [MessageHandler(filters.TEXT & ~filters.COMMAND, goal_received)],
            BIO: [MessageHandler(filters.TEXT & ~filters.COMMAND, bio_received)],
        },
        fallbacks=[
            CommandHandler("cancel", cancel),
            CommandHandler("start", start)
        ]
    )

    telegram_app.add_handler(conv_handler)
    telegram_app.add_handler(CommandHandler("start", start))
    telegram_app.add_handler(CommandHandler("profile", profile))
    telegram_app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_buttons))

    # reset_database()
    default_tags = [
        "музыка", "спорт", "кино", "книги", "путешествия", "программирование",
        "еда", "технологии", "йога", "искусство", "игры", "авто"
    ]
    initialize_tags(default_tags)

    setup_scheduler(telegram_app)

    # запуск в фоне
    await telegram_app.initialize()
    await telegram_app.start()
    await telegram_app.updater.start_polling()


@app.on_event("shutdown")
async def shutdown_bot():
    global telegram_app
    await telegram_app.updater.stop()
    await telegram_app.stop()
    await telegram_app.shutdown()


def setup_scheduler(application):
    scheduler = AsyncIOScheduler()
    scheduler.add_job(match_waiting_users, "interval", seconds=10, args=[application.bot])
    scheduler.start()
