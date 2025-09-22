import os
import asyncio
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

from bot.registration_service import *
from document_schemas.tags_schema import *
from bot.matching_service import *
from bot.messages import *
from db_services.db_service import *
from db_services.db_statistics import mark_user_active_today


async def profile(update: Update, context: ContextTypes.DEFAULT_TYPE, returned_from_form_view: bool = False):
    user_id = update.effective_user.id
    mark_user_active_today(user_id)
    user_data = get_user_by_id(user_id)
    if not user_data:
        await update.message.reply_text(UNREGISTERED_USER_MESSAGE)
        return
    like_count = get_like_count_for_user(user_id)
    if not returned_from_form_view:
        reply_markup = get_main_keyboard(user_registered=True, user_views_profile=True)
    else:
        reply_markup = get_main_keyboard(user_registered=True)
    await update.message.reply_text(f"Профиль\n❤️ Вас лайкнули: {like_count} человек", reply_markup=reply_markup)


async def handle_text_buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    user_id = update.effective_user.id
    mark_user_active_today(user_id)

    if text == BTN_MY_FORM:
        user_data = get_user_by_id(user_id)
        if user_data:
            profile_text = get_user_profile_text(user_data)
            markup = get_main_keyboard(user_registered=True, user_views_form=True)
            if user_data.get(USER_PHOTO_FIELD):
                await update.message.reply_photo(
                    photo=user_data[USER_PHOTO_FIELD],
                    caption=profile_text,
                    reply_markup=markup
                )
            else:
                await update.message.reply_text(profile_text, reply_markup=markup)
        else:
            return await update.message.reply_text(UNREGISTERED_USER_MESSAGE)
    elif text == BTN_REDO_FORM:
        return await register(update, context)
    elif text == BTN_RETURN_FROM_FORM:
        return await profile(update, context, returned_from_form_view=True)
    elif text == BTN_PROFILE:
        return await profile(update, context)
    elif text == BTN_CANCEL:
        return await cancel(update, context)
    elif text == BTN_START:
        return await start(update, context)
    elif text == BTN_SKIP:
        current_state = context.user_data.get(FIELD_CURRENT_STATE)
        if current_state == AGE:
            return await skip_age(update, context)
        elif current_state == OCCUPATION:
            return await skip_occupation(update, context)
    elif text == BTN_VIEW_MUTUAL_LIKES:
        return await start_viewing_mutual_likes(update, context)
    elif text == BTN_FIND_PERSON:
        return await start_matching(update, context)
    elif text == BTN_RETURN_MAIN_MENU:
        await update.message.reply_text(
            "Вы вернулись в главное меню",
            reply_markup=get_main_keyboard(user_registered=True)
        )
    elif text == BTN_DELETE_PROFILE:
        keyboard = InlineKeyboardMarkup([
            [
                InlineKeyboardButton("✅ Да, удалить", callback_data="confirm_delete_profile"),
                InlineKeyboardButton("❌ Отмена", callback_data="cancel_delete_profile")
            ]
        ])
        await update.message.reply_text(
            "Вы уверены, что хотите удалить свой профиль? Это действие нельзя отменить.",
            reply_markup=keyboard
        )
    else:
        user_id = update.effective_user.id
        user_data = get_user_by_id(user_id)

        reply_markup = get_main_keyboard(user_registered=bool(user_data))

        return await update.message.reply_text(UNKNOWN_COMMAND, reply_markup=reply_markup)
