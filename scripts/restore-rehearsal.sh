#!/usr/bin/env bash
# Proves that a backup of the running Compose stack can be restored.
# It restores into a separate database and drops that database afterwards.
set -euo pipefail

scratch=alumniconnect_restore_check

in_mysql() {
  # $MYSQL_ROOT_PASSWORD is set inside the container, so it is never printed here.
  docker compose exec -T mysql sh -c 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" exec "$@"' sh "$@"
}

live=$(docker compose exec -T mysql printenv MYSQL_DATABASE | tr -d '\r')
tables=$(in_mysql mysql -uroot -N -e "SELECT table_name FROM information_schema.tables
  WHERE table_schema='$live' AND table_type='BASE TABLE' ORDER BY table_name")
[ -n "$tables" ]

checksums() {
  for table in $tables; do
    in_mysql mysql -uroot -N "$1" -e "CHECKSUM TABLE \`$table\`" < /dev/null | sed "s/^$1\.//"
  done
}
programs() {
  in_mysql mysql -uroot -N -e "
    SELECT 'trigger', trigger_name FROM information_schema.triggers WHERE trigger_schema='$1'
    UNION ALL SELECT routine_type, routine_name FROM information_schema.routines WHERE routine_schema='$1'
    UNION ALL SELECT 'view', table_name FROM information_schema.views WHERE table_schema='$1'
    ORDER BY 1, 2" < /dev/null
}

docker compose stop outbox-worker backend
trap 'in_mysql mysql -uroot -e "DROP DATABASE IF EXISTS $scratch" < /dev/null; docker compose start backend outbox-worker' EXIT

backup=$(mktemp)
in_mysql mysqldump -uroot --single-transaction --routines --triggers "$live" < /dev/null > "$backup"
in_mysql mysql -uroot -e "CREATE DATABASE $scratch CHARACTER SET utf8mb4" < /dev/null
in_mysql mysql -uroot "$scratch" < "$backup"

diff <(checksums "$live") <(checksums "$scratch")
diff <(programs "$live") <(programs "$scratch")
echo "Restored $(wc -w <<< "$tables") tables, $(programs "$scratch" | wc -l) views, routines and triggers: identical to $live"
rm "$backup"
