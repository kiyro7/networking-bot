from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton, Bot
from telegram.ext import ContextTypes, ConversationHandler

from db_services.db_service import save_user, get_all_tags, reset_database, get_user_by_id
from bot.messages import *
from bot.user_buttons import *
from bot.bot_buttons import *
from bot.user_data_fields import *
from document_schemas.user_schema import *


# Этапы регистрации
NAME, AGE, OCCUPATION, TAGS, GOAL, BIO = range(6)
TAGS_PER_PAGE = 10
ALL_SPECIAL_BUTTONS = get_all_buttons()


def get_user_profile_text(user_data):
    parts = [
        f"👤 Имя: {user_data.get(USER_NAME_FIELD, '—')}",
        f"🎂 Возраст: {user_data.get(USER_AGE_FIELD) if user_data.get(USER_AGE_FIELD) else '—'}",
        f"💼 Занятость: {user_data.get(USER_OCCUPATION_FIELD) if user_data.get(USER_OCCUPATION_FIELD) else '—'}",
        f"🏷 Теги: {', '.join(user_data.get(USER_INTERESTS_FIELD, [])) or '—'}",
        f"🎯 Цель: {user_data.get(USER_GOAL_FIELD, '—')}",
        f"📝 Био: {user_data.get(USER_BIO_FIELD, '—')}",
    ]
    return "\n".join(parts)


def get_main_keyboard(user_registered: bool, user_views_form: bool = False) -> ReplyKeyboardMarkup:
    buttons = []
    if not user_registered:
        buttons.append([KeyboardButton(BTN_START)])
        buttons.append([KeyboardButton(BTN_REGISTER)])
    elif user_views_form:
        buttons.append([KeyboardButton(BTN_REDO_FORM)])
        buttons.append([KeyboardButton(BTN_RETURN_FROM_FORM)])
    else:
        buttons.append([KeyboardButton(BTN_PROFILE), KeyboardButton(BTN_MY_FORM)])
        buttons.append([KeyboardButton(BTN_FIND_PERSON), KeyboardButton(BTN_VIEW_MUTUAL_LIKES)])
    return ReplyKeyboardMarkup(buttons, resize_keyboard=True)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    is_registered = bool(get_user_by_id(user_id))
    reply_markup = get_main_keyboard(is_registered)
    if FIELD_CURRENT_STATE in context.user_data:
        del context.user_data[FIELD_CURRENT_STATE]

    await update.message.reply_text(START_MESSAGE, reply_markup=reply_markup)
    return ConversationHandler.END  # ← Добавлено: завершает диалог


async def handle_special_buttons(update, context):
    if not update or not update.message:
        return None

    text = update.message.text
    current_state = context.user_data.get(FIELD_CURRENT_STATE)

    # Разрешённые действия
    if text == BTN_CANCEL:
        return await cancel(update, context)
    elif text == BTN_START:
        return await start(update, context)
    elif text == BTN_PROFILE:
        return await profile(update, context)
    elif text == BTN_SKIP:
        if current_state == AGE:
            return await skip_age(update, context)
        elif current_state == OCCUPATION:
            return await skip_occupation(update, context)
        else:
            await update.message.reply_text("Этот шаг нельзя пропустить, пожалуйста заполни это поле")
            return current_state

    # Универсальная проверка — если это спецкнопка, но не подходит к текущему шагу
    if text in ALL_SPECIAL_BUTTONS:
        await update.message.reply_text("Невозможный ввод на этом шаге, пожалуйста введи другое")
        return current_state

    # Не спецкнопка — позволяем обработку дальше
    return None


def get_registration_keyboard(extra_buttons: list[str] = None) -> ReplyKeyboardMarkup:
    buttons = [[KeyboardButton(BTN_START)], [KeyboardButton(BTN_CANCEL)]]
    if extra_buttons:
        for btn in extra_buttons:
            buttons.append([KeyboardButton(btn)])
    return ReplyKeyboardMarkup(buttons, resize_keyboard=True)


