import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from telegram import Update, Message, User, Chat, Bot, CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from dotenv import load_dotenv
import os

from bot.bot import (
    register, name_received, age_received, skip_age,
    occupation_received, skip_occupation,
    goal_received, bio_received, cancel, start, handle_tag_selection
)
from bot.registration_service import NAME, AGE, OCCUPATION, TAGS, GOAL, BIO
from bot.user_buttons import *
from bot.user_data_fields import *
from document_schemas.user_schema import *

load_dotenv()

# todo: переписать тесты, падают из-за появившейся фотки в реге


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


def build_callback_update(data, user_id=123):
    user = User(id=user_id, is_bot=False, first_name="TestUser")
    chat = Chat(id=user_id, type="private")
    message = Message(message_id=1, date=None, chat=chat, text=None, from_user=user)
    query = CallbackQuery(id="1", from_user=user, chat_instance="instance", data=data, message=message)
    return Update(update_id=2, callback_query=query)


# ==== Тесты ====

@pytest.mark.asyncio
async def test_cancel_on_name():
    update = build_update("/register")
    context = build_context()
    await register(update, context)

    cancel_update = build_update(BTN_CANCEL)
    context.user_data[FIELD_CURRENT_STATE] = NAME
    result = await cancel(cancel_update, context)

    assert result is not None
    assert FIELD_CURRENT_STATE not in context.user_data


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
    cancel_update = build_update(BTN_CANCEL)
    context.user_data[FIELD_CURRENT_STATE] = AGE
    result = await cancel(cancel_update, context)

    assert result is not None
    assert FIELD_CURRENT_STATE not in context.user_data


@pytest.mark.asyncio
async def test_skip_age_continue_registration():
    update = build_update("/register")
    context = build_context()
    await register(update, context)

    name_update = build_update("Мария")
    await name_received(name_update, context)

    skip_update = build_update(BTN_SKIP)
    result = await skip_age(skip_update, context)

    assert result == OCCUPATION
    assert context.user_data[FIELD_REGISTRATION][USER_AGE_FIELD] is None


@pytest.mark.asyncio
async def test_age_invalid_input_then_valid():
    update = build_update("/register")
    context = build_context()
    await register(update, context)

    await name_received(build_update("Андрей"), context)

    # Некорректный возраст
    bad_age = build_update("двадцать")
    res1 = await age_received(bad_age, context)
    assert res1 == AGE

    # Число вне диапазона
    out_of_range = build_update("150")
    res2 = await age_received(out_of_range, context)
    assert res2 == AGE

    # Корректный возраст
    good_age = build_update("25")
    res3 = await age_received(good_age, context)
    assert res3 == OCCUPATION
    assert context.user_data[FIELD_REGISTRATION][USER_AGE_FIELD] == 25


@pytest.mark.asyncio
async def test_skip_occupation_and_continue():
    update = build_update("/register")
    context = build_context()
    await register(update, context)

    await name_received(build_update("Оля"), context)
    await age_received(build_update("30"), context)

    skip_occ = build_update(BTN_SKIP)
    result = await skip_occupation(skip_occ, context)

    assert result == TAGS
    assert context.user_data[FIELD_REGISTRATION][USER_OCCUPATION_FIELD] is None


@pytest.mark.asyncio
async def test_full_registration_success(mocker):
    # Мокаем БД-сохранение
    mocker.patch("bot.registration_service.save_user")

    update = build_update("/register")
    context = build_context()
    await register(update, context)

    # Проходим все шаги
    await name_received(build_update("Артем"), context)
    await age_received(build_update("28"), context)
    await occupation_received(build_update("Программист"), context)

    # Пропускаем теги: вручную подставим selected_tags
    context.user_data[FIELD_SELECTED_TAGS] = ["Python", "AI"]
    context.user_data[FIELD_REGISTRATION]["tags"] = ["Python", "AI"]

    # Цель
    await goal_received(build_update("Поиск единомышленников"), context)

    # Био
    result = await bio_received(build_update("Люблю кодить"), context)

    # Проверка финала
    assert result is not None
    assert context.user_data[FIELD_REGISTRATION][USER_BIO_FIELD] == "Люблю кодить"
    assert context.user_data[FIELD_REGISTRATION][USER_GOAL_FIELD] == "Поиск единомышленников"
    assert FIELD_CURRENT_STATE not in context.user_data


