"""
Orang 3 - Entitas booking (+ detail_booking & log_booking)
File: routes/booking.py
Endpoint:
  MySQL  : GET/POST /api/mysql/booking, PATCH/DELETE /api/mysql/booking/<id>
  MongoDB: GET/POST /api/mongo/booking, PATCH/DELETE /api/mongo/booking/<id>

Contoh body POST:
{
  "id_pelanggan": 1, "id_fotografer": 2, "id_ruang": 1, "id_admin": 1,
  "waktu_mulai": "2026-12-25 10:00:00", "waktu_selesai": "2026-12-25 11:00:00",
  "catatan": "opsional",
  "items": [ {"id_paket": 1, "qty": 1}, {"id_paket": 3, "qty": 5} ]
}

Aturan bisnis:
  - pelanggan, fotografer (role fotografer), admin (role admin), ruang, paket harus ada & aktif.
  - waktu_selesai > waktu_mulai; ruang/fotografer yang sama tidak boleh bentrok jadwal (409).
  - kode_booking dibuat server (BK-0001, ...); harga_satuan diambil dari paket_foto;
    subtotal & total_tagihan dihitung server.
  - Setiap perubahan status dicatat di log. Status batal wajib alasan_batal.
  - DELETE ditolak (409) jika booking sudah punya pembayaran; gunakan PATCH status=batal.

Catatan untuk interview:
  - MySQL  : 3 tabel (booking, detail_booking, log_booking) ditulis dalam SATU transaksi.
  - MongoDB: detail & log TERTANAM (embedded) di dokumen booking, tanpa JOIN.
"""
import re
import uuid
from datetime import datetime
from decimal import Decimal

import pymysql
from flask import Blueprint, jsonify, request

from config.db import get_mongo, get_mysql, next_mongo_id

# Nama Blueprint WAJIB sama dengan yang terdaftar di app.py
mysql_booking_bp = Blueprint("mysql_booking", __name__, url_prefix="/api/mysql")
mongo_booking_bp = Blueprint("mongo_booking", __name__, url_prefix="/api/mongo")

STATUS_VALID = ("dipesan", "berlangsung", "selesai", "batal")
FMT = "%Y-%m-%d %H:%M:%S"
FIELD_PATCH = ("waktu_mulai", "waktu_selesai", "id_ruang", "id_fotografer",
               "status", "alasan_batal", "link_hasil", "catatan")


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


def parse_dt(value):
    """Terima 'YYYY-MM-DD HH:MM:SS' atau format ISO dengan 'T'. Return datetime / None."""
    if isinstance(value, str):
        for fmt in (FMT, "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M"):
            try:
                return datetime.strptime(value.strip(), fmt)
            except ValueError:
                continue
    return None


def clean(row):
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


def validate_items(items):
    """Return (list[(id_paket, qty)], error)."""
    if not isinstance(items, list) or not items:
        return None, "items wajib diisi (minimal 1 paket)"
    hasil = []
    for item in items:
        if not isinstance(item, dict):
            return None, "setiap item harus berupa objek {id_paket, qty}"
        id_paket = to_int(item.get("id_paket"))
        qty = to_int(item.get("qty", 1))
        if id_paket is None or qty is None or qty < 1:
            return None, "id_paket harus angka dan qty minimal 1"
        hasil.append((id_paket, qty))
    return hasil, None


def validate_create_body(body):
    """Validasi field dasar POST. Return (dict, error)."""
    ids = {}
    for key in ("id_pelanggan", "id_fotografer", "id_ruang", "id_admin"):
        ids[key] = to_int(body.get(key))
        if ids[key] is None:
            return None, f"{key} wajib diisi (angka)"
    mulai, selesai = parse_dt(body.get("waktu_mulai")), parse_dt(body.get("waktu_selesai"))
    if not mulai or not selesai:
        return None, "waktu_mulai dan waktu_selesai wajib, format: YYYY-MM-DD HH:MM:SS"
    if selesai <= mulai:
        return None, "waktu_selesai harus lebih besar dari waktu_mulai"
    items, err = validate_items(body.get("items"))
    if err:
        return None, err
    return {**ids, "mulai": mulai, "selesai": selesai, "items": items,
            "catatan": body.get("catatan")}, None


