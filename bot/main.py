import os
from dotenv import load_dotenv
from fastapi import FastAPI
from pymongo import MongoClient
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from functools import wraps
from telegram import Update
from telegram.ext import ContextTypes

from db_services.db_service import *
from bot.bot import *
from bot.user_buttons import *
from document_schemas.tags_schema import *
from bot.protected_handlers import *
from bot.matching_service import *

# FastAPI-приложение
app = FastAPI()

telegram_app = None


@app.get("/users")
def get_users():
    all_users = get_all_users()
    return all_users


@app.get("/tags")
def get_users():
    all_tags = get_all_tags()
    return {TAGS_TAGS_FIELD: all_tags}


@app.get("/likes")
def get_users():
    all_likes = get_all_likes()
    return all_likes


async def check_and_save_mutual_likes():
    mutual_likes = get_mutual_likes()
    for u1, u2 in mutual_likes:
        save_mutual_like(u1, u2)


# Запуск Telegram-бота при старте FastAPI
@app.on_event("startup")
async def start_bot():
    if os.getenv("RUN_MAIN") != "true":
        return
    global telegram_app

    # reset_database()
    default_tags = read_tags()
    initialize_tags(default_tags)
    import_data_from_files()

    telegram_app = ApplicationBuilder().token(os.getenv("TELEGRAM_TOKEN")).build()

    registration_handler = ProtectedConversationHandler(
        entry_points=[
                ProtectedCommandHandler(BTN_REGISTER_BOT, register),
                ProtectedMessageHandler(filters.Regex(f"^{BTN_REGISTER}$"), register),
                ProtectedMessageHandler(filters.Regex(f"^{BTN_REDO_FORM}$"), register)
            ],
        states={
            NAME: [ProtectedMessageHandler(filters.TEXT & ~filters.COMMAND, name_received)],
            AGE: [
                ProtectedMessageHandler(filters.TEXT & ~filters.COMMAND, age_received),
                ProtectedCommandHandler(BTN_SKIP_BOT, skip_age),
            ],
            OCCUPATION: [
                ProtectedMessageHandler(filters.TEXT & ~filters.COMMAND, occupation_received),
                ProtectedCommandHandler(BTN_SKIP_BOT, skip_occupation),
            ],
            TAGS: [
                ProtectedCallbackQueryHandler(handle_tag_selection),
                ProtectedMessageHandler(filters.TEXT & ~filters.COMMAND, handle_special_buttons)
            ],
            GOAL: [ProtectedMessageHandler(filters.TEXT & ~filters.COMMAND, goal_received)],
            BIO: [ProtectedMessageHandler(filters.TEXT & ~filters.COMMAND, bio_received)],
        },
        fallbacks=[
            ProtectedCommandHandler(BTN_CANCEL_BOT, cancel),
            ProtectedCommandHandler(BTN_START_BOT, start)
        ]
    )

    matching_handler = ProtectedConversationHandler(
        entry_points=[ProtectedMessageHandler(filters.Regex(f"^{BTN_FIND_PERSON}$"), start_matching)],
        states={
            SHOWING_PROFILE: [
                ProtectedCallbackQueryHandler(handle_match_action),
            ],
        },
        fallbacks=[
            ProtectedCommandHandler(BTN_CANCEL_BOT, cancel),
            ProtectedCommandHandler(BTN_START_BOT, start)
        ]
    )

    mutual_likes_handler = ProtectedConversationHandler(
        entry_points=[ProtectedMessageHandler(filters.Regex(f"^{BTN_VIEW_MUTUAL_LIKES}$"), start_viewing_mutual_likes)],
        states={
            VIEWING_MUTUALS: [
                ProtectedMessageHandler(filters.TEXT & ~filters.COMMAND, handle_mutual_likes_navigation)
            ],
        },
        fallbacks=[
            ProtectedCommandHandler(BTN_CANCEL_BOT, cancel),
            ProtectedCommandHandler(BTN_START_BOT, start)
        ]
    )

    telegram_app.add_handler(registration_handler)
    telegram_app.add_handler(matching_handler)
    telegram_app.add_handler(mutual_likes_handler)
    telegram_app.add_handler(ProtectedCommandHandler(BTN_START_BOT, start))
    telegram_app.add_handler(ProtectedCommandHandler(BTN_PROFILE_BOT, profile))
    telegram_app.add_handler(ProtectedMessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_buttons))

    scheduler = AsyncIOScheduler()
    scheduler.add_job(check_and_save_mutual_likes, "interval", seconds=5)  # todo: в проде поменять на пару (десятков?) минут
    scheduler.start()

    # запуск в фоне
    await telegram_app.initialize()
    await telegram_app.start()
    await telegram_app.updater.start_polling()


@app.on_event("shutdown")
async def shutdown_bot():
    global telegram_app
    export_data_to_files()
    await telegram_app.updater.stop()
    await telegram_app.stop()
    await telegram_app.shutdown()
