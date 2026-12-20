import importlib
from flask import Flask, jsonify
from config.db import get_mysql, get_mongo

app = Flask(__name__)
app.json.sort_keys = False


@app.get("/api/health")
def health():
    status = {}
    try:
        conn = get_mysql()
        conn.ping()
        conn.close()
        status["mysql"] = "connected"
    except Exception as e:
        status["mysql"] = f"error: {e}"
    try:
        get_mongo().command("ping")
        status["mongodb"] = "connected"
    except Exception as e:
        status["mongodb"] = f"error: {e}"
    return jsonify({"success": True, "data": status})


# Daftarkan Blueprint tiap anggota. Tiap file route wajib punya
# variabel: mysql_<nama>_bp (url_prefix="/api/mysql") dan
# mongo_<nama>_bp (url_prefix="/api/mongo").
# Jika file belum dibuat, dilewati supaya server tetap jalan.
ROUTE_MODULES = [
    ("routes.master", ["mysql_pelanggan_bp", "mongo_pelanggan_bp"]),         # Orang 1
    ("routes.paket_foto", ["mysql_paket_foto_bp", "mongo_paket_foto_bp"]),   # Orang 2
    ("routes.booking", ["mysql_booking_bp", "mongo_booking_bp"]),            # Orang 3
    ("routes.pembayaran", ["mysql_pembayaran_bp", "mongo_pembayaran_bp"]),   # Orang 4
    ("routes.ruang_studio", ["ruang_studio_bp"]),
    ("routes.users", ["users_bp"]),
]

for module_name, bp_names in ROUTE_MODULES:
    try:
        module = importlib.import_module(module_name)
    except ModuleNotFoundError:
        print(f"[skip] {module_name} belum dibuat")
        continue
    for bp_name in bp_names:
        app.register_blueprint(getattr(module, bp_name))

if __name__ == "__main__":
    app.run(debug=True, port=5000)
