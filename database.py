import os
from pymongo import AsyncMongoClient
from dotenv import load_dotenv

load_dotenv()

MONGODB_URL = os.getenv("MONGODB_URL")
DATABASE_NAME = os.getenv("DATABASE_NAME")

client = AsyncMongoClient(MONGODB_URL)

db = client[DATABASE_NAME]

users_collection = db["users"]
