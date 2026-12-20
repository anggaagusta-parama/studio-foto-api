"""
Orang 2 - Entitas paket_foto
File: routes/paket_foto.py
Endpoint:
  MySQL  : GET/POST /api/mysql/paket-foto, PATCH/DELETE /api/mysql/paket-foto/<id>
  MongoDB: GET/POST /api/mongo/paket-foto, PATCH/DELETE /api/mongo/paket-foto/<id>

Catatan untuk interview:
  - MySQL  : tabel relasional, hapus paket yang dipakai detail_booking ditolak FK (RESTRICT).
  - MongoDB: paket_foto berdiri sendiri; detail booking tertanam di dokumen booking,
             jadi aturan "tidak boleh dihapus jika dipakai" dicek manual lewat query.
"""
from decimal import Decimal, InvalidOperation

import pymysql
from flask import Blueprint, jsonify, request

from config.db import get_mongo, get_mysql, next_mongo_id

# Nama Blueprint WAJIB sama dengan yang terdaftar di app.py
mysql_paket_foto_bp = Blueprint("mysql_paket_foto", __name__, url_prefix="/api/mysql")
mongo_paket_foto_bp = Blueprint("mongo_paket_foto", __name__, url_prefix="/api/mongo")

FIELD_BOLEH_DIUBAH = ("nama", "deskripsi", "jenis", "harga", "durasi_menit", "is_active")


# ---------------------------------------------------------------- helper umum
def ok(source, data, code=200):
    return jsonify({"success": True, "source": source, "data": data}), code


def fail(source, message, code=400):
    return jsonify({"success": False, "source": source, "data": message}), code


def parse_bool(value):
    if isinstance(value, bool):
        return value
    if str(value).lower() in ("true", "1"):
        return True
    if str(value).lower() in ("false", "0"):
        return False
    return None


def to_int(value):
    """Ubah ke int jika valid (bukan bool/desimal), selain itu None."""
    if isinstance(value, bool):
        return None
    try:
        as_float = float(value)
        as_int = int(as_float)
    except (TypeError, ValueError, OverflowError):
        return None
    return as_int if as_int == as_float else None


def to_decimal(value):
    if isinstance(value, bool):
        return None
    try:
        d = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    return d if d.is_finite() else None


def clean(row):
    """Decimal -> float supaya mudah dibaca di JSON."""
    if row is None:
        return None
    return {k: (float(v) if isinstance(v, Decimal) else v) for k, v in row.items()}


def validate(body, partial):
    """Validasi body. partial=True untuk PATCH. Return (data, error_message)."""
    data = {k: body[k] for k in FIELD_BOLEH_DIUBAH if k in body}
    if partial and not data:
        return None, "tidak ada field yang diubah"
    if not partial:
        if not str(body.get("nama") or "").strip():
            return None, "nama wajib diisi"
        if "harga" not in body:
            return None, "harga wajib diisi"
        data.setdefault("jenis", "jasa")
        data.setdefault("durasi_menit", 0)
        data.setdefault("is_active", True)

    if "nama" in data:
        data["nama"] = str(data["nama"] or "").strip()
        if not data["nama"]:
            return None, "nama tidak boleh kosong"
        if len(data["nama"]) > 100:
            return None, "nama maksimal 100 karakter"
    if "jenis" in data:
        data["jenis"] = str(data["jenis"] or "").strip()
        if not data["jenis"] or len(data["jenis"]) > 20:
            return None, "jenis wajib diisi (maksimal 20 karakter), contoh: jasa / produk"
    if "harga" in data:
        harga = to_decimal(data["harga"])
        if harga is None or harga < 0:
            return None, "harga harus angka dan tidak boleh negatif"
        data["harga"] = harga
    if "durasi_menit" in data:
        durasi = to_int(data["durasi_menit"])
        if durasi is None or durasi < 0:
            return None, "durasi_menit harus bilangan bulat dan tidak boleh negatif"
        data["durasi_menit"] = durasi
    if "is_active" in data:
        flag = parse_bool(data["is_active"])
        if flag is None:
            return None, "is_active harus true atau false"
        data["is_active"] = flag
    return data, None


# =====================================================================
# MYSQL
# =====================================================================
@mysql_paket_foto_bp.get("/paket-foto")
def mysql_list_paket():
    sql = "SELECT * FROM paket_foto"
    where, params = [], []
    if request.args.get("jenis"):
        where.append("jenis = %s")
        params.append(request.args["jenis"])
    if request.args.get("is_active") is not None:
        flag = parse_bool(request.args["is_active"])
        if flag is None:
            return fail("mysql", "is_active harus true atau false")
        where.append("is_active = %s")
        params.append(flag)
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY id_paket"

    conn = get_mysql()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return ok("mysql", [clean(r) for r in cur.fetchall()])
    finally:
        conn.close()


