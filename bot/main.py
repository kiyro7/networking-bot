import os
from dotenv import load_dotenv
from fastapi import FastAPI
from pymongo import MongoClient
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from functools import wraps
from telegram import Update
from telegram.ext import ContextTypes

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


def username_required(func):
    @wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE, *args, **kwargs):
        user = update.effective_user
        if not user or not user.username:
            await update.message.reply_text("Пожалуйста, установите username в Telegram.")
            return
        return await func(update, context, *args, **kwargs)
    return wrapper


# Запуск Telegram-бота при старте FastAPI
@app.on_event("startup")
async def start_bot():
    if os.getenv("RUN_MAIN") != "true":
        return
    global telegram_app
    telegram_app = ApplicationBuilder().token(os.getenv("TELEGRAM_TOKEN")).build()

    # Оборачиваем командные хендлеры
    start_wrapped = username_required(start)
    profile_wrapped = username_required(profile)
    register_wrapped = username_required(register)
    name_received_wrapped = username_required(name_received)
    age_received_wrapped = username_required(age_received)
    skip_age_wrapped = username_required(skip_age)
    occupation_received_wrapped = username_required(occupation_received)
    skip_occupation_wrapped = username_required(skip_occupation)
    handle_tag_selection_wrapped = username_required(handle_tag_selection)
    handle_special_buttons_wrapped = username_required(handle_special_buttons)
    goal_received_wrapped = username_required(goal_received)
    bio_received_wrapped = username_required(bio_received)
    cancel_wrapped = username_required(cancel)
    handle_text_buttons_wrapped = username_required(handle_text_buttons)

    conv_handler = ConversationHandler(
        entry_points=[
                CommandHandler("register", register_wrapped),
                MessageHandler(filters.Regex(f"^{BTN_REGISTER}$"), register_wrapped),
                MessageHandler(filters.Regex(f"^{BTN_REDO_FORM}$"), register_wrapped)
            ],
        states={
            NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, name_received_wrapped)],
            AGE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, age_received_wrapped),
                CommandHandler("skip", skip_age_wrapped),
            ],
            OCCUPATION: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, occupation_received_wrapped),
                CommandHandler("skip", skip_occupation_wrapped),
            ],
            TAGS: [
                CallbackQueryHandler(handle_tag_selection_wrapped),
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_special_buttons_wrapped)
            ],
            GOAL: [MessageHandler(filters.TEXT & ~filters.COMMAND, goal_received_wrapped)],
            BIO: [MessageHandler(filters.TEXT & ~filters.COMMAND, bio_received_wrapped)],
        },
        fallbacks=[
            CommandHandler("cancel", cancel_wrapped),
            CommandHandler("start", start_wrapped)
        ]
    )

    telegram_app.add_handler(conv_handler)
    telegram_app.add_handler(CommandHandler("start", start_wrapped))
    telegram_app.add_handler(CommandHandler("profile", profile_wrapped))
    telegram_app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_buttons_wrapped))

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
