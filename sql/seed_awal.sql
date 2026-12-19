-- Jalankan SETELAH schema_mysql.sql
USE studio_foto_db;

INSERT INTO users (nama, username, password_hash, role, no_hp) VALUES
('Admin Studio',  'admin',  'hash_dummy_admin', 'admin',      '081200000001'),
('Fotografer A',  'foto_a', 'hash_dummy_a',     'fotografer', '081200000002'),
('Fotografer B',  'foto_b', 'hash_dummy_b',     'fotografer', '081200000003');

INSERT INTO ruang_studio (nama, tema, deskripsi, kapasitas) VALUES
('Studio 1', 'Minimalis', 'Latar putih polos', 4),
('Studio 2', 'Vintage',   'Properti klasik',   6);

INSERT INTO pelanggan (nama, no_hp, email) VALUES
('Budi Santoso', '081311110001', 'budi@example.com'),
('Sari Dewi',    '081311110002', 'sari@example.com'),
('Made Arta',    '081311110003', NULL);

INSERT INTO paket_foto (nama, deskripsi, jenis, harga, durasi_menit) VALUES
('Foto Wisuda',   'Sesi foto wisuda',        'jasa',   350000, 60),
('Foto Keluarga', 'Sesi foto keluarga',      'jasa',   500000, 90),
('Cetak 10R',     'Cetak foto ukuran 10R',   'produk',  25000, 0);

INSERT INTO booking (kode_booking, id_pelanggan, id_fotografer, id_ruang, id_admin,
                     waktu_mulai, waktu_selesai, status, total_tagihan) VALUES
('BK-0001', 1, 2, 1, 1, '2026-12-20 10:00:00', '2026-12-20 11:00:00', 'dipesan', 350000);

INSERT INTO detail_booking (id_booking, id_paket, qty, harga_satuan, subtotal) VALUES
(1, 1, 1, 350000, 350000);

INSERT INTO log_booking (id_booking, id_user, status_lama, status_baru, keterangan) VALUES
(1, 1, NULL, 'dipesan', 'Booking dibuat');
