import os
import asyncio
from dotenv import load_dotenv
from fastapi import FastAPI

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder, CommandHandler, ContextTypes,
    MessageHandler, CallbackQueryHandler,
    filters, ConversationHandler
)
from pymongo import MongoClient

from db_service import save_user, get_all_tags, reset_database

# Загрузка переменных окружения
load_dotenv()

# Подключение к MongoDB
client = MongoClient(os.getenv("MONGO_URI"))
db = client["mybot"]
users = db["users"]
tags_collection = db["tags_for_users"]

# FastAPI-приложение
app = FastAPI()

telegram_app = None

# Этапы регистрации
NAME, AGE, OCCUPATION, TAGS, GOAL, BIO = range(6)
TAGS_PER_PAGE = 10


# Команды Telegram-бота
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Привет! Для регистрации используй команду /register\n"
        "В твоей анкете будут следующие пункты:\n"
        "- имя/никнейм\n"
        "- возраст (можно пропустить)\n"
        "- занятость (можно пропустить)\n"
        "- цель, зачем ты сюда вообще пришёл :)\n"
        "- о себе (что угодно, ссылки даже например)"
    )


async def register(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    context.user_data["registration"] = {
        "user_id": user.id,
        "username": user.username or None
    }
    context.user_data["selected_tags"] = []
    await update.message.reply_text("Как к тебе обращаться?")
    return NAME


async def name_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["registration"]["name"] = update.message.text
    await update.message.reply_text("Сколько тебе лет? (можешь не отвечать и нажать /skip)")
    return AGE


async def age_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    if text.isdigit():
        context.user_data["registration"]["age"] = int(text)
    else:
        context.user_data["registration"]["age"] = None
    await update.message.reply_text(
        "Где ты учишься/работаешь? (университет (факультет, направление), работа и т.д.)\n"
        "Если не хочешь указывать — напиши /skip"
    )
    return OCCUPATION


async def skip_age(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["registration"]["age"] = None
    await update.message.reply_text(
        "Где ты учишься/работаешь? (университет (факультет, направление), работа и т.д.)\n"
        "Если не хочешь указывать — напиши /skip"
    )
    return OCCUPATION



async def skip_occupation(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["registration"]["occupation"] = None
    context.user_data["tag_page"] = 0
    await send_tags_page(update, context, 0)
    return TAGS


async def occupation_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["registration"]["occupation"] = update.message.text
    context.user_data["tag_page"] = 0
    await send_tags_page(update, context, 0)
    return TAGS


async def send_tags_page(update: Update, context: ContextTypes.DEFAULT_TYPE, page: int):
    all_tags = get_all_tags()
    selected_tags = context.user_data.get("selected_tags", [])
    total_pages = (len(all_tags) - 1) // TAGS_PER_PAGE + 1
    page = max(0, min(page, total_pages - 1))
    context.user_data["tag_page"] = page

    start_idx = page * TAGS_PER_PAGE
    end_idx = start_idx + TAGS_PER_PAGE
    tags_on_page = all_tags[start_idx:end_idx]

    keyboard = []
    for tag in tags_on_page:
        if tag in selected_tags:
            button_text = f"✅ {tag}"
        else:
            button_text = tag
        keyboard.append([InlineKeyboardButton(button_text, callback_data=f"tag_{tag}")])

    nav_buttons = []
    if page > 0:
        nav_buttons.append(InlineKeyboardButton("⬅️ Назад", callback_data="prev"))
    if page < total_pages - 1:
        nav_buttons.append(InlineKeyboardButton("➡️ Вперёд", callback_data="next"))
    if nav_buttons:
        keyboard.append(nav_buttons)

    keyboard.append([InlineKeyboardButton("✅ Завершить выбор", callback_data="done")])
    reply_markup = InlineKeyboardMarkup(keyboard)

    if update.callback_query:
        await update.callback_query.edit_message_text("Выбери интересы (теги):", reply_markup=reply_markup)
    else:
        await update.message.reply_text("Выбери интересы (теги):", reply_markup=reply_markup)


async def handle_tag_selection(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data

    if data == "next":
        await send_tags_page(update, context, context.user_data["tag_page"] + 1)
    elif data == "prev":
        await send_tags_page(update, context, context.user_data["tag_page"] - 1)
    elif data == "done":
        registration_data = context.user_data["registration"]
        registration_data["tags"] = context.user_data.get("selected_tags", [])
        save_user(registration_data)
        await query.edit_message_text("Зачем ты регистрируешься? Что ты ищешь?")
        return GOAL
    elif data.startswith("tag_"):
        tag = data[4:]
        selected = context.user_data.get("selected_tags", [])
        if tag in selected:
            selected.remove(tag)
        else:
            selected.append(tag)
        context.user_data["selected_tags"] = selected
        await send_tags_page(update, context, context.user_data["tag_page"])


async def goal_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["registration"]["goal"] = update.message.text
    await update.message.reply_text("Расскажи немного о себе (био):")
    return BIO


async def bio_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["registration"]["bio"] = update.message.text
    registration_data = context.user_data["registration"]
    registration_data["tags"] = context.user_data.get("selected_tags", [])
    save_user(registration_data)
    await update.message.reply_text("Регистрация завершена. Спасибо!")
    return ConversationHandler.END


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Регистрация отменена.")
    return ConversationHandler.END


# Запуск Telegram-бота при старте FastAPI
@app.on_event("startup")
async def start_bot():
    if os.getenv("RUN_MAIN") != "true":
        return
    global telegram_app
    telegram_app = ApplicationBuilder().token(os.getenv("TELEGRAM_TOKEN")).build()

    conv_handler = ConversationHandler(
        entry_points=[CommandHandler("register", register)],
        states={
            NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, name_received)],
            AGE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, age_received),
                CommandHandler("skip", skip_age)
            ],
            OCCUPATION: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, occupation_received),
                CommandHandler("skip", skip_occupation)
            ],
            TAGS: [CallbackQueryHandler(handle_tag_selection)],
            GOAL: [MessageHandler(filters.TEXT & ~filters.COMMAND, goal_received)],
            BIO: [MessageHandler(filters.TEXT & ~filters.COMMAND, bio_received)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
        per_user=True,
    )

    telegram_app.add_handler(CommandHandler("start", start))
    telegram_app.add_handler(conv_handler)

    reset_database()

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
