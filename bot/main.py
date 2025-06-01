from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder, CommandHandler, ContextTypes,
    MessageHandler, CallbackQueryHandler,
    filters, ConversationHandler
)
from pymongo import MongoClient
import os
from dotenv import load_dotenv

from db_service import save_user, get_all_tags, initialize_tags


# Команда /start
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Привет! Для регистрации используй команду /register")


# Начало регистрации
async def register(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    context.user_data["registration"] = {
        "user_id": user.id,
        "username": user.username or None
    }
    context.user_data["selected_tags"] = []
    await update.message.reply_text("Расскажи немного о себе (био):")
    return BIO


# Сбор био
async def bio_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["registration"]["bio"] = update.message.text
    context.user_data["tag_page"] = 0
    await send_tags_page(update, context, 0)
    return TAGS


# Отображение кнопок с тегами
async def send_tags_page(update: Update, context: ContextTypes.DEFAULT_TYPE, page: int):
    all_tags = get_all_tags()
    total_pages = (len(all_tags) - 1) // TAGS_PER_PAGE + 1
    page = max(0, min(page, total_pages - 1))  # ограничить в пределах
    context.user_data["tag_page"] = page

    start = page * TAGS_PER_PAGE
    end = start + TAGS_PER_PAGE
    tags_on_page = all_tags[start:end]

    keyboard = [[InlineKeyboardButton(tag, callback_data=f"tag_{tag}")] for tag in tags_on_page]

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


# Обработка выбора тегов и навигации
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
        await query.edit_message_text("Регистрация завершена. Спасибо!")
        return ConversationHandler.END
    elif data.startswith("tag_"):
        tag = data[4:]
        selected = context.user_data.get("selected_tags", [])
        if tag in selected:
            selected.remove(tag)
        else:
            selected.append(tag)
        context.user_data["selected_tags"] = selected
        await send_tags_page(update, context, context.user_data["tag_page"])


# Отмена
async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Регистрация отменена.")
    return ConversationHandler.END


if __name__ == "__main__":
    load_dotenv()

    client = MongoClient(os.getenv("MONGO_URI"))
    db = client["mybot"]
    users = db["users"]
    tags_collection = db["tags_for_users"]

    # Этапы
    BIO, TAGS = range(2)

    # Сколько тегов на странице
    TAGS_PER_PAGE = 10

    # Настройка бота
    app = ApplicationBuilder().token(os.getenv("TELEGRAM_TOKEN")).build()

    conv_handler = ConversationHandler(
        entry_points=[CommandHandler("register", register)],
        states={
            BIO: [MessageHandler(filters.TEXT & ~filters.COMMAND, bio_received)],
            TAGS: [CallbackQueryHandler(handle_tag_selection)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
        per_message=True,
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(conv_handler)

    default_tags = ["музыка", "спорт", "кино", "книги", "путешествия", "программирование",
                    "еда", "технологии", "йога", "искусство", "игры", "авто"]
    initialize_tags(default_tags)

    app.run_polling()
