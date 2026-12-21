#!/usr/bin/env bash
set -euo pipefail
: "${PGHOST:?}" "${PGDATABASE:?}" "${PGPASSWORD:?}" "${APP_PASSWORD:?}"
export PGUSER=postgres PGCONNECT_TIMEOUT=20
for migration in /migrations/00[1-3]_*.sql; do
  psql -X -v ON_ERROR_STOP=1 -f "$migration"
done
psql -X -v ON_ERROR_STOP=1 <<'SQL'
\getenv app_password APP_PASSWORD
BEGIN;
SELECT format('CREATE ROLE angkasa_app LOGIN PASSWORD %L', :'app_password')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='angkasa_app') \gexec
SELECT format('ALTER ROLE angkasa_app LOGIN PASSWORD %L NOCREATEDB NOCREATEROLE', :'app_password') \gexec
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
REVOKE ALL ON SCHEMA angkasa FROM angkasa_app;
REVOKE ALL ON ALL TABLES IN SCHEMA angkasa FROM angkasa_app;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA angkasa FROM angkasa_app;
GRANT CONNECT ON DATABASE angkasa_dev TO angkasa_app;
GRANT USAGE ON SCHEMA angkasa TO angkasa_app;
GRANT SELECT ON angkasa.lookup_type,angkasa.lookup_value,angkasa.application,angkasa.application_lookup,angkasa.application_document,angkasa.ocr_intake TO angkasa_app;
GRANT INSERT ON angkasa.application,angkasa.application_lookup,angkasa.application_audit,angkasa.ocr_intake TO angkasa_app;
GRANT UPDATE(registration_number,cooperative_name,workflow,payload,updated_by,updated_at,version) ON angkasa.application TO angkasa_app;
GRANT UPDATE(application_id,reviewed_by,reviewed_at) ON angkasa.ocr_intake TO angkasa_app;
GRANT DELETE ON angkasa.application_lookup TO angkasa_app;
GRANT USAGE ON SEQUENCE angkasa.application_audit_id_seq TO angkasa_app;
COMMIT;
SQL
psql -X -v ON_ERROR_STOP=1 -c 'SELECT count(*) AS lookup_count FROM angkasa.lookup_value;'
