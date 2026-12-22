-- Tambahkan deskripsi/catatan masalah pada laporan.
-- Jalankan satu kali pada database versi lama.

ALTER TABLE reports
  ADD COLUMN description VARCHAR(500) NOT NULL DEFAULT '' AFTER rejection_reason;


-- Jalankan SETELAH schema.sql (instalasi baru) atau langsung di database lama. Cukup satu kali.
USE scwe_maintenance;

-- Kolom baru di users: NIM (unik) dan status persetujuan akun.
-- Akun lama (user, admin) otomatis berstatus 'active'.
ALTER TABLE users
  ADD COLUMN nim VARCHAR(20) NULL AFTER username,
  ADD COLUMN status ENUM('active', 'pending', 'rejected') NOT NULL DEFAULT 'active' AFTER is_active,
  ADD UNIQUE KEY uq_users_nim (nim),
  ADD KEY ix_users_status (status);

-- Daftar resmi penghuni asrama (boleh kosong di awal).
CREATE TABLE IF NOT EXISTS residents (
  nim VARCHAR(20) NOT NULL,
  full_name VARCHAR(120) NOT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (nim)
) ENGINE=InnoDB;

-- Contoh isi manual (opsional):
-- INSERT INTO residents (nim, full_name) VALUES ('2301234567', 'Budi Santoso');
