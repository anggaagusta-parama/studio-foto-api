// 1. users
db.users.insertMany([
  {
    id_user: 1,
    nama: "Rina Wijaya",
    username: "admin_rina",
    password_hash: "$2b$12$dummyhashadmin1234567890",
    role: "admin",
    no_hp: "081234567801",
    is_active: true,
    created_at: new Date("2026-12-01T08:00:00Z"),
  },
  {
    id_user: 2,
    nama: "Budi Santoso",
    username: "foto_budi",
    password_hash: "$2b$12$dummyhashfotografer12345",
    role: "fotografer",
    no_hp: "081234567802",
    is_active: true,
    created_at: new Date("2026-12-01T08:15:00Z"),
  },
  {
    id_user: 3,
    nama: "Dina Kartika",
    username: "foto_dina",
    password_hash: "$2b$12$dummyhashfotografer67890",
    role: "fotografer",
    no_hp: "081234567803",
    is_active: true,
    created_at: new Date("2026-12-02T09:00:00Z"),
  },
]);

// 2. pelanggan
db.pelanggan.insertMany([
  {
    id_pelanggan: 1,
    nama: "Siti Aminah",
    no_hp: "085611112222",
    email: "siti.aminah@email.com",
    is_active: true,
    created_at: new Date("2026-12-10T10:00:00Z"),
  },
  {
    id_pelanggan: 2,
    nama: "Andi Pratama",
    no_hp: "085633334444",
    email: "andi.pratama@email.com",
    is_active: true,
    created_at: new Date("2026-12-12T11:30:00Z"),
  },
  {
    id_pelanggan: 3,
    nama: "Nadia Putri",
    no_hp: "085655556666",
    email: "nadia.putri@email.com",
    is_active: true,
    created_at: new Date("2026-12-15T14:20:00Z"),
  },
]);

// 3. paket_foto
db.paket_foto.insertMany([
  {
    id_paket: 1,
    nama: "Paket Self Photo Basic",
    deskripsi:
      "30 menit sesi self photo, 1 background polos, semua file softcopy",
    jenis: "jasa",
    harga: 100000,
    durasi_menit: 30,
    is_active: true,
  },
  {
    id_paket: 2,
    nama: "Paket Portrait Studio",
    deskripsi: "1 jam sesi foto dengan fotografer, 10 foto edit, 1 background",
    jenis: "jasa",
    harga: 250000,
    durasi_menit: 60,
    is_active: true,
  },
  {
    id_paket: 3,
    nama: "Paket Couple",
    deskripsi: "1.5 jam sesi foto berdua, 20 foto edit, 2 background",
    jenis: "jasa",
    harga: 400000,
    durasi_menit: 90,
    is_active: true,
  },
  {
    id_paket: 4,
    nama: "Paket Wisuda",
    deskripsi: "2 jam sesi foto wisuda, 25 foto edit, cetak 4R 5 lembar",
    jenis: "jasa",
    harga: 550000,
    durasi_menit: 120,
    is_active: true,
  },
  {
    id_paket: 5,
    nama: "Paket Keluarga",
    deskripsi:
      "2 jam sesi foto maksimal 6 orang, 30 foto edit, cetak 10R + frame",
    jenis: "jasa",
    harga: 750000,
    durasi_menit: 120,
    is_active: true,
  },
  {
    id_paket: 6,
    nama: "Tambahan Cetak 10R + Frame",
    deskripsi: "Cetak foto ukuran 10R dengan bingkai minimalis kayu",
    jenis: "produk",
    harga: 75000,
    durasi_menit: 0,
    is_active: true,
  },
  {
    id_paket: 7,
    nama: "Paket Promo Musiman (Lama)",
    deskripsi: "Paket arsip yang sudah tidak aktif",
    jenis: "jasa",
    harga: 199000,
    durasi_menit: 45,
    is_active: false,
  },
]);

// 4. ruang_studio
db.ruang_studio.insertMany([
  {
    id_ruang: 1,
    nama: "Studio A",
    tema: "Minimalis Putih",
    deskripsi: "Background polos putih & krem dengan lighting natural",
    kapasitas: 6,
    is_active: true,
  },
  {
    id_ruang: 2,
    nama: "Studio B",
    tema: "Vintage Hangat",
    deskripsi: "Properti sofa retro, karpet estetik, dan warm lighting",
    kapasitas: 4,
    is_active: true,
  },
  {
    id_ruang: 3,
    nama: "Studio C",
    tema: "Dark Moody",
    deskripsi: "Background hitam & abu gelap dengan spotlight dramatis",
    kapasitas: 5,
    is_active: true,
  },
]);

