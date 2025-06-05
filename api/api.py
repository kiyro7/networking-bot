import os
from dotenv import load_dotenv
from fastapi import FastAPI
from pymongo import MongoClient

from db_services.db_service import get_all_tags, get_all_users

app = FastAPI()


@app.get("/users")
def get_users():
    all_users = get_all_users()
    return all_users


@app.get("/tags")
def get_users():
    tags = get_all_tags()
    return {"tags": tags}
