from db_services import tags_statistics_collection, users_statistics_collection, users_collection


def write_tags_statistics_to_db(tags_dict):
    tags_result = tags_statistics_collection.delete_many({})
    result = tags_statistics_collection.insert_one(tags_dict)


def get_tags_statistics():
    return list(tags_statistics_collection.find({}, {"_id": 0}))


def get_and_write_users_count():
    users_count = users_collection.count_documents({})
    users_statistics_collection.insert_one({"users_count": users_count})
    return users_count
