from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton, Bot
from telegram.ext import ContextTypes, ConversationHandler

from db_services.db_service import save_user, get_all_tags, reset_database, get_user_by_id
from bot.messages import *
from bot.user_buttons import *
from bot.bot_buttons import *
from bot.user_data_fields import *
from document_schemas.user_schema import *
from db_services.db_statistics import get_and_write_users_count, mark_user_active_today


# Этапы регистрации
NAME, AGE, OCCUPATION, TAGS, GOAL, BIO, PHOTO = range(7)
TAGS_PER_PAGE = 10
ALL_SPECIAL_BUTTONS = get_all_buttons()
MIN_AGE, MAX_AGE = 1, 100

MAX_TEXT_LENGTH = 2000  # Максимальное количество символов для текстовых полей
MAX_PHOTO_MB = 2       # Максимальный размер фото в мегабайтах


def is_text_too_long(text: str) -> bool:
    return len(text) > MAX_TEXT_LENGTH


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


def get_main_keyboard(user_registered: bool, user_views_form: bool = False, user_views_profile: bool = False) -> ReplyKeyboardMarkup:
    buttons = []
    if not user_registered:
        buttons.append([KeyboardButton(BTN_START)])
        buttons.append([KeyboardButton(BTN_REGISTER)])
    elif user_views_form:
        buttons.append([KeyboardButton(BTN_REDO_FORM)])
        buttons.append([KeyboardButton(BTN_RETURN_FROM_FORM)])
    elif user_views_profile:
        buttons.append([KeyboardButton(BTN_DELETE_PROFILE)])
        buttons.append([KeyboardButton(BTN_RETURN_MAIN_MENU)])
    else:
        buttons.append([KeyboardButton(BTN_PROFILE), KeyboardButton(BTN_MY_FORM)])
        buttons.append([KeyboardButton(BTN_FIND_PERSON), KeyboardButton(BTN_VIEW_MUTUAL_LIKES)])
    return ReplyKeyboardMarkup(buttons, resize_keyboard=True)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    mark_user_active_today(user_id)
    is_registered = bool(get_user_by_id(user_id))
    reply_markup = get_main_keyboard(is_registered)
    if FIELD_CURRENT_STATE in context.user_data:
        del context.user_data[FIELD_CURRENT_STATE]

    await update.message.reply_text(f"Привет, нас тут уже {get_and_write_users_count()}!\n\n" + START_MESSAGE, reply_markup=reply_markup)
    # await update.message.reply_photo(
    #     photo=open(START_IMAGE_PATH, mode="rb"),  # локальный файл
    #     caption=START_MESSAGE,  # текст под фото
    #     reply_markup=reply_markup
    # )
    return ConversationHandler.END


async def handle_special_buttons(update, context):
    if not update or not update.message:
        return None

    text = update.message.text
    current_state = context.user_data.get(FIELD_CURRENT_STATE)
    mark_user_active_today(update.effective_user.id)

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
        elif current_state == PHOTO:
            return await skip_photo(update, context)
        else:
            await update.message.reply_text(CANT_SKIP_STEP_MESSAGE)
            return current_state

    # Универсальная проверка — если это спецкнопка, но не подходит к текущему шагу
    if text in ALL_SPECIAL_BUTTONS:
        await update.message.reply_text(NOT_REGISTRATION_COMMAND_MESSAGE)
        return current_state

    # Не спецкнопка — позволяем обработку дальше
    return None


def get_registration_keyboard(extra_buttons: list[str] = None) -> ReplyKeyboardMarkup:
    buttons = [[KeyboardButton(BTN_CANCEL)]]
    if extra_buttons:
        for btn in extra_buttons:
            buttons.append([KeyboardButton(btn)])
    return ReplyKeyboardMarkup(buttons, resize_keyboard=True)


