#!/usr/bin/env bash
# Fedora 45 x86_64 local integration check. Stop only processes started here.
set -euo pipefail
umask 077
project=$(cd "$(dirname "$0")/../.." && pwd)
scripts=$project/scripts
cd "$project/.venv/m0"
base=$PWD
export LD_LIBRARY_PATH=$base/db/usr/lib/x86_64-linux-gnu
export PATH=$base/bench/env/bin:$base/db/usr/bin:$base/redis-7.4.2/src:$PATH
export PYTHONPATH="$project/frappe_extension${PYTHONPATH:+:$PYTHONPATH}"
unset SITES_PATH
test -x "$base/bench/env/bin/python" && test -x "$base/db/usr/sbin/mariadbd" &&
    test -x "$base/redis-7.4.2/src/redis-server" || {
        echo 'M0 tools are missing. Run bash scripts/m0/prepare.sh first.' >&2
        exit 1
    }
runtime=${CAMPUS_RUNTIME:-runtime}
[[ $runtime =~ ^runtime(-[a-z0-9-]+)?$ ]] || { echo 'Invalid local runtime name.' >&2; exit 1; }
if (($#)); then
    [[ $1 == -- && $# -ge 2 ]] || { echo 'Usage: run.sh [-- command ...]' >&2; exit 1; }
    shift
fi
mkdir -p "$runtime"/bench/{sites,logs,config}
cd "$runtime"
export FRAPPE_BENCH_ROOT="$PWD/bench"
exec 9>run.lock
flock -n 9 || { echo 'Another M0 run is using this runtime.' >&2; exit 1; }
python - <<'PY'
import socket

for port in (13306, 16379, 8082):
    try:
        with socket.socket() as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("127.0.0.1", port))
    except OSError as error:
        raise SystemExit(f"M0 needs loopback port {port}: {error.strerror}") from None
PY
if [[ ! -e bench/apps ]]; then ln -s ../../bench/apps bench/apps; fi
if [[ ! -e bench/env ]]; then ln -s ../../bench/env bench/env; fi
if [[ ! -e bench/sites/common_site_config.json ]]; then
    if [[ -e bench/sites/campus.localhost || -e bench/sites/apps.txt ]]; then
        echo 'Existing site layout is missing common configuration. Inspect it privately.' >&2
        exit 1
    fi
    cp "$scripts/m0/common_site_config.json" bench/sites/
    printf 'frappe\ntelephony\nhelpdesk\n' > bench/sites/apps.txt
fi
if [[ ! -d data ]]; then
    mariadb-install-db --no-defaults --basedir="$base/db/usr" --datadir="$PWD/data" \
        --auth-root-authentication-method=socket >initialize.log 2>&1
    python - <<'PY'
from pathlib import Path
import secrets
password = secrets.token_hex(32)
with Path("native.cnf").open("x") as out:
    out.write(f"[client]\nuser=m0setup\npassword={password}\nhost=127.0.0.1\nport=13306\n")
with Path("init.sql").open("x") as out:
    out.write(f"CREATE USER 'm0setup'@'127.0.0.1' IDENTIFIED BY '{password}';\n")
    out.write("GRANT ALL PRIVILEGES ON *.* TO 'm0setup'@'127.0.0.1' WITH GRANT OPTION;\n")
PY
fi
if [[ ! -f native.cnf ]]; then
    echo 'Existing MariaDB directory is missing its setup credentials. Inspect the runtime privately.' >&2
    exit 1
fi
db_client=(mariadb --defaults-file="$PWD/native.cnf" --host=127.0.0.1 --port=13306 --protocol=TCP --user=m0setup -N)
extra=()
if [[ -f init.sql ]]; then extra+=(--init-file="$PWD/init.sql"); fi
pids=()
check_services() {
    for pid in "${pids[@]}"; do
        kill -0 "$pid" 2>/dev/null || {
            echo "A native service exited. Inspect logs in $base/$runtime." >&2
            return 1
        }
    done
}
cleanup() {
    # Drain the worker before stopping its Redis and database connections.
    for ((i=${#pids[@]}-1; i>=0; i--)); do
        kill "${pids[i]}" 2>/dev/null || true
        wait "${pids[i]}" || true
    done
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
"$base/db/usr/sbin/mariadbd" --no-defaults --basedir="$base/db/usr" --datadir="$PWD/data" \
    --bind-address=127.0.0.1 --port=13306 --socket= --pid-file="$PWD/data/db.pid" \
    --innodb-snapshot-isolation=OFF --character-set-server=utf8mb4 --collation-server=utf8mb4_unicode_ci \
    "${extra[@]}" >db.log 2>&1 &
pids+=($!)
redis-server --bind 127.0.0.1 --port 16379 --save '' --dir "$PWD" >redis.log 2>&1 &
pids+=($!)
for i in {1..30}; do
    if "${db_client[@]}" -e 'select version()' 2>client.log; then break; fi
    kill -0 "${pids[@]}"
    sleep 1
done
check_services
redis-cli -p 16379 ping | grep -x PONG
"${db_client[@]}" -e 'select 1' 2>client.log
if [[ -f init.sql ]]; then rm init.sql; fi
if ! python "$scripts/m0/site_setup.py" >site.log 2>&1; then
    echo 'M0 site setup failed. Inspect runtime/site.log privately.' >&2
    exit 1
fi
grep -E '^(M0 app versions|Installed apps|Both cross-database checks denied)' site.log
cd bench/sites
python - < "$scripts/configure_site.py" >../../metadata.log
for i in 1 2; do
    python - --apply < "$scripts/configure_site.py" >"../../fixture-$i.log"
done
python - < "$scripts/provision_m0.py"
if [[ ${CAMPUS_WORKFLOW:-0} == 1 ]]; then
    python "$scripts/m1/configure_ticket_fields.py"
    python "$scripts/m2/setup_workflow.py"
fi
python - <<'PY'
import frappe
frappe.init(site="campus.localhost")
frappe.connect()
try:
    if frappe.db.get_single_value("HD Settings", "default_ticket_status") != "Open":
        raise RuntimeError("Unexpected creation default")
    for name, category in [("Open", "Open"), ("In Progress", "Open"), ("Resolved", "Resolved")]:
        if not frappe.db.exists("HD Ticket Status", {"name": name, "category": category, "enabled": 1}):
            raise RuntimeError(f"Invalid status {name}")
    print("Verified default Open and all three enabled statuses")
finally:
    frappe.destroy()
PY
python -m frappe.utils.bench_helper frappe worker --queue short,default,long >../../worker.log 2>&1 &
pids+=($!)
python -m frappe.utils.bench_helper frappe schedule >../../scheduler.log 2>&1 &
pids+=($!)
python -m gunicorn --bind 127.0.0.1:8082 --workers "${CAMPUS_WEB_WORKERS:-1}" --timeout 60 frappe.app:application >../../web.log 2>&1 &
pids+=($!)
export CAMPUS_FRAPPE_WEB_PID=$!
ready=0
for i in {1..25}; do
    if curl --noproxy '*' -fsS -H 'Host: campus.localhost' http://127.0.0.1:8082/api/method/ping 2>/dev/null | grep -q pong; then ready=1; break; fi
    sleep 1
done
if [[ $ready != 1 ]]; then echo "Frappe ping failed" >&2; exit 1; fi
echo "campus.localhost ping returned pong"
check_services
python - <<'PY'
import time

import frappe
from frappe.utils.scheduler import is_schduler_process_running

frappe.init(site="campus.localhost")
frappe.connect()
try:
    expected = frappe.get_installed_apps()
    job = frappe.enqueue("frappe.get_installed_apps", queue="short", timeout=15)
    for _ in range(30):
        if job.is_finished or job.is_failed:
            break
        time.sleep(1)
    if not job.is_finished or job.return_value() != expected:
        raise SystemExit("Worker did not complete the M0 site read")
    if not is_schduler_process_running():
        raise SystemExit("Scheduler did not acquire its Bench lock")
    print("Worker read the installed apps from the site and the scheduler acquired its lock")
finally:
    frappe.destroy()
PY
smoke_runs=1
if (($# == 0)) || [[ ${CAMPUS_M0_DOUBLE_SMOKE:-0} == 1 ]]; then
    smoke_runs=2
fi
python - "$scripts" "$smoke_runs" <<'PY'
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
from smoke import run
cfg = dict(line.split("=", 1) for line in Path("campus.localhost/private/m0.env").read_text().splitlines())
for attempt in range(int(sys.argv[2])):
    run(cfg["FRAPPE_API_KEY"] + ":" + cfg["FRAPPE_API_SECRET"])
PY
check_services
if (($#)); then
    "$@" &
    pids+=($!)
    wait "$!"
fi