# =====================================================================
# MYSQL
# =====================================================================
BOOKING_SELECT = """
    SELECT b.*, p.nama AS nama_pelanggan, f.nama AS nama_fotografer,
           r.nama AS nama_ruang, a.nama AS nama_admin
    FROM booking b
    JOIN pelanggan p    ON p.id_pelanggan = b.id_pelanggan
    JOIN users f        ON f.id_user = b.id_fotografer
    JOIN ruang_studio r ON r.id_ruang = b.id_ruang
    JOIN users a        ON a.id_user = b.id_admin
"""


def mysql_attach_detail(cur, rows):
    """Tempelkan daftar detail_booking ke tiap booking."""
    ids = [r["id_booking"] for r in rows]
    for r in rows:
        r["detail"] = []
    if not ids:
        return rows
    marks = ",".join(["%s"] * len(ids))
    cur.execute(
        f"SELECT d.*, pk.nama AS nama_paket FROM detail_booking d "
        f"JOIN paket_foto pk ON pk.id_paket = d.id_paket "
        f"WHERE d.id_booking IN ({marks}) ORDER BY d.id_detail", ids)
    by_id = {r["id_booking"]: r for r in rows}
    for d in cur.fetchall():
        by_id[d["id_booking"]]["detail"].append(clean(d))
    return rows


def mysql_get_booking(cur, id_booking):
    cur.execute(BOOKING_SELECT + " WHERE b.id_booking = %s", (id_booking,))
    row = cur.fetchone()
    if not row:
        return None
    mysql_attach_detail(cur, [row])
    return clean(row)


def mysql_bentrok(cur, id_ruang, id_fotografer, mulai, selesai, exclude_id=None):
    sql = ("SELECT id_booking, kode_booking FROM booking "
           "WHERE status <> 'batal' AND (id_ruang = %s OR id_fotografer = %s) "
           "AND waktu_mulai < %s AND waktu_selesai > %s")
    params = [id_ruang, id_fotografer, selesai, mulai]
    if exclude_id is not None:
        sql += " AND id_booking <> %s"
        params.append(exclude_id)
    cur.execute(sql + " LIMIT 1", params)
    return cur.fetchone()


@mysql_booking_bp.get("/booking")
def mysql_list_booking():
    where, params = [], []
    status = request.args.get("status")
    if status:
        if status not in STATUS_VALID:
            return fail("mysql", f"status harus salah satu dari: {', '.join(STATUS_VALID)}")
        where.append("b.status = %s")
        params.append(status)
    tanggal = request.args.get("tanggal")
    if tanggal:
        try:
            datetime.strptime(tanggal, "%Y-%m-%d")
        except ValueError:
            return fail("mysql", "tanggal harus berformat YYYY-MM-DD")
        where.append("DATE(b.waktu_mulai) = %s")
        params.append(tanggal)
    if request.args.get("id_pelanggan") is not None:
        id_pelanggan = to_int(request.args["id_pelanggan"])
        if id_pelanggan is None:
            return fail("mysql", "id_pelanggan harus angka")
        where.append("b.id_pelanggan = %s")
        params.append(id_pelanggan)

    sql = BOOKING_SELECT + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY b.id_booking"
    conn = get_mysql()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = mysql_attach_detail(cur, cur.fetchall())
            return ok("mysql", [clean(r) for r in rows])
    finally:
        conn.close()


