from datetime import datetime

from db_services import tags_statistics_collection, users_count_collection, users_collection, daily_users_collection, users_stat_collection


def write_tags_statistics_to_db(tags_dict):
    tags_result = tags_statistics_collection.delete_many({})
    result = tags_statistics_collection.insert_one(tags_dict)


def get_tags_statistics():
    return list(tags_statistics_collection.find({}, {"_id": 0}))


def get_and_write_users_count():
    users_count = users_collection.count_documents({})
    users_count_collection.update_one(
        {"_id": "unique_identifier"},  # Уникальный идентификатор для записи
        {"$set": {"users_count": users_count}},  # Обновление поля users_count
        upsert=True  # Вставка, если запись не найдена
    )
    return users_count


def mark_user_active_today(user_id: int):
    """
    Помечаем пользователя как активного сегодня.
    Если он уже был отмечен, ничего не делаем.
    """
    today = datetime.utcnow().strftime("%Y-%m-%d")

    daily_users_collection.update_one(
        {"date": today},
        {
            "$addToSet": {"user_ids": user_id},  # не добавит дубликат
            "$set": {"updated_at": datetime.utcnow()}
        },
        upsert=True
    )


def finalize_daily_user_count(date: str):
    """
    Финализируем статистику за день (записываем count)
    """
    doc = daily_users_collection.find_one({"date": date})
    if not doc:
        count = 0
    else:
        count = len(doc.get("user_ids", []))

    daily_users_collection.update_one(
        {"date": date},
        {"$set": {"count": count, "updated_at": datetime.utcnow()}},
        upsert=True
    )
    return count


def get_daily_user_count(date: str):
    record = daily_users_collection.find_one({"date": date})
    return record["count"] if record else 0


def get_all_daily_history():
    return list(daily_users_collection.find({}, {"_id": 0}))


def count_match(first_user_id, second_user_id):
    """ записывает в бд, что у юзера 1 случился метч с 2, и что у 2 случился метч с 1 """
    users_stat_collection.update_one(
        {"user_id": first_user_id},
        {
            "$addToSet": {"matches_ids": second_user_id},
            "$set": {"updated_at": datetime.utcnow()}
        },
        upsert=True
    )

    users_stat_collection.update_one(
        {"user_id": second_user_id},
        {
            "$addToSet": {"matches_ids": first_user_id},
            "$set": {"updated_at": datetime.utcnow()}
        },
        upsert=True
    )


def count_reaction(from_user_id, to_user_id, reaction):
    """ записывает реакцию пользователя в соответствующее поле - скип (reaction=False) или лайк (reaction=True)"""
    if reaction:  # лайк
        users_stat_collection.update_one(
            {"user_id": from_user_id},
            {
                "$addToSet": {"liked_ids": to_user_id},
                "$pull": {"skip_ids": to_user_id},  # убираем из скипов, если вдруг был
                "$set": {"updated_at": datetime.utcnow()}
            },
            upsert=True
        )
    else:  # скип
        users_stat_collection.update_one(
            {"user_id": from_user_id},
            {
                "$addToSet": {"skip_ids": to_user_id},
                "$pull": {"liked_ids": to_user_id},  # убираем из лайков, если вдруг был
                "$set": {"updated_at": datetime.utcnow()}
            },
            upsert=True
        )


def get_all_users_stats():
    """
    Возвращает статистику по всем пользователям:
    [
      {
        "user_id": 123,
        "matches_count": 2,
        "liked_count": 5,
        "skip_count": 3,
        "matches_ids": [...],
        "liked_ids": [...],
        "skip_ids": [...]
      },
      ...
    ]
    """
    stats = []
    for doc in users_stat_collection.find({}):
        a = doc.get("updated_at", [])
        if a:
            a = a.isoformat()
        stats.append({
            "user_id": doc["user_id"],
            "matches_count": len(doc.get("matches_ids", [])),
            "liked_count": len(doc.get("liked_ids", [])),
            "skip_count": len(doc.get("skip_ids", [])),
            "matches_ids": doc.get("matches_ids", []),
            "liked_ids": doc.get("liked_ids", []),
            "skip_ids": doc.get("skip_ids", []),
            "updated_at": a,
        })
    return stats


"""

"""