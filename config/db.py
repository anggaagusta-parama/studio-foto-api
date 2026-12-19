import os
import pymysql
from pymongo import MongoClient, ReturnDocument
from dotenv import load_dotenv

load_dotenv()


def get_mysql():
    """Buka koneksi MySQL baru. Pakai di tiap request, tutup setelah selesai."""
    return pymysql.connect(
        host=os.getenv("MYSQL_HOST", "localhost"),
        port=int(os.getenv("MYSQL_PORT", 3306)),
        user=os.getenv("MYSQL_USER", "root"),
        password=os.getenv("MYSQL_PASSWORD", ""),
        database=os.getenv("MYSQL_DB", "studio_foto_db"),
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=False,
    )


_mongo_client = MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017"),
                            serverSelectionTimeoutMS=3000)


def get_mongo():
    """Kembalikan object database MongoDB."""
    return _mongo_client[os.getenv("MONGO_DB", "studio_foto_db")]


def next_mongo_id(collection_name):
    """ID integer berurutan di MongoDB (supaya konsisten dengan MySQL).
    Contoh: next_mongo_id("pelanggan") -> 1, 2, 3, ..."""
    doc = get_mongo()["counters"].find_one_and_update(
        {"_id": collection_name},
        {"$inc": {"seq": 1}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return doc["seq"]
