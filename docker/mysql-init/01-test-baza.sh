#!/bin/bash
# Pravi test bazu ribolov_test i daje prava korisniku iz .env (MYSQL_USER).
# MySQL kontejner izvršava ovu skriptu samo pri prvom pokretanju (prazan volumen).
set -euo pipefail

mysql -uroot -p"${MYSQL_ROOT_PASSWORD}" <<EOSQL
CREATE DATABASE IF NOT EXISTS ribolov_test;
GRANT ALL PRIVILEGES ON ribolov_test.* TO '${MYSQL_USER}'@'%';
FLUSH PRIVILEGES;
EOSQL
