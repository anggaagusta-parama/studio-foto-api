// Jalankan: mongosh < mongo/seed_awal.js
use("studio_foto_db");

["users","pelanggan","paket_foto","ruang_studio","booking","pembayaran","counters"]
  .forEach(c => db[c].drop());

db.users.insertMany([
  { id_user: 1, nama: "Admin Studio", username: "admin",  password_hash: "hash_dummy_admin", role: "admin",      no_hp: "081200000001", is_active: true },
  { id_user: 2, nama: "Fotografer A", username: "foto_a", password_hash: "hash_dummy_a",     role: "fotografer", no_hp: "081200000002", is_active: true },
  { id_user: 3, nama: "Fotografer B", username: "foto_b", password_hash: "hash_dummy_b",     role: "fotografer", no_hp: "081200000003", is_active: true },
]);

db.ruang_studio.insertMany([
  { id_ruang: 1, nama: "Studio 1", tema: "Minimalis", deskripsi: "Latar putih polos", kapasitas: 4, is_active: true },
  { id_ruang: 2, nama: "Studio 2", tema: "Vintage",   deskripsi: "Properti klasik",   kapasitas: 6, is_active: true },
]);

db.pelanggan.insertMany([
  { id_pelanggan: 1, nama: "Budi Santoso", no_hp: "081311110001", email: "budi@example.com", is_active: true },
  { id_pelanggan: 2, nama: "Sari Dewi",    no_hp: "081311110002", email: "sari@example.com", is_active: true },
  { id_pelanggan: 3, nama: "Made Arta",    no_hp: "081311110003", email: null,               is_active: true },
]);

db.paket_foto.insertMany([
  { id_paket: 1, nama: "Foto Wisuda",   deskripsi: "Sesi foto wisuda",      jenis: "jasa",   harga: 350000, durasi_menit: 60, is_active: true },
  { id_paket: 2, nama: "Foto Keluarga", deskripsi: "Sesi foto keluarga",    jenis: "jasa",   harga: 500000, durasi_menit: 90, is_active: true },
  { id_paket: 3, nama: "Cetak 10R",     deskripsi: "Cetak foto ukuran 10R", jenis: "produk", harga: 25000,  durasi_menit: 0,  is_active: true },
]);

// detail & log disimpan tertanam (embedded) di dokumen booking
db.booking.insertOne({
  id_booking: 1, kode_booking: "BK-0001", id_pelanggan: 1, id_fotografer: 2, id_ruang: 1, id_admin: 1,
  waktu_mulai: "2026-12-20 10:00:00", waktu_selesai: "2026-12-20 11:00:00",
  status: "dipesan", alasan_batal: null, total_tagihan: 350000, link_hasil: null, catatan: null,
  detail: [{ id_paket: 1, qty: 1, harga_satuan: 350000, subtotal: 350000 }],
  log: [{ id_user: 1, status_lama: null, status_baru: "dipesan", keterangan: "Booking dibuat" }],
});

// counter untuk next_mongo_id (nilai = id terakhir yang dipakai)
db.counters.insertMany([
  { _id: "users", seq: 3 }, { _id: "ruang_studio", seq: 2 }, { _id: "pelanggan", seq: 3 },
  { _id: "paket_foto", seq: 3 }, { _id: "booking", seq: 1 }, { _id: "pembayaran", seq: 0 },
]);
print("Seed MongoDB selesai");
