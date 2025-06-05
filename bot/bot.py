import os
import asyncio
from dotenv import load_dotenv

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import (
    ApplicationBuilder, CommandHandler, ContextTypes,
    MessageHandler, CallbackQueryHandler,
    filters, ConversationHandler
)

from db_services.db_service import save_user, get_all_tags, reset_database, get_user_by_id
from bot.messages import *

# Загрузка переменных окружения
load_dotenv()

telegram_app = None

# Этапы регистрации
NAME, AGE, OCCUPATION, TAGS, GOAL, BIO = range(6)
TAGS_PER_PAGE = 10


def get_user_profile_text(user_data):
    parts = [
        f"👤 Имя: {user_data.get('name', '—')}",
        f"🎂 Возраст: {user_data.get('age') if user_data.get('age') else '—'}",
        f"💼 Занятость: {user_data.get('occupation') or '—'}",
        f"🏷 Теги: {', '.join(user_data.get('tags', [])) or '—'}",
        f"🎯 Цель: {user_data.get('goal', '—')}",
        f"📝 Био: {user_data.get('bio', '—')}",
    ]
    return "\n".join(parts)


# Команды Telegram-бота
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(START_MESSAGE)


async def register(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    context.user_data["registration"] = {
        "user_id": user.id,
        "username": user.username or None
    }
    context.user_data["selected_tags"] = []
    await update.message.reply_text(USERNAME_MESSAGE)
    return NAME


async def name_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["registration"]["name"] = update.message.text
    await update.message.reply_text(AGE_MESSAGE)
    return AGE


async def age_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    if text.isdigit():
        if int(text) in range(1, 101):
            context.user_data["registration"]["age"] = int(text)
            await update.message.reply_text(OCCUPATION_MESSAGE)
            return OCCUPATION
        else:
            await update.message.reply_text(AGE_NOT_IN_RANGE_MESSAGE)
            return AGE
    else:
        await update.message.reply_text(AGE_NOT_INT_MESSAGE)
        return AGE



async def skip_age(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["registration"]["age"] = None
    await update.message.reply_text(OCCUPATION_MESSAGE)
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
        await update.callback_query.edit_message_text(TAGS_MESSAGE, reply_markup=reply_markup)
    else:
        await update.message.reply_text(TAGS_MESSAGE, reply_markup=reply_markup)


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
        await query.edit_message_text(GOAL_MESSAGE)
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
    await update.message.reply_text(BIO_MESSAGE)
    return BIO


async def bio_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["registration"]["bio"] = update.message.text
    registration_data = context.user_data["registration"]
    registration_data["tags"] = context.user_data.get("selected_tags", [])
    save_user(registration_data)

    profile_text = get_user_profile_text(registration_data)

    await update.message.reply_text(REGISTRATION_END_MESSAGE)
    await update.message.reply_text(f"📋 Твоя анкета:\n\n{profile_text}\nПосмотреть профиль: \profile")

    return ConversationHandler.END



async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(REGISTRATION_CANCELED_MESSAGE)
    return ConversationHandler.END


async def profile(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_data = get_user_by_id(user_id)

    if not user_data:
        await update.message.reply_text("Ты ещё не заполнил анкету. Напиши /register.")
        return

    reply_markup = ReplyKeyboardMarkup(
        [
            [KeyboardButton("Моя анкета")],
            [KeyboardButton("Заполнить анкету заново")]
        ],
        resize_keyboard=True
    )

    await update.message.reply_text("📄 Профиль", reply_markup=reply_markup)


async def handle_text_buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    user_id = update.effective_user.id

    if text == "Моя анкета":
        user_data = get_user_by_id(user_id)
        if user_data:
            profile_text = get_user_profile_text(user_data)
            markup = ReplyKeyboardMarkup(
                [[KeyboardButton("Назад")]],
                resize_keyboard=True
            )
            await update.message.reply_text(profile_text, reply_markup=markup)

    elif text == "Назад":
        await profile(update, context)

    elif text == "Заполнить анкету заново":
        return await register(update, context)
