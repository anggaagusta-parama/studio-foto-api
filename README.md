# Photo Studio Booking API — Dual Database (MySQL & MongoDB)

REST API sistem booking studio foto dengan Flask, MySQL (PyMySQL), dan MongoDB (PyMongo).
Proyek UAS Manajemen Basis Data, dikerjakan tim 4 orang.

## Struktur
- `config/db.py` — koneksi MySQL & MongoDB, helper `next_mongo_id`
- `routes/` — satu file per anggota (lihat `_contoh_template.py`)
- `sql/` — skema & seed MySQL
- `mongo/seed_awal.js` — seed MongoDB
- `bruno/` — koleksi pengujian API
- `app.py` — entry point & pendaftaran Blueprint

## Pembagian
| Orang | File route | Entitas |
|---|---|---|
| 1 | `routes/master.py` | pelanggan |
| 2 | `routes/paket_foto.py` | paket_foto |
| 3 | `routes/booking.py` | booking (+ detail_booking, log_booking) |
| 4 | `routes/pembayaran.py` | pembayaran |

Nama Blueprint yang harus dipakai: `mysql_<entitas>_bp` dan `mongo_<entitas>_bp`
(lihat daftar di `app.py`).

## Setup
```bash
git clone <URL_REPO>
cd studio-foto-api
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # Linux/macOS
pip install -r requirements.txt
cp .env.example .env            # Windows: copy .env.example .env
```
1. Edit `.env` sesuai komputermu.
2. MySQL: `CREATE DATABASE studio_foto_db;` lalu jalankan `sql/schema_mysql.sql` dan `sql/seed_awal.sql`.
3. MongoDB: `mongosh < mongo/seed_awal.js`
4. `python app.py`, lalu buka `GET http://localhost:5000/api/health`.

## Format response
```json
{"success": true, "source": "mysql", "data": {}}
```
`source` bernilai `"mysql"` atau `"mongodb"`.

## Alur kerja Git
Jangan ngoding di `main`. Buat branch: `git checkout -b feat/orangX-nama-entitas`,
lalu commit, push, dan buat Pull Request ke `main`. Jangan commit `.env` dan `.venv`.
