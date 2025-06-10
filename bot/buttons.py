# Основные кнопки
BTN_START = "Старт"
BTN_REGISTER = "Зарегистрироваться"
BTN_PROFILE = "Профиль"
BTN_MY_FORM = "Моя анкета"
BTN_REDO_FORM = "Заполнить анкету заново"
BTN_CANCEL = "Отменить"
BTN_SKIP = "Пропустить"
BTN_BACK = "Назад"
BTN_FIND_COMPANION = "Найти собеседника"

# Кнопки для тегов
BTN_TAG_DONE = "✅   Завершить выбор"
BTN_TAG_NEXT = "➡️Вперёд"
BTN_TAG_PREV = "⬅️Назад"


# Автоматическая сборка всех кнопок
def get_all_buttons():
    return {
        value for name, value in globals().items()
        if name.startswith("BTN_") and isinstance(value, str)
    }
