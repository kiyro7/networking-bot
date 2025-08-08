import json
import os
from datetime import datetime

from . import users_collection, tags_collection, likes_collection, mutual_likes_collection
from document_schemas.user_schema import *
from document_schemas.tags_schema import *
from document_schemas.likes_schema import *
from document_schemas.mutual_likes_schema import *
from db_services.mongo_collections import TAGS_FILE_PATH
from db_services.dump_files import *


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


def save_like(from_user_id, to_user_id):
    existing_like = likes_collection.find_one({
        LIKE_FROM_ID_FIELD: from_user_id,
        LIKE_TO_ID_FIELD: to_user_id
    })

    if not existing_like:
        likes_collection.insert_one({
            LIKE_FROM_ID_FIELD: from_user_id,
            LIKE_TO_ID_FIELD: to_user_id,
            LIKES_TIMESTAMP_FIELD: datetime.utcnow()
        })


def get_likes_for_user(user_id):
    return list(likes_collection.find({LIKE_TO_ID_FIELD: user_id}))


def save_profile_view_timestamp(viewer_id, viewed_id):
    users_collection.update_one(
        {USER_ID_FIELD: viewer_id},
        {"$set": {f"{USER_VIEWED_PROFILES_FIELD}.{viewed_id}": datetime.utcnow().isoformat()}}
    )


def get_all_likes() -> list[dict]:
    likes = likes_collection.find({}, {"_id": 0})
    return list(likes)


def save_likes(likes: list[dict]):
    if not likes:
        print("⚠️ Нет лайков для сохранения.")
        return

    # Очистка существующих лайков
    likes_collection.delete_many({})
    print("🗑️ Предыдущие лайки удалены.")

    # Преобразование timestamps обратно в datetime, если нужно
    for like in likes:
        if isinstance(like.get(LIKES_TIMESTAMP_FIELD), str):
            like[LIKES_TIMESTAMP_FIELD] = datetime.fromisoformat(like[LIKES_TIMESTAMP_FIELD])

    result = likes_collection.insert_many(likes)
    print(f"✅ Сохранено лайков: {len(result.inserted_ids)}")


def export_data_to_files():
    users = get_all_users()
    tags = get_all_tags()
    likes = get_all_likes()
    mutual_likes = get_all_mutual_likes()
    for like in likes:
        like[LIKES_TIMESTAMP_FIELD] = like[LIKES_TIMESTAMP_FIELD].isoformat()
    for mutual_like in mutual_likes:
        mutual_like[LIKES_TIMESTAMP_FIELD] = mutual_like[LIKES_TIMESTAMP_FIELD].isoformat()

    with open(TAGS_BACKUP_FILE, "w+", encoding="utf-8") as f:
        json.dump({TAGS_TAGS_FIELD: tags}, f, ensure_ascii=False, indent=4)
    with open(USERS_BACKUP_FILE, "w+", encoding="utf-8") as f:
        json.dump(users, f, ensure_ascii=False, indent=4)
    with open(LIKES_DUMP_FILE, "w+", encoding="utf-8") as f:
        json.dump(likes, f, ensure_ascii=False, indent=4)
    with open(MUTUAL_LIKES_DUMP_FILE, "w+", encoding="utf-8") as f:
        json.dump(mutual_likes, f, ensure_ascii=False, indent=4)
    print("✅ Данные успешно сохранены в файлы.")


