#!/usr/bin/env bash
# Restore drill for a Compose backup inside an isolated --network none MariaDB container.
set -euo pipefail
umask 077

backup=$(realpath "${1:?Supply a protected Compose backup directory}")
test -s "$backup/campus_auth.sql"
gzip -t "$backup"/*.sql.gz
tar tf "$backup"/*private-files.tar >/dev/null

engine=${CONTAINER_ENGINE:-docker}
command -v "$engine" >/dev/null 2>&1 || { echo "Container engine '$engine' not found." >&2; exit 1; }
mariadb_image="docker.io/library/mariadb:11.8@sha256:2b25eed044d8a905fc485627cd479a424b44561ae5f5a39b63cc3e89edbb20d8"

cid=$("$engine" run -d --rm --network none -e MARIADB_ALLOW_EMPTY_ROOT_PASSWORD=1 "$mariadb_image" --character-set-server=utf8mb4 --collation-server=utf8mb4_unicode_ci --innodb-snapshot-isolation=OFF)
work=$(mktemp -d)
cleanup() {
    "$engine" stop -t 2 "$cid" >/dev/null 2>&1 || true
    rm -rf "$work"
}
trap cleanup EXIT

ready=0
for _ in $(seq 1 45); do
    ready_count=$("$engine" logs "$cid" 2>&1 | grep -c "mariadbd: ready for connections" || true)
    if [[ $ready_count -ge 2 ]] && "$engine" exec "$cid" mariadb -u root -e "SELECT 1" >/dev/null 2>&1; then
        ready=1
        break
    fi
    sleep 1
done
if [[ $ready != 1 ]]; then
    echo "Timed out waiting for isolated MariaDB container to finish initialization." >&2
    exit 1
fi

"$engine" exec "$cid" mariadb -u root -e "CREATE DATABASE restored_auth; CREATE DATABASE restored_site;"
"$engine" exec -i "$cid" mariadb -u root restored_auth <"$backup/campus_auth.sql"
gzip -dc "$backup"/*.sql.gz | "$engine" exec -i "$cid" mariadb -u root restored_site

for archive in "$backup"/*.tar; do
    python3 -c '
import sys, tarfile
with tarfile.open(sys.argv[1]) as bundle:
    bundle.extractall(sys.argv[2], filter="data")
' "$archive" "$work"
done

"$engine" exec "$cid" mariadb -u root -N -e "SELECT uuid FROM restored_auth.accounts_user;" >"$work/auth.tsv"
"$engine" exec "$cid" mariadb -u root -N -e "SELECT name, custom_campus_requester_uuid, custom_campus_revision, status FROM restored_site.\`tabHD Ticket\` WHERE COALESCE(custom_campus_requester_uuid,'')!='';" >"$work/tickets.tsv"
"$engine" exec "$cid" mariadb -u root -N -e "SELECT ticket, sequence, to_status FROM restored_site.\`tabCampus Ticket Event\` ORDER BY ticket, sequence;" >"$work/events.tsv"
"$engine" exec "$cid" mariadb -u root -N -e "SELECT attached_to_name, file_url, file_size FROM restored_site.\`tabFile\` WHERE attached_to_doctype='HD Ticket' AND is_private=1;" >"$work/files.tsv"

python3 - "$work" "$backup" <<'PY'
import json
from pathlib import Path
import sys
from urllib.parse import unquote
from uuid import UUID

work, backup = Path(sys.argv[1]), Path(sys.argv[2])
auth_raw = (work / "auth.tsv").read_text()
tickets_raw = (work / "tickets.tsv").read_text()
events_raw = (work / "events.tsv").read_text()
files_raw = (work / "files.tsv").read_text()

cfg = json.loads(next(backup.glob("*site_config_backup.json")).read_text())
assert cfg.get("db_name"), "site_config_backup.json missing db_name"

identities = {str(UUID(line.strip())) for line in auth_raw.splitlines() if line.strip()}
tickets = {}
for line in tickets_raw.splitlines():
    if not line.strip():
        continue
    name, owner, revision, status = line.split("\t")
    tickets[name] = (str(UUID(owner)), int(revision), status)
assert tickets, "No Campus tickets found in restored_site."
missing = [name for name, (owner, _, _) in tickets.items() if owner not in identities]
assert not missing, f"Tickets reference missing auth identities: {missing[:5]}"

events = {}
for line in events_raw.splitlines():
    if not line.strip():
        continue
    ticket, seq, status = line.split("\t")
    events.setdefault(ticket, []).append((int(seq), status))
for name, (_, revision, status) in tickets.items():
    history = events.get(name, [])
    assert len(history) == revision and history[-1] == (revision, status), (name, revision, status, history)

checked_files = 0
for line in files_raw.splitlines():
    if not line.strip():
        continue
    ticket, url, size = line.split("\t")
    if ticket in tickets and "/campus-" in url:
        asset = work / "campus.localhost" / unquote(url).lstrip("/")
        assert asset.resolve().is_relative_to(work.resolve()), f"Escaped path: {asset}"
        assert asset.is_file() and asset.stat().st_size == int(size), f"Missing/mismatched file: {asset}"
        checked_files += 1

print(f"Isolated Compose restore verified {len(identities)} identities, {len(tickets)} owned histories, and {checked_files} private file links.")
PY
