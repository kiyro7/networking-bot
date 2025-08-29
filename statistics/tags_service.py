from collections import Counter

from db_services.db_service import get_all_users
from db_services.db_statistics import write_tags_statistics_to_db
from document_schemas.user_schema import USER_INTERESTS_FIELD


def count_tag_popularity():
    users = get_all_users()
    all_tags = []

    for user in users:
        user_tags = user.get(USER_INTERESTS_FIELD, [])
        all_tags.extend(user_tags)

    tags_count = dict(Counter(all_tags))
    tags_count = dict(sorted([item for item in tags_count.items()], key=lambda x: x[1], reverse=True))
    write_tags_statistics_to_db(tags_count)
