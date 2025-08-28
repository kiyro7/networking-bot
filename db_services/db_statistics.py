from datetime import datetime

from db_services import tags_statistics_collection, users_statistics_collection, users_collection, daily_users_collection


def write_tags_statistics_to_db(tags_dict):
    tags_result = tags_statistics_collection.delete_many({})
    result = tags_statistics_collection.insert_one(tags_dict)


def get_tags_statistics():
    return list(tags_statistics_collection.find({}, {"_id": 0}))


def get_and_write_users_count():
    users_count = users_collection.count_documents({})
    users_statistics_collection.insert_one({"users_count": users_count})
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