@mysql_paket_foto_bp.post("/paket-foto")
def mysql_create_paket():
    data, err = validate(request.get_json(silent=True) or {}, partial=False)
    if err:
        return fail("mysql", err)
    conn = get_mysql()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO paket_foto (nama, deskripsi, jenis, harga, durasi_menit, is_active) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (data["nama"], data.get("deskripsi"), data["jenis"], data["harga"],
                 data["durasi_menit"], data["is_active"]),
            )
            new_id = cur.lastrowid
            conn.commit()
            cur.execute("SELECT * FROM paket_foto WHERE id_paket = %s", (new_id,))
            return ok("mysql", clean(cur.fetchone()), 201)
    finally:
        conn.close()


@mysql_paket_foto_bp.patch("/paket-foto/<int:id_paket>")
def mysql_update_paket(id_paket):
    data, err = validate(request.get_json(silent=True) or {}, partial=True)
    if err:
        return fail("mysql", err)
    set_clause = ", ".join(f"{k} = %s" for k in data)
    conn = get_mysql()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id_paket FROM paket_foto WHERE id_paket = %s", (id_paket,))
            if not cur.fetchone():
                return fail("mysql", "paket tidak ditemukan", 404)
            cur.execute(
                f"UPDATE paket_foto SET {set_clause} WHERE id_paket = %s",
                (*data.values(), id_paket),
            )
            conn.commit()
            cur.execute("SELECT * FROM paket_foto WHERE id_paket = %s", (id_paket,))
            return ok("mysql", clean(cur.fetchone()))
    finally:
        conn.close()


@mysql_paket_foto_bp.delete("/paket-foto/<int:id_paket>")
def mysql_delete_paket(id_paket):
    conn = get_mysql()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM paket_foto WHERE id_paket = %s", (id_paket,))
            row = cur.fetchone()
            if not row:
                return fail("mysql", "paket tidak ditemukan", 404)
            cur.execute("DELETE FROM paket_foto WHERE id_paket = %s", (id_paket,))
            conn.commit()
            return ok("mysql", {"message": "paket dihapus", "deleted": clean(row)})
    except pymysql.err.IntegrityError:
        conn.rollback()
        return fail("mysql", "paket sudah dipakai di booking, nonaktifkan saja (is_active=false)", 409)
    finally:
        conn.close()


# =====================================================================
# MONGODB
# =====================================================================
@mongo_paket_foto_bp.get("/paket-foto")
def mongo_list_paket():
    query = {}
    if request.args.get("jenis"):
        query["jenis"] = request.args["jenis"]
    if request.args.get("is_active") is not None:
        flag = parse_bool(request.args["is_active"])
        if flag is None:
            return fail("mongodb", "is_active harus true atau false")
        query["is_active"] = flag
    docs = list(get_mongo()["paket_foto"].find(query, {"_id": 0}).sort("id_paket", 1))
    return ok("mongodb", docs)


@mongo_paket_foto_bp.post("/paket-foto")
def mongo_create_paket():
    data, err = validate(request.get_json(silent=True) or {}, partial=False)
    if err:
        return fail("mongodb", err)
    doc = {
        "id_paket": next_mongo_id("paket_foto"),
        "nama": data["nama"],
        "deskripsi": data.get("deskripsi"),
        "jenis": data["jenis"],
        "harga": float(data["harga"]),
        "durasi_menit": data["durasi_menit"],
        "is_active": data["is_active"],
    }
    get_mongo()["paket_foto"].insert_one(doc)
    doc.pop("_id", None)
    return ok("mongodb", doc, 201)


@mongo_paket_foto_bp.patch("/paket-foto/<int:id_paket>")
def mongo_update_paket(id_paket):
    data, err = validate(request.get_json(silent=True) or {}, partial=True)
    if err:
        return fail("mongodb", err)
    if "harga" in data:
        data["harga"] = float(data["harga"])
    col = get_mongo()["paket_foto"]
    if not col.find_one({"id_paket": id_paket}):
        return fail("mongodb", "paket tidak ditemukan", 404)
    col.update_one({"id_paket": id_paket}, {"$set": data})
    return ok("mongodb", col.find_one({"id_paket": id_paket}, {"_id": 0}))


@mongo_paket_foto_bp.delete("/paket-foto/<int:id_paket>")
def mongo_delete_paket(id_paket):
    db = get_mongo()
    doc = db["paket_foto"].find_one({"id_paket": id_paket}, {"_id": 0})
    if not doc:
        return fail("mongodb", "paket tidak ditemukan", 404)
    # Meniru ON DELETE RESTRICT: detail booking tertanam di dokumen booking
    if db["booking"].find_one({"detail.id_paket": id_paket}):
        return fail("mongodb", "paket sudah dipakai di booking, nonaktifkan saja (is_active=false)", 409)
    db["paket_foto"].delete_one({"id_paket": id_paket})
    return ok("mongodb", {"message": "paket dihapus", "deleted": doc})