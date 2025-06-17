import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from telegram import Update, Message, User, Chat, Bot
from telegram.ext import ContextTypes
from dotenv import load_dotenv
import os

from bot.bot import (
    register, name_received, age_received, skip_age,
    occupation_received, skip_occupation,
    goal_received, bio_received, cancel, start, handle_tag_selection,
    find_companion
)

import pytest
from unittest.mock import AsyncMock, MagicMock
from telegram import Update, Message, User, Chat, CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

load_dotenv()

# ==== Вспомогательные функции ====

def build_update(text, user_id=123):
    user = User(id=user_id, is_bot=False, first_name="TestUser")
    chat = Chat(id=user_id, type="private")
    bot = AsyncMock(spec=Bot)
    message = Message(
        message_id=1,
        date=None,
        chat=chat,
        text=text,
        from_user=user
    )
    message._bot = bot  # <-- Привязываем мок-бота к сообщению
    # message.reply_text = AsyncMock(return_value=None)  # На всякий случай
    return Update(update_id=1, message=message)

def build_context():
    ctx = MagicMock()
    ctx.user_data = {}
    ctx.bot = AsyncMock()
    return ctx


# ==== Тесты ====

@pytest.mark.asyncio
async def test_cancel_on_name():
    update = build_update("/register")
    context = build_context()
    await register(update, context)

    cancel_update = build_update("❌ Отмена")
    context.user_data["current_state"] = 0  # NAME
    result = await cancel(cancel_update, context)

    assert result is not None
    assert "current_state" not in context.user_data


@pytest.mark.asyncio
async def test_cancel_on_age():
    # Начинаем регистрацию
    update = build_update("/register")
    context = build_context()
    await register(update, context)

    # Вводим имя
    name_update = build_update("Иван")
    await name_received(name_update, context)

    # Отмена на шаге возраста
    cancel_update = build_update("❌ Отмена")
    context.user_data["current_state"] = 1  # AGE
    result = await cancel(cancel_update, context)

    assert result is not None
    assert "current_state" not in context.user_data


@pytest.mark.asyncio
async def test_skip_age_continue_registration():
    update = build_update("/register")
    context = build_context()
    await register(update, context)

    name_update = build_update("Мария")
    await name_received(name_update, context)

    skip_update = build_update("⏭ Пропустить")
    result = await skip_age(skip_update, context)

    assert result == 2  # OCCUPATION
    assert context.user_data["registration"]["age"] is None


@pytest.mark.asyncio
async def test_age_invalid_input_then_valid():
    update = build_update("/register")
    context = build_context()
    await register(update, context)

    await name_received(build_update("Андрей"), context)

    # Некорректный возраст
    bad_age = build_update("двадцать")
    res1 = await age_received(bad_age, context)
    assert res1 == 1  # Остались на AGE

    # Число вне диапазона
    out_of_range = build_update("150")
    res2 = await age_received(out_of_range, context)
    assert res2 == 1

    # Корректный возраст
    good_age = build_update("25")
    res3 = await age_received(good_age, context)
    assert res3 == 2  # OCCUPATION
    assert context.user_data["registration"]["age"] == 25


@pytest.mark.asyncio
async def test_skip_occupation_and_continue():
    update = build_update("/register")
    context = build_context()
    await register(update, context)

    await name_received(build_update("Оля"), context)
    await age_received(build_update("30"), context)

    skip_occ = build_update("⏭ Пропустить")
    result = await skip_occupation(skip_occ, context)

    assert result == 3  # TAGS
    assert context.user_data["registration"]["occupation"] is None


@pytest.mark.asyncio
async def test_full_registration_success(mocker):
    # Мокаем БД-сохранение
    mocker.patch("bot.bot.save_user")

    update = build_update("/register")
    context = build_context()
    await register(update, context)

    # Проходим все шаги
    await name_received(build_update("Артем"), context)
    await age_received(build_update("28"), context)
    await occupation_received(build_update("Программист"), context)

    # Пропускаем теги: вручную подставим selected_tags
    context.user_data["selected_tags"] = ["Python", "AI"]
    context.user_data["registration"]["tags"] = ["Python", "AI"]

    # Цель
    await goal_received(build_update("Поиск единомышленников"), context)

    # Био
    result = await bio_received(build_update("Люблю кодить"), context)

    # Проверка финала
    assert result is not None
    assert context.user_data["registration"]["bio"] == "Люблю кодить"
    assert context.user_data["registration"]["goal"] == "Поиск единомышленников"
    assert "current_state" not in context.user_data


@pytest.mark.asyncio
async def test_start_always_resets_state():
    update = build_update("/start")
    context = build_context()
    context.user_data["current_state"] = 3  # TAGS

    await start(update, context)
    assert "current_state" not in context.user_data


def build_callback_update(data, user_id=123):
    user = User(id=user_id, is_bot=False, first_name="TestUser")
    chat = Chat(id=user_id, type="private")
    message = Message(message_id=1, date=None, chat=chat, text=None, from_user=user)
    query = CallbackQuery(id="1", from_user=user, chat_instance="instance", data=data, message=message)
    return Update(update_id=2, callback_query=query)


