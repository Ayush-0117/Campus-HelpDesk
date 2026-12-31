#!/usr/bin/env bash
# Back up the selected, running native demo into a new owner-only directory.
set -euo pipefail
umask 077
project=$(cd "$(dirname "$0")/../.." && pwd)
base=$project/.venv/m0
name=${CAMPUS_RUNTIME:-runtime-m1}
[[ $name =~ ^runtime(-[a-z0-9-]+)?$ ]]
runtime=$base/$name
dest=$(mktemp -d "$base/backup-$name-XXXXXXXX")
backup_done=0
cleanup_backup() {
    if [[ $backup_done != 1 && -d $dest ]]; then
        rm -rf "$dest"
    fi
}
trap cleanup_backup EXIT
export PATH=$base/db/usr/bin:$base/bench/env/bin:$PATH
export PYTHONPATH="$project/frappe_extension"
db_lib="$base/db/usr/lib/x86_64-linux-gnu"
# Match the selected runtime to the live server before reading any records.
datadir=$(LD_LIBRARY_PATH="$db_lib" mariadb --defaults-file="$runtime/native.cnf" -N -e 'SELECT @@datadir')
[[ $(realpath "$datadir") == "$(realpath "$runtime/data")" ]]
cd "$runtime/bench/sites"
LD_LIBRARY_PATH="$db_lib" python -m frappe.utils.bench_helper frappe --site campus.localhost backup --with-files --backup-path "$dest" >"$dest/bench.log"
LD_LIBRARY_PATH="$db_lib" mysqldump --defaults-file="$runtime/native.cnf" --column-statistics=0 --no-tablespaces --single-transaction campus_auth >"$dest/campus_auth.sql"
test -s "$dest/campus_auth.sql"
gzip -t "$dest"/*.sql.gz
tar tf "$dest"/*private-files.tar >/dev/null
backup_done=1
echo "Protected backup: $dest"
