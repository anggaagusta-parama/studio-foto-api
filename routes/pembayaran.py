"""
Orang 4 - Entitas pembayaran
File: routes/pembayaran.py
Endpoint:
  MySQL  : GET/POST /api/mysql/pembayaran, PATCH/DELETE /api/mysql/pembayaran/<id>
  MongoDB: GET/POST /api/mongo/pembayaran, PATCH/DELETE /api/mongo/pembayaran/<id>

Aturan bisnis:
  - id_booking dan id_user harus ada; booking yang sudah batal tidak bisa dibayar.
  - jumlah > 0 dan total semua pembayaran tidak boleh melebihi total_tagihan booking.
  - metode : tunai / transfer / qris      jenis : dp / pelunasan
  - PATCH hanya boleh mengubah metode, jenis, jumlah, catatan (bukan id_booking / id_user).

Catatan untuk interview:
  - MySQL  : total dibayar dihitung dengan SUM() pada tabel pembayaran.
  - MongoDB: pembayaran koleksi terpisah; total dihitung dengan aggregate $group.
"""
from datetime import datetime
from decimal import Decimal, InvalidOperation

from flask import Blueprint, jsonify, request

from config.db import get_mongo, get_mysql, next_mongo_id

# Nama Blueprint WAJIB sama dengan yang terdaftar di app.py
mysql_pembayaran_bp = Blueprint("mysql_pembayaran", __name__, url_prefix="/api/mysql")
mongo_pembayaran_bp = Blueprint("mongo_pembayaran", __name__, url_prefix="/api/mongo")

METODE_VALID = ("tunai", "transfer", "qris")
JENIS_VALID = ("dp", "pelunasan")
FIELD_PATCH = ("metode", "jenis", "jumlah", "catatan")
FMT = "%Y-%m-%d %H:%M:%S"


# ---------------------------------------------------------------- helper umum
def ok(source, data, code=200):
    return jsonify({"success": True, "source": source, "data": data}), code


def fail(source, message, code=400):
    return jsonify({"success": False, "source": source, "data": message}), code


def to_int(value):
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
    return d.quantize(Decimal("0.01")) if d.is_finite() else None


def clean(row):
    """datetime -> string, Decimal -> float supaya JSON mudah dibaca."""
    if row is None:
        return None
    out = {}
    for k, v in row.items():
        if isinstance(v, datetime):
            out[k] = v.strftime(FMT)
        elif isinstance(v, Decimal):
            out[k] = float(v)
        else:
            out[k] = v
    return out


def validate_common(body, partial):
    """Validasi field metode/jenis/jumlah/catatan. Return (data, error)."""
    data = {}
    if "metode" in body or not partial:
        metode = str(body.get("metode") or "").strip().lower()
        if metode not in METODE_VALID:
            return None, f"metode harus salah satu dari: {', '.join(METODE_VALID)}"
        data["metode"] = metode
    if "jenis" in body or not partial:
        jenis = str(body.get("jenis") or "").strip().lower()
        if jenis not in JENIS_VALID:
            return None, f"jenis harus salah satu dari: {', '.join(JENIS_VALID)}"
        data["jenis"] = jenis
    if "jumlah" in body or not partial:
        jumlah = to_decimal(body.get("jumlah"))
        if jumlah is None or jumlah <= 0:
            return None, "jumlah harus angka lebih dari 0"
        data["jumlah"] = jumlah
    if "catatan" in body:
        catatan = body.get("catatan")
        if catatan is not None and len(str(catatan)) > 255:
            return None, "catatan maksimal 255 karakter"
        data["catatan"] = catatan
    return data, None


# =====================================================================
# MYSQL
# =====================================================================
@mysql_pembayaran_bp.get("/pembayaran")
def mysql_list_pembayaran():
    sql = ("SELECT p.*, b.kode_booking, u.nama AS nama_penerima "
           "FROM pembayaran p "
           "JOIN booking b ON b.id_booking = p.id_booking "
           "JOIN users u ON u.id_user = p.id_user")
    params = []
    if request.args.get("id_booking") is not None:
        id_booking = to_int(request.args["id_booking"])
        if id_booking is None:
            return fail("mysql", "id_booking harus angka")
        sql += " WHERE p.id_booking = %s"
        params.append(id_booking)
    sql += " ORDER BY p.id_pembayaran"

    conn = get_mysql()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return ok("mysql", [clean(r) for r in cur.fetchall()])
    finally:
        conn.close()


