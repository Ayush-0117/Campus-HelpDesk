#!/usr/bin/env bash
# Back up a running Compose stack (Frappe site + files and Django campus_auth DB)
# into a new owner-only (0700) directory without printing secrets.
set -euo pipefail
umask 077

project=$(cd "$(dirname "$0")/../.." && pwd)
cd "$project"

env_file=${CAMPUS_ENV_FILE:-.env}
project_name=${COMPOSE_PROJECT_NAME:-campus-m0}
backup_root=${CAMPUS_BACKUP_DIR:-$project/private/backups}
mkdir -p "$backup_root"
chmod 0700 "$backup_root"
dest=$(mktemp -d "$backup_root/compose-backup-XXXXXXXX")

if docker compose version >/dev/null 2>&1; then
    compose=(docker compose)
elif [[ -x /usr/local/bin/docker-compose ]]; then
    compose=(/usr/local/bin/docker-compose)
else
    echo "Neither 'docker compose' nor /usr/local/bin/docker-compose is available." >&2
    exit 1
fi

files=(-f compose.yaml)
if [[ ${CAMPUS_STAGING_BACKUP:-0} == 1 ]]; then
    files+=(-f compose.staging.yaml)
fi
cmd=("${compose[@]}" -p "$project_name" --env-file "$env_file" "${files[@]}")

site_backup_dir=/tmp/campus-backup-$$
"${cmd[@]}" exec -T web bash -ec "
    trap 'rm -rf \"$site_backup_dir\"' EXIT
    mkdir -p '$site_backup_dir' && chmod 0700 '$site_backup_dir'
    cd frappe-bench
    bench --site campus.localhost backup --with-files --backup-path '$site_backup_dir' >/dev/null
    tar -C '$site_backup_dir' -cf - .
" >"$dest/frappe-backup.tar"
tar -C "$dest" -xf "$dest/frappe-backup.tar"
rm -f "$dest/frappe-backup.tar"

"${cmd[@]}" exec -T db sh -ec '
    MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb-dump -u root --single-transaction --no-tablespaces campus_auth
' >"$dest/campus_auth.sql"

test -s "$dest/campus_auth.sql"
gzip -t "$dest"/*.sql.gz
tar tf "$dest"/*private-files.tar >/dev/null
echo "Protected Compose backup: $dest"
