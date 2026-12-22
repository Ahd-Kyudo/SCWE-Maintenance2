CREATE DATABASE IF NOT EXISTS scwe_maintenance
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE scwe_maintenance;

CREATE TABLE IF NOT EXISTS categories (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  name VARCHAR(120) NOT NULL,
  icon VARCHAR(16) NOT NULL DEFAULT 'tools',
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_categories_name (name)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS damage_types (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  category_id INT UNSIGNED NOT NULL,
  name VARCHAR(180) NOT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_damage_category_name (category_id, name),
  UNIQUE KEY uq_damage_id_category (id, category_id),
  CONSTRAINT fk_damage_category
    FOREIGN KEY (category_id) REFERENCES categories (id)
    ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS users (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  username VARCHAR(60) NOT NULL,
  display_name VARCHAR(120) NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  role ENUM('user', 'admin') NOT NULL,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_users_username (username),
  KEY ix_users_role_active (role, is_active)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS reports (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  ticket_code VARCHAR(32) NOT NULL,
  category_id INT UNSIGNED NOT NULL,
  damage_type_id INT UNSIGNED NOT NULL,
  building VARCHAR(80) NOT NULL,
  floor VARCHAR(40) NOT NULL,
  room VARCHAR(80) NOT NULL,
  reporter_user_id INT UNSIGNED NOT NULL,
  reporter VARCHAR(120) NOT NULL,
  status ENUM('Menunggu', 'Diproses', 'Selesai', 'Ditolak')
    NOT NULL DEFAULT 'Menunggu',
  rejection_reason VARCHAR(500) NULL,
  description VARCHAR(500) NOT NULL DEFAULT '',
  image LONGTEXT NULL,
  reported_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_reports_ticket_code (ticket_code),
  KEY ix_reports_status_date (status, reported_at),
  KEY ix_reports_reporter_date (reporter, reported_at),
  KEY ix_reports_reporter_user_date (reporter_user_id, reported_at),
  KEY ix_reports_category (category_id),
  CONSTRAINT fk_reports_category
    FOREIGN KEY (category_id) REFERENCES categories (id)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT fk_reports_reporter_user
    FOREIGN KEY (reporter_user_id) REFERENCES users (id)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT fk_reports_damage_category
    FOREIGN KEY (damage_type_id, category_id)
    REFERENCES damage_types (id, category_id)
    ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS report_updates (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  report_id BIGINT UNSIGNED NOT NULL,
  title VARCHAR(120) NOT NULL,
  note VARCHAR(500) NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY ix_report_updates_report_date (report_id, created_at),
  CONSTRAINT fk_report_updates_report
    FOREIGN KEY (report_id) REFERENCES reports (id)
    ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB;

INSERT IGNORE INTO categories (name, icon) VALUES
  ('Listrik', '⚡'),
  ('Air dan Sanitasi', '💧'),
  ('Furniture', '🪑'),
  ('Bangunan', '🏠'),
  ('Kebersihan dan Lingkungan', '🧹'),
  ('Fasilitas Lainnya', '📡');

INSERT IGNORE INTO users (username, display_name, password_hash, role) VALUES
  ('user', 'user', 'scrypt:32768:8:1$5UC8Vr76CLkJRzeM$f4dc25ba1c691cf93ff5415ad6156e2af30567c0171f21e3ed01460a4956d1faafc44c9f61c711486e72dff354494d5475161d831c867411852d5a30511bf233', 'user'),
  ('admin', 'admin', 'scrypt:32768:8:1$h1ukcg6VD66f2Mpb$14f6060c6043f67e662f89692e28005b05bf6dcfb5e65ad90b812f91103e9cfa7c1577b6802f0f3d671549391525d3123bad74fc14d6402602e9cf7869e7ce3b', 'admin');

INSERT IGNORE INTO damage_types (category_id, name)
SELECT id, 'Lampu mati' FROM categories WHERE name = 'Listrik'
UNION ALL SELECT id, 'Stop kontak tidak berfungsi' FROM categories WHERE name = 'Listrik'
UNION ALL SELECT id, 'Saklar rusak' FROM categories WHERE name = 'Listrik'
UNION ALL SELECT id, 'Kabel terkelupas' FROM categories WHERE name = 'Listrik'
UNION ALL SELECT id, 'Kipas angin tidak berfungsi' FROM categories WHERE name = 'Listrik'
UNION ALL SELECT id, 'AC tidak dingin' FROM categories WHERE name = 'Listrik'
UNION ALL SELECT id, 'MCB atau listrik sering turun' FROM categories WHERE name = 'Listrik'
UNION ALL SELECT id, 'Keran air bocor' FROM categories WHERE name = 'Air dan Sanitasi'
UNION ALL SELECT id, 'Air tidak mengalir' FROM categories WHERE name = 'Air dan Sanitasi'
UNION ALL SELECT id, 'Saluran air tersumbat' FROM categories WHERE name = 'Air dan Sanitasi'
UNION ALL SELECT id, 'Kloset rusak' FROM categories WHERE name = 'Air dan Sanitasi'
UNION ALL SELECT id, 'Shower tidak berfungsi' FROM categories WHERE name = 'Air dan Sanitasi'
UNION ALL SELECT id, 'Pipa bocor' FROM categories WHERE name = 'Air dan Sanitasi'
UNION ALL SELECT id, 'Kamar mandi mengalami kebocoran' FROM categories WHERE name = 'Air dan Sanitasi'
UNION ALL SELECT id, 'Meja rusak' FROM categories WHERE name = 'Furniture'
UNION ALL SELECT id, 'Kursi rusak' FROM categories WHERE name = 'Furniture'
UNION ALL SELECT id, 'Lemari rusak' FROM categories WHERE name = 'Furniture'
UNION ALL SELECT id, 'Tempat tidur rusak' FROM categories WHERE name = 'Furniture'
UNION ALL SELECT id, 'Pintu lemari rusak' FROM categories WHERE name = 'Furniture'
UNION ALL SELECT id, 'Atap bocor' FROM categories WHERE name = 'Bangunan'
UNION ALL SELECT id, 'Plafon rusak' FROM categories WHERE name = 'Bangunan'
UNION ALL SELECT id, 'Dinding retak' FROM categories WHERE name = 'Bangunan'
UNION ALL SELECT id, 'Lantai rusak' FROM categories WHERE name = 'Bangunan'
UNION ALL SELECT id, 'Pintu rusak' FROM categories WHERE name = 'Bangunan'
UNION ALL SELECT id, 'Jendela rusak' FROM categories WHERE name = 'Bangunan'
UNION ALL SELECT id, 'Kunci pintu rusak' FROM categories WHERE name = 'Bangunan'
UNION ALL SELECT id, 'Tempat sampah rusak' FROM categories WHERE name = 'Kebersihan dan Lingkungan'
UNION ALL SELECT id, 'Saluran pembuangan bermasalah' FROM categories WHERE name = 'Kebersihan dan Lingkungan'
UNION ALL SELECT id, 'Area asrama mengalami kebocoran' FROM categories WHERE name = 'Kebersihan dan Lingkungan'
UNION ALL SELECT id, 'Fasilitas kebersihan rusak' FROM categories WHERE name = 'Kebersihan dan Lingkungan'
UNION ALL SELECT id, 'Wi-Fi tidak berfungsi' FROM categories WHERE name = 'Fasilitas Lainnya'
UNION ALL SELECT id, 'CCTV bermasalah' FROM categories WHERE name = 'Fasilitas Lainnya'
UNION ALL SELECT id, 'Mesin cuci rusak' FROM categories WHERE name = 'Fasilitas Lainnya'
UNION ALL SELECT id, 'Fasilitas umum lainnya bermasalah' FROM categories WHERE name = 'Fasilitas Lainnya';

INSERT IGNORE INTO reports
  (ticket_code, category_id, damage_type_id, building, floor, room,
   reporter_user_id, reporter, status, rejection_reason, reported_at)
SELECT seed.ticket_code, c.id, d.id, seed.building, seed.floor, seed.room,
       u.id, u.display_name,
       seed.status, seed.rejection_reason, seed.reported_at
FROM (
  SELECT 'MNT-2026-0148' AS ticket_code, 'Air dan Sanitasi' AS category_name,
         'Keran air bocor' AS damage_name, 'Gedung 1' AS building, 'Lantai 2' AS floor,
         'Kamar 208' AS room, 'user' AS reporter, 'Menunggu' AS status,
         NULL AS rejection_reason, '2026-11-21 09:42:00' AS reported_at
  UNION ALL SELECT 'MNT-2026-0147', 'Listrik', 'Lampu mati', 'Gedung 2', 'Lantai 3',
         'Kamar 312', 'user', 'Diproses', NULL, '2026-11-21 08:15:00'
  UNION ALL SELECT 'MNT-2026-0146', 'Furniture', 'Kursi rusak', 'Gedung 1', 'Lantai 1',
         'Kamar 105', 'user', 'Selesai', NULL, '2026-11-20 10:20:00'
  UNION ALL SELECT 'MNT-2026-0145', 'Bangunan', 'Jendela rusak', 'Gedung 1', 'Lantai 4',
         'Kamar 410', 'user', 'Selesai', NULL, '2026-11-19 14:05:00'
  UNION ALL SELECT 'MNT-2026-0144', 'Fasilitas Lainnya', 'Wi-Fi tidak berfungsi', 'Gedung 2',
         'Lantai 2', 'Area belajar', 'user', 'Ditolak',
         'Gangguan berasal dari penyedia jaringan. Tiket telah diteruskan ke tim IT.',
         '2026-11-19 11:10:00'
  UNION ALL SELECT 'MNT-2026-0143', 'Air dan Sanitasi', 'Saluran air tersumbat', 'Gedung 2',
         'Lantai 2', 'Kamar 211', 'user', 'Diproses', NULL, '2026-11-18 15:32:00'
) AS seed
JOIN categories AS c ON c.name = seed.category_name
JOIN damage_types AS d ON d.category_id = c.id AND d.name = seed.damage_name
JOIN users AS u ON u.username = seed.reporter;

INSERT INTO report_updates (report_id, title, note, created_at)
SELECT r.id, seed.title, seed.note, seed.created_at
FROM (
  SELECT 'MNT-2026-0148' AS ticket_code, 'Laporan dikirim' AS title,
         'Laporan berhasil diterima sistem' AS note, '2026-11-21 09:42:00' AS created_at
  UNION ALL SELECT 'MNT-2026-0147', 'Laporan dikirim', 'Laporan berhasil diterima sistem', '2026-11-21 08:15:00'
  UNION ALL SELECT 'MNT-2026-0147', 'Sedang diproses', 'Petugas maintenance ditugaskan untuk pemeriksaan', '2026-11-21 09:10:00'
  UNION ALL SELECT 'MNT-2026-0146', 'Laporan dikirim', 'Laporan berhasil diterima sistem', '2026-11-20 10:20:00'
  UNION ALL SELECT 'MNT-2026-0146', 'Selesai diperbaiki', 'Kursi telah diperbaiki oleh tim maintenance', '2026-11-21 08:30:00'
  UNION ALL SELECT 'MNT-2026-0145', 'Laporan dikirim', 'Laporan berhasil diterima sistem', '2026-11-19 14:05:00'
  UNION ALL SELECT 'MNT-2026-0145', 'Selesai diperbaiki', 'Engsel jendela telah diganti', '2026-11-20 16:40:00'
  UNION ALL SELECT 'MNT-2026-0144', 'Laporan dikirim', 'Laporan berhasil diterima sistem', '2026-11-19 11:10:00'
  UNION ALL SELECT 'MNT-2026-0144', 'Laporan ditolak', 'Gangguan telah diteruskan ke tim IT', '2026-11-19 13:15:00'
  UNION ALL SELECT 'MNT-2026-0143', 'Laporan dikirim', 'Laporan berhasil diterima sistem', '2026-11-18 15:32:00'
  UNION ALL SELECT 'MNT-2026-0143', 'Sedang diproses', 'Tim maintenance sedang menyiapkan peralatan', '2026-11-19 08:20:00'
) AS seed
JOIN reports AS r ON r.ticket_code = seed.ticket_code
WHERE NOT EXISTS (
  SELECT 1 FROM report_updates AS existing
  WHERE existing.report_id = r.id AND existing.title = seed.title
    AND existing.created_at = seed.created_at
);
