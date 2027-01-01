#!/usr/bin/env bash
# Back up a running Compose stack (Frappe site + files and Django campus_auth DB)
# into a new owner-only (0700) directory without printing secrets.
set -euo pipefail
umask 077

project=$(cd "$(dirname "$0")/../.." && pwd)
cd "$project"

is_windows_bash() {
    case "$(uname -s 2>/dev/null || printf 'unknown')" in
        MINGW*|MSYS*|CYGWIN*) return 0 ;;
        *) return 1 ;;
    esac
}

to_posix_path() {
    local p="$1"
    if is_windows_bash && command -v cygpath >/dev/null 2>&1; then
        case "$p" in
            [A-Za-z]:/*|[A-Za-z]:\\*) cygpath -u "$p"; return 0 ;;
        esac
    fi
    printf '%s' "$p"
}

env_file=$(to_posix_path "${CAMPUS_ENV_FILE:-.env}")
project_name=${COMPOSE_PROJECT_NAME:-campus-m0}
backup_root=$(to_posix_path "${CAMPUS_BACKUP_DIR:-$project/private/backups}")
mkdir -p "$backup_root"
chmod 0700 "$backup_root"
dest=$(mktemp -d "$backup_root/compose-backup-XXXXXXXX")
backup_complete=0
cleanup_incomplete() {
    if [[ $backup_complete != 1 ]]; then
        rm -rf "$dest"
    fi
}
trap cleanup_incomplete EXIT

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
compose_exec() {
    if is_windows_bash; then
        MSYS_NO_PATHCONV=1 "${cmd[@]}" "$@"
    else
        "${cmd[@]}" "$@"
    fi
}
compose_exec exec -T web bash -ec "
    trap 'rm -rf \"$site_backup_dir\"' EXIT
    mkdir -p '$site_backup_dir' && chmod 0700 '$site_backup_dir'
    cd frappe-bench
    bench --site campus.localhost backup --with-files --backup-path '$site_backup_dir' >/dev/null
    tar -C '$site_backup_dir' -cf - .
" >"$dest/frappe-backup.tar"
tar -C "$dest" -xf "$dest/frappe-backup.tar"
rm -f "$dest/frappe-backup.tar"

compose_exec exec -T db sh -ec '
    MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb-dump -u root --single-transaction --no-tablespaces campus_auth
' >"$dest/campus_auth.sql"

if ! compose_exec exec -T django sh -ec 'tar -C /var/lib/campus-frappe -cf - .' >"$dest/frappe-integration.tar"; then
    rm -f "$dest/frappe-integration.tar"
    if [[ ${CAMPUS_STAGING_BACKUP:-0} == 1 ]]; then
        echo "Failed to archive frappe-integration volume from django container." >&2
        exit 1
    fi
    echo "WARNING: frappe-integration volume was not archived (django container unavailable)." >&2
fi

test -s "$dest/campus_auth.sql"
gzip -t "$dest"/*.sql.gz
tar tf "$dest"/*private-files.tar >/dev/null
backup_complete=1
echo "Protected Compose backup: $dest"
echo "Note: keep the deployment .env file backed up separately in secure storage."
