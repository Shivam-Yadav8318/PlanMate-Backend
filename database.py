
import os
from pymongo import AsyncMongoClient
from dotenv import load_dotenv

load_dotenv()

MONGODB_URL = os.getenv("MONGODB_URL")
DATABASE_NAME = os.getenv("DATABASE_NAME", "planmate")

if not MONGODB_URL:
    raise ValueError("MONGODB_URL environment variable is missing!")

client = AsyncMongoClient(
    MONGODB_URL,
    serverSelectionTimeoutMS=30000
)

db = client[DATABASE_NAME]

users_collection = db["users"]
