from pymongo import MongoClient
import os
from dotenv import load_dotenv

load_dotenv()

# Инициализация клиента и коллекций
client = MongoClient(os.getenv("MONGO_URI"))
db = client["mybot"]

users_collection = db["users"]
tags_collection = db["tags_for_users"]


# Добавить или обновить пользователя
def save_user(data: dict):
    users_collection.update_one(
        {"user_id": data["user_id"]},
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
    return all_tags["tags"]


# Инициализация тегов, если коллекция пуста
def initialize_tags(default_tags: list[str]):
    if tags_collection.count_documents({}) == 0:
        tags_collection.insert_one({"tags": default_tags})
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

    # Переинициализация тегов
    default_tags = [
        "музыка", "спорт", "кино", "книги", "путешествия", "программирование",
        "еда", "технологии", "йога", "искусство", "игры", "авто"
    ]
    initialize_tags(default_tags)


# Получить пользователя по user_id
def get_user_by_id(user_id: int) -> dict | None:
    user = users_collection.find_one({"user_id": user_id}, {"_id": 0})
    return user
