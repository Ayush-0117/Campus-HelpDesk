#!/usr/bin/env bash
# Acceptance drill using a new private DB process with networking disabled.
set -euo pipefail
umask 077
project=$(cd "$(dirname "$0")/../.." && pwd)
backup=$(realpath "${1:?Supply a protected native backup directory}")
base=$project/.venv/m0
export PATH=$base/db/usr/bin:$PATH
export LD_LIBRARY_PATH=$base/db/usr/lib/x86_64-linux-gnu
work=$(mktemp -d "$base/restore-drill-XXXXXXXX")
sock=$work/db.sock
pid=""
cleanup_restore() {
    if [[ -n $pid ]]; then
        kill "$pid" 2>/dev/null || true
        wait "$pid" || true
    fi
    if [[ ${KEEP_RESTORE_WORK:-0} != 1 ]]; then
        rm -rf "$work"
    fi
}
trap cleanup_restore EXIT
test -s "$backup/campus_auth.sql"
mariadb-install-db --no-defaults --basedir="$base/db/usr" --datadir="$work/data" --auth-root-authentication-method=socket >"$work/init.log" 2>&1
"$base/db/usr/sbin/mariadbd" --no-defaults --basedir="$base/db/usr" --datadir="$work/data" --skip-networking \
    --socket="$sock" --pid-file="$work/db.pid" --innodb-buffer-pool-size=64M >"$work/server.log" 2>&1 &
pid=$!
client=(mariadb --no-defaults --protocol=SOCKET --socket="$sock" -N)
for i in {1..30}; do
    if "${client[@]}" -e 'SELECT 1' >/dev/null 2>&1; then break; fi
    kill -0 "$pid"
    sleep 1
done
"${client[@]}" -e 'CREATE DATABASE restored_auth; CREATE DATABASE restored_site'
"${client[@]}" restored_auth <"$backup/campus_auth.sql"
gzip -dc "$backup"/*.sql.gz | "${client[@]}" restored_site
"$base/bench/env/bin/python" - "$sock" "$work" "$backup" <<'PY'
import getpass, json, sys, tarfile
from pathlib import Path
from urllib.parse import unquote
from uuid import UUID
import pymysql

sock, work, backup = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
site = work / "files"
for archive in backup.glob("*-files.tar"):
    with tarfile.open(archive) as bundle:
        bundle.extractall(site, filter="data")
assert json.loads(next(backup.glob("*site_config_backup.json")).read_text()).get("db_name")
with pymysql.connect(unix_socket=sock, user=getpass.getuser()) as db, db.cursor() as cur:
    cur.execute("SELECT uuid FROM restored_auth.accounts_user")
    identities = {str(UUID(row[0])) for row in cur}
    cur.execute("SELECT name, custom_campus_requester_uuid,custom_campus_revision,status FROM restored_site.`tabHD Ticket` WHERE COALESCE(custom_campus_requester_uuid,'')!=''")
    tickets = {str(name): (owner, revision, status) for name, owner, revision, status in cur}
    assert tickets and all(owner in identities for owner, _, _ in tickets.values())
    cur.execute("SELECT ticket,sequence,from_status,to_status FROM restored_site.`tabCampus Ticket Event` ORDER BY ticket,sequence")
    events = {}
    for ticket, seq, from_status, status in cur:
        events.setdefault(str(ticket), []).append((seq, from_status or None, status))
    for name, (_, revision, status) in tickets.items():
        history = events.get(name, [])
        assert history and len(history) == revision and history[-1][0] == revision and history[-1][2] == status
        prev = None
        for expected_seq, (seq, from_status, to_status) in enumerate(history, 1):
            assert seq == expected_seq and from_status == prev
            prev = to_status
    cur.execute("SELECT attached_to_name,file_url,file_size FROM restored_site.`tabFile` WHERE attached_to_doctype='HD Ticket' AND is_private=1")
    count = 0
    for ticket,url,size in cur:
        if str(ticket) in tickets and "/campus-" in url:
            asset = site/"campus.localhost"/unquote(url).lstrip("/")
            assert asset.resolve().is_relative_to(site.resolve()) and asset.stat().st_size == size
            count += 1
    assert count, "This evidence drill requires at least one backed-up private ticket image."
print(f"Isolated restore verified {len(identities)} identities, {len(tickets)} owned histories and {count} private file links.")
PY
