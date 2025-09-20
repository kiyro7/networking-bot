import json
import os
from datetime import datetime

from . import *
from document_schemas.user_schema import *
from document_schemas.tags_schema import *
from document_schemas.likes_schema import *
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
        print(f"Добавлен 1 документ с {len(default_tags)} тегами")
    else:
        print("Коллекция тегов уже содержит данные")


def reset_database():
    # Очистка коллекции тегов
    tags_result = tags_collection.delete_many({})
    print(f"Удалено {tags_result.deleted_count} тегов")

    # Очистка коллекции пользователей
    users_result = users_collection.delete_many({})
    print(f"Удалено {users_result.deleted_count} пользователей")

    # Очистка коллекции лайков
    likes_result = likes_collection.delete_many({})
    print(f"Удалено {likes_result.deleted_count} лайков")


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


def save_like(from_user_id, to_user_id, decision) -> bool:
    """ возвращает true если случился метч """
    now = datetime.utcnow().isoformat()

    first_existing_like = likes_collection.find_one(
        {LIKE_FIRST_ID: from_user_id, LIKE_SECOND_ID: to_user_id}
    )
    second_existing_like = likes_collection.find_one(
        {LIKE_FIRST_ID: to_user_id, LIKE_SECOND_ID: from_user_id}
    )

    if not first_existing_like and not second_existing_like:
        likes_collection.insert_one({
            LIKE_FIRST_ID: from_user_id,
            LIKE_SECOND_ID: to_user_id,
            LIKE_FIRST_DECISION: decision,
            LIKE_SECOND_DECISION: None,
            LAST_REACTION_TIME: now
        })
        return False
    else:
        if first_existing_like:
            likes_collection.update_one(
                {LIKE_FIRST_ID: from_user_id, LIKE_SECOND_ID: to_user_id},
                {"$set": {
                    LIKE_FIRST_DECISION: decision,
                    LAST_REACTION_TIME: now
                }}
            )
            updated_like = likes_collection.find_one(
                {LIKE_FIRST_ID: from_user_id, LIKE_SECOND_ID: to_user_id}
            )
        else:
            likes_collection.update_one(
                {LIKE_FIRST_ID: to_user_id, LIKE_SECOND_ID: from_user_id},
                {"$set": {
                    LIKE_SECOND_DECISION: decision,
                    LAST_REACTION_TIME: now
                }}
            )
            updated_like = likes_collection.find_one(
                {LIKE_FIRST_ID: to_user_id, LIKE_SECOND_ID: from_user_id}
            )

        return updated_like[LIKE_FIRST_DECISION] and updated_like[LIKE_SECOND_DECISION]


def remove_like(from_user_id, to_user_id):
    """
    Убирает лайк у пользователя:
    - обнуляет решение в likes_collection
    - убирает to_user_id из liked_ids в users_matches_likes_count_collection
    - если был матч, удаляет друг друга из matches_ids
    """
    like_doc = likes_collection.find_one({
        "$or": [
            {LIKE_FIRST_ID: from_user_id, LIKE_SECOND_ID: to_user_id},
            {LIKE_FIRST_ID: to_user_id, LIKE_SECOND_ID: from_user_id},
        ]
    })

    if not like_doc:
        return False  # нечего удалять

    now = datetime.utcnow().isoformat()

    # обнуляем решение текущего пользователя
    if like_doc[LIKE_FIRST_ID] == from_user_id:
        likes_collection.update_one(
            {"_id": like_doc["_id"]},
            {"$set": {
                LIKE_FIRST_DECISION: None,
                LAST_REACTION_TIME: now
            }}
        )
    else:
        likes_collection.update_one(
            {"_id": like_doc["_id"]},
            {"$set": {
                LIKE_SECOND_DECISION: None,
                LAST_REACTION_TIME: now
            }}
        )

    # убираем из liked_ids
    users_stat_collection.update_one(
        {"user_id": from_user_id},
        {"$pull": {"liked_ids": to_user_id}}
    )

    # если был матч → удаляем у обоих
    if like_doc.get(LIKE_FIRST_DECISION) and like_doc.get(LIKE_SECOND_DECISION):
        users_stat_collection.update_one(
            {"user_id": from_user_id},
            {"$pull": {"matches_ids": to_user_id}}
        )
        users_stat_collection.update_one(
            {"user_id": to_user_id},
            {"$pull": {"matches_ids": from_user_id}}
        )

    return True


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
        print("⚠️ Нет лайков для сохранения")
        return

    # Очистка существующих лайков
    likes_collection.delete_many({})
    print("🗑️ Предыдущие лайки удалены")

    # # Преобразование timestamps обратно в datetime, если нужно
    # for like in likes:
    #     if isinstance(like.get(LIKES_TIMESTAMP_FIELD), str):
    #         like[LIKES_TIMESTAMP_FIELD] = datetime.fromisoformat(like[LIKES_TIMESTAMP_FIELD])

    result = likes_collection.insert_many(likes)
    print(f"✅ Сохранено лайков: {len(result.inserted_ids)}")