async def register(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    mark_user_active_today(update.effective_user.id)
    context.user_data[FIELD_REGISTRATION] = {
        USER_ID_FIELD: user.id,
        USER_USERNAME_FIELD: user.username or None
    }
    context.user_data[FIELD_SELECTED_TAGS] = []

    await update.message.reply_text(USERNAME_MESSAGE, reply_markup=get_registration_keyboard())
    context.user_data[FIELD_CURRENT_STATE] = NAME
    return NAME


async def name_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    mark_user_active_today(update.effective_user.id)
    result = await handle_special_buttons(update, context)
    if result is not None:
        return result
    if is_text_too_long(update.message.text):
        await update.message.reply_text(
            f"⚠️ Максимальная длина текста — {MAX_TEXT_LENGTH} символов, давай поменьше простыню)",
            reply_markup=get_registration_keyboard()
        )
        return NAME
    context.user_data[FIELD_REGISTRATION][USER_NAME_FIELD] = update.message.text
    await update.message.reply_text(AGE_MESSAGE, reply_markup=get_registration_keyboard([BTN_SKIP]))
    context.user_data[FIELD_CURRENT_STATE] = AGE
    return AGE


async def age_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    mark_user_active_today(update.effective_user.id)
    result = await handle_special_buttons(update, context)
    if result is not None:
        return result
    context.user_data[FIELD_CURRENT_STATE] = AGE
    text = update.message.text
    if text.isdigit():
        if int(text) in range(MIN_AGE, MAX_AGE + 1):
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
    mark_user_active_today(update.effective_user.id)
    context.user_data[FIELD_REGISTRATION][USER_AGE_FIELD] = None
    await update.message.reply_text(OCCUPATION_MESSAGE, reply_markup=get_registration_keyboard([BTN_SKIP]))
    context.user_data[FIELD_CURRENT_STATE] = OCCUPATION
    return OCCUPATION


async def occupation_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    mark_user_active_today(update.effective_user.id)
    result = await handle_special_buttons(update, context)
    if result is not None:
        return result
    if is_text_too_long(update.message.text):
        await update.message.reply_text(
            f"⚠️ Максимальная длина текста — {MAX_TEXT_LENGTH} символов, давай поменьше простыню)",
            reply_markup=get_registration_keyboard()
        )
        return OCCUPATION
    context.user_data[FIELD_REGISTRATION][USER_OCCUPATION_FIELD] = update.message.text
    context.user_data[FIELD_TAG_PAGE] = 0
    context.user_data[FIELD_CURRENT_STATE] = TAGS
    await send_tags_page(update, context, 0)
    return TAGS


async def skip_occupation(update: Update, context: ContextTypes.DEFAULT_TYPE):
    mark_user_active_today(update.effective_user.id)
    context.user_data[FIELD_REGISTRATION][USER_OCCUPATION_FIELD] = None
    context.user_data[FIELD_TAG_PAGE] = 0
    context.user_data[FIELD_CURRENT_STATE] = TAGS
    await send_tags_page(update, context, 0)
    return TAGS


async def send_tags_page(update: Update, context: ContextTypes.DEFAULT_TYPE, page: int):
    mark_user_active_today(update.effective_user.id)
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
        await update.message.reply_text(SELECT_TAGS_MESSAGE, reply_markup=get_registration_keyboard())


async def handle_tag_selection(update: Update, context: ContextTypes.DEFAULT_TYPE):
    mark_user_active_today(update.effective_user.id)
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
        registration_data[USER_INTERESTS_FIELD] = context.user_data.get(FIELD_SELECTED_TAGS, [])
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
    mark_user_active_today(update.effective_user.id)
    result = await handle_special_buttons(update, context)
    if result is not None:
        return result
    if is_text_too_long(update.message.text):
        await update.message.reply_text(
            f"⚠️ Максимальная длина текста — {MAX_TEXT_LENGTH} символов, давай поменьше простыню)",
            reply_markup=get_registration_keyboard()
        )
        return GOAL
    context.user_data[FIELD_REGISTRATION][USER_GOAL_FIELD] = update.message.text
    await update.message.reply_text(BIO_MESSAGE, reply_markup=get_registration_keyboard())
    context.user_data[FIELD_CURRENT_STATE] = BIO
    return BIO


async def bio_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    mark_user_active_today(update.effective_user.id)
    result = await handle_special_buttons(update, context)
    if result is not None:
        return result
    if is_text_too_long(update.message.text):
        await update.message.reply_text(
            f"⚠️ Максимальная длина текста — {MAX_TEXT_LENGTH} символов, давай поменьше простыню)",
            reply_markup=get_registration_keyboard()
        )
        return BIO

    context.user_data[FIELD_REGISTRATION][USER_BIO_FIELD] = update.message.text

    await update.message.reply_text(
        ADD_PHOTO_MESSAGE,
        reply_markup=get_registration_keyboard([BTN_SKIP])
    )
    context.user_data[FIELD_CURRENT_STATE] = PHOTO
    return PHOTO


async def photo_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    mark_user_active_today(update.effective_user.id)
    if not update.message.photo:
        await update.message.reply_text(NOT_PHOTO_MESSAGE)
        return PHOTO

    # Берем самое большое фото
    largest_photo = update.message.photo[-1]
    photo_file = await context.bot.get_file(largest_photo.file_id)

    # Проверка размера
    file_size_mb = photo_file.file_size / (1024 * 1024)
    if file_size_mb > MAX_PHOTO_MB:
        await update.message.reply_text(
            f"⚠️ Фото слишком большое! Максимум {MAX_PHOTO_MB} МБ, давай поменьше)",
            reply_markup=get_registration_keyboard([BTN_SKIP])
        )
        return PHOTO

    context.user_data[FIELD_REGISTRATION][USER_PHOTO_FIELD] = largest_photo.file_id
    return await finish_registration(update, context)



async def skip_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    mark_user_active_today(update.effective_user.id)
    context.user_data[FIELD_REGISTRATION][USER_PHOTO_FIELD] = None
    return await finish_registration(update, context)


async def finish_registration(update: Update, context: ContextTypes.DEFAULT_TYPE):
    mark_user_active_today(update.effective_user.id)
    registration_data = context.user_data[FIELD_REGISTRATION]
    save_user(registration_data)

    profile_text = get_user_profile_text(registration_data)
    reply_markup = get_main_keyboard(user_registered=True)

    await update.message.reply_text(REGISTRATION_END_MESSAGE)

    # Если есть фото — отправляем его с подписью
    if registration_data.get(USER_PHOTO_FIELD):
        await update.message.reply_photo(
            photo=registration_data[USER_PHOTO_FIELD],
            caption=f"📋 Твоя анкета:\n\n{profile_text}",
            reply_markup=reply_markup
        )
    else:
        await update.message.reply_text(f"📋 Твоя анкета:\n\n{profile_text}", reply_markup=reply_markup)

    context.user_data.pop(FIELD_CURRENT_STATE, None)
    return ConversationHandler.END


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    mark_user_active_today(update.effective_user.id)
    user_id = update.effective_user.id
    is_registered = bool(get_user_by_id(user_id))
    reply_markup = get_main_keyboard(is_registered)

    await update.message.reply_text(REGISTRATION_CANCELED_MESSAGE, reply_markup=reply_markup)
    context.user_data.pop(FIELD_CURRENT_STATE, None)
    return ConversationHandler.END


async def custom_tags_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    mark_user_active_today(update.effective_user.id)
    result = await handle_special_buttons(update, context)
    if result is not None:
        return result

    if not update.message.text:  # если пользователь прислал не текст
        await update.message.reply_text("⚠️ Введи теги текстом через запятую, либо выбери готовые кнопками.")
        return TAGS

    # Берем только первое сообщение текста для своих тегов
    if context.user_data.get("custom_tags_entered", False):
        await update.message.reply_text("⚠️ Свои теги можно ввести только один раз. Выбирай готовые из списка.")
        return TAGS

    user_input = update.message.text.strip()
    if not user_input:
        await update.message.reply_text("⚠️ Пустая строка. Введи хотя бы один тег или выбери кнопками.")
        return TAGS

    # Разбиваем по запятой, убираем пробелы
    custom_tags = [tag.strip() for tag in user_input.split(",") if tag.strip()]
    if not custom_tags:
        await update.message.reply_text("⚠️ Не получилось распознать теги. Попробуй ещё раз.")
        return TAGS

    # Сохраняем кастомные теги
    selected = context.user_data.get(FIELD_SELECTED_TAGS, [])
    selected.extend(custom_tags)
    context.user_data[FIELD_SELECTED_TAGS] = list(set(selected))  # убираем дубли
    context.user_data["custom_tags_entered"] = True

    await update.message.reply_text(
        f"Добавлены твои теги: {', '.join(custom_tags)}.\nТеперь можешь выбрать ещё из списка или нажать 'Готово'."
    )
    return TAGS


async def tags_text_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Сначала проверяем спецкнопки
    result = await handle_special_buttons(update, context)
    if result is not None:
        return result

    # Если это не спецкнопка — пробуем разобрать кастомные теги
    return await custom_tags_received(update, context)
