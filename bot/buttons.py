# Основные кнопки
BTN_START = "Старт"
BTN_START_ENG = "start"
BTN_REGISTER = "Зарегистрироваться"
BTN_REGISTER_ENG = "register"
BTN_PROFILE = "Профиль"
BTN_PROFILE_ENG = "profile"
BTN_MY_FORM = "Моя анкета"
BTN_REDO_FORM = "Заполнить анкету заново"
BTN_CANCEL = "Отменить"
BTN_CANCEL_ENG = "cancel"
BTN_SKIP = "Пропустить"
BTN_SKIP_ENG = "skip"
BTN_BACK = "Назад"

# Кнопки для тегов
BTN_TAG_PREFIX = "tag_"
BTN_TAG_DONE = "✅   Завершить выбор"
BTN_TAG_DONE_ENG = "done"
BTN_TAG_NEXT = "➡️Вперёд"
BTN_TAG_NEXT_ENG = "next"
BTN_TAG_PREV = "⬅️Назад"
BTN_TAG_PREV_ENG = "prev"


# Автоматическая сборка всех кнопок
def get_all_buttons():
    return {
        value for name, value in globals().items()
        if name.startswith("BTN_") and isinstance(value, str)
    }