@mysql_booking_bp.post("/booking")
def mysql_create_booking():
    body = request.get_json(silent=True) or {}
    v, err = validate_create_body(body)
    if err:
        return fail("mysql", err)

    conn = get_mysql()
    try:
        with conn.cursor() as cur:
            # --- validasi referensi
            cur.execute("SELECT 1 FROM pelanggan WHERE id_pelanggan=%s AND is_active=TRUE", (v["id_pelanggan"],))
            if not cur.fetchone():
                return fail("mysql", "pelanggan tidak ditemukan atau tidak aktif", 404)
            cur.execute("SELECT 1 FROM users WHERE id_user=%s AND role='fotografer' AND is_active=TRUE",
                        (v["id_fotografer"],))
            if not cur.fetchone():
                return fail("mysql", "fotografer tidak ditemukan (user harus role fotografer & aktif)", 404)
            cur.execute("SELECT 1 FROM users WHERE id_user=%s AND role='admin' AND is_active=TRUE", (v["id_admin"],))
            if not cur.fetchone():
                return fail("mysql", "admin tidak ditemukan (user harus role admin & aktif)", 404)
            cur.execute("SELECT 1 FROM ruang_studio WHERE id_ruang=%s AND is_active=TRUE", (v["id_ruang"],))
            if not cur.fetchone():
                return fail("mysql", "ruang studio tidak ditemukan atau tidak aktif", 404)

            harga = {}
            for id_paket, _ in v["items"]:
                cur.execute("SELECT harga FROM paket_foto WHERE id_paket=%s AND is_active=TRUE", (id_paket,))
                row = cur.fetchone()
                if not row:
                    return fail("mysql", f"paket {id_paket} tidak ditemukan atau tidak aktif", 404)
                harga[id_paket] = row["harga"]

            # --- cek jadwal bentrok
            bentrok = mysql_bentrok(cur, v["id_ruang"], v["id_fotografer"], v["mulai"], v["selesai"])
            if bentrok:
                return fail("mysql", f"jadwal bentrok dengan booking {bentrok['kode_booking']}", 409)

            # --- tulis ke 3 tabel dalam satu transaksi
            cur.execute(
                "INSERT INTO booking (kode_booking, id_pelanggan, id_fotografer, id_ruang, id_admin, "
                "waktu_mulai, waktu_selesai, status, total_tagihan, catatan) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,'dipesan',0,%s)",
                ("TMP-" + uuid.uuid4().hex[:12], v["id_pelanggan"], v["id_fotografer"], v["id_ruang"],
                 v["id_admin"], v["mulai"], v["selesai"], v["catatan"]))
            id_booking = cur.lastrowid

            total = Decimal("0")
            for id_paket, qty in v["items"]:
                subtotal = harga[id_paket] * qty
                total += subtotal
                cur.execute(
                    "INSERT INTO detail_booking (id_booking, id_paket, qty, harga_satuan, subtotal) "
                    "VALUES (%s,%s,%s,%s,%s)", (id_booking, id_paket, qty, harga[id_paket], subtotal))

            cur.execute("UPDATE booking SET kode_booking=%s, total_tagihan=%s WHERE id_booking=%s",
                        (f"BK-{id_booking:04d}", total, id_booking))
            cur.execute(
                "INSERT INTO log_booking (id_booking, id_user, status_lama, status_baru, keterangan) "
                "VALUES (%s,%s,NULL,'dipesan','Booking dibuat')", (id_booking, v["id_admin"]))
            conn.commit()
            return ok("mysql", mysql_get_booking(cur, id_booking), 201)
    except pymysql.err.IntegrityError as e:
        conn.rollback()
        return fail("mysql", f"data tidak valid: {e.args[-1]}", 409)
    finally:
        conn.close()


