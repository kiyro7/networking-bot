from fastapi import FastAPI
from pymongo import MongoClient
import os
from dotenv import load_dotenv

load_dotenv()

client = MongoClient(os.getenv("MONGO_URI"))
db = client["mybot"]
users = db["users"]

app = FastAPI()


@app.get("/users")
def get_users():
    all_users = list(users.find({}, {"_id": 0}))
    return {"users": all_users}
