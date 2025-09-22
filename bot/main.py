import json
import os
from datetime import datetime
from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from telegram.ext import ContextTypes, filters
from telegram.error import Forbidden
from telegram import InlineKeyboardMarkup, InlineKeyboardButton

from db_services.db_service import *
from bot.bot import *
from bot.user_buttons import *
from document_schemas.tags_schema import *
from bot.protected_handlers import *
from bot.matching_service import *
from . import telegram_app
from statistics.tags_service import count_tag_popularity
from db_services.db_statistics import get_tags_statistics, get_and_write_users_count, finalize_daily_user_count, \
    get_daily_user_count, get_all_daily_history, get_all_users_stats

# FastAPI-приложение
app = FastAPI()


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
    telegram_app.add_handler(ProtectedAuthenticationCallbackQueryHandler(confirm_delete_profile_callback, pattern="^confirm_delete_profile$"))
    telegram_app.add_handler(ProtectedAuthenticationCallbackQueryHandler(cancel_delete_profile_callback, pattern="^cancel_delete_profile$"))
    telegram_app.add_handler(ProtectedUsernameCommandHandler(BTN_START_BOT, start))
    telegram_app.add_handler(ProtectedUsernameCommandHandler(BTN_PROFILE_BOT, profile))
    telegram_app.add_handler(ProtectedUsernameMessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_buttons))
    telegram_app.add_handler(ProtectedAuthenticationCallbackQueryHandler(disable_reminder_callback, pattern="^disable_broadcast$"))
    telegram_app.add_handler(ProtectedAuthenticationCallbackQueryHandler(thanks_reminder_callback, pattern="^thanks_broadcast$"))

    scheduler = AsyncIOScheduler(timezone="Europe/Moscow")
    scheduler.add_job(count_tag_popularity, "interval", hours=24)  # каждые 24 часа
    scheduler.add_job(get_and_write_users_count, "interval", minutes=20)  # каждые 20 секунд
    scheduler.add_job(finalize_daily_user_count, "cron", args=[datetime.utcnow().strftime("%Y-%m-%d")], minute=5)  # раз в день в 00:05
    scheduler.add_job(send_weekly_message, "cron", day_of_week="mon", hour=21, minute=21)  # каждый понедельник в 21:21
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


def get_html_text(title, data):
    return f"""
    <html>
      <head>
        <title>{title}</title>
        <meta charset="utf-8" />
      </head>
      <body>
        <pre>{data}</pre>
      </body>
    </html>
    """


@app.get("/users", response_class=HTMLResponse)
def get_users(request: Request):
    # Проверим заголовки — если это XHR / API-запрос, вернем "голый JSON"
    accept_header = request.headers.get("accept", "")
    if "application/json" in accept_header:
        return JSONResponse(content=get_all_users())

    # Иначе отдадим HTML с JSON внутри и кастомным <title>
    users = get_all_users()
    json_data = json.dumps(users)
    return HTMLResponse(content=get_html_text("users", json_data))


@app.get("/tags", response_class=HTMLResponse)
def get_tags(request: Request):
    accept_header = request.headers.get("accept", "")
    if "application/json" in accept_header:
        return JSONResponse(content={TAGS_TAGS_FIELD: get_all_tags()})
    all_tags = get_all_tags()
    json_data = json.dumps({TAGS_TAGS_FIELD: all_tags})
    return HTMLResponse(content=get_html_text("tags", json_data))


# def convert_likes_to_iso(likes):
#     for like in likes:
#         like['timestamp'] = like['timestamp'].isoformat()  # Преобразуем в ISO формат
#     return likes


@app.get("/likes", response_class=HTMLResponse)
def get_likes(request: Request):
    accept_header = request.headers.get("accept", "")
    likes = get_all_likes()

    if "application/json" in accept_header:
        return JSONResponse(content=likes)

    json_data = json.dumps(likes)
    return HTMLResponse(content=get_html_text("likes", json_data))


