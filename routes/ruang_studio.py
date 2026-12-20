import pymysql
from flask import Blueprint, jsonify, request

from config.db import get_mongo, get_mysql, next_mongo_id

ruang_studio_bp = Blueprint("ruang_studio_bp", __name__)


# ==================== MYSQL ====================

@ruang_studio_bp.route("/api/mysql/ruang-studio", methods=["GET"])
def get_ruang_studio_mysql():
    conn = get_mysql()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM ruang_studio ORDER BY id_ruang ASC")
            rows = cur.fetchall()
        return jsonify({"success": True, "source": "mysql", "data": rows}), 200
    except pymysql.MySQLError as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        conn.close()


@ruang_studio_bp.route("/api/mysql/ruang-studio", methods=["POST"])
def create_ruang_studio_mysql():
    data = request.get_json() or {}
    nama = data.get("nama")
    if not nama:
        return jsonify({"success": False, "message": "Field 'nama' wajib diisi"}), 400

    conn = get_mysql()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO ruang_studio (nama, tema, deskripsi, kapasitas, is_active)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    nama,
                    data.get("tema"),
                    data.get("deskripsi"),
                    data.get("kapasitas", 1),
                    1 if data.get("is_active", True) else 0,
                ),
            )
            conn.commit()
            new_id = cur.lastrowid
        return jsonify({"success": True, "source": "mysql", "id_ruang": new_id}), 201
    except pymysql.MySQLError as e:
        conn.rollback()
        return jsonify({"success": False, "message": str(e)}), 409
    finally:
        conn.close()


@ruang_studio_bp.route("/api/mysql/ruang-studio/<int:id_ruang>", methods=["PATCH"])
def update_ruang_studio_mysql(id_ruang):
    data = request.get_json() or {}
    allowed = ["nama", "tema", "deskripsi", "kapasitas", "is_active"]
    updates = []
    values = []
    for key in allowed:
        if key in data:
            updates.append(f"{key} = %s")
            values.append((1 if data[key] else 0) if key == "is_active" else data[key])

    if not updates:
        return jsonify({"success": False, "message": "Tidak ada field yang diubah"}), 400

    values.append(id_ruang)
    conn = get_mysql()
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"UPDATE ruang_studio SET {', '.join(updates)} WHERE id_ruang = %s",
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


@ruang_studio_bp.route("/api/mysql/ruang-studio/<int:id_ruang>", methods=["DELETE"])
def delete_ruang_studio_mysql(id_ruang):
    conn = get_mysql()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM ruang_studio WHERE id_ruang = %s", (id_ruang,))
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

@ruang_studio_bp.route("/api/mongo/ruang-studio", methods=["GET"])
def get_ruang_studio_mongo():
    db = get_mongo()
    docs = list(db.ruang_studio.find({}, {"_id": 0}))
    return jsonify({"success": True, "source": "mongo", "data": docs}), 200


@ruang_studio_bp.route("/api/mongo/ruang-studio", methods=["POST"])
def create_ruang_studio_mongo():
    data = request.get_json() or {}
    if not data.get("nama"):
        return jsonify({"success": False, "message": "Field 'nama' wajib diisi"}), 400

    db = get_mongo()
    new_id = next_mongo_id("ruang_studio")
    doc = {
        "id_ruang": new_id,
        "nama": data["nama"],
        "tema": data.get("tema"),
        "deskripsi": data.get("deskripsi"),
        "kapasitas": data.get("kapasitas", 1),
        "is_active": bool(data.get("is_active", True)),
    }
    db.ruang_studio.insert_one(doc)
    doc.pop("_id", None)
    return jsonify({"success": True, "source": "mongo", "data": doc}), 201


@ruang_studio_bp.route("/api/mongo/ruang-studio/<int:id_ruang>", methods=["PATCH"])
def update_ruang_studio_mongo(id_ruang):
    data = request.get_json() or {}
    allowed = {"nama", "tema", "deskripsi", "kapasitas", "is_active"}
    update_fields = {k: v for k, v in data.items() if k in allowed}
    if not update_fields:
        return jsonify({"success": False, "message": "Tidak ada field yang diubah"}), 400

    db = get_mongo()
    result = db.ruang_studio.update_one({"id_ruang": id_ruang}, {"$set": update_fields})
    if result.matched_count == 0:
        return jsonify({"success": False, "message": "Data tidak ditemukan"}), 404
    return jsonify({"success": True, "source": "mongo", "message": "Data diperbarui"}), 200


@ruang_studio_bp.route("/api/mongo/ruang-studio/<int:id_ruang>", methods=["DELETE"])
def delete_ruang_studio_mongo(id_ruang):
    db = get_mongo()
    result = db.ruang_studio.delete_one({"id_ruang": id_ruang})
    if result.deleted_count == 0:
        return jsonify({"success": False, "message": "Data tidak ditemukan"}), 404
    return jsonify({"success": True, "source": "mongo", "message": "Data dihapus"}), 200