@mysql_pembayaran_bp.post("/pembayaran")
def mysql_create_pembayaran():
    body = request.get_json(silent=True) or {}
    id_booking = to_int(body.get("id_booking"))
    id_user = to_int(body.get("id_user"))
    if id_booking is None or id_user is None:
        return fail("mysql", "id_booking dan id_user wajib diisi (angka)")
    data, err = validate_common(body, partial=False)
    if err:
        return fail("mysql", err)

    conn = get_mysql()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT total_tagihan, status FROM booking WHERE id_booking = %s", (id_booking,))
            booking = cur.fetchone()
            if not booking:
                return fail("mysql", "booking tidak ditemukan", 404)
            if booking["status"] == "batal":
                return fail("mysql", "booking sudah dibatalkan, tidak bisa dibayar", 409)
            cur.execute("SELECT id_user FROM users WHERE id_user = %s", (id_user,))
            if not cur.fetchone():
                return fail("mysql", "user tidak ditemukan", 404)

            cur.execute("SELECT COALESCE(SUM(jumlah), 0) AS total FROM pembayaran WHERE id_booking = %s",
                        (id_booking,))
            sudah_dibayar = cur.fetchone()["total"]
            sisa = booking["total_tagihan"] - sudah_dibayar
            if data["jumlah"] > sisa:
                return fail("mysql", f"jumlah melebihi sisa tagihan (sisa: {float(sisa)})", 409)

            cur.execute(
                "INSERT INTO pembayaran (id_booking, id_user, jumlah, metode, jenis, catatan) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (id_booking, id_user, data["jumlah"], data["metode"], data["jenis"], data.get("catatan")),
            )
            new_id = cur.lastrowid
            conn.commit()
            cur.execute("SELECT * FROM pembayaran WHERE id_pembayaran = %s", (new_id,))
            return ok("mysql", clean(cur.fetchone()), 201)
    finally:
        conn.close()


@mysql_pembayaran_bp.patch("/pembayaran/<int:id_pembayaran>")
def mysql_update_pembayaran(id_pembayaran):
    body = request.get_json(silent=True) or {}
    if "id_booking" in body or "id_user" in body:
        return fail("mysql", "id_booking dan id_user tidak bisa diubah")
    body = {k: body[k] for k in FIELD_PATCH if k in body}
    if not body:
        return fail("mysql", "tidak ada field yang diubah")
    data, err = validate_common(body, partial=True)
    if err:
        return fail("mysql", err)

    conn = get_mysql()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM pembayaran WHERE id_pembayaran = %s", (id_pembayaran,))
            lama = cur.fetchone()
            if not lama:
                return fail("mysql", "pembayaran tidak ditemukan", 404)

            if "jumlah" in data:
                cur.execute("SELECT total_tagihan FROM booking WHERE id_booking = %s", (lama["id_booking"],))
                total_tagihan = cur.fetchone()["total_tagihan"]
                cur.execute(
                    "SELECT COALESCE(SUM(jumlah), 0) AS total FROM pembayaran "
                    "WHERE id_booking = %s AND id_pembayaran <> %s",
                    (lama["id_booking"], id_pembayaran),
                )
                pembayaran_lain = cur.fetchone()["total"]
                if data["jumlah"] > total_tagihan - pembayaran_lain:
                    return fail("mysql", "jumlah melebihi sisa tagihan booking", 409)

            set_clause = ", ".join(f"{k} = %s" for k in data)
            cur.execute(f"UPDATE pembayaran SET {set_clause} WHERE id_pembayaran = %s",
                        (*data.values(), id_pembayaran))
            conn.commit()
            cur.execute("SELECT * FROM pembayaran WHERE id_pembayaran = %s", (id_pembayaran,))
            return ok("mysql", clean(cur.fetchone()))
    finally:
        conn.close()


@mysql_pembayaran_bp.delete("/pembayaran/<int:id_pembayaran>")
def mysql_delete_pembayaran(id_pembayaran):
    conn = get_mysql()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM pembayaran WHERE id_pembayaran = %s", (id_pembayaran,))
            row = cur.fetchone()
            if not row:
                return fail("mysql", "pembayaran tidak ditemukan", 404)
            cur.execute("DELETE FROM pembayaran WHERE id_pembayaran = %s", (id_pembayaran,))
            conn.commit()
            return ok("mysql", {"message": "pembayaran dihapus", "deleted": clean(row)})
    finally:
        conn.close()