// 5. booking
db.booking.insertMany([
  {
    id_booking: 1,
    kode_booking: "BK-20261220-001",
    id_pelanggan: 1,
    id_fotografer: 2,
    id_ruang: 1,
    id_admin: 1,
    waktu_mulai: new Date("2026-12-22T10:00:00Z"),
    waktu_selesai: new Date("2026-12-22T11:00:00Z"),
    status: "dipesan",
    alasan_batal: null,
    total_tagihan: 325000,
    link_hasil: null,
    catatan: "Pakai properti bunga kering",
    created_at: new Date("2026-12-20T09:00:00Z"),
  },
  {
    id_booking: 2,
    kode_booking: "BK-20261220-002",
    id_pelanggan: 2,
    id_fotografer: 3,
    id_ruang: 2,
    id_admin: 1,
    waktu_mulai: new Date("2026-12-23T13:00:00Z"),
    waktu_selesai: new Date("2026-12-23T14:30:00Z"),
    status: "selesai",
    alasan_batal: null,
    total_tagihan: 400000,
    link_hasil: "https://drive.google.com/example-hasil-bk002",
    catatan: "Konsep retro pasangan",
    created_at: new Date("2026-12-18T11:00:00Z"),
  },
  {
    id_booking: 3,
    kode_booking: "BK-20261220-003",
    id_pelanggan: 3,
    id_fotografer: 2,
    id_ruang: 1,
    id_admin: 1,
    waktu_mulai: new Date("2026-12-24T09:00:00Z"),
    waktu_selesai: new Date("2026-12-24T11:00:00Z"),
    status: "dibatalkan",
    alasan_batal: "Jadwal bentrok dengan acara keluarga",
    total_tagihan: 550000,
    link_hasil: null,
    catatan: "Akan dijadwalkan ulang bulan depan",
    created_at: new Date("2026-12-19T15:45:00Z"),
  },
]);

// 6. detail_booking
db.detail_booking.insertMany([
  {
    id_detail: 1,
    id_booking: 1,
    id_paket: 2,
    qty: 1,
    harga_satuan: 250000,
    subtotal: 250000,
  },
  {
    id_detail: 2,
    id_booking: 1,
    id_paket: 6,
    qty: 1,
    harga_satuan: 75000,
    subtotal: 75000,
  },
  {
    id_detail: 3,
    id_booking: 2,
    id_paket: 3,
    qty: 1,
    harga_satuan: 400000,
    subtotal: 400000,
  },
  {
    id_detail: 4,
    id_booking: 3,
    id_paket: 4,
    qty: 1,
    harga_satuan: 550000,
    subtotal: 550000,
  },
]);

// 7. pembayaran
db.pembayaran.insertMany([
  {
    id_pembayaran: 1,
    id_booking: 1,
    id_user: 1,
    jumlah: 150000,
    metode: "transfer",
    jenis: "dp",
    waktu_bayar: new Date("2026-12-20T09:15:00Z"),
    catatan: "DP awal via transfer bank",
  },
  {
    id_pembayaran: 2,
    id_booking: 2,
    id_user: 1,
    jumlah: 400000,
    metode: "qris",
    jenis: "pelunasan",
    waktu_bayar: new Date("2026-12-23T14:40:00Z"),
    catatan: "Lunas saat selesai sesi foto",
  },
]);

// 8. log_booking
db.log_booking.insertMany([
  {
    id_log: 1,
    id_booking: 1,
    id_user: 1,
    status_lama: null,
    status_baru: "dipesan",
    keterangan: "Booking baru dibuat oleh admin",
    waktu: new Date("2026-12-20T09:00:00Z"),
  },
  {
    id_log: 2,
    id_booking: 2,
    id_user: 1,
    status_lama: null,
    status_baru: "dipesan",
    keterangan: "Booking baru dibuat oleh admin",
    waktu: new Date("2026-12-18T11:00:00Z"),
  },
  {
    id_log: 3,
    id_booking: 2,
    id_user: 3,
    status_lama: "dipesan",
    status_baru: "selesai",
    keterangan: "Sesi foto selesai dan link hasil sudah dikirim",
    waktu: new Date("2026-12-23T15:00:00Z"),
  },
  {
    id_log: 4,
    id_booking: 3,
    id_user: 1,
    status_lama: "dipesan",
    status_baru: "dibatalkan",
    keterangan: "Dibatalkan atas permintaan pelanggan",
    waktu: new Date("2026-12-19T16:30:00Z"),
  },
]);

print("Berhasil mengisi seluruh 8 koleksi dummy di database studio_foto!");
