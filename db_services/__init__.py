from pymongo import MongoClient
import os
from dotenv import load_dotenv

from db_services.mongo_collections import *

load_dotenv()

CHANNEL_URL, POLICY_URL = os.getenv("CHANNEL_URL"), os.getenv("POLICY_URL")

_client = MongoClient(os.getenv("MONGO_URI"))
_db = _client[os.getenv("MONGO_CLIENT")]

users_collection = _db[USERS_COLLECTION]
tags_collection = _db[TAGS_COLLECTION]
likes_collection = _db[LIKES_COLLECTION]
tags_statistics_collection = _db[TAGS_STATISTICS_COLLECTION]
users_count_collection = _db[USERS_COUNT_COLLECTION]
daily_users_collection = _db[DAILY_USERS_COLLECTION]
users_stat_collection = _db[USERS_STAT_COLLECTION]
users_no_reminder_collection = _db[USERS_NO_REMINDER_COLLECTION]