# =====================================================================
# MONGODB
# =====================================================================
def mongo_total_dibayar(db, id_booking, exclude_id=None):
    match = {"id_booking": id_booking}
    if exclude_id is not None:
        match["id_pembayaran"] = {"$ne": exclude_id}
    hasil = list(db["pembayaran"].aggregate([
        {"$match": match},
        {"$group": {"_id": None, "total": {"$sum": "$jumlah"}}},
    ]))
    return round(hasil[0]["total"], 2) if hasil else 0.0


@mongo_pembayaran_bp.get("/pembayaran")
def mongo_list_pembayaran():
    query = {}
    if request.args.get("id_booking") is not None:
        id_booking = to_int(request.args["id_booking"])
        if id_booking is None:
            return fail("mongodb", "id_booking harus angka")
        query["id_booking"] = id_booking
    docs = list(get_mongo()["pembayaran"].find(query, {"_id": 0}).sort("id_pembayaran", 1))
    return ok("mongodb", docs)


@mongo_pembayaran_bp.post("/pembayaran")
def mongo_create_pembayaran():
    body = request.get_json(silent=True) or {}
    id_booking = to_int(body.get("id_booking"))
    id_user = to_int(body.get("id_user"))
    if id_booking is None or id_user is None:
        return fail("mongodb", "id_booking dan id_user wajib diisi (angka)")
    data, err = validate_common(body, partial=False)
    if err:
        return fail("mongodb", err)

    db = get_mongo()
    booking = db["booking"].find_one({"id_booking": id_booking})
    if not booking:
        return fail("mongodb", "booking tidak ditemukan", 404)
    if booking.get("status") == "batal":
        return fail("mongodb", "booking sudah dibatalkan, tidak bisa dibayar", 409)
    if not db["users"].find_one({"id_user": id_user}):
        return fail("mongodb", "user tidak ditemukan", 404)

    jumlah = float(data["jumlah"])
    sisa = round(booking["total_tagihan"] - mongo_total_dibayar(db, id_booking), 2)
    if jumlah > sisa:
        return fail("mongodb", f"jumlah melebihi sisa tagihan (sisa: {sisa})", 409)

    doc = {
        "id_pembayaran": next_mongo_id("pembayaran"),
        "id_booking": id_booking,
        "id_user": id_user,
        "jumlah": jumlah,
        "metode": data["metode"],
        "jenis": data["jenis"],
        "waktu_bayar": datetime.now().strftime(FMT),
        "catatan": data.get("catatan"),
    }
    db["pembayaran"].insert_one(doc)
    doc.pop("_id", None)
    return ok("mongodb", doc, 201)


@mongo_pembayaran_bp.patch("/pembayaran/<int:id_pembayaran>")
def mongo_update_pembayaran(id_pembayaran):
    body = request.get_json(silent=True) or {}
    if "id_booking" in body or "id_user" in body:
        return fail("mongodb", "id_booking dan id_user tidak bisa diubah")
    body = {k: body[k] for k in FIELD_PATCH if k in body}
    if not body:
        return fail("mongodb", "tidak ada field yang diubah")
    data, err = validate_common(body, partial=True)
    if err:
        return fail("mongodb", err)

    db = get_mongo()
    lama = db["pembayaran"].find_one({"id_pembayaran": id_pembayaran})
    if not lama:
        return fail("mongodb", "pembayaran tidak ditemukan", 404)

    if "jumlah" in data:
        data["jumlah"] = float(data["jumlah"])
        booking = db["booking"].find_one({"id_booking": lama["id_booking"]})
        lainnya = mongo_total_dibayar(db, lama["id_booking"], exclude_id=id_pembayaran)
        if data["jumlah"] > round(booking["total_tagihan"] - lainnya, 2):
            return fail("mongodb", "jumlah melebihi sisa tagihan booking", 409)

    db["pembayaran"].update_one({"id_pembayaran": id_pembayaran}, {"$set": data})
    return ok("mongodb", db["pembayaran"].find_one({"id_pembayaran": id_pembayaran}, {"_id": 0}))


@mongo_pembayaran_bp.delete("/pembayaran/<int:id_pembayaran>")
def mongo_delete_pembayaran(id_pembayaran):
    col = get_mongo()["pembayaran"]
    doc = col.find_one({"id_pembayaran": id_pembayaran}, {"_id": 0})
    if not doc:
        return fail("mongodb", "pembayaran tidak ditemukan", 404)
    col.delete_one({"id_pembayaran": id_pembayaran})
    return ok("mongodb", {"message": "pembayaran dihapus", "deleted": doc})