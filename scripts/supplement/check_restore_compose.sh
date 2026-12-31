#!/usr/bin/env bash
# Restore drill for a Compose backup inside an isolated --network none MariaDB container.
set -euo pipefail
umask 077

expect_files=0
if [[ ${1:-} == "--expect-files" ]]; then
    expect_files=1
    shift
fi
backup=$(realpath "${1:?Supply a protected Compose backup directory}")
test -s "$backup/campus_auth.sql"
gzip -t "$backup"/*.sql.gz
tar tf "$backup"/*private-files.tar >/dev/null

engine=${CONTAINER_ENGINE:-docker}
command -v "$engine" >/dev/null 2>&1 || { echo "Container engine '$engine' not found." >&2; exit 1; }
mariadb_image="docker.io/library/mariadb:11.8@sha256:2b25eed044d8a905fc485627cd479a424b44561ae5f5a39b63cc3e89edbb20d8"

work=$(mktemp -d)
cid=""
cleanup() {
    if [[ -n $cid ]]; then
        "$engine" stop -t 2 "$cid" >/dev/null 2>&1 || true
    fi
    rm -rf "$work"
}
trap cleanup EXIT
cid=$("$engine" run -d --rm --network none -e MARIADB_ALLOW_EMPTY_ROOT_PASSWORD=1 "$mariadb_image" --character-set-server=utf8mb4 --collation-server=utf8mb4_unicode_ci --innodb-snapshot-isolation=OFF)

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

for archive in "$backup"/*-files.tar; do
    test -f "$archive" || continue
    python3 -c '
import sys, tarfile
with tarfile.open(sys.argv[1]) as bundle:
    bundle.extractall(sys.argv[2], filter="data")
' "$archive" "$work"
done

"$engine" exec "$cid" mariadb -u root -N -e "SELECT uuid FROM restored_auth.accounts_user;" >"$work/auth.tsv"
"$engine" exec "$cid" mariadb -u root -N -e "SELECT name, custom_campus_requester_uuid, custom_campus_revision, status FROM restored_site.\`tabHD Ticket\` WHERE COALESCE(custom_campus_requester_uuid,'')!='';" >"$work/tickets.tsv"
"$engine" exec "$cid" mariadb -u root -N -e "SELECT ticket, sequence, from_status, to_status FROM restored_site.\`tabCampus Ticket Event\` ORDER BY ticket, sequence;" >"$work/events.tsv"
"$engine" exec "$cid" mariadb -u root -N -e "SELECT attached_to_name, file_url, file_size FROM restored_site.\`tabFile\` WHERE attached_to_doctype='HD Ticket' AND is_private=1;" >"$work/files.tsv"
for table in "tabCampus Incident" "tabCampus Incident Audit" "tabCampus Review Decision" "tabCampus Batch" "tabCampus Batch Item" "tabCampus Publication"; do
    "$engine" exec "$cid" mariadb -u root -N -e "SELECT COUNT(*) FROM restored_site.\`$table\`;" >>"$work/table_counts.tsv"
done

python3 - "$work" "$backup" "$expect_files" <<'PY'
import json
from pathlib import Path
import sys
from urllib.parse import unquote
from uuid import UUID

work, backup, expect_files = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3] == "1"
auth_raw = (work / "auth.tsv").read_text()
tickets_raw = (work / "tickets.tsv").read_text()
events_raw = (work / "events.tsv").read_text()
files_raw = (work / "files.tsv").read_text()
table_counts = [int(line.strip()) for line in (work / "table_counts.tsv").read_text().splitlines() if line.strip()]
assert len(table_counts) == 6, table_counts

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
    ticket, seq, from_status, to_status = line.split("\t")
    events.setdefault(ticket, []).append((int(seq), None if from_status in ("", "NULL") else from_status, to_status))
for name, (_, revision, status) in tickets.items():
    history = events.get(name, [])
    assert history and len(history) == revision and history[-1][0] == revision and history[-1][2] == status, (name, revision, status, history)
    prev_status = None
    for expected_seq, (seq, from_status, to_status) in enumerate(history, 1):
        assert seq == expected_seq and from_status == prev_status, (name, expected_seq, (seq, from_status, to_status))
        prev_status = to_status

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
if expect_files:
    assert checked_files > 0, "Expected at least one backed-up private ticket image."

print(f"Isolated Compose restore verified {len(identities)} identities, {len(tickets)} owned histories, {checked_files} private file links, and 6 Campus tables ({table_counts}).")
PY
