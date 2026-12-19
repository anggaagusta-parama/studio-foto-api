"""
TEMPLATE ROUTE - jangan diedit. Salin file ini jadi routes/<bagianmu>.py
lalu ganti nama entitas. Contoh di bawah memakai tabel `paket_foto`.
Format response WAJIB seragam: {"success": ..., "source": ..., "data": ...}
"""
from flask import Blueprint, request, jsonify
from config.db import get_mysql, get_mongo, next_mongo_id

mysql_contoh_bp = Blueprint("mysql_contoh", __name__, url_prefix="/api/mysql")
mongo_contoh_bp = Blueprint("mongo_contoh", __name__, url_prefix="/api/mongo")


def ok(source, data, code=200):
    return jsonify({"success": True, "source": source, "data": data}), code


def fail(source, message, code=400):
    return jsonify({"success": False, "source": source, "data": message}), code


# ---------- MySQL ----------
@mysql_contoh_bp.get("/contoh")
def mysql_list():
    conn = get_mysql()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM paket_foto")
            return ok("mysql", cur.fetchall())
    finally:
        conn.close()


# TODO: POST, PATCH /<int:id>, DELETE /<int:id> untuk MySQL

# ---------- MongoDB ----------
@mongo_contoh_bp.get("/contoh")
def mongo_list():
    docs = list(get_mongo()["paket_foto"].find({}, {"_id": 0}))
    return ok("mongodb", docs)


# TODO: POST (pakai next_mongo_id("paket_foto")), PATCH, DELETE untuk MongoDB
