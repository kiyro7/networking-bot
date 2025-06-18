import os
import asyncio
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton, Bot
from telegram.error import TelegramError
from telegram.ext import (
    ApplicationBuilder, CommandHandler, ContextTypes,
    MessageHandler, CallbackQueryHandler,
    filters, ConversationHandler
)

from bot.registration_service import *
from document_schemas.tags_schema import *


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    is_registered = bool(get_user_by_id(user_id))
    reply_markup = get_main_keyboard(is_registered)
    del context.user_data["current_state"]

    await update.message.reply_text(START_MESSAGE, reply_markup=reply_markup)
    return ConversationHandler.END  # ← Добавлено: завершает диалог


async def profile(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_data = get_user_by_id(user_id)
    if not user_data:
        await update.message.reply_text(UNREGISTERED_USER_MESSAGE)
        return
    reply_markup = get_main_keyboard(user_registered=True)
    await update.message.reply_text(PROFILE_MESSAGE, reply_markup=reply_markup)


async def handle_text_buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    user_id = update.effective_user.id

    if text == BTN_MY_FORM:
        user_data = get_user_by_id(user_id)
        if user_data:
            profile_text = get_user_profile_text(user_data)
            markup = get_main_keyboard(user_registered=True)
            return await update.message.reply_text(profile_text, reply_markup=markup)
        else:
            return await update.message.reply_text(UNREGISTERED_USER_MESSAGE)
    elif text == BTN_REDO_FORM:
        return await register(update, context)
    elif text == BTN_PROFILE:
        return await profile(update, context)
    elif text == BTN_CANCEL:
        return await cancel(update, context)
    elif text == BTN_START:
        return await start(update, context)
    elif text == BTN_SKIP:
        current_state = context.user_data.get("current_state")
        if current_state == AGE:
            return await skip_age(update, context)
        elif current_state == OCCUPATION:
            return await skip_occupation(update, context)
