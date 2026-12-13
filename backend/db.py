import os
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv()
_client = None

def get_db():
    global _client
    if _client is None:
        uri = os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017/")
        _client = MongoClient(uri, serverSelectionTimeoutMS=3000)
    return _client[os.getenv("DB_NAME", "aifwir")]
