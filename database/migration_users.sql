USE scwe_maintenance;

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

INSERT IGNORE INTO users (username, display_name, password_hash, role) VALUES
  ('user', 'user', 'scrypt:32768:8:1$5UC8Vr76CLkJRzeM$f4dc25ba1c691cf93ff5415ad6156e2af30567c0171f21e3ed01460a4956d1faafc44c9f61c711486e72dff354494d5475161d831c867411852d5a30511bf233', 'user'),
  ('admin', 'admin', 'scrypt:32768:8:1$h1ukcg6VD66f2Mpb$14f6060c6043f67e662f89692e28005b05bf6dcfb5e65ad90b812f91103e9cfa7c1577b6802f0f3d671549391525d3123bad74fc14d6402602e9cf7869e7ce3b', 'admin');

ALTER TABLE reports
  ADD COLUMN reporter_user_id INT UNSIGNED NULL AFTER room,
  ADD KEY ix_reports_reporter_user_date (reporter_user_id, reported_at),
  ADD CONSTRAINT fk_reports_reporter_user
    FOREIGN KEY (reporter_user_id) REFERENCES users (id)
    ON UPDATE CASCADE ON DELETE RESTRICT;

UPDATE reports AS r
JOIN users AS u ON u.username = 'user'
SET r.reporter_user_id = u.id
WHERE r.reporter_user_id IS NULL AND r.reporter = 'User';



