from datetime import datetime, timedelta
import random
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update, ReplyKeyboardMarkup
from telegram.ext import ConversationHandler, CallbackQueryHandler, ContextTypes, MessageHandler, filters

from db_services.db_service import *
from bot.registration_service import get_user_by_id, get_user_profile_text
from bot.user_buttons import *
from bot.bot_buttons import *
from bot.registration_service import cancel, start, get_main_keyboard
from bot.protected_handlers import *
from document_schemas.likes_schema import *
from document_schemas.user_schema import *
from bot.user_buttons import *
from bot.user_data_fields import *
from bot.messages import *
from db_services.db_statistics import mark_user_active_today, count_match, count_reaction
from db_services import users_stat_collection

REPEAT_INTERVAL_MINUTES = 10
SHOWING_PROFILE, VIEWING_MUTUALS = range(2)


def get_sorted_profiles_for_user(current_user):
    """
    Возвращаем список юзеров вида:
    1. сначала те, кого наш юзер ещё не видел (новые сверху)
    2. затем те, кто лайкнул нашего юзера (новые сверху)
    3. после все остальные (новые сверху)
    """
    all_users = get_all_users()
    current_user_id = current_user[USER_ID_FIELD]
    mark_user_active_today(current_user_id)

    # лайки, полученные текущим пользователем
    likes_received = get_likes_for_user(current_user_id)
    liked_you_ids = {
        like[LIKE_FIRST_ID] if like[LIKE_FIRST_ID] != current_user_id else like[LIKE_SECOND_ID]
        for like in likes_received
    }

    shown_profiles = current_user.get(USER_VIEWED_PROFILES_FIELD, {})

    eligible_profiles = []
    for user in all_users:
        user_id = user[USER_ID_FIELD]
        if user_id == current_user_id:
            continue
        last_viewed = shown_profiles.get(str(user_id))
        if last_viewed:
            last_time = datetime.fromisoformat(last_viewed)
            if datetime.utcnow() - last_time < timedelta(minutes=REPEAT_INTERVAL_MINUTES):
                continue
        eligible_profiles.append(user)

    # достаём last_reaction_time из лайков (если есть)
    def get_last_reaction_time(uid):
        like_doc = likes_collection.find_one({
            "$or": [
                {LIKE_FIRST_ID: uid, LIKE_SECOND_ID: current_user_id},
                {LIKE_FIRST_ID: current_user_id, LIKE_SECOND_ID: uid},
            ]
        })
        if like_doc and like_doc.get(LAST_REACTION_TIME):
            try:
                return datetime.fromisoformat(like_doc[LAST_REACTION_TIME])
            except Exception:
                return datetime.min
        return datetime.min

    # новые (никогда не были просмотрены)
    new_profiles = [u for u in eligible_profiles if str(u[USER_ID_FIELD]) not in shown_profiles]

    # лайкнувшие (из уже виденных или новых)
    liked_you_profiles = [
        u for u in eligible_profiles
        if u[USER_ID_FIELD] in liked_you_ids and str(u[USER_ID_FIELD]) in shown_profiles
    ]

    # остальные
    other_profiles = [
        u for u in eligible_profiles
        if u[USER_ID_FIELD] not in liked_you_ids and str(u[USER_ID_FIELD]) in shown_profiles
    ]

    # сортировки
    new_profiles.sort(key=lambda u: u.get("created_at", datetime.min), reverse=True)  # предполагается поле created_at
    liked_you_profiles.sort(key=lambda u: get_last_reaction_time(u[USER_ID_FIELD]), reverse=True)
    other_profiles.sort(key=lambda u: get_last_reaction_time(u[USER_ID_FIELD]), reverse=True)

    return new_profiles + liked_you_profiles + other_profiles


def update_profile_view_timestamp(viewer_id, viewed_id):
    save_profile_view_timestamp(viewer_id, viewed_id)


async def like_user(from_user_id, to_user_id, context):
    mark_user_active_today(from_user_id)
    count_reaction(from_user_id, to_user_id, True)
    if save_like(from_user_id, to_user_id, True):
        count_match(from_user_id, to_user_id)
        await context.bot.send_message(chat_id=from_user_id, text=NEW_MATCH_NOTIFICATION_MESSAGE)
        await context.bot.send_message(chat_id=to_user_id, text=NEW_MATCH_NOTIFICATION_MESSAGE)


def skip_user(from_user_id, to_user_id):
    mark_user_active_today(from_user_id)

    # проверяем, есть ли уже лайк
    user_stats = users_stat_collection.find_one({"user_id": from_user_id})
    if user_stats and to_user_id in user_stats.get("liked_ids", []):
        # юзер уже лайкнул — не пишем skip
        return

    count_reaction(from_user_id, to_user_id, False)
    save_like(from_user_id, to_user_id, False)


