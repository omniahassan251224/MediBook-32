-- MediBook: limited database user for the 5 services
-- Run as root AFTER schema.sql.
-- The services only need SELECT / INSERT / UPDATE (no DELETE, no DROP).
-- The same password must be in DB_CONFIG in every service's config.py.

CREATE USER IF NOT EXISTS 'clinic_user'@'localhost' IDENTIFIED BY 'Clinic@2026';
GRANT SELECT, INSERT, UPDATE ON clinic_system.* TO 'clinic_user'@'localhost';
FLUSH PRIVILEGES;
