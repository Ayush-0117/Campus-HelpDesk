#!/usr/bin/env bash
# Called from the running local Frappe bench/sites directory.
set -euo pipefail
umask 077
project=$(cd "$(dirname "$0")/../.." && pwd)
runtime=$(cd ../.. && pwd)
export DB_HOST=127.0.0.1 DB_PORT=13306
export FRAPPE_API_KEY= FRAPPE_API_SECRET=
export FRAPPE_BASE_URL=http://127.0.0.1:8082 FRAPPE_SITE_NAME=campus.localhost
export FRAPPE_CREDENTIAL_FILE="$PWD/campus.localhost/private/m0.env"
export FRAPPE_TIME_ZONE
FRAPPE_TIME_ZONE=$(python - <<'PY'
import frappe
frappe.init(site="campus.localhost")
frappe.connect()
try:
    print(frappe.db.get_single_value("System Settings", "time_zone") or "UTC")
finally:
    frappe.destroy()
PY
)
cd "$project"
django=$project/.venv/bin/python
"$django" backend/manage.py migrate --noinput
"$django" backend/manage.py seed_demo_accounts "$runtime/demo-accounts.json" --simple-passwords
pids=()
cleanup() {
    for pid in "${pids[@]}"; do kill "$pid" 2>/dev/null || true; done
    for pid in "${pids[@]}"; do wait "$pid" 2>/dev/null || true; done
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
"$django" backend/manage.py runserver 127.0.0.1:8081 --noreload --insecure >"$runtime/django.log" 2>&1 &
pids+=($!)
node frontend/node_modules/vite/bin/vite.js --config frontend/vite.config.js frontend >"$runtime/vite.log" 2>&1 &
pids+=($!)
for attempt in {1..35}; do
    kill -0 "${pids[@]}" || { echo "App startup failed. Inspect logs in $runtime." >&2; exit 1; }
    if curl --noproxy '*' -fsS http://127.0.0.1:8080/accounts/login/ >/dev/null 2>&1; then
        echo 'Campus Helpdesk is ready at http://127.0.0.1:8080'
        echo "Fictional account passwords: $runtime/demo-accounts.json"
        if (($#)); then
            export CAMPUS_DEMO_CREDENTIAL_FILE="$runtime/demo-accounts.json"
            "$@"
        else
            wait -n "${pids[@]}"
        fi
        exit
    fi
    sleep 1
done
echo "App startup timed out. Inspect logs in $runtime." >&2
exit 1
