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
export LD_LIBRARY_PATH=$base/db/usr/lib/x86_64-linux-gnu
export PATH=$base/db/usr/bin:$base/bench/env/bin:$PATH
export PYTHONPATH="$project/frappe_extension"
# Match the selected runtime to the live server before reading any records.
datadir=$(mariadb --defaults-file="$runtime/native.cnf" -N -e 'SELECT @@datadir')
[[ $(realpath "$datadir") == "$(realpath "$runtime/data")" ]]
cd "$runtime/bench/sites"
python -m frappe.utils.bench_helper frappe --site campus.localhost backup --with-files --backup-path "$dest" >"$dest/bench.log"
mysqldump --defaults-file="$runtime/native.cnf" --column-statistics=0 --no-tablespaces --single-transaction campus_auth >"$dest/campus_auth.sql"
test -s "$dest/campus_auth.sql"
gzip -t "$dest"/*.sql.gz
tar tf "$dest"/*private-files.tar >/dev/null
echo "Protected backup: $dest"