@mysql_booking_bp.patch("/booking/<int:id_booking>")
def mysql_update_booking(id_booking):
    body = request.get_json(silent=True) or {}
    changes = {k: body[k] for k in FIELD_PATCH if k in body}
    if not changes:
        return fail("mysql", "tidak ada field yang diubah")

    conn = get_mysql()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM booking WHERE id_booking = %s", (id_booking,))
            lama = cur.fetchone()
            if not lama:
                return fail("mysql", "booking tidak ditemukan", 404)

            for key in ("waktu_mulai", "waktu_selesai"):
                if key in changes:
                    dt = parse_dt(changes[key])
                    if not dt:
                        return fail("mysql", f"{key} harus berformat YYYY-MM-DD HH:MM:SS")
                    changes[key] = dt
            for key in ("id_ruang", "id_fotografer"):
                if key in changes:
                    changes[key] = to_int(changes[key])
                    if changes[key] is None:
                        return fail("mysql", f"{key} harus angka")

            baru = {**lama, **changes}
            if baru["waktu_selesai"] <= baru["waktu_mulai"]:
                return fail("mysql", "waktu_selesai harus lebih besar dari waktu_mulai")
            if baru["status"] not in STATUS_VALID:
                return fail("mysql", f"status harus salah satu dari: {', '.join(STATUS_VALID)}")
            if baru["status"] == "batal" and not str(baru.get("alasan_batal") or "").strip():
                return fail("mysql", "alasan_batal wajib diisi jika status batal")

            if "id_ruang" in changes:
                cur.execute("SELECT 1 FROM ruang_studio WHERE id_ruang=%s AND is_active=TRUE", (changes["id_ruang"],))
                if not cur.fetchone():
                    return fail("mysql", "ruang studio tidak ditemukan atau tidak aktif", 404)
            if "id_fotografer" in changes:
                cur.execute("SELECT 1 FROM users WHERE id_user=%s AND role='fotografer' AND is_active=TRUE",
                            (changes["id_fotografer"],))
                if not cur.fetchone():
                    return fail("mysql", "fotografer tidak ditemukan (user harus role fotografer & aktif)", 404)

            jadwal_berubah = any(k in changes for k in ("waktu_mulai", "waktu_selesai", "id_ruang", "id_fotografer"))
            if jadwal_berubah and baru["status"] != "batal":
                bentrok = mysql_bentrok(cur, baru["id_ruang"], baru["id_fotografer"],
                                        baru["waktu_mulai"], baru["waktu_selesai"], exclude_id=id_booking)
                if bentrok:
                    return fail("mysql", f"jadwal bentrok dengan booking {bentrok['kode_booking']}", 409)

            set_clause = ", ".join(f"{k} = %s" for k in changes)
            cur.execute(f"UPDATE booking SET {set_clause} WHERE id_booking = %s", (*changes.values(), id_booking))

            if baru["status"] != lama["status"]:
                id_user = to_int(body.get("id_user")) or lama["id_admin"]
                cur.execute(
                    "INSERT INTO log_booking (id_booking, id_user, status_lama, status_baru, keterangan) "
                    "VALUES (%s,%s,%s,%s,%s)",
                    (id_booking, id_user, lama["status"], baru["status"],
                     baru.get("alasan_batal") if baru["status"] == "batal" else "Status diubah"))
            conn.commit()
            return ok("mysql", mysql_get_booking(cur, id_booking))
    except pymysql.err.IntegrityError as e:
        conn.rollback()
        return fail("mysql", f"data tidak valid (cek id_user): {e.args[-1]}", 409)
    finally:
        conn.close()


@mysql_booking_bp.delete("/booking/<int:id_booking>")
def mysql_delete_booking(id_booking):
    conn = get_mysql()
    try:
        with conn.cursor() as cur:
            data = mysql_get_booking(cur, id_booking)
            if not data:
                return fail("mysql", "booking tidak ditemukan", 404)
            cur.execute("SELECT COUNT(*) AS n FROM pembayaran WHERE id_booking = %s", (id_booking,))
            if cur.fetchone()["n"] > 0:
                return fail("mysql", "booking sudah punya pembayaran, batalkan lewat PATCH status=batal", 409)
            cur.execute("DELETE FROM log_booking WHERE id_booking = %s", (id_booking,))
            cur.execute("DELETE FROM detail_booking WHERE id_booking = %s", (id_booking,))
            cur.execute("DELETE FROM booking WHERE id_booking = %s", (id_booking,))
            conn.commit()
            return ok("mysql", {"message": "booking dihapus", "deleted": data})
    except pymysql.err.IntegrityError:
        conn.rollback()
        return fail("mysql", "booking masih dipakai data lain, tidak bisa dihapus", 409)
    finally:
        conn.close()


# =====================================================================
# MONGODB  (detail & log tertanam di dokumen booking)
# =====================================================================
def mongo_bentrok(db, id_ruang, id_fotografer, mulai_str, selesai_str, exclude_id=None):
    # String 'YYYY-MM-DD HH:MM:SS' bisa dibandingkan langsung secara urutan abjad
    query = {
        "status": {"$ne": "batal"},
        "$or": [{"id_ruang": id_ruang}, {"id_fotografer": id_fotografer}],
        "waktu_mulai": {"$lt": selesai_str},
        "waktu_selesai": {"$gt": mulai_str},
    }
    if exclude_id is not None:
        query["id_booking"] = {"$ne": exclude_id}
    return db["booking"].find_one(query)