def import_data_from_files():
    # Загрузка тегов (только если коллекция пустая)
    if os.path.exists(TAGS_BACKUP_FILE) and tags_collection.count_documents({}) == 0:
        with open(TAGS_BACKUP_FILE, "r", encoding="utf-8") as f:
            tags_data = json.load(f)
            tags_collection.insert_one(tags_data)
        print("✅ Теги импортированы из файла.")

    # Загрузка пользователей
    if os.path.exists(USERS_BACKUP_FILE):
        with open(USERS_BACKUP_FILE, "r", encoding="utf-8") as f:
            users = json.load(f)

            # Очистка существующих лайков
            users_collection.delete_many({})
            print("🗑️ Предыдущие пользователи удалены.")

            for user in users:
                save_user(user)
        print(f"✅ Импортировано пользователей: {len(users)}")

    # Загрузка лайков
    if os.path.exists(LIKES_DUMP_FILE):
        with open(LIKES_DUMP_FILE, "r", encoding="utf-8") as f:
            likes = json.load(f)
            save_likes(likes)
        print(f"✅ Импортировано лайков: {len(likes)}")

    if os.path.exists(MUTUAL_LIKES_DUMP_FILE):
        with open(MUTUAL_LIKES_DUMP_FILE, "r", encoding="utf-8") as f:
            mutual_likes = json.load(f)
            save_mutual_likes(mutual_likes)
        print(f"✅ Импортировано взаимных лайков: {len(mutual_likes)}")


def get_mutual_likes_list():
    all_likes = list(likes_collection.find({}))
    mutual_pairs = set()
    seen = set()

    for like in all_likes:
        pair = (like[LIKE_FROM_ID_FIELD], like[LIKE_TO_ID_FIELD])
        reverse = (like[LIKE_TO_ID_FIELD], like[LIKE_FROM_ID_FIELD])

        if reverse in seen:
            mutual_pairs.add(tuple(sorted(pair)))  # Сортируем, чтобы не было дублей
        else:
            seen.add(pair)

    return list(mutual_pairs)


def get_all_mutual_likes():
    all_mutual_likes = list(mutual_likes_collection.find({}, {"_id": 0}))
    return all_mutual_likes


def save_mutual_like(user1_id, user2_id):
    existing = mutual_likes_collection.find_one({
        "$or": [
            {MUTUAL_LIKES_USER1_ID_FIELD: user1_id, MUTUAL_LIKES_USER2_ID_FIELD: user2_id},
            {MUTUAL_LIKES_USER1_ID_FIELD: user2_id, MUTUAL_LIKES_USER2_ID_FIELD: user1_id}
        ]
    })
    if not existing:
        mutual_likes_collection.insert_one({
            MUTUAL_LIKES_USER1_ID_FIELD: user1_id,
            MUTUAL_LIKES_USER2_ID_FIELD: user2_id,
            MUTUAL_LIKES_TIMESTAMP_FIELD: datetime.utcnow()
        })


def get_mutual_likes_for_user(user_id):
    return list(mutual_likes_collection.find({
        "$or": [{MUTUAL_LIKES_USER1_ID_FIELD: user_id}, {MUTUAL_LIKES_USER2_ID_FIELD: user_id}]
    }))


async def check_and_save_mutual_likes():
    mutual_likes = get_mutual_likes_list()
    for u1, u2 in mutual_likes:
        save_mutual_like(u1, u2)


def save_mutual_likes(mutual_likes: list[dict]):
    if not mutual_likes:
        print("⚠️ Нет взаимных лайков для сохранения.")
        return

    # Очистка существующих взаимных лайков
    mutual_likes_collection.delete_many({})
    print("🗑️ Предыдущие взаимные лайки удалены.")

    # Преобразование timestamps обратно в datetime
    for mutual_like in mutual_likes:
        if isinstance(mutual_like.get(MUTUAL_LIKES_TIMESTAMP_FIELD), str):
            mutual_like[MUTUAL_LIKES_TIMESTAMP_FIELD] = datetime.fromisoformat(mutual_like[MUTUAL_LIKES_TIMESTAMP_FIELD])

    result = mutual_likes_collection.insert_many(mutual_likes)
    print(f"✅ Сохранено взаимных лайков: {len(result.inserted_ids)}")


def get_like_count_for_user(user_id: int) -> int:
    """
    Возвращает количество уникальных пользователей, которые лайкнули данного пользователя
    """
    likes = likes_collection.distinct(LIKE_FROM_ID_FIELD, {LIKE_TO_ID_FIELD: user_id})
    return len(likes)


def get_likes_by_user(user_id):
    # Возвращает список лайков, где like_from_id == user_id
    # Например, если у вас MongoDB:
    return likes_collection.find({LIKE_FROM_ID_FIELD: user_id})
