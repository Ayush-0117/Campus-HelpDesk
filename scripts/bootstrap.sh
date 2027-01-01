#!/usr/bin/env bash
# Runs inside the Compose setup service.
set -euo pipefail
site=campus.localhost
handoff="${CAMPUS_FRAPPE_HANDOFF:-/var/lib/campus-frappe}"
test -d "$handoff" && test -r "$handoff" && test -w "$handoff" || {
    echo "Shared handoff directory $handoff is not readable/writable by uid $(id -u)." >&2
    exit 1
}
bench --version
python3 --version
node --version
yarn --version
python3 -c 'import sys; sys.exit(sys.version_info[:2] != (3, 14))' || {
    echo 'Select a Bench image with Python 3.14.' >&2
    exit 1
}
node -e 'process.exit(process.versions.node.split(".")[0] === "24" ? 0 : 1)' || {
    echo 'Select a Bench image with Node 24.' >&2
    exit 1
}
# Pin source before installing into a new Bench. Existing checkouts are only inspected.
staging=$(mktemp -d)
trap 'rm -rf "$staging"' EXIT
pinned_source() {
    local app=$1 url=$2 revision=$3
    git init -q "$staging/$app"
    echo "Fetching pinned $app source"
    timeout 300 git -C "$staging/$app" -c http.version=HTTP/1.1 \
        -c http.lowSpeedLimit=1024 -c http.lowSpeedTime=60 fetch --depth=1 "$url" "$revision"
    git -C "$staging/$app" checkout -q -b campus-pinned FETCH_HEAD
}
frappe_rev=1e59ebb8121933131de8bea83d58e8e6c80ac43b
telephony_rev=ce3eed5283b4145c4d9fd9e79f3fc24aff0a5896
helpdesk_rev=251c77ee432d943c5bba371a517c7b3c858e8346
if [[ -d frappe-bench && ! -f "frappe-bench/sites/$site/site_config.json" ]]; then
    if [[ ! -d frappe-bench/apps/frappe/.git || ! -f frappe-bench/sites/assets/assets.json ]]; then
        echo "Removing incomplete frappe-bench from an interrupted previous setup..."
        rm -rf frappe-bench
    fi
fi
if [[ ! -d frappe-bench ]]; then
    pinned_source frappe https://github.com/frappe/frappe "$frappe_rev"
    bench init --rollback --python "$(command -v python3)" --frappe-path "$staging/frappe" --frappe-branch campus-pinned \
        --skip-redis-config-generation frappe-bench </dev/null
fi
cd frappe-bench
test "$(git -C apps/frappe rev-parse HEAD)" = "$frappe_rev" || { echo "Review the existing Framework revision."; exit 1; }
if [[ ! -f sites/$site/site_config.json ]]; then
    bench set-config -g db_host db
fi
redis_url=$(python3 - <<'PY'
import os
from urllib.parse import quote
pw = os.environ.get("REDIS_PASSWORD", "")
print(f"redis://:{quote(pw, safe='')}@redis:6379" if pw else "redis://redis:6379")
PY
)
python3 - "$redis_url" <<'PY'
import json
import pathlib
import subprocess
import sys

desired = sys.argv[1]
cfg_path = pathlib.Path("sites/common_site_config.json")
current = json.loads(cfg_path.read_text()) if cfg_path.is_file() else {}
for key in ("redis_cache", "redis_queue", "redis_socketio"):
    if current.get(key) != desired:
        subprocess.run(["bench", "set-config", "-g", key, desired], check=True)
PY
for app in telephony helpdesk; do
    rev_var=${app}_rev
    if [[ ! -d apps/$app ]]; then
        pinned_source "$app" "https://github.com/frappe/$app" "${!rev_var}"
        bench get-app --branch campus-pinned "$staging/$app"
    fi
    test "$(git -C "apps/$app" rev-parse HEAD)" = "${!rev_var}" || { echo "Review the existing $app revision."; exit 1; }
done
if [[ ! -f sites/assets/assets.json ]]; then
    bench build --app frappe
fi
bench build --app helpdesk
if [[ ! -f sites/$site/site_config.json ]]; then
    bench new-site "$site" --db-host db --mariadb-user-host-login-scope='%' \
        --db-root-password "$MARIADB_ROOT_PASSWORD" --admin-password "$FRAPPE_ADMIN_PASSWORD"
fi
bench use "$site"
bench --site "$site" set-config mute_emails 1
for app in telephony helpdesk; do
    installed=$(bench --site "$site" list-apps)
    if ! grep -Eq "^$app[[:space:]]" <<< "$installed"; then
        bench --site "$site" install-app "$app"
    fi
done
bench --site "$site" migrate
bench --site "$site" list-apps
bench version

cd sites
../env/bin/python /project/scripts/configure_site.py --apply
../env/bin/python /project/scripts/m1/configure_ticket_fields.py
../env/bin/python /project/scripts/m2/setup_workflow.py
../env/bin/python /project/scripts/provision_m0.py