# ==== Отмена на каждом шаге ====

@pytest.mark.asyncio
async def test_cancel_on_each_step():
    steps = ["AGE", "OCCUPATION", "TAGS", "GOAL", "BIO"]
    states = [1, 2, 3, 4, 5]

    for state in states:
        update = build_update("❌ Отмена")
        context = build_context()
        context.user_data["current_state"] = state
        context.user_data["registration"] = {"name": "Иван"}
        await cancel(update, context)
        assert "current_state" not in context.user_data


# ==== Тест: выбор и удаление тегов ====

@pytest.mark.asyncio
async def test_tags_selection_and_removal():
    context = build_context()
    context.user_data["selected_tags"] = []
    context.user_data["current_state"] = 3
    context.user_data["registration"] = {}
    context.user_data["tag_page"] = 0

    mock_bot = Bot(token=os.getenv("TELEGRAM_TOKEN"))

    # Добавление тега
    update = build_callback_update("tag_Python")
    update.callback_query._bot = mock_bot
    update.callback_query.message._bot = mock_bot
    with patch.object(CallbackQuery, "answer", new_callable=AsyncMock) as mock_answer, \
         patch("bot.bot.send_tags_page", new_callable=AsyncMock) as mock_send_tags_page:  # Путь заменить на твой
        await handle_tag_selection(update, context)
        assert "Python" in context.user_data["selected_tags"]
        mock_send_tags_page.assert_awaited_once()

    # Удаление того же тега
    update2 = build_callback_update("tag_Python")
    update2.callback_query._bot = mock_bot
    update2.callback_query.message._bot = mock_bot
    with patch.object(CallbackQuery, "answer", new_callable=AsyncMock) as mock_answer, \
            patch("bot.bot.send_tags_page", new_callable=AsyncMock) as mock_send_tags_page:  # Путь заменить на твой
        await handle_tag_selection(update, context)
        assert "Python" not in context.user_data["selected_tags"]
        mock_send_tags_page.assert_awaited_once()


# ==== Тест: завершение регистрации после повторного /register ====

@pytest.mark.asyncio
async def test_restart_registration_clears_state():
    update = build_update("/register")
    context = build_context()
    context.user_data["registration"] = {"name": "Старое имя"}
    context.user_data["current_state"] = 2

    await register(update, context)
    assert context.user_data["registration"].get("name") is None or "name" not in context.user_data["registration"]
    assert "user_id" in context.user_data["registration"]
    assert context.user_data["registration"]["user_id"] == update.effective_user.id


# ==== Тест: find_match запускается и отвечает ====

from unittest.mock import patch, AsyncMock

@patch("telegram.Message.reply_text", new_callable=AsyncMock)
@pytest.mark.asyncio
@patch("bot.bot.get_user_by_id")
@patch("bot.bot.update_looking_status")
@patch("bot.bot.find_best_match")
async def test_find_match_response(
    mock_find_best_match,
    mock_update_looking_status,
    mock_get_user_by_id,
    mock_reply_text,  # теперь мок метода reply_text класса Message
):
    mock_get_user_by_id.return_value = {
        "user_id": 1,
        "username": "ivan",
    }

    mock_find_best_match.return_value = {
        "user_id": 2,
        "username": "olga",
    }

    mock_update_looking_status.return_value = None

    update = build_update("🔍 Найти собеседника", user_id=1)
    context = build_context()

    context.bot.send_message = AsyncMock()

    result = await find_companion(update, context)

    mock_find_best_match.assert_called_once_with(mock_get_user_by_id.return_value)

    mock_update_looking_status.assert_any_call(1, True)
    mock_update_looking_status.assert_any_call(1, False)
    mock_update_looking_status.assert_any_call(2, False)

    context.bot.send_message.assert_awaited_with(chat_id=2, text="✅ Найден собеседник: @ivan")

    mock_reply_text.assert_awaited_with("✅ Найден собеседник: @olga")




# ==== Повторно: успешная регистрация через пропуски и инлайн ====

@pytest.mark.asyncio
async def test_registration_with_skips_and_tags(mocker):
    mocker.patch("bot.bot.save_user")
    update = build_update("/register")
    context = build_context()
    await register(update, context)

    await name_received(build_update("Катя"), context)
    await skip_age(build_update("⏭ Пропустить"), context)
    await skip_occupation(build_update("⏭ Пропустить"), context)

    # Выбор тегов
    tag_update = build_callback_update("tag_AI")
    tag_update.callback_query._bot = context.bot
    tag_update.callback_query.message._bot = context.bot
    await handle_tag_selection(tag_update, context)
    assert context.user_data["selected_tags"] == ["AI"]

    # Ручной переход на следующий шаг
    context.user_data["registration"]["tags"] = ["AI"]
    context.user_data["current_state"] = 4

    await goal_received(build_update("Хочу найти команду"), context)
    result = await bio_received(build_update("Пишу на Go и Rust"), context)

    assert result is not None
    assert context.user_data["registration"]["goal"] == "Хочу найти команду"
    assert context.user_data["registration"]["bio"] == "Пишу на Go и Rust"
