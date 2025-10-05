# Основные кнопки регистрации и главного меню
BTN_START = "Старт"
BTN_REGISTER = "Зарегистрироваться"
BTN_PROFILE = "Профиль"
BTN_MY_FORM = "Моя анкета"
BTN_REDO_FORM = "Заполнить анкету заново"
BTN_RETURN_FROM_FORM = "Вернуться"
BTN_CANCEL = "Отменить"
BTN_SKIP = "Пропустить"
BTN_BACK = "Назад"

# кнопки профиля
BTN_DELETE_PROFILE = "🗑️ Удалить профиль"
BTN_RETURN_MAIN_MENU = "🏠 Главное меню"

# Кнопки для тегов
BTN_TAG_DONE = "✅   Завершить выбор"
BTN_TAG_NEXT = "➡️Вперёд"
BTN_TAG_PREV = "⬅️Назад"


# Кнопки matching сервиса
BTN_FIND_PERSON = "🔍 Найти человека"
BTN_LIKE_PERSON = "👍 Лайк"
BTN_SKIP_PERSON = "⏭ Пропустить"
BTN_BACK_FROM_MATCHING_SEARCH = "🔙 Назад"
BTN_VIEW_MUTUAL_LIKES = "🔄 Метчи"
BTN_VIEW_NEXT_MATCH = "⏭ Далее"
BTN_BACK_TO_MENU = "🔙 В меню"


# Автоматическая сборка всех кнопок
def get_all_buttons():
    return {
        value for name, value in globals().items()
        if name.startswith("BTN_") and isinstance(value, str)
    }