async def register(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    context.user_data[FIELD_REGISTRATION] = {
        USER_ID_FIELD: user.id,
        USER_USERNAME_FIELD: user.username or None
    }
    context.user_data[FIELD_SELECTED_TAGS] = []

    await update.message.reply_text(USERNAME_MESSAGE, reply_markup=get_registration_keyboard())
    context.user_data[FIELD_CURRENT_STATE] = NAME
    return NAME


async def name_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    result = await handle_special_buttons(update, context)
    if result is not None:
        return result
    context.user_data[FIELD_REGISTRATION][USER_NAME_FIELD] = update.message.text
    await update.message.reply_text(AGE_MESSAGE, reply_markup=get_registration_keyboard([BTN_SKIP]))
    context.user_data[FIELD_CURRENT_STATE] = AGE
    return AGE


async def age_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    result = await handle_special_buttons(update, context)
    if result is not None:
        return result
    context.user_data[FIELD_CURRENT_STATE] = AGE
    text = update.message.text
    if text.isdigit():
        if int(text) in range(1, 101):
            context.user_data[FIELD_REGISTRATION][USER_AGE_FIELD] = int(text)
            await update.message.reply_text(OCCUPATION_MESSAGE, reply_markup=get_registration_keyboard([BTN_SKIP]))
            context.user_data[FIELD_CURRENT_STATE] = OCCUPATION
            return OCCUPATION
        else:
            await update.message.reply_text(AGE_NOT_IN_RANGE_MESSAGE, reply_markup=get_registration_keyboard([BTN_SKIP]))
            return AGE
    else:
        await update.message.reply_text(AGE_NOT_INT_MESSAGE, reply_markup=get_registration_keyboard([BTN_SKIP]))
        return AGE


async def skip_age(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data[FIELD_REGISTRATION][USER_AGE_FIELD] = None
    await update.message.reply_text(OCCUPATION_MESSAGE, reply_markup=get_registration_keyboard([BTN_SKIP]))
    context.user_data[FIELD_CURRENT_STATE] = OCCUPATION
    return OCCUPATION


async def skip_occupation(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data[FIELD_REGISTRATION][USER_OCCUPATION_FIELD] = None
    context.user_data[FIELD_TAG_PAGE] = 0
    context.user_data[FIELD_CURRENT_STATE] = TAGS
    await send_tags_page(update, context, 0)
    return TAGS


async def occupation_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    result = await handle_special_buttons(update, context)
    if result is not None:
        return result
    context.user_data[FIELD_REGISTRATION][USER_OCCUPATION_FIELD] = update.message.text
    context.user_data[FIELD_TAG_PAGE] = 0
    context.user_data[FIELD_CURRENT_STATE] = TAGS
    await send_tags_page(update, context, 0)
    return TAGS


async def send_tags_page(update: Update, context: ContextTypes.DEFAULT_TYPE, page: int):
    all_tags = get_all_tags()
    selected_tags = context.user_data.get(FIELD_SELECTED_TAGS, [])
    total_pages = (len(all_tags) - 1) // TAGS_PER_PAGE + 1
    page = max(0, min(page, total_pages - 1))
    context.user_data[FIELD_TAG_PAGE] = page

    start_idx = page * TAGS_PER_PAGE
    end_idx = start_idx + TAGS_PER_PAGE
    tags_on_page = all_tags[start_idx:end_idx]

    keyboard = []
    for tag in tags_on_page:
        if tag in selected_tags:
            button_text = f"✅ {tag}"
        else:
            button_text = tag
        keyboard.append([InlineKeyboardButton(button_text, callback_data=f"{BTN_TAG_PREFIX}{tag}")])

    nav_buttons = []
    if page > 0:
        nav_buttons.append(InlineKeyboardButton(BTN_TAG_PREV, callback_data=BTN_TAG_PREV_BOT))
    if page < total_pages - 1:
        nav_buttons.append(InlineKeyboardButton(BTN_TAG_NEXT, callback_data=BTN_TAG_NEXT_BOT))
    if nav_buttons:
        keyboard.append(nav_buttons)

    keyboard.append([InlineKeyboardButton(BTN_TAG_DONE, callback_data=BTN_TAG_DONE_BOT)])
    reply_markup = InlineKeyboardMarkup(keyboard)

    if update.callback_query:
        try:
            await update.callback_query.edit_message_text(TAGS_MESSAGE, reply_markup=reply_markup)
        except Exception as e:
            print(f"Error editing message: {e}")
    else:
        await update.message.reply_text(TAGS_MESSAGE, reply_markup=reply_markup)
        await update.message.reply_text("Выбери теги с помощью кнопок выше 👆", reply_markup=get_registration_keyboard())


async def handle_tag_selection(update: Update, context: ContextTypes.DEFAULT_TYPE):
    result = await handle_special_buttons(update, context)
    if result is not None:
        return result
    query = update.callback_query
    await query.answer()
    data = query.data

    if data == BTN_TAG_NEXT_BOT:
        await send_tags_page(update, context, context.user_data[FIELD_TAG_PAGE] + 1)
    elif data == BTN_TAG_PREV_BOT:
        await send_tags_page(update, context, context.user_data[FIELD_TAG_PAGE] - 1)
    elif data == BTN_TAG_DONE_BOT:
        registration_data = context.user_data[FIELD_REGISTRATION]
        registration_data["tags"] = context.user_data.get(FIELD_SELECTED_TAGS, [])
        await query.message.delete()
        await context.bot.send_message(
            chat_id=query.from_user.id,
            text=GOAL_MESSAGE,
            reply_markup=get_registration_keyboard()
        )
        context.user_data[FIELD_CURRENT_STATE] = GOAL
        return GOAL
    elif data.startswith(BTN_TAG_PREFIX):
        tag = data[len(BTN_TAG_PREFIX):]
        selected = context.user_data.get(FIELD_SELECTED_TAGS, [])
        if tag in selected:
            selected.remove(tag)
        else:
            selected.append(tag)
        context.user_data[FIELD_SELECTED_TAGS] = selected
        await send_tags_page(update, context, context.user_data[FIELD_TAG_PAGE])


async def goal_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    result = await handle_special_buttons(update, context)
    if result is not None:
        return result
    context.user_data[FIELD_REGISTRATION][USER_GOAL_FIELD] = update.message.text
    await update.message.reply_text(BIO_MESSAGE, reply_markup=get_registration_keyboard())
    context.user_data[FIELD_CURRENT_STATE] = BIO
    return BIO


async def bio_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    result = await handle_special_buttons(update, context)
    if result is not None:
        return result
    context.user_data[FIELD_REGISTRATION][USER_BIO_FIELD] = update.message.text
    registration_data = context.user_data[FIELD_REGISTRATION]
    registration_data[USER_INTERESTS_FIELD] = context.user_data.get(FIELD_SELECTED_TAGS, [])
    save_user(registration_data)

    profile_text = get_user_profile_text(registration_data)
    reply_markup = get_main_keyboard(user_registered=True)

    await update.message.reply_text(REGISTRATION_END_MESSAGE)
    await update.message.reply_text(f"📋 Твоя анкета:\n\n{profile_text}", reply_markup=reply_markup)
    context.user_data.pop(FIELD_CURRENT_STATE, None)
    return ConversationHandler.END


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    is_registered = bool(get_user_by_id(user_id))
    reply_markup = get_main_keyboard(is_registered)

    await update.message.reply_text(REGISTRATION_CANCELED_MESSAGE, reply_markup=reply_markup)
    context.user_data.pop(FIELD_CURRENT_STATE, None)
    return ConversationHandler.END
