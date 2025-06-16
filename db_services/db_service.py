from . import users_collection, tags_collection
from document_schemas.user_schema import *
from document_schemas.tags_schema import *


# Добавить или обновить пользователя
def save_user(data: dict):
    users_collection.update_one(
        {USER_ID_FIELD: data[USER_ID_FIELD]},
        {"$set": data},
        upsert=True
    )


def get_all_users() -> list[dict]:
    users = users_collection.find({}, {"_id": 0})
    return list(users)


# Получить все теги (списком строк)
def get_all_tags() -> list[str]:
    all_tags = tags_collection.find_one({}, {"_id": 0})
    if all_tags is None:
        return ["No tags"]
    return all_tags[TAGS_TAGS_FIELD]


# Инициализация тегов, если коллекция пуста
def initialize_tags(default_tags: list[str]):
    if tags_collection.count_documents({}) == 0:
        tags_collection.insert_one({TAGS_TAGS_FIELD: default_tags})
        print(f"Добавлен 1 документ с {len(default_tags)} тегами.")
    else:
        print("Коллекция тегов уже содержит данные.")


def reset_database():
    # Очистка коллекции тегов
    tags_result = tags_collection.delete_many({})
    print(f"Удалено {tags_result.deleted_count} тегов.")

    # Очистка коллекции пользователей
    users_result = users_collection.delete_many({})
    print(f"Удалено {users_result.deleted_count} пользователей.")


# Получить пользователя по user_id
def get_user_by_id(user_id: int) -> dict | None:
    user = users_collection.find_one({USER_ID_FIELD: user_id}, {"_id": 0})
    return user


# Обновление looking_for_match статуса
def update_looking_status(user_id: int, status: bool):
    users_collection.update_one(
        {USER_ID_FIELD: user_id},
        {"$set": {USER_MATCH_FIELD: status}}
    )


# Поиск лучшего совпадения среди тех, кто ищет
def find_best_match(current_user: dict) -> dict | None:
    all_candidates = list(users_collection.find({
        USER_MATCH_FIELD: True,
        USER_ID_FIELD: {"$ne": current_user[USER_ID_FIELD]}  # исключаем себя
    }, {"_id": 0}))

    if not all_candidates:
        return None

    current_tags = set(current_user.get(USER_INTERESTS_FIELD, []))

    best_match = None
    max_common = -1

    for candidate in all_candidates:
        candidate_tags = set(candidate.get(USER_INTERESTS_FIELD, []))
        common_tags = current_tags & candidate_tags
        if len(common_tags) > max_common:
            max_common = len(common_tags)
            best_match = candidate

    return best_match


def get_all_looking_users() -> list:
    return list(users_collection.find({USER_MATCH_FIELD: True}, {"_id": 0}))
