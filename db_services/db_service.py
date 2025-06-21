from . import users_collection, tags_collection
from document_schemas.user_schema import *
from document_schemas.tags_schema import *
from db_services.mongo_collections import TAGS_FILE_PATH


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


def read_tags():
    try:
        with open(TAGS_FILE_PATH, encoding="utf-8", mode="r") as tags_file:
            tags_file = tags_file.readlines()
            return [x.strip() for x in tags_file]
    except Exception as e:
        raise Exception(f"Failed reading tags.txt file: {e}")
