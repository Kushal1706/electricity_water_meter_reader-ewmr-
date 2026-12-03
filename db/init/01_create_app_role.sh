#!/bin/sh
set -eu

psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  --set=app_password="$POSTGRES_APP_PASSWORD" \
  --set=migrator_password="$POSTGRES_MIGRATOR_PASSWORD" \
  --set=db_name="$POSTGRES_DB" <<'SQL'
CREATE ROLE mahe_migrator LOGIN PASSWORD :'migrator_password';
GRANT CONNECT ON DATABASE :"db_name" TO mahe_migrator;
GRANT USAGE, CREATE ON SCHEMA public TO mahe_migrator;

CREATE ROLE mahe_app LOGIN PASSWORD :'app_password';
GRANT CONNECT ON DATABASE :"db_name" TO mahe_app;
GRANT USAGE ON SCHEMA public TO mahe_app;
ALTER DEFAULT PRIVILEGES FOR ROLE mahe_migrator IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO mahe_app;
ALTER DEFAULT PRIVILEGES FOR ROLE mahe_migrator IN SCHEMA public
  GRANT USAGE, SELECT, UPDATE ON SEQUENCES TO mahe_app;
SQL
