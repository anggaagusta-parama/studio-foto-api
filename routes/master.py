"""
Orang 1 - Entitas pelanggan
File: routes/master.py
Endpoint:
  MySQL  : GET/POST /api/mysql/pelanggan, PATCH/DELETE /api/mysql/pelanggan/<id>
  MongoDB: GET/POST /api/mongo/pelanggan, PATCH/DELETE /api/mongo/pelanggan/<id>
"""
from datetime import datetime

import pymysql
from flask import Blueprint, jsonify, request

from config.db import get_mongo, get_mysql, next_mongo_id

# Nama Blueprint WAJIB sama dengan yang terdaftar di app.py
mysql_pelanggan_bp = Blueprint("mysql_pelanggan", __name__, url_prefix="/api/mysql")
mongo_pelanggan_bp = Blueprint("mongo_pelanggan", __name__, url_prefix="/api/mongo")

FIELD_BOLEH_DIUBAH = ("nama", "no_hp", "email", "is_active")


def ok(source, data, code=200):
    return jsonify({"success": True, "source": source, "data": data}), code


def fail(source, message, code=400):
    return jsonify({"success": False, "source": source, "data": message}), code


def parse_bool(value):
    """Ubah 'true'/'false'/1/0 jadi boolean. Kembalikan None jika tidak valid."""
    if isinstance(value, bool):
        return value
    if str(value).lower() in ("true", "1"):
        return True
    if str(value).lower() in ("false", "0"):
        return False
    return None


# =====================================================================
# MYSQL
# =====================================================================
@mysql_pelanggan_bp.get("/pelanggan")
def mysql_list_pelanggan():
    sql = "SELECT * FROM pelanggan"
    params = []
    is_active = request.args.get("is_active")
    if is_active is not None:
        flag = parse_bool(is_active)
        if flag is None:
            return fail("mysql", "is_active harus true atau false")
        sql += " WHERE is_active = %s"
        params.append(flag)
    sql += " ORDER BY id_pelanggan"

    conn = get_mysql()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return ok("mysql", cur.fetchall())
    finally:
        conn.close()


@mysql_pelanggan_bp.post("/pelanggan")
def mysql_create_pelanggan():
    body = request.get_json(silent=True) or {}
    nama = (body.get("nama") or "").strip()
    no_hp = (body.get("no_hp") or "").strip()
    email = body.get("email")
    if not nama or not no_hp:
        return fail("mysql", "nama dan no_hp wajib diisi")

    conn = get_mysql()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO pelanggan (nama, no_hp, email) VALUES (%s, %s, %s)",
                (nama, no_hp, email),
            )
            new_id = cur.lastrowid
            conn.commit()
            cur.execute("SELECT * FROM pelanggan WHERE id_pelanggan = %s", (new_id,))
            return ok("mysql", cur.fetchone(), 201)
    except pymysql.err.IntegrityError:
        conn.rollback()
        return fail("mysql", "no_hp sudah terdaftar", 409)
    finally:
        conn.close()


@mysql_pelanggan_bp.patch("/pelanggan/<int:id_pelanggan>")
def mysql_update_pelanggan(id_pelanggan):
    body = request.get_json(silent=True) or {}
    data = {k: body[k] for k in FIELD_BOLEH_DIUBAH if k in body}
    if not data:
        return fail("mysql", "tidak ada field yang diubah")
    if "is_active" in data:
        flag = parse_bool(data["is_active"])
        if flag is None:
            return fail("mysql", "is_active harus true atau false")
        data["is_active"] = flag
    for k in ("nama", "no_hp"):
        if k in data and not str(data[k]).strip():
            return fail("mysql", f"{k} tidak boleh kosong")

    set_clause = ", ".join(f"{k} = %s" for k in data)
    conn = get_mysql()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id_pelanggan FROM pelanggan WHERE id_pelanggan = %s", (id_pelanggan,))
            if not cur.fetchone():
                return fail("mysql", "pelanggan tidak ditemukan", 404)
            cur.execute(
                f"UPDATE pelanggan SET {set_clause} WHERE id_pelanggan = %s",
                (*data.values(), id_pelanggan),
            )
            conn.commit()
            cur.execute("SELECT * FROM pelanggan WHERE id_pelanggan = %s", (id_pelanggan,))
            return ok("mysql", cur.fetchone())
    except pymysql.err.IntegrityError:
        conn.rollback()
        return fail("mysql", "no_hp sudah dipakai pelanggan lain", 409)
    finally:
        conn.close()


