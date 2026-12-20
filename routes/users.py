import pymysql
from flask import Blueprint, jsonify, request

from config.db import get_mongo, get_mysql, next_mongo_id

users_bp = Blueprint("users_bp", __name__)


# ==================== MYSQL ====================

@users_bp.route("/api/mysql/users", methods=["GET"])
def get_users_mysql():
    conn = get_mysql()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM users ORDER BY id_user ASC")
            rows = cur.fetchall()
        return jsonify({"success": True, "source": "mysql", "data": rows}), 200
    except pymysql.MySQLError as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        conn.close()


@users_bp.route("/api/mysql/users", methods=["POST"])
def create_users_mysql():
    data = request.get_json() or {}
    if not data.get("nama") or not data.get("username") or not data.get("password_hash"):
        return jsonify({"success": False, "message": "nama, username, dan password_hash wajib diisi"}), 400

    conn = get_mysql()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO users (nama, username, password_hash, role, no_hp, is_active)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    data["nama"],
                    data["username"],
                    data["password_hash"],
                    data.get("role", "fotografer"),
                    data.get("no_hp"),
                    1 if data.get("is_active", True) else 0,
                ),
            )
            conn.commit()
            new_id = cur.lastrowid
        return jsonify({"success": True, "source": "mysql", "id_user": new_id}), 201
    except pymysql.MySQLError as e:
        conn.rollback()
        return jsonify({"success": False, "message": str(e)}), 409
    finally:
        conn.close()


@users_bp.route("/api/mysql/users/<int:id_user>", methods=["PATCH"])
def update_users_mysql(id_user):
    data = request.get_json() or {}
    allowed = ["nama", "username", "password_hash", "role", "no_hp", "is_active"]
    updates = []
    values = []
    for key in allowed:
        if key in data:
            updates.append(f"{key} = %s")
            values.append((1 if data[key] else 0) if key == "is_active" else data[key])

    if not updates:
        return jsonify({"success": False, "message": "Tidak ada field yang diubah"}), 400

    values.append(id_user)
    conn = get_mysql()
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"UPDATE users SET {', '.join(updates)} WHERE id_user = %s",
                tuple(values),
            )
            conn.commit()
            if cur.rowcount == 0:
                return jsonify({"success": False, "message": "Data tidak ditemukan"}), 404
        return jsonify({"success": True, "source": "mysql", "message": "Data diperbarui"}), 200
    except pymysql.MySQLError as e:
        conn.rollback()
        return jsonify({"success": False, "message": str(e)}), 400
    finally:
        conn.close()


@users_bp.route("/api/mysql/users/<int:id_user>", methods=["DELETE"])
def delete_users_mysql(id_user):
    conn = get_mysql()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM users WHERE id_user = %s", (id_user,))
            conn.commit()
            if cur.rowcount == 0:
                return jsonify({"success": False, "message": "Data tidak ditemukan"}), 404
        return jsonify({"success": True, "source": "mysql", "message": "Data dihapus"}), 200
    except pymysql.MySQLError as e:
        conn.rollback()
        return jsonify({"success": False, "message": str(e)}), 409
    finally:
        conn.close()


# ==================== MONGODB ====================

@users_bp.route("/api/mongo/users", methods=["GET"])
def get_users_mongo():
    db = get_mongo()
    docs = list(db.users.find({}, {"_id": 0}))
    return jsonify({"success": True, "source": "mongo", "data": docs}), 200


@users_bp.route("/api/mongo/users", methods=["POST"])
def create_users_mongo():
    data = request.get_json() or {}
    if not data.get("nama") or not data.get("username") or not data.get("password_hash"):
        return jsonify({"success": False, "message": "nama, username, dan password_hash wajib diisi"}), 400

    db = get_mongo()
    new_id = next_mongo_id("users")
    doc = {
        "id_user": new_id,
        "nama": data["nama"],
        "username": data["username"],
        "password_hash": data["password_hash"],
        "role": data.get("role", "fotografer"),
        "no_hp": data.get("no_hp"),
        "is_active": bool(data.get("is_active", True)),
    }
    db.users.insert_one(doc)
    doc.pop("_id", None)
    return jsonify({"success": True, "source": "mongo", "data": doc}), 201


@users_bp.route("/api/mongo/users/<int:id_user>", methods=["PATCH"])
def update_users_mongo(id_user):
    data = request.get_json() or {}
    allowed = {"nama", "username", "password_hash", "role", "no_hp", "is_active"}
    update_fields = {k: v for k, v in data.items() if k in allowed}
    if not update_fields:
        return jsonify({"success": False, "message": "Tidak ada field yang diubah"}), 400

    db = get_mongo()
    result = db.users.update_one({"id_user": id_user}, {"$set": update_fields})
    if result.matched_count == 0:
        return jsonify({"success": False, "message": "Data tidak ditemukan"}), 404
    return jsonify({"success": True, "source": "mongo", "message": "Data diperbarui"}), 200


@users_bp.route("/api/mongo/users/<int:id_user>", methods=["DELETE"])
def delete_users_mongo(id_user):
    db = get_mongo()
    result = db.users.delete_one({"id_user": id_user})
    if result.deleted_count == 0:
        return jsonify({"success": False, "message": "Data tidak ditemukan"}), 404
    return jsonify({"success": True, "source": "mongo", "message": "Data dihapus"}), 200