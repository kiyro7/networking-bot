from pymongo import MongoClient
import os
from dotenv import load_dotenv

from db_services.mongo_collections import *

load_dotenv()

_client = MongoClient(os.getenv("MONGO_URI"))
_db = _client[os.getenv("MONGO_CLIENT")]

users_collection = _db[USERS_COLLECTION]
tags_collection = _db[TAGS_COLLECTION]
likes_collection = _db[LIKES_COLLECTION]
mutual_likes_collection = _db[MUTUAL_LIKES_COLLECTION]