async def start_matching(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    mark_user_active_today(user_id)
    user = get_user_by_id(user_id)
    await context.bot.send_message(chat_id=user_id, text=STARTED_SEARCH_MESSAGE)
    context.user_data[FIELD_USER_MATCHES] = get_sorted_profiles_for_user(user)
    if len(context.user_data[FIELD_USER_MATCHES]) == 0:
        await context.bot.send_message(chat_id=user_id, text=NO_PROFILES_TO_SHOW_MESSAGE)
        return
    context.user_data[FIELD_CURRENT_MATCH_INDEX] = 0
    return await show_next_profile(update, context)


async def show_next_profile(update: Update, context: ContextTypes.DEFAULT_TYPE):
    matches = context.user_data.get(FIELD_USER_MATCHES, [])
    index = context.user_data.get(FIELD_CURRENT_MATCH_INDEX, 0)

    if index >= len(matches):
        if update.callback_query:
            await update.callback_query.message.reply_text(NO_MORE_PROFILES_TO_SHOW_MESSAGE)
        else:
            await update.message.reply_text(NO_MORE_PROFILES_TO_SHOW_MESSAGE)
        return ConversationHandler.END

    match = matches[index]
    context.user_data[FIELD_CURRENT_MATCH_ID] = match[USER_ID_FIELD]
    update_profile_view_timestamp(update.effective_user.id, match[USER_ID_FIELD])
    context.user_data[FIELD_CURRENT_MATCH_INDEX] = index + 1

    text = get_user_profile_text(match)

    # Проверяем, лайкал ли уже юзер этого кандидата
    user_stats = users_stat_collection.find_one({"user_id": update.effective_user.id})
    liked_ids = user_stats.get("liked_ids", []) if user_stats else []
    if match[USER_ID_FIELD] in liked_ids:
        like_button_text = "Убрать лайк"
        like_callback = "remove_like"
    else:
        like_button_text = BTN_LIKE_PERSON
        like_callback = BTN_LIKE_MATCH

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton(like_button_text, callback_data=like_callback)],
        [InlineKeyboardButton(BTN_SKIP_PERSON, callback_data=BTN_SKIP_MATCH)]
    ])

    if match.get(USER_PHOTO_FIELD):
        await context.bot.send_photo(
            chat_id=update.effective_user.id,
            photo=match[USER_PHOTO_FIELD],
            caption=text,
            reply_markup=keyboard
        )
    else:
        if update.callback_query:
            await update.callback_query.message.reply_text(text, reply_markup=keyboard)
        else:
            await update.message.reply_text(text, reply_markup=keyboard)

    return SHOWING_PROFILE


async def handle_match_action(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    action = query.data
    mark_user_active_today(update.effective_user.id)
    from_id = update.effective_user.id
    to_id = context.user_data[FIELD_CURRENT_MATCH_ID]

    if action == BTN_LIKE_MATCH:
        await like_user(from_id, to_id, context)
        await query.message.reply_text(LIKE_MESSAGE)
        return await show_next_profile(update, context)
    elif action == "remove_like":
        # удаляем лайк
        remove_like(from_id, to_id)
        await query.message.reply_text("Лайк убран")
        return await show_next_profile(update, context)
    elif action == BTN_SKIP_MATCH:
        skip_user(from_id, to_id)
        return await show_next_profile(update, context)
    elif action == BTN_BACK_FROM_MATCHING_SEARCH:
        await query.message.reply_text(BACK_TO_MENU_MASSAGE)
        return ConversationHandler.END
    await query.message.reply_text(UNKNOWN_COMMAND)
    return SHOWING_PROFILE


async def start_viewing_mutual_likes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    mark_user_active_today(user_id)
    mutual_likes = get_mutual_likes_for_user(user_id)

    other_ids = []
    for like in mutual_likes:
        other_id = like[LIKE_FIRST_ID] if like[LIKE_SECOND_ID] == user_id else like[LIKE_SECOND_ID]
        other_ids.append(other_id)
    other_ids = other_ids[::-1]

    context.user_data[FIELD_MUTUAL_LIKES_LIST] = other_ids
    context.user_data[FIELD_MUTUAL_LIKES_INDEX] = 0

    return await show_next_mutual_like(update, context)


async def show_next_mutual_like(update: Update, context: ContextTypes.DEFAULT_TYPE):
    users = context.user_data.get(FIELD_MUTUAL_LIKES_LIST, [])
    index = context.user_data.get(FIELD_MUTUAL_LIKES_INDEX, 0)
    mark_user_active_today(update.effective_user.id)

    if index >= len(users):
        await update.message.reply_text(NO_MORE_MUTUAL_LIKES_TO_SHOW_MESSAGE, reply_markup=get_main_keyboard(True))
        return ConversationHandler.END

    target_id = users[index]
    await sync_username(target_id, context.bot)
    user_data = get_user_by_id(target_id)
    if not user_data:
        context.user_data[FIELD_MUTUAL_LIKES_INDEX] += 1
        return await show_next_mutual_like(update, context)

    context.user_data[FIELD_MUTUAL_LIKES_INDEX] += 1

    text = get_user_profile_text(user_data)
    if user_data.get(USER_USERNAME_FIELD):
        text += f"\n\nTelegram: @{user_data[USER_USERNAME_FIELD]}"

    keyboard = ReplyKeyboardMarkup([
        [BTN_VIEW_NEXT_MATCH, BTN_BACK_TO_MENU]
    ], resize_keyboard=True)

    if user_data.get(USER_PHOTO_FIELD):
        await context.bot.send_photo(
            chat_id=update.effective_user.id,
            photo=user_data[USER_PHOTO_FIELD],
            caption=text,
            reply_markup=keyboard
        )
    else:
        if update.callback_query:
            await update.callback_query.message.reply_text(text, reply_markup=keyboard)
        else:
            await update.message.reply_text(text, reply_markup=keyboard)

    question = random.choice(ICEBREAKING_QUESTIONS)
    await context.bot.send_message(
        chat_id=update.effective_user.id,
        text=f"{MATCH_QUESTION_MESSAGE}{question}"
    )

    return VIEWING_MUTUALS


async def handle_mutual_likes_navigation(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    mark_user_active_today(update.effective_user.id)

    if text == BTN_VIEW_NEXT_MATCH:
        return await show_next_mutual_like(update, context)
    elif text == BTN_BACK_TO_MENU:
        await update.message.reply_text(BACK_TO_MENU_MASSAGE, reply_markup=get_main_keyboard(True))
        return ConversationHandler.END
    else:
        await update.message.reply_text(NOT_MATCHING_COMMAND_MESSAGE)
        return VIEWING_MUTUALS
