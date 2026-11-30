#!/bin/sh
# Crea la base de tests (solo corre la primera vez que se inicializa el volumen).
set -eu
TEST_DB="${POSTGRES_TEST_DB:-fluxus_test}"
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<SQL
SELECT 'CREATE DATABASE "$TEST_DB" OWNER "$POSTGRES_USER"'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = '$TEST_DB')\gexec
SQL
