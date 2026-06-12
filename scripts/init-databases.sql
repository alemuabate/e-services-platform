-- PostgreSQL Database Initialisation Script
-- Runs once on first container startup
-- Creates per-service databases and users

\echo '==> Creating service databases and users...'

-- Identity Service
CREATE USER identity_user WITH PASSWORD 'identity_pass';
CREATE DATABASE identity_db OWNER identity_user;
GRANT ALL PRIVILEGES ON DATABASE identity_db TO identity_user;

-- Audit Service
CREATE USER audit_user WITH PASSWORD 'audit_pass';
CREATE DATABASE audit_db OWNER audit_user;
GRANT ALL PRIVILEGES ON DATABASE audit_db TO audit_user;

-- Service Registry
CREATE USER registry_user WITH PASSWORD 'registry_pass';
CREATE DATABASE registry_db OWNER registry_user;
GRANT ALL PRIVILEGES ON DATABASE registry_db TO registry_user;

-- Application Engine
CREATE USER app_user WITH PASSWORD 'app_pass';
CREATE DATABASE application_db OWNER app_user;
GRANT ALL PRIVILEGES ON DATABASE application_db TO app_user;

-- Notification Service
CREATE USER notif_user WITH PASSWORD 'notif_pass';
CREATE DATABASE notification_db OWNER notif_user;
GRANT ALL PRIVILEGES ON DATABASE notification_db TO notif_user;

-- Document Service
CREATE USER doc_user WITH PASSWORD 'doc_pass';
CREATE DATABASE document_db OWNER doc_user;
GRANT ALL PRIVILEGES ON DATABASE document_db TO doc_user;

\echo '==> Databases and users created successfully.'
