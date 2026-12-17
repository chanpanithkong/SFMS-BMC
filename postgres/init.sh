#!/bin/sh
# Runs once on an empty database. The owner runs migrations; the two roles below cannot change the schema.
set -eu
psql -v ON_ERROR_STOP=1 -v app="$APP_DB_PASSWORD" -v retention="$RETENTION_DB_PASSWORD" -U "$POSTGRES_USER" -d "$POSTGRES_DB" <<'SQL'
CREATE ROLE shf_app LOGIN PASSWORD :'app';
CREATE ROLE shf_retention LOGIN PASSWORD :'retention';
SQL
