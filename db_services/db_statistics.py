from db_services import tags_statistics_collection


def write_tags_statistics_to_db(tags_dict):
    tags_result = tags_statistics_collection.delete_many({})
    result = tags_statistics_collection.insert_one(tags_dict)


def get_tags_statistics():
    return list(tags_statistics_collection.find({}, {"_id": 0}))