@pytest.mark.asyncio
async def test_start_always_resets_state():
    update = build_update("/start")
    context = build_context()
    context.user_data[FIELD_CURRENT_STATE] = TAGS

    await start(update, context)
    assert FIELD_CURRENT_STATE not in context.user_data


# ==== Отмена на каждом шаге ====

@pytest.mark.asyncio
async def test_cancel_on_each_step():
    states = range(1, 6)  # AGE, OCCUPATION, TAGS, GOAL, BIO

    for state in states:
        update = build_update(BTN_CANCEL)
        context = build_context()
        context.user_data[FIELD_CURRENT_STATE] = state
        context.user_data[FIELD_REGISTRATION] = {USER_NAME_FIELD: "Иван"}
        await cancel(update, context)
        assert FIELD_CURRENT_STATE not in context.user_data


# ==== Тест: выбор и удаление тегов ====

@pytest.mark.asyncio
async def test_tags_selection_and_removal():
    context = build_context()
    context.user_data[FIELD_SELECTED_TAGS] = []
    context.user_data[FIELD_CURRENT_STATE] = TAGS
    context.user_data[FIELD_REGISTRATION] = {}
    context.user_data[FIELD_TAG_PAGE] = 0

    mock_bot = Bot(token=os.getenv("TELEGRAM_TOKEN"))

    # Добавление тега
    update = build_callback_update("tag_Python")
    update.callback_query._bot = mock_bot
    update.callback_query.message._bot = mock_bot
    with patch.object(CallbackQuery, "answer", new_callable=AsyncMock) as mock_answer, \
         patch("bot.registration_service.send_tags_page", new_callable=AsyncMock) as mock_send_tags_page:
        await handle_tag_selection(update, context)
        assert "Python" in context.user_data[FIELD_SELECTED_TAGS]
        mock_send_tags_page.assert_awaited_once()

    # Удаление того же тега
    update2 = build_callback_update("tag_Python")
    update2.callback_query._bot = mock_bot
    update2.callback_query.message._bot = mock_bot
    with patch.object(CallbackQuery, "answer", new_callable=AsyncMock) as mock_answer, \
            patch("bot.registration_service.send_tags_page", new_callable=AsyncMock) as mock_send_tags_page:
        await handle_tag_selection(update, context)
        assert "Python" not in context.user_data[FIELD_SELECTED_TAGS]
        mock_send_tags_page.assert_awaited_once()


# ==== Тест: завершение регистрации после повторного /register ====

@pytest.mark.asyncio
async def test_restart_registration_clears_state():
    update = build_update("/register")
    context = build_context()
    context.user_data[FIELD_REGISTRATION] = {USER_NAME_FIELD: "Старое имя"}
    context.user_data[FIELD_CURRENT_STATE] = OCCUPATION

    await register(update, context)
    assert context.user_data[FIELD_REGISTRATION].get(USER_NAME_FIELD) is None or USER_NAME_FIELD not in context.user_data[FIELD_REGISTRATION]
    assert USER_ID_FIELD in context.user_data[FIELD_REGISTRATION]
    assert context.user_data[FIELD_REGISTRATION][USER_ID_FIELD] == update.effective_user.id


# ==== Повторно: успешная регистрация через пропуски и инлайн ====

@pytest.mark.asyncio
async def test_registration_with_skips_and_tags(mocker):
    mocker.patch("bot.registration_service.save_user")
    update = build_update("/register")
    context = build_context()
    await register(update, context)

    await name_received(build_update("Катя"), context)
    await skip_age(build_update(BTN_SKIP), context)
    await skip_occupation(build_update(BTN_SKIP), context)

    # Выбор тегов
    tag_update = build_callback_update("tag_AI")
    tag_update.callback_query._bot = context.bot
    tag_update.callback_query.message._bot = context.bot
    await handle_tag_selection(tag_update, context)
    assert context.user_data[FIELD_SELECTED_TAGS] == ["AI"]

    # Ручной переход на следующий шаг
    context.user_data[FIELD_REGISTRATION]["tags"] = ["AI"]
    context.user_data[FIELD_CURRENT_STATE] = GOAL

    await goal_received(build_update("Хочу найти команду"), context)
    result = await bio_received(build_update("Пишу на Go и Rust"), context)

    assert result is not None
    assert context.user_data[FIELD_REGISTRATION][USER_GOAL_FIELD] == "Хочу найти команду"
    assert context.user_data[FIELD_REGISTRATION][USER_BIO_FIELD] == "Пишу на Go и Rust"
