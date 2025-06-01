from fastapi import FastAPI
from pymongo import MongoClient
import os
from dotenv import load_dotenv

load_dotenv()

client = MongoClient(os.getenv("MONGO_URI"))
db = client["mybot"]
users = db["users"]
tags = db["tags_for_users"]

app = FastAPI()


@app.get("/users")
def get_users():
    all_users = list(users.find({}))
    return {"users": all_users}


@app.get("/tags")
def get_users():
    all_users = list(tags.find({}, {"_id": 0}))
    return {"tags": all_users}
