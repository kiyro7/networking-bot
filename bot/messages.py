from bot.bot_buttons import BTN_START_BOT, BTN_REGISTER_BOT
from bot.user_buttons import BTN_VIEW_MUTUAL_LIKES
from db_services.__init__ import CHANNEL_URL, POLICY_URL

# начало
START_MESSAGE = f"""Всё просто:
- заполняешь анкетку
- лайкаешь кто понравился
- смотришь метчи
- идёшь общаться

Для регистрации используй команду /{BTN_REGISTER_BOT}
Если что-то сломалось, используй /{BTN_START_BOT}
Канал с личными сообщениями - {CHANNEL_URL}

Продолжая использовать бота, бла бла бла, ты соглашаешься с пользовательским соглашением ({POLICY_URL}) (прикинь :D)

Удачи!"""


# регистрация
USERNAME_MESSAGE = "Как к тебе обращаться?"
AGE_MESSAGE = "Сколько тебе лет?"
AGE_NOT_INT_MESSAGE = "Пожалуйста, введи возраст числом"
AGE_NOT_IN_RANGE_MESSAGE = "Давай тебе будет от 1 до 100 лет, ладно?"
OCCUPATION_MESSAGE = """Где ты учишься/работаешь? (университет (факультет, направление), работа и т.д.)"""
TAGS_MESSAGE = "Выбери интересы (теги):"
GOAL_MESSAGE = 'Зачем ты регистрируешься? Что ты тут делаешь? (лучше не писать "просто так :)"'
BIO_MESSAGE = "Расскажи немного о себе (био):"
REGISTRATION_END_MESSAGE = "Регистрация завершена, спасибо!"
REGISTRATION_CANCELED_MESSAGE = "Регистрация отменена"
NOT_REGISTRATION_COMMAND_MESSAGE = "Невозможный ввод на этом шаге, пожалуйста введи другое"
CANT_SKIP_STEP_MESSAGE = "Этот шаг нельзя пропустить, пожалуйста заполни это поле"
SELECT_TAGS_MESSAGE = "Выбери теги с помощью кнопок выше 👆"
ADD_PHOTO_MESSAGE = "📷 Отправь фото для анкеты (будет прикольнее :) )"
NOT_PHOTO_MESSAGE = "❌ Пожалуйста, отправь фото как изображение, а не как файл/документ"

# общие
UNREGISTERED_USER_MESSAGE = "Ты ещё не заполнил анкету, напиши /register"
UNKNOWN_COMMAND = "Недопонял тебя"

# защищённые хендлеры
NO_USERNAME_MESSAGE = "⛔ Установи username в Telegram чтобы продолжить пользоваться ботом\nДля этого открой настройки и установите имя пользователя"


# метчинг
STARTED_SEARCH_MESSAGE = "Поиск начат! Ищем подходящие профили..."
NO_MORE_PROFILES_TO_SHOW_MESSAGE = "Больше анкет пока нет"
NO_PROFILES_TO_SHOW_MESSAGE = "Пока больше анкет нет, заходи попозже("
LIKE_MESSAGE = "Лайк отправлен!"
BACK_TO_MENU_MASSAGE = "Ты вернулся в меню"
NO_MORE_MUTUAL_LIKES_TO_SHOW_MESSAGE = "Нет новых взаимных симпатий"
NOT_MATCHING_COMMAND_MESSAGE = "Пожалуйста, используй кнопки ниже"
NEW_MATCH_NOTIFICATION_MESSAGE = f"🤩🥳🤩🥳🤩🥳🤩🥳\n     У тебя новый метч!\n🤩🥳🤩🥳🤩🥳🤩🥳\nИспользуй кнопку {BTN_VIEW_MUTUAL_LIKES}, чтобы посмотреть свои метчи"