@app.get("/tags_stat", response_class=HTMLResponse)
def get_tags_stat(request: Request):
    accept_header = request.headers.get("accept", "")
    tags_stat = get_tags_statistics()

    if "application/json" in accept_header:
        return JSONResponse(content=tags_stat)

    json_data = json.dumps(tags_stat)
    return HTMLResponse(content=get_html_text("tags statistics", json_data))


@app.get("/users_count", response_class=HTMLResponse)
def get_users_count(request: Request):
    accept_header = request.headers.get("accept", "")
    users_stat = get_and_write_users_count()

    if "application/json" in accept_header:
        return JSONResponse(content=users_stat)

    json_data = json.dumps({"users count": users_stat})
    return HTMLResponse(content=get_html_text("users count", json_data))


@app.get("/users_daily", response_class=HTMLResponse)
def get_users_daily_stat(request: Request):
    accept_header = request.headers.get("accept", "")
    users_stat = get_all_daily_history()
    for item in users_stat:
        item["updated_at"] = item["updated_at"].isoformat()


    if "application/json" in accept_header:
        return JSONResponse(content=users_stat)

    json_data = json.dumps(users_stat)
    return HTMLResponse(content=get_html_text("users daily count", json_data))


@app.get("/users_stat", response_class=HTMLResponse)
def get_users_stat(request: Request):
    accept_header = request.headers.get("accept", "")
    users_stat = get_all_users_stats()

    if "application/json" in accept_header:
        return JSONResponse(content=users_stat)

    json_data = json.dumps(users_stat)
    return HTMLResponse(content=get_html_text("users stats", json_data))


@app.get("/del_user/{user_id}", response_class=HTMLResponse)
def delete_user_endpoint(request: Request, user_id: int):
    result = delete_user_by_id(user_id)

    if result is True:
        message = {"status": "success", "message": f"Пользователь {user_id} удалён"}
    else:
        message = {"status": "error", "message": str(result)}

    # Возвращаем JSON или HTML в зависимости от заголовка
    accept_header = request.headers.get("accept", "")
    if "application/json" in accept_header:
        return JSONResponse(content=message)

    return HTMLResponse(content=get_html_text("delete user", json.dumps(message, ensure_ascii=False)))


@app.get("/broadcast", response_class=HTMLResponse)
def broadcast_form():
    html_form = """
    <html>
      <head><meta charset="utf-8"><title>Broadcast</title></head>
      <body>
        <h3>Рассылка сообщения</h3>
        <form method="post">
          <label>Сообщение:</label><br>
          <textarea name="message" rows="5" cols="40"></textarea><br><br>

          <label>ID нужных (через запятую):</label><br>
          <input type="text" name="needed_ids" /><br><br>

          <label>ID ненужных (через запятую):</label><br>
          <input type="text" name="excluded_ids" /><br><br>

          <input type="submit" value="Отправить" />
        </form>
      </body>
    </html>
    """
    return HTMLResponse(content=html_form)


@app.post("/broadcast", response_class=HTMLResponse)
async def broadcast_message(
        request: Request,
        message: str = Form(...),
        needed_ids: str = Form(""),
        excluded_ids: str = Form("")
):
    all_users = get_all_users()
    all_ids = {u[USER_ID_FIELD] for u in all_users}

    needed_set = {int(x.strip()) for x in needed_ids.split(",") if x.strip().isdigit()}
    excluded_set = {int(x.strip()) for x in excluded_ids.split(",") if x.strip().isdigit()}

    # Определяем итоговый список получателей
    if not needed_set and not excluded_set:
        final_ids = all_ids
    elif needed_set and not excluded_set:
        final_ids = needed_set
    elif not needed_set and excluded_set:
        final_ids = all_ids - excluded_set
    else:  # оба заполнены
        final_ids = needed_set - excluded_set

    sent, failed = [], []

    for uid in final_ids:
        try:
            # проверяем что бот может писать этому пользователю
            await telegram_app.bot.send_message(chat_id=uid, text=message)
            sent.append(uid)
        except Forbidden:
            failed.append({"id": uid, "reason": "Нет диалога с пользователем"})
        except Exception as e:
            failed.append({"id": uid, "reason": str(e)})

    result = {
        "status": "done",
        "sent_count": len(sent),
        "sent": sent,
        "failed_count": len(failed),
        "failed": failed
    }

    accept_header = request.headers.get("accept", "")
    if "application/json" in accept_header:
        return JSONResponse(content=result)

    return HTMLResponse(content=get_html_text("broadcast result", json.dumps(result, ensure_ascii=False)))


