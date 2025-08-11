import os
from telegram.ext import ApplicationBuilder
from telegram.error import TelegramError

telegram_app = ApplicationBuilder().token(os.getenv("TELEGRAM_TOKEN")).build()


async def send_message(user_id, message):
    try:
        await telegram_app.bot.send_message(chat_id=user_id, text=message)
        # print(f"Сообщение отправлено пользователю {user_id}: {message}")
    except TelegramError as e:
        print(f"Ошибка при отправке сообщения пользователю {user_id}: {e}")