def mongo_enrich(db, docs):
    """Tambahkan nama pelanggan/fotografer/ruang/admin (pengganti JOIN di MySQL)."""
    pel = {d["id_pelanggan"]: d["nama"] for d in db["pelanggan"].find({}, {"_id": 0})}
    usr = {d["id_user"]: d["nama"] for d in db["users"].find({}, {"_id": 0})}
    rng = {d["id_ruang"]: d["nama"] for d in db["ruang_studio"].find({}, {"_id": 0})}
    pkt = {d["id_paket"]: d["nama"] for d in db["paket_foto"].find({}, {"_id": 0})}
    for d in docs:
        d["nama_pelanggan"] = pel.get(d.get("id_pelanggan"))
        d["nama_fotografer"] = usr.get(d.get("id_fotografer"))
        d["nama_ruang"] = rng.get(d.get("id_ruang"))
        d["nama_admin"] = usr.get(d.get("id_admin"))
        for item in d.get("detail", []):
            item["nama_paket"] = pkt.get(item["id_paket"])
    return docs


@mongo_booking_bp.get("/booking")
def mongo_list_booking():
    query = {}
    status = request.args.get("status")
    if status:
        if status not in STATUS_VALID:
            return fail("mongodb", f"status harus salah satu dari: {', '.join(STATUS_VALID)}")
        query["status"] = status
    tanggal = request.args.get("tanggal")
    if tanggal:
        try:
            datetime.strptime(tanggal, "%Y-%m-%d")
        except ValueError:
            return fail("mongodb", "tanggal harus berformat YYYY-MM-DD")
        query["waktu_mulai"] = {"$regex": "^" + re.escape(tanggal)}
    if request.args.get("id_pelanggan") is not None:
        id_pelanggan = to_int(request.args["id_pelanggan"])
        if id_pelanggan is None:
            return fail("mongodb", "id_pelanggan harus angka")
        query["id_pelanggan"] = id_pelanggan

    db = get_mongo()
    docs = list(db["booking"].find(query, {"_id": 0}).sort("id_booking", 1))
    return ok("mongodb", mongo_enrich(db, docs))


@mongo_booking_bp.post("/booking")
def mongo_create_booking():
    body = request.get_json(silent=True) or {}
    v, err = validate_create_body(body)
    if err:
        return fail("mongodb", err)

    db = get_mongo()
    if not db["pelanggan"].find_one({"id_pelanggan": v["id_pelanggan"], "is_active": True}):
        return fail("mongodb", "pelanggan tidak ditemukan atau tidak aktif", 404)
    if not db["users"].find_one({"id_user": v["id_fotografer"], "role": "fotografer", "is_active": True}):
        return fail("mongodb", "fotografer tidak ditemukan (user harus role fotografer & aktif)", 404)
    if not db["users"].find_one({"id_user": v["id_admin"], "role": "admin", "is_active": True}):
        return fail("mongodb", "admin tidak ditemukan (user harus role admin & aktif)", 404)
    if not db["ruang_studio"].find_one({"id_ruang": v["id_ruang"], "is_active": True}):
        return fail("mongodb", "ruang studio tidak ditemukan atau tidak aktif", 404)

    detail, total = [], 0.0
    for nomor, (id_paket, qty) in enumerate(v["items"], start=1):
        paket = db["paket_foto"].find_one({"id_paket": id_paket, "is_active": True})
        if not paket:
            return fail("mongodb", f"paket {id_paket} tidak ditemukan atau tidak aktif", 404)
        subtotal = round(paket["harga"] * qty, 2)
        total += subtotal
        detail.append({"id_detail": nomor, "id_paket": id_paket, "qty": qty,
                       "harga_satuan": paket["harga"], "subtotal": subtotal})

    mulai_str, selesai_str = v["mulai"].strftime(FMT), v["selesai"].strftime(FMT)
    bentrok = mongo_bentrok(db, v["id_ruang"], v["id_fotografer"], mulai_str, selesai_str)
    if bentrok:
        return fail("mongodb", f"jadwal bentrok dengan booking {bentrok['kode_booking']}", 409)

    id_booking = next_mongo_id("booking")
    sekarang = datetime.now().strftime(FMT)
    doc = {
        "id_booking": id_booking,
        "kode_booking": f"BK-{id_booking:04d}",
        "id_pelanggan": v["id_pelanggan"], "id_fotografer": v["id_fotografer"],
        "id_ruang": v["id_ruang"], "id_admin": v["id_admin"],
        "waktu_mulai": mulai_str, "waktu_selesai": selesai_str,
        "status": "dipesan", "alasan_batal": None,
        "total_tagihan": round(total, 2), "link_hasil": None, "catatan": v["catatan"],
        "created_at": sekarang,
        "detail": detail,
        "log": [{"id_user": v["id_admin"], "status_lama": None, "status_baru": "dipesan",
                 "keterangan": "Booking dibuat", "waktu": sekarang}],
    }
    db["booking"].insert_one(doc)
    doc.pop("_id", None)
    return ok("mongodb", mongo_enrich(db, [doc])[0], 201)