async def send_weekly_message():
    """Отправка еженедельного сообщения всем пользователям (кроме отказавшихcя)."""
    all_users = get_all_users()
    all_ids = {u[USER_ID_FIELD] for u in all_users}

    disabled_ids = get_disabled_broadcast_users()
    final_ids = all_ids - disabled_ids

    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🙏 Спасибо", callback_data="thanks_broadcast"),
            InlineKeyboardButton("🚫 Отключить напоминания", callback_data="disable_broadcast")
        ]
    ])

    for uid in final_ids:
        try:
            await telegram_app.bot.send_message(chat_id=uid, text=REMINDER_MESSAGE, reply_markup=keyboard)
            await asyncio.sleep(0.05)  # чтобы не словить бан от телеги за спам
        except Forbidden:
            print(f"⚠️ Нет диалога с пользователем {uid}")
        except Exception as e:
            print(f"❌ Ошибка отправки {uid}: {e}")


async def disable_reminder_callback(update, context):
    user_id = update.effective_user.id
    add_user_to_disabled_broadcast(user_id)
    await update.callback_query.answer("Вы больше не будете получать напоминания ✅")
    await update.callback_query.edit_message_reply_markup(reply_markup=None)  # удаляем инлайн кнопки


async def thanks_reminder_callback(update, context):
    await update.callback_query.answer("🙏")
    await update.effective_chat.send_message("✨ Всегда пожалуйста!")
    await update.callback_query.edit_message_reply_markup(reply_markup=None)  # удаляем инлайн кнопки


@app.get("/users_reminder_off", response_class=HTMLResponse)
def get_disabled_reminders(request: Request):
    accept_header = request.headers.get("accept", "")

    # Получаем список юзеров
    disabled_users = list(get_disabled_broadcast_users())

    if "application/json" in accept_header:
        return JSONResponse(content=disabled_users)

    json_data = json.dumps(disabled_users, ensure_ascii=False, indent=4)
    return HTMLResponse(content=get_html_text("disabled reminders", json_data))


async def confirm_delete_profile_callback(update, context):
    user_id = update.effective_user.id
    result = delete_user_by_id(user_id)
    if result is True:
        await update.callback_query.answer("Ваш профиль удален ✅")
        await update.callback_query.message.reply_text(
            "Ваш профиль был удален. До свидания!",
            reply_markup=get_main_keyboard(user_registered=False)  # Обновляем клавиатуру
        )
    else:
        await update.callback_query.answer("Ошибка при удалении профиля ❌")
        await update.callback_query.message.reply_text(
            f"Не удалось удалить профиль: {result}",
            reply_markup=get_main_keyboard(user_registered=True)  # Обновляем клавиатуру
        )

    await update.callback_query.edit_message_reply_markup(reply_markup=None)  # удаляем инлайн кнопки


async def cancel_delete_profile_callback(update, context):
    await update.callback_query.answer("Удаление отменено ❌")
    await update.callback_query.message.reply_text(
        "Удаление профиля отменено.",
        reply_markup=get_main_keyboard(user_registered=True)  # Обновляем клавиатуру
    )
    await update.callback_query.edit_message_reply_markup(reply_markup=None)  # удаляем инлайн кнопки
