import json
import os
from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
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

    registration_handler = ProtectedUsernameConversationHandler(
        entry_points=[
                ProtectedUsernameCommandHandler(BTN_REGISTER_BOT, register),
                ProtectedUsernameMessageHandler(filters.Regex(f"^{BTN_REGISTER}$"), register),
                ProtectedUsernameMessageHandler(filters.Regex(f"^{BTN_REDO_FORM}$"), register)
            ],
        states={
            NAME: [ProtectedUsernameMessageHandler(filters.TEXT & ~filters.COMMAND, name_received)],
            AGE: [
                ProtectedUsernameMessageHandler(filters.TEXT & ~filters.COMMAND, age_received),
                ProtectedUsernameCommandHandler(BTN_SKIP_BOT, skip_age),
            ],
            OCCUPATION: [
                ProtectedUsernameMessageHandler(filters.TEXT & ~filters.COMMAND, occupation_received),
                ProtectedUsernameCommandHandler(BTN_SKIP_BOT, skip_occupation),
            ],
            TAGS: [
                ProtectedUsernameCallbackQueryHandler(handle_tag_selection),
                ProtectedUsernameMessageHandler(filters.TEXT & ~filters.COMMAND, handle_special_buttons)
            ],
            GOAL: [ProtectedUsernameMessageHandler(filters.TEXT & ~filters.COMMAND, goal_received)],
            BIO: [ProtectedUsernameMessageHandler(filters.TEXT & ~filters.COMMAND, bio_received)],
            PHOTO: [
                ProtectedUsernameMessageHandler(filters.PHOTO & ~filters.TEXT, photo_received),
                ProtectedUsernameMessageHandler(~filters.PHOTO & ~filters.TEXT, photo_received),
                ProtectedUsernameMessageHandler(filters.TEXT & ~filters.COMMAND, handle_special_buttons),
            ],
        },
        fallbacks=[
            ProtectedUsernameCommandHandler(BTN_CANCEL_BOT, cancel),
            ProtectedUsernameCommandHandler(BTN_START_BOT, start)
        ]
    )

    matching_handler = ProtectedAuthenticationConversationHandler(
        entry_points=[ProtectedAuthenticationMessageHandler(filters.Regex(f"^{BTN_FIND_PERSON}$"), start_matching)],
        states={
            SHOWING_PROFILE: [
                ProtectedAuthenticationCallbackQueryHandler(handle_match_action),
            ],
        },
        fallbacks=[
            ProtectedUsernameCommandHandler(BTN_CANCEL_BOT, cancel),
            ProtectedUsernameCommandHandler(BTN_START_BOT, start)
        ]
    )

    mutual_likes_handler = ProtectedAuthenticationConversationHandler(
        entry_points=[ProtectedAuthenticationMessageHandler(filters.Regex(f"^{BTN_VIEW_MUTUAL_LIKES}$"), start_viewing_mutual_likes)],
        states={
            VIEWING_MUTUALS: [
                ProtectedAuthenticationMessageHandler(filters.TEXT & ~filters.COMMAND, handle_mutual_likes_navigation)
            ],
        },
        fallbacks=[
            ProtectedUsernameCommandHandler(BTN_CANCEL_BOT, cancel),
            ProtectedUsernameCommandHandler(BTN_START_BOT, start)
        ]
    )

    telegram_app.add_handler(registration_handler)
    telegram_app.add_handler(matching_handler)
    telegram_app.add_handler(mutual_likes_handler)
    telegram_app.add_handler(ProtectedUsernameCommandHandler(BTN_START_BOT, start))
    telegram_app.add_handler(ProtectedUsernameCommandHandler(BTN_PROFILE_BOT, profile))
    telegram_app.add_handler(ProtectedUsernameMessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_buttons))

    scheduler = AsyncIOScheduler()
    scheduler.add_job(check_and_save_mutual_likes, "interval", seconds=5)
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


@app.get("/users", response_class=HTMLResponse)
def get_users(request: Request):
    # Проверим заголовки — если это XHR / API-запрос, вернем "голый JSON"
    accept_header = request.headers.get("accept", "")
    if "application/json" in accept_header:
        return JSONResponse(content=get_all_users())

    # Иначе отдадим HTML с JSON внутри и кастомным <title>
    users = get_all_users()
    json_data = json.dumps(users)
    return HTMLResponse(content=f"""
    <html>
      <head>
        <title>users</title>
        <meta charset="utf-8" />
      </head>
      <body>
        <pre>{json_data}</pre>
      </body>
    </html>
    """)


@app.get("/tags", response_class=HTMLResponse)
def get_tags(request: Request):
    accept_header = request.headers.get("accept", "")
    if "application/json" in accept_header:
        return JSONResponse(content={TAGS_TAGS_FIELD: get_all_tags()})
    all_tags = get_all_tags()
    json_data = json.dumps({TAGS_TAGS_FIELD: all_tags})
    return HTMLResponse(content=f"""
        <html>
          <head>
            <title>tags</title>
            <meta charset="utf-8" />
          </head>
          <body>
            <pre>{json_data}</pre>
          </body>
        </html>
        """)


def convert_likes_to_iso(likes):
    for like in likes:
        like['timestamp'] = like['timestamp'].isoformat()  # Преобразуем в ISO формат
    return likes


@app.get("/likes", response_class=HTMLResponse)
def get_likes(request: Request):
    accept_header = request.headers.get("accept", "")
    likes = get_all_likes()
    likes = convert_likes_to_iso(likes)  # Преобразуем временные метки

    if "application/json" in accept_header:
        return JSONResponse(content=likes)

    json_data = json.dumps(likes)
    return HTMLResponse(content=f"""
        <html>
          <head>
            <title>likes</title>
            <meta charset="utf-8" />
          </head>
          <body>
            <pre>{json_data}</pre>
          </body>
        </html>
        """)


@app.get("/mutual_likes", response_class=HTMLResponse)
def get_mutual_likes(request: Request):
    accept_header = request.headers.get("accept", "")
    likes = get_all_mutual_likes()
    likes = convert_likes_to_iso(likes)  # Преобразуем временные метки

    if "application/json" in accept_header:
        return JSONResponse(content=likes)

    json_data = json.dumps(likes)
    return HTMLResponse(content=f"""
            <html>
              <head>
                <title>mutual likes</title>
                <meta charset="utf-8" />
              </head>
              <body>
                <pre>{json_data}</pre>
              </body>
            </html>
            """)