def export_data_to_files():
    users = get_all_users()
    tags = get_all_tags()
    likes = get_all_likes()
    tags_stats = list(tags_statistics_collection.find({}, {"_id": 0}))
    users_stats = list(users_count_collection.find({}, {"_id": 0}))
    daily_users = list(daily_users_collection.find({}, {"_id": 0}))
    users_stat = list(users_stat_collection.find({}, {"_id": 0}))
    no_reminder_users = list(users_no_reminder_collection.find({}, {"_id": 0}))
    for item in daily_users:
        item["updated_at"] = item["updated_at"].isoformat()
    for item in users_stat:
        item["updated_at"] = item["updated_at"].isoformat()

    with open(TAGS_BACKUP_FILE, "w+", encoding="utf-8") as f:
        json.dump({TAGS_TAGS_FIELD: tags}, f, ensure_ascii=False, indent=4)
    with open(USERS_BACKUP_FILE, "w+", encoding="utf-8") as f:
        json.dump(users, f, ensure_ascii=False, indent=4)
    with open(LIKES_DUMP_FILE, "w+", encoding="utf-8") as f:
        json.dump(likes, f, ensure_ascii=False, indent=4)
    with open(TAGS_STAT_DUMP_FILE, "w+", encoding="utf-8") as f:
        json.dump(tags_stats, f, ensure_ascii=False, indent=4)

    with open(USERS_COUNT_DUMP_FILE, "w+", encoding="utf-8") as f:
        json.dump(users_stats, f, ensure_ascii=False, indent=4)

    with open(DAILY_USERS_STAT_DUMP_FILE, "w+", encoding="utf-8") as f:
        json.dump(daily_users, f, ensure_ascii=False, indent=4)

    with open(USERS_STAT_DUMP_FILE, "w+", encoding="utf-8") as f:
        json.dump(users_stat, f, ensure_ascii=False, indent=4)

    with open(USERS_NO_REMINDER_DUMP_FILE, "w+", encoding="utf-8") as f:
        json.dump(no_reminder_users, f, ensure_ascii=False, indent=4)
    print("✅ Данные успешно сохранены в файлы")