@mongo_booking_bp.patch("/booking/<int:id_booking>")
def mongo_update_booking(id_booking):
    body = request.get_json(silent=True) or {}
    changes = {k: body[k] for k in FIELD_PATCH if k in body}
    if not changes:
        return fail("mongodb", "tidak ada field yang diubah")

    db = get_mongo()
    lama = db["booking"].find_one({"id_booking": id_booking}, {"_id": 0})
    if not lama:
        return fail("mongodb", "booking tidak ditemukan", 404)

    for key in ("waktu_mulai", "waktu_selesai"):
        if key in changes:
            dt = parse_dt(changes[key])
            if not dt:
                return fail("mongodb", f"{key} harus berformat YYYY-MM-DD HH:MM:SS")
            changes[key] = dt.strftime(FMT)
    for key in ("id_ruang", "id_fotografer"):
        if key in changes:
            changes[key] = to_int(changes[key])
            if changes[key] is None:
                return fail("mongodb", f"{key} harus angka")

    baru = {**lama, **changes}
    if baru["waktu_selesai"] <= baru["waktu_mulai"]:
        return fail("mongodb", "waktu_selesai harus lebih besar dari waktu_mulai")
    if baru["status"] not in STATUS_VALID:
        return fail("mongodb", f"status harus salah satu dari: {', '.join(STATUS_VALID)}")
    if baru["status"] == "batal" and not str(baru.get("alasan_batal") or "").strip():
        return fail("mongodb", "alasan_batal wajib diisi jika status batal")

    if "id_ruang" in changes and not db["ruang_studio"].find_one({"id_ruang": changes["id_ruang"], "is_active": True}):
        return fail("mongodb", "ruang studio tidak ditemukan atau tidak aktif", 404)
    if "id_fotografer" in changes and not db["users"].find_one(
            {"id_user": changes["id_fotografer"], "role": "fotografer", "is_active": True}):
        return fail("mongodb", "fotografer tidak ditemukan (user harus role fotografer & aktif)", 404)

    jadwal_berubah = any(k in changes for k in ("waktu_mulai", "waktu_selesai", "id_ruang", "id_fotografer"))
    if jadwal_berubah and baru["status"] != "batal":
        bentrok = mongo_bentrok(db, baru["id_ruang"], baru["id_fotografer"],
                                baru["waktu_mulai"], baru["waktu_selesai"], exclude_id=id_booking)
        if bentrok:
            return fail("mongodb", f"jadwal bentrok dengan booking {bentrok['kode_booking']}", 409)

    update = {"$set": changes}
    if baru["status"] != lama["status"]:
        id_user = to_int(body.get("id_user")) or lama["id_admin"]
        if not db["users"].find_one({"id_user": id_user}):
            return fail("mongodb", "id_user tidak ditemukan", 404)
        update["$push"] = {"log": {
            "id_user": id_user, "status_lama": lama["status"], "status_baru": baru["status"],
            "keterangan": baru.get("alasan_batal") if baru["status"] == "batal" else "Status diubah",
            "waktu": datetime.now().strftime(FMT)}}
    db["booking"].update_one({"id_booking": id_booking}, update)
    doc = db["booking"].find_one({"id_booking": id_booking}, {"_id": 0})
    return ok("mongodb", mongo_enrich(db, [doc])[0])


@mongo_booking_bp.delete("/booking/<int:id_booking>")
def mongo_delete_booking(id_booking):
    db = get_mongo()
    doc = db["booking"].find_one({"id_booking": id_booking}, {"_id": 0})
    if not doc:
        return fail("mongodb", "booking tidak ditemukan", 404)
    if db["pembayaran"].find_one({"id_booking": id_booking}):
        return fail("mongodb", "booking sudah punya pembayaran, batalkan lewat PATCH status=batal", 409)
    db["booking"].delete_one({"id_booking": id_booking})  # detail & log ikut terhapus (tertanam)
    return ok("mongodb", {"message": "booking dihapus", "deleted": doc})