import pytest
from unittest.mock import patch, AsyncMock, MagicMock
from telegram import Update, User, Chat, Message, CallbackQuery
from telegram.ext import ContextTypes
from datetime import datetime, timedelta

from bot.matching_service import (
    start_matching, show_next_profile, handle_match_action,
    get_sorted_profiles_for_user, like_user, REPEAT_INTERVAL_MINUTES
)
from bot.user_data_fields import *
from document_schemas.likes_schema import *
from document_schemas.user_schema import *
from bot.user_buttons import *
from bot.matching_service import SHOWING_PROFILE, VIEWING_MUTUALS
from bot.user_buttons import *

# todo: переписать тесты, падают из-за появившейся фотки в реге


# ==== Вспомогательные функции ====


def build_update_with_message(text, user_id=123):
    user = User(id=user_id, is_bot=False, first_name="TestUser")
    chat = Chat(id=user_id, type="private")
    message = Message(message_id=1, date=None, chat=chat, text=text, from_user=user)
    message._bot = AsyncMock()
    return Update(update_id=1, message=message)


def build_callback_update(data, user_id=123):
    user = User(id=user_id, is_bot=False, first_name="TestUser")
    chat = Chat(id=user_id, type="private")
    message = Message(message_id=1, date=None, chat=chat, text=None, from_user=user)
    query = CallbackQuery(id="1", from_user=user, chat_instance="abc", data=data, message=message)
    query._bot = AsyncMock()
    message._bot = AsyncMock()
    return Update(update_id=2, callback_query=query)


def build_context():
    ctx = MagicMock()
    ctx.user_data = {}
    ctx.bot = AsyncMock()
    return ctx


# ==== Тесты ====

@pytest.mark.asyncio
async def test_start_matching_with_profiles(mocker):
    mock_user = {
        USER_ID_FIELD: 123,
        USER_NAME_FIELD: "Test",
        USER_VIEWED_PROFILES_FIELD: {}
    }

    mock_profiles = [
        {USER_ID_FIELD: 456, USER_NAME_FIELD: "Alice", USER_BIO_FIELD: "Hi!"},
        {USER_ID_FIELD: 789, USER_NAME_FIELD: "Bob", USER_BIO_FIELD: "Hello!"}
    ]

    mocker.patch("bot.matching_service.get_user_by_id", return_value=mock_user)
    mocker.patch("bot.matching_service.get_sorted_profiles_for_user", return_value=mock_profiles)
    mocker.patch("bot.matching_service.update_profile_view_timestamp")
    mocker.patch("bot.matching_service.get_user_profile_text", return_value="Profile Text")

    update = build_update_with_message("/match")
    context = build_context()

    result = await start_matching(update, context)

    assert FIELD_USER_MATCHES in context.user_data
    assert context.user_data[FIELD_CURRENT_MATCH_INDEX] == 1
    assert context.user_data[FIELD_CURRENT_MATCH_ID] == 456
    assert result == SHOWING_PROFILE


@pytest.mark.asyncio
async def test_show_next_profile_none_left():
    update = build_update_with_message("Next")
    context = build_context()
    context.user_data[FIELD_USER_MATCHES] = []
    context.user_data[FIELD_CURRENT_MATCH_INDEX] = 0

    result = await show_next_profile(update, context)
    assert result == -1  # ConversationHandler.END


@pytest.mark.asyncio
async def test_handle_match_like(mocker):
    update = build_callback_update(BTN_LIKE_PERSON)
    context = build_context()
    context.user_data[FIELD_CURRENT_MATCH_ID] = 456
    context.user_data[FIELD_USER_MATCHES] = [{USER_ID_FIELD: 456, USER_NAME_FIELD: "Alice"}]
    context.user_data[FIELD_CURRENT_MATCH_INDEX] = 0

    mocker.patch("bot.matching_service.update_profile_view_timestamp")
    mocker.patch("bot.matching_service.get_user_profile_text", return_value="Profile Text")
    mocker.patch("bot.matching_service.like_user")
    result = await handle_match_action(update, context)
    assert result == SHOWING_PROFILE


@pytest.mark.asyncio
async def test_handle_match_skip(mocker):
    update = build_callback_update(BTN_SKIP_PERSON)
    context = build_context()
    context.user_data[FIELD_CURRENT_MATCH_ID] = 456
    context.user_data[FIELD_USER_MATCHES] = [{USER_ID_FIELD: 456, USER_NAME_FIELD: "Alice"}]
    context.user_data[FIELD_CURRENT_MATCH_INDEX] = 0

    mocker.patch("bot.matching_service.update_profile_view_timestamp")
    mocker.patch("bot.matching_service.get_user_profile_text", return_value="Profile Text")
    result = await handle_match_action(update, context)
    assert result == SHOWING_PROFILE


@pytest.mark.asyncio
async def test_handle_match_back_to_menu():
    update = build_callback_update(BTN_BACK_FROM_MATCHING_SEARCH)
    context = build_context()
    result = await handle_match_action(update, context)
    assert result == -1  # ConversationHandler.END


def test_get_sorted_profiles_only_valid(mocker):
    now = datetime.utcnow()
    mock_user = {
        USER_ID_FIELD: 1,
        USER_VIEWED_PROFILES_FIELD: {
            "2": (now - timedelta(minutes=REPEAT_INTERVAL_MINUTES // 2)).isoformat(),   # too recent
            "3": (now - timedelta(minutes=3 * REPEAT_INTERVAL_MINUTES // 2)).isoformat()    # valid
        }
    }

    mock_all_users = [
        {USER_ID_FIELD: 1, USER_NAME_FIELD: "Self"},  # should be excluded
        {USER_ID_FIELD: 2, USER_NAME_FIELD: "TooSoon"},
        {USER_ID_FIELD: 3, USER_NAME_FIELD: "Good"},
        {USER_ID_FIELD: 4, USER_NAME_FIELD: "Unviewed"},
    ]

    mock_likes = [
        {LIKE_FROM_ID_FIELD: 4, LIKES_TO_ID_FIELD: 1}  # User 4 liked current user
    ]

    mocker.patch("bot.matching_service.get_all_users", return_value=mock_all_users)
    mocker.patch("bot.matching_service.get_likes_for_user", return_value=mock_likes)

    result = get_sorted_profiles_for_user(mock_user)
    result_ids = [u[USER_ID_FIELD] for u in result]

    assert 2 not in result_ids
    assert 3 in result_ids
    assert 4 in result_ids
    assert result_ids.index(4) < result_ids.index(3) or result_ids.index(4) == 0  # 4 is prioritized (liked you)


@pytest.mark.asyncio
async def test_like_user_calls_save_like(mocker):
    mock = mocker.patch("bot.matching_service.save_like")
    like_user(1, 2)
    mock.assert_called_once_with(1, 2)