def import_data_from_files():
    # Загрузка тегов (только если коллекция пустая)
    if os.path.exists(TAGS_BACKUP_FILE) and tags_collection.count_documents({}) == 0:
        with open(TAGS_BACKUP_FILE, "r", encoding="utf-8") as f:
            tags_data = json.load(f)
            tags_collection.insert_one(tags_data)
        print("✅ Теги импортированы из файла")

    # Загрузка пользователей
    if os.path.exists(USERS_BACKUP_FILE):
        with open(USERS_BACKUP_FILE, "r", encoding="utf-8") as f:
            users = json.load(f)

            if users:
                # Очистка существующих лайков
                users_collection.delete_many({})
                print("🗑️ Предыдущие пользователи удалены")

                for user in users:
                    save_user(user)
                print(f"✅ Импортировано пользователей: {len(users)}")

    # Загрузка лайков
    if os.path.exists(LIKES_DUMP_FILE):
        with open(LIKES_DUMP_FILE, "r", encoding="utf-8") as f:
            likes = json.load(f)
            if likes:
                save_likes(likes)
                print(f"✅ Импортировано лайков: {len(likes)}")

    if os.path.exists(TAGS_STAT_DUMP_FILE):
        with open(TAGS_STAT_DUMP_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if data:
                tags_statistics_collection.delete_many({})
                tags_statistics_collection.insert_many(data)
        print(f"✅ Импортировано статистики по тегам: {len(data)}")

    if os.path.exists(USERS_COUNT_DUMP_FILE):
        with open(USERS_COUNT_DUMP_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if data:
                users_count_collection.delete_many({})
                users_count_collection.insert_many(data)
        print(f"✅ Импортировано количеств пользователей: {len(data)}")

    if os.path.exists(DAILY_USERS_STAT_DUMP_FILE):
        with open(DAILY_USERS_STAT_DUMP_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if data:
                for item in data:
                    item["updated_at"] = datetime.fromisoformat(item["updated_at"])
                daily_users_collection.delete_many({})
                daily_users_collection.insert_many(data)
        print(f"✅ Импортировано daily users: {len(data)}")

    if os.path.exists(USERS_STAT_DUMP_FILE):
        with open(USERS_STAT_DUMP_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if data:
                for item in data:
                    item["updated_at"] = datetime.fromisoformat(item["updated_at"])
                users_stat_collection.delete_many({})
                users_stat_collection.insert_many(data)
        print(f"✅ Импортировано статистики лайков/матчей: {len(data)}")

    if os.path.exists(USERS_NO_REMINDER_DUMP_FILE):
        with open(USERS_NO_REMINDER_DUMP_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if data:
                users_no_reminder_collection.delete_many({})
                users_no_reminder_collection.insert_many(data)
        print(f"✅ Импортировано пользователей отключивших напоминание: {len(data)}")


def get_mutual_likes_for_user(user_id):
    mutual_likes = likes_collection.find({
        "$or": [
            {
                LIKE_FIRST_ID: user_id,
                LIKE_SECOND_DECISION: True,
                LIKE_FIRST_DECISION: True
            },
            {
                LIKE_SECOND_ID: user_id,
                LIKE_FIRST_DECISION: True,
                LIKE_SECOND_DECISION: True
            }
        ]
    })

    return list(mutual_likes)


def get_like_count_for_user(user_id: int) -> int:
    # Подсчитываем количество лайков, где другой пользователь поставил лайк нашему пользователю
    count = likes_collection.count_documents({
        "$or": [
            {
                LIKE_FIRST_ID: {"$ne": user_id},
                LIKE_SECOND_ID: user_id,
                LIKE_FIRST_DECISION: True  # Проверяем, что решение второго пользователя равно True
            },
            {
                LIKE_FIRST_ID: user_id,
                LIKE_SECOND_ID: {"$ne": user_id},
                LIKE_SECOND_DECISION: True  # Проверяем, что решение первого пользователя равно True
            }
        ]
    })
    return count


def get_likes_for_user(user_id):
    likes_received = likes_collection.find({
        "$or": [
            {LIKE_SECOND_ID: user_id, LIKE_SECOND_DECISION: True},  # Лайк поставлен пользователю как второму
            {LIKE_FIRST_ID: user_id, LIKE_FIRST_DECISION: True}  # Лайк поставлен пользователю как первому
        ]
    })

    return list(likes_received)


async def sync_username(user_id: int, bot):
    """Проверяет и обновляет username пользователя в базе, если он изменился."""
    chat = await bot.get_chat(user_id)
    current_username = chat.username
    user = users_collection.find_one({USER_ID_FIELD: user_id})
    if user:
        stored_username = user.get(USER_USERNAME_FIELD)
        if stored_username != current_username:
            users_collection.update_one(
                {USER_ID_FIELD: user_id},
                {"$set": {USER_USERNAME_FIELD: current_username}}
            )


def delete_user_by_id(user_id: int):
    """Удаляет пользователя и все связанные с ним лайки.
    Возвращает True, 'Юзер не найден' или текст ошибки.
    """
    try:
        result = users_collection.delete_one({USER_ID_FIELD: user_id})

        if result.deleted_count == 0:
            return "Юзер не найден"

        # Удаляем лайки
        likes_collection.delete_many({
            "$or": [
                {LIKE_FIRST_ID: user_id},
                {LIKE_SECOND_ID: user_id}
            ]
        })

        return True
    except Exception as e:
        return str(e)


def add_user_to_disabled_broadcast(user_id: int):
    """Добавляет пользователя в коллекцию отключивших рассылку"""
    users_no_reminder_collection.update_one(
        {"user_id": user_id},
        {"$set": {"user_id": user_id}},
        upsert=True
    )


def remove_user_from_disabled_broadcast(user_id: int):
    """Удаляет пользователя из коллекции отключивших рассылку"""
    users_no_reminder_collection.delete_one({"user_id": user_id})


def get_disabled_broadcast_users() -> set[int]:
    """Возвращает множество user_id, отключивших рассылку"""
    users = users_no_reminder_collection.find({}, {"_id": 0, "user_id": 1})
    return {u["user_id"] for u in users}
