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


# Получить все теги (списком строк)
def get_all_tags() -> list[str]:
    return [tag["name"] for tag in tags_collection.find()]


# Инициализация тегов, если коллекция пуста
def initialize_tags(default_tags: list[str]):
    if tags_collection.count_documents({}) == 0:
        tags_collection.insert_many([{"name": tag} for tag in default_tags])
        print(f"Добавлено {len(default_tags)} тегов в базу.")
    else:
        print("Коллекция тегов уже содержит данные.")