@mysql_pelanggan_bp.delete("/pelanggan/<int:id_pelanggan>")
def mysql_delete_pelanggan(id_pelanggan):
    conn = get_mysql()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM pelanggan WHERE id_pelanggan = %s", (id_pelanggan,))
            row = cur.fetchone()
            if not row:
                return fail("mysql", "pelanggan tidak ditemukan", 404)
            cur.execute("DELETE FROM pelanggan WHERE id_pelanggan = %s", (id_pelanggan,))
            conn.commit()
            return ok("mysql", {"message": "pelanggan dihapus", "deleted": row})
    except pymysql.err.IntegrityError:
        conn.rollback()
        return fail("mysql", "pelanggan masih punya booking, tidak bisa dihapus", 409)
    finally:
        conn.close()


# =====================================================================
# MONGODB
# =====================================================================
@mongo_pelanggan_bp.get("/pelanggan")
def mongo_list_pelanggan():
    query = {}
    is_active = request.args.get("is_active")
    if is_active is not None:
        flag = parse_bool(is_active)
        if flag is None:
            return fail("mongodb", "is_active harus true atau false")
        query["is_active"] = flag
    docs = list(get_mongo()["pelanggan"].find(query, {"_id": 0}).sort("id_pelanggan", 1))
    return ok("mongodb", docs)


@mongo_pelanggan_bp.post("/pelanggan")
def mongo_create_pelanggan():
    body = request.get_json(silent=True) or {}
    nama = (body.get("nama") or "").strip()
    no_hp = (body.get("no_hp") or "").strip()
    if not nama or not no_hp:
        return fail("mongodb", "nama dan no_hp wajib diisi")

    col = get_mongo()["pelanggan"]
    if col.find_one({"no_hp": no_hp}):
        return fail("mongodb", "no_hp sudah terdaftar", 409)

    doc = {
        "id_pelanggan": next_mongo_id("pelanggan"),
        "nama": nama,
        "no_hp": no_hp,
        "email": body.get("email"),
        "is_active": True,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    col.insert_one(doc)
    doc.pop("_id", None)
    return ok("mongodb", doc, 201)


@mongo_pelanggan_bp.patch("/pelanggan/<int:id_pelanggan>")
def mongo_update_pelanggan(id_pelanggan):
    body = request.get_json(silent=True) or {}
    data = {k: body[k] for k in FIELD_BOLEH_DIUBAH if k in body}
    if not data:
        return fail("mongodb", "tidak ada field yang diubah")
    if "is_active" in data:
        flag = parse_bool(data["is_active"])
        if flag is None:
            return fail("mongodb", "is_active harus true atau false")
        data["is_active"] = flag
    for k in ("nama", "no_hp"):
        if k in data and not str(data[k]).strip():
            return fail("mongodb", f"{k} tidak boleh kosong")

    col = get_mongo()["pelanggan"]
    if not col.find_one({"id_pelanggan": id_pelanggan}):
        return fail("mongodb", "pelanggan tidak ditemukan", 404)
    if "no_hp" in data and col.find_one(
        {"no_hp": data["no_hp"], "id_pelanggan": {"$ne": id_pelanggan}}
    ):
        return fail("mongodb", "no_hp sudah dipakai pelanggan lain", 409)

    col.update_one({"id_pelanggan": id_pelanggan}, {"$set": data})
    return ok("mongodb", col.find_one({"id_pelanggan": id_pelanggan}, {"_id": 0}))


@mongo_pelanggan_bp.delete("/pelanggan/<int:id_pelanggan>")
def mongo_delete_pelanggan(id_pelanggan):
    db = get_mongo()
    doc = db["pelanggan"].find_one({"id_pelanggan": id_pelanggan}, {"_id": 0})
    if not doc:
        return fail("mongodb", "pelanggan tidak ditemukan", 404)
    # Meniru aturan ON DELETE RESTRICT di MySQL
    if db["booking"].find_one({"id_pelanggan": id_pelanggan}):
        return fail("mongodb", "pelanggan masih punya booking, tidak bisa dihapus", 409)
    db["pelanggan"].delete_one({"id_pelanggan": id_pelanggan})
    return ok("mongodb", {"message": "pelanggan dihapus", "deleted": doc})
