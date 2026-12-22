USE scwe_maintenance;

-- Semua laporan beserta status dan riwayat maintenance.
SELECT
  r.ticket_code,
  r.reporter,
  c.name AS category,
  d.name AS damage_type,
  r.building,
  r.floor,
  r.room,
  r.status,
  r.rejection_reason,
  r.description,
  r.reported_at,
  u.title AS history_title,
  u.note AS history_note,
  u.created_at AS history_date
FROM reports AS r
JOIN categories AS c ON c.id = r.category_id
JOIN damage_types AS d ON d.id = r.damage_type_id
LEFT JOIN report_updates AS u ON u.report_id = r.id
ORDER BY r.reported_at DESC, u.created_at;

-- Riwayat pekerjaan yang telah selesai.
SELECT
  r.ticket_code,
  r.reporter,
  c.name AS category,
  d.name AS damage_type,
  CONCAT(r.building, ', ', r.floor, ' · ', r.room) AS location,
  r.reported_at,
  MAX(u.created_at) AS completed_at
FROM reports AS r
JOIN categories AS c ON c.id = r.category_id
JOIN damage_types AS d ON d.id = r.damage_type_id
LEFT JOIN report_updates AS u
  ON u.report_id = r.id AND u.title = 'Selesai diperbaiki'
WHERE r.status = 'Selesai'
GROUP BY r.id, r.ticket_code, r.reporter, c.name, d.name,
         r.building, r.floor, r.room, r.reported_at
ORDER BY completed_at DESC;

-- Ringkasan laporan per status.
SELECT status, COUNT(*) AS total
FROM reports
GROUP BY status
ORDER BY FIELD(status, 'Menunggu', 'Diproses', 'Selesai', 'Ditolak');

-- Ringkasan laporan per kategori.
SELECT c.name AS category, COUNT(r.id) AS total
FROM categories AS c
LEFT JOIN reports AS r ON r.category_id = c.id
GROUP BY c.id, c.name
ORDER BY total DESC, c.name;
