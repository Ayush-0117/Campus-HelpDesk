#!/usr/bin/env bash
# Campus Helpdesk Docker launcher for Linux.
# Auto-skips bootstrap/rebuild on repeat runs. Prompts for sudo only if Docker socket denies access.
# Never prints .env values or API tokens. Displays fictional local demo passwords from demo-accounts.json.
set -euo pipefail

ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"

ENV_FILE="$ROOT/.env"
ROSTER_CSV="$ROOT/scripts/fixtures/demo-campus-roster.csv"
CREDENTIALS_DEST="$ROOT/private/demo-accounts.json"

ACTION="start"
FORCE_SETUP=0
FORCE_REBUILD=0
SKIP_SETUP=0
NO_BUILD=0
NO_ROSTER=0
NO_SEED=0

DOCKER=(docker)
DOCKER_DIAG=(docker)
COMPOSE=()
USE_SUDO=0
SUDO_KEEPALIVE_PID=""
CALLER_BIND_IP="${CAMPUS_BIND_IP-}"
CALLER_PORT="${CAMPUS_PORT-}"

cleanup_sudo_keepalive() {
    if [[ -n "${SUDO_KEEPALIVE_PID:-}" ]]; then
        kill "$SUDO_KEEPALIVE_PID" 2>/dev/null || true
        wait "$SUDO_KEEPALIVE_PID" 2>/dev/null || true
        SUDO_KEEPALIVE_PID=""
    fi
}
trap cleanup_sudo_keepalive EXIT

C_RESET="" C_BOLD="" C_DIM="" C_RED="" C_GREEN="" C_YELLOW="" C_CYAN=""
C_E_RESET="" C_E_DIM="" C_E_RED="" C_E_YELLOW=""
if [[ -z "${NO_COLOR:-}" && "${TERM:-}" != "dumb" ]]; then
    if [[ -t 1 ]]; then
        C_RESET=$'\033[0m'; C_BOLD=$'\033[1m'; C_DIM=$'\033[2m'
        C_RED=$'\033[1;31m'; C_GREEN=$'\033[1;32m'; C_YELLOW=$'\033[1;33m'; C_CYAN=$'\033[1;36m'
    fi
    if [[ -t 2 ]]; then
        C_E_RESET=$'\033[0m'; C_E_DIM=$'\033[2m'
        C_E_RED=$'\033[1;31m'; C_E_YELLOW=$'\033[1;33m'
    fi
fi

log()  { printf '%s==>%s %s\n' "$C_CYAN" "$C_RESET" "$*"; }
ok()   { printf '%s[OK]%s %s\n' "$C_GREEN" "$C_RESET" "$*"; }
warn() { printf '%sWarning:%s %s\n' "$C_E_YELLOW" "$C_E_RESET" "$*" >&2; }
fail() {
    printf '\n%s[ERROR]%s %s\n' "$C_E_RED" "$C_E_RESET" "$1" >&2
    shift || true
    while (($# > 0)); do
        printf '  %s%s%s\n' "$C_E_DIM" "$1" "$C_E_RESET" >&2
        shift
    done
    exit 1
}

usage() {
    cat <<'EOF'
Usage: bash scripts/start-linux-docker.sh [options]

Start Campus Helpdesk on Linux using Docker Compose.
(For the non-container Fedora 45 stack, use: bash scripts/start-linux-native.sh)

First run builds pinned Frappe/Helpdesk assets (several minutes).
Repeat runs skip bootstrap and rebuilds automatically and start quickly.

Options:
  --setup       Force re-running the idempotent Frappe/Helpdesk bootstrap.
  --rebuild     Force rebuilding all container images and re-running setup.
  --skip-setup  Never run the setup bootstrap.
  --no-build    Never rebuild container images.
  --no-roster   Skip loading the fictional demo roster when empty.
  --no-seed     Skip loading the repeatable fictional reviewer scenario.
  --status      Show Docker Compose container status.
  --stop        Stop containers (keeps databases and private files).
  -h, --help    Show this help message.
EOF
}

while (($# > 0)); do
    case "$1" in
        --setup) FORCE_SETUP=1 ;;
        --rebuild) FORCE_REBUILD=1; FORCE_SETUP=1 ;;
        --skip-setup) SKIP_SETUP=1 ;;
        --no-build) NO_BUILD=1 ;;
        --no-roster) NO_ROSTER=1 ;;
        --no-seed) NO_SEED=1 ;;
        --stop)
            [[ "$ACTION" == "status" ]] && fail "Cannot use --stop and --status together."
            ACTION="stop"
            ;;
        --status)
            [[ "$ACTION" == "stop" ]] && fail "Cannot use --stop and --status together."
            ACTION="status"
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            fail "Unknown option: $1" \
                 "Run 'bash scripts/start-linux-docker.sh --help' to see supported options." \
                 "For native Fedora startup, use: bash scripts/start-linux-native.sh"
            ;;
    esac
    shift
done

[[ "$FORCE_SETUP" == 0 || "$SKIP_SETUP" == 0 ]] || fail "Cannot use --setup/--rebuild and --skip-setup together."
[[ "$FORCE_REBUILD" == 0 || "$NO_BUILD" == 0 ]] || fail "Cannot use --rebuild and --no-build together."

detect_python() {
    local candidate
    for candidate in python3 python; do
        if command -v "$candidate" >/dev/null 2>&1; then
            if "$candidate" -c 'import sys; sys.exit(0 if sys.version_info[0] == 3 else 1)' >/dev/null 2>&1; then
                PYTHON_BIN="$candidate"
                return 0
            fi
        fi
    done
    return 1
}

read_env_setting() {
    local wanted="$1" line key val
    [[ -f "$ENV_FILE" ]] || return 1
    while IFS= read -r line || [[ -n "$line" ]]; do
        line="${line%$'\r'}"
        line="${line#"${line%%[![:space:]]*}"}"
        line="${line%"${line##*[![:space:]]}"}"
        case "$line" in
            ""|\#*) continue ;;
            *=*) ;;
            *) continue ;;
        esac
        key="${line%%=*}"
        key="${key%"${key##*[![:space:]]}"}"
        [[ "$key" == "$wanted" ]] || continue
        val="${line#*=}"
        val="${val#"${val%%[![:space:]]*}"}"
        val="${val%"${val##*[![:space:]]}"}"
        case "$val" in
            \"*\") val="${val#\"}"; val="${val%\"}" ;;
            \'*\') val="${val#\'}"; val="${val%\'}" ;;
        esac
        printf '%s' "$val"
        return 0
    done < "$ENV_FILE"
    return 1
}

resolve_url() {
    local env_bind="" env_port="" host
    env_bind=$(read_env_setting CAMPUS_BIND_IP || true)
    env_port=$(read_env_setting CAMPUS_PORT || true)
    BIND_IP="${CAMPUS_BIND_IP:-${env_bind:-127.0.0.1}}"
    APP_PORT="${CAMPUS_PORT:-${env_port:-8080}}"
    case "$APP_PORT" in
        ''|*[!0-9]*)
            fail "Invalid CAMPUS_PORT value: '$APP_PORT'" \
                 "Set CAMPUS_PORT to a valid port number (for example 8080 or 18080) in .env."
            ;;
    esac
    if ((APP_PORT < 1 || APP_PORT > 65535)); then
        fail "CAMPUS_PORT ($APP_PORT) is out of range (1-65535)."
    fi
    case "$BIND_IP" in
        \[*\]) host="$BIND_IP" ;;
        *:*) host="[$BIND_IP]" ;;
        *) host="$BIND_IP" ;;
    esac
    APP_URL="http://${host}:${APP_PORT}"
}

check_port_free() {
    local host="$1" port="$2" err
    [[ -n "${PYTHON_BIN:-}" ]] || return 0
    if ! err=$("$PYTHON_BIN" - "$host" "$port" <<'PY' 2>&1
import socket, sys
host = sys.argv[1].strip("[]")
port = int(sys.argv[2])
family = socket.AF_INET6 if ":" in host else socket.AF_INET
sock = socket.socket(family, socket.SOCK_STREAM)
try:
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((host, port))
except OSError as exc:
    print(exc.strerror or str(exc))
    sys.exit(1)
finally:
    sock.close()
PY
    ); then
        fail "Port $port on $host is already in use or unavailable: ${err:-busy}." \
             "Stop the other process using port $port, or set CAMPUS_PORT=18080 in .env."
    fi
}

compose_cmd() {
    if [[ "$USE_SUDO" == 1 ]] && [[ -n "$CALLER_BIND_IP" || -n "$CALLER_PORT" ]]; then
        local args=()
        [[ -n "$CALLER_BIND_IP" ]] && args+=("CAMPUS_BIND_IP=$CALLER_BIND_IP")
        [[ -n "$CALLER_PORT" ]] && args+=("CAMPUS_PORT=$CALLER_PORT")
        sudo env "${args[@]}" "${COMPOSE[@]:1}" "$@"
    else
        "${COMPOSE[@]}" "$@"
    fi
}

compose_diag() {
    # Never block on a sudo password prompt inside error-reporting helpers.
    if [[ "$USE_SUDO" == 1 ]]; then
        sudo -n "${COMPOSE[@]:1}" "$@"
    else
        "${COMPOSE[@]}" "$@"
    fi
}

start_sudo_keepalive() {
    # Refresh sudo timestamp during long first-time image builds/bootstrap; exits immediately on trap.
    (
        spid=""
        trap '[[ -n "$spid" ]] && kill "$spid" 2>/dev/null || true; exit 0' TERM INT
        while kill -0 "$$" 2>/dev/null; do
            sleep 60 &
            spid=$!
            wait "$spid" 2>/dev/null || true
            spid=""
            sudo -n -v >/dev/null 2>&1 || exit 0
        done
    ) </dev/null >/dev/null 2>&1 &
    SUDO_KEEPALIVE_PID=$!
}

request_sudo_for_docker() {
    local err
    if [[ "$(id -u)" == "0" ]] || ! command -v sudo >/dev/null 2>&1; then
        return 1
    fi
    if sudo -n true >/dev/null 2>&1; then
        log "Docker socket requires elevated access; using active sudo session."
    elif [[ -t 0 ]]; then
        log "Docker socket requires elevated permissions. Enter your sudo password to run Docker Compose:"
        if ! sudo -v; then
            fail "Could not obtain sudo permission to access Docker." \
                 "Retry with your sudo password, or add your user to the 'docker' group."
        fi
    else
        fail "Cannot access the Docker daemon (permission denied), and no interactive terminal is available for sudo." \
             "Run this script directly in a terminal, use 'sudo bash scripts/start-linux-docker.sh', or add your user to the 'docker' group."
    fi
    if ! err=$(sudo docker version 2>&1 >/dev/null); then
        case "$err" in
            *[Cc]annot\ connect*|*[Nn]ot\ running*|*pipe*|*[Dd]aemon*)
                fail "Docker daemon is not running even with sudo." \
                     "Start it with 'sudo systemctl start docker', then retry." \
                     "Raw error: $(printf '%s' "$err" | head -n 3 | tr '\n' ' ')"
                ;;
            *)
                fail "Docker failed even with sudo." \
                     "Raw error: $(printf '%s' "$err" | head -n 3 | tr '\n' ' ')"
                ;;
        esac
    fi
    USE_SUDO=1
    DOCKER=(sudo docker)
    DOCKER_DIAG=(sudo -n docker)
    start_sudo_keepalive
    return 0
}

detect_docker() {
    local err
    if ! command -v docker >/dev/null 2>&1; then
        fail "Docker CLI was not found." \
             "Install Docker Engine with Compose v2, or try native mode: bash scripts/start-linux-native.sh"
    fi
    if ! err=$(docker version 2>&1 >/dev/null); then
        case "$err" in
            *[Pp]ermission\ denied*)
                if ! request_sudo_for_docker; then
                    fail "Cannot access the Docker daemon (permission denied)." \
                         "Add your user to the 'docker' group (or run with sudo) and retry." \
                         "Raw error: $(printf '%s' "$err" | head -n 3 | tr '\n' ' ')"
                fi
                ;;
            *[Cc]annot\ connect*|*[Nn]ot\ running*|*pipe*|*[Dd]aemon*)
                fail "Docker daemon is not running or cannot be reached." \
                     "Start Docker with 'sudo systemctl start docker', then retry." \
                     "Raw error: $(printf '%s' "$err" | head -n 3 | tr '\n' ' ')"
                ;;
            *)
                fail "Docker is not ready." \
                     "Raw error: $(printf '%s' "$err" | head -n 3 | tr '\n' ' ')"
                ;;
        esac
    fi
    if "${DOCKER[@]}" compose version >/dev/null 2>&1; then
        COMPOSE=("${DOCKER[@]}" compose)
    elif command -v docker-compose >/dev/null 2>&1 && {
        if [[ "$USE_SUDO" == 1 ]]; then
            sudo docker-compose version >/dev/null 2>&1
        else
            docker-compose version >/dev/null 2>&1
        fi
    }; then
        if [[ "$USE_SUDO" == 1 ]]; then
            COMPOSE=(sudo docker-compose)
        else
            COMPOSE=(docker-compose)
        fi
    else
        fail "Docker Compose v2 was not found." \
             "Install the docker-compose-plugin package, then retry."
    fi
}

show_service_logs() {
    local svc="$1" lines="${2:-40}"
    printf '\n%s--- Last %s lines from service "%s" ---%s\n' "$C_E_DIM" "$lines" "$svc" "$C_E_RESET" >&2
    compose_diag --profile application logs --no-color --tail="$lines" "$svc" >&2 || true
}

explain_docker_error_text() {
    local text="$1" rc="${2:-1}"
    if ((rc == 137 || rc == 143)); then
        warn "Process terminated (exit $rc) - often out-of-memory during first-time Frappe/Helpdesk asset build."
        warn "Configure Docker with 4 GB RAM and 4 GB swap (the tested Windows/WSL2 allocation) and retry. See docs/SETUP.md for details."
    fi
    if ((rc == 124)); then
        case "$text" in
            *Fetching\ pinned*)
                warn "Timed out downloading pinned Frappe/Helpdesk/Telephony sources from github.com (exit 124)."
                warn "Your network/ISP may be throttling GitHub right now. Try another network/VPN, or on Fedora 45 run: bash scripts/start-linux-native.sh"
                ;;
            *)
                warn "A step hit its timeout limit (exit 124). Check internet speed/proxy and retry."
                ;;
        esac
    fi
    case "$text" in
        *address\ already\ in\ use*|*port\ is\ already\ allocated*|*Bind\ for\ *failed*)
            warn "Host port $APP_PORT is occupied. Stop that process or set CAMPUS_PORT=18080 in .env."
            ;;
        *Cannot\ assign\ requested\ address*)
            warn "CAMPUS_BIND_IP ($BIND_IP) is not assigned to this machine. Set CAMPUS_BIND_IP=127.0.0.1 in .env."
            ;;
        *no\ space\ left\ on\ device*)
            warn "Disk is full. Free space (check 'docker system df') and retry."
            ;;
        *not\ readable/writable*)
            warn "Shared Frappe handoff volume permissions do not match container UID/GID. Check CAMPUS_UID/CAMPUS_GID in .env."
            ;;
        *Review\ the\ existing\ *\ revision*|*credentials\ differ*|*credentials\ changed*)
            warn "Existing Frappe volume does not match the pinned revision or credentials. Inspect the volume before continuing."
            ;;
        *Could\ not\ resolve*|*Temporary\ failure*|*TLS\ handshake*|*Connection\ timed\ out*|*pull\ access\ denied*|*network\ is\ unreachable*|*failed\ to\ fetch*)
            warn "Network or registry error while downloading images/sources. Check internet access, DNS, or proxy settings."
            ;;
    esac
}

diagnose_docker() {
    local svc cid state health exit_code found_problem=0
    set +e
    printf '\n%s--- Docker Compose container status ---%s\n' "$C_E_DIM" "$C_E_RESET" >&2
    compose_diag --profile application ps -a >&2 || true
    for svc in db redis web worker scheduler django frontend; do
        cid=$(compose_diag --profile application ps -aq "$svc" 2>/dev/null | head -n 1)
        [[ -n "$cid" ]] || continue
        state=$("${DOCKER_DIAG[@]}" inspect --format '{{.State.Status}}' "$cid" 2>/dev/null || printf 'unknown')
        health=$("${DOCKER_DIAG[@]}" inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' "$cid" 2>/dev/null || printf 'none')
        exit_code=$("${DOCKER_DIAG[@]}" inspect --format '{{.State.ExitCode}}' "$cid" 2>/dev/null || printf '?')
        if [[ "$state" != "running" || "$health" == "unhealthy" || "$health" == "starting" ]]; then
            found_problem=1
            printf '\n%s[DIAGNOSIS]%s Service "%s" is %s (health: %s, exit code: %s).\n' "$C_E_YELLOW" "$C_E_RESET" "$svc" "$state" "$health" "$exit_code" >&2
            show_service_logs "$svc" 40
        fi
    done
    if [[ "$found_problem" == 0 ]]; then
        for svc in django frontend web; do
            cid=$(compose_diag --profile application ps -aq "$svc" 2>/dev/null | head -n 1)
            [[ -n "$cid" ]] && show_service_logs "$svc" 25
        done
    fi
    set -e
}

run_docker_step() {
    local label="$1"
    shift
    local log_file rc=0
    log_file=$(mktemp)
    set +e
    "$@" 2>&1 | tee "$log_file"
    rc=${PIPESTATUS[0]}
    set -e
    if ((rc != 0)); then
        printf '\n%s[ERROR]%s Step failed: %s (exit %s)\n' "$C_E_RED" "$C_E_RESET" "$label" "$rc" >&2
        explain_docker_error_text "$(tail -n 80 "$log_file" 2>/dev/null || true)" "$rc"
        rm -f "$log_file"
        diagnose_docker
        fail "Startup stopped because '$label' failed." \
             "Inspect logs with: ${COMPOSE[*]} --profile application logs --tail=100"
    fi
    rm -f "$log_file"
}

check_http_status() {
    local url="$1"
    if command -v curl >/dev/null 2>&1; then
        curl --noproxy '*' -sS -o /dev/null -w '%{http_code}' --max-time 5 "$url" 2>/dev/null || printf '000'
    elif [[ -n "${PYTHON_BIN:-}" ]]; then
        "$PYTHON_BIN" - "$url" <<'PY' 2>/dev/null || printf '000'
import sys
from urllib.error import HTTPError
from urllib.request import ProxyHandler, build_opener
opener = build_opener(ProxyHandler({}))
try:
    with opener.open(sys.argv[1], timeout=5) as resp:
        print(resp.status)
except HTTPError as err:
    print(err.code)
except Exception:
    print("000")
PY
    else
        printf '000'
    fi
}

wait_for_login() {
    local target="${APP_URL}/accounts/login/" elapsed=0 max_wait=120 code="000"
    log "Waiting for $target ..."
    while ((elapsed < max_wait)); do
        code=$(check_http_status "$target")
        case "$code" in
            200|301|302) return 0 ;;
        esac
        sleep 2
        elapsed=$((elapsed + 2))
    done
    diagnose_docker
    fail "Timed out after ${max_wait}s waiting for $target (last HTTP status: $code)." \
         "Check that frontend/django containers are healthy and no firewall blocks port $APP_PORT."
}

image_exists() {
    "${DOCKER[@]}" image inspect "$1" >/dev/null 2>&1
}

handoff_ready() {
    local env_proj="" proj
    env_proj=$(read_env_setting COMPOSE_PROJECT_NAME || true)
    proj="${COMPOSE_PROJECT_NAME:-${env_proj:-campus-m0}}"
    "${DOCKER[@]}" volume inspect "${proj}_frappe-integration" >/dev/null 2>&1 || return 1
    image_exists "campus-helpdesk-bench:local" || return 1
    "${DOCKER[@]}" run --rm --entrypoint test \
        -v "${proj}_frappe-integration:/v:ro" \
        campus-helpdesk-bench:local -r /v/m0.env >/dev/null 2>&1
}

app_images_exist() {
    local img imgs
    imgs=$(compose_cmd --profile application config --images 2>/dev/null || true)
    [[ -n "$imgs" ]] || return 1
    while IFS= read -r img; do
        [[ -n "$img" ]] || continue
        image_exists "$img" || return 1
    done <<< "$imgs"
    return 0
}

detect_docker

if [[ "$ACTION" == "stop" ]]; then
    log "Stopping Campus Helpdesk containers (databases and private files preserved)..."
    compose_cmd --profile application stop || fail "Failed to stop containers."
    exit 0
fi
if [[ "$ACTION" == "status" ]]; then
    compose_cmd --profile application ps -a || fail "Failed to query container status."
    exit 0
fi

[[ -f "$ROOT/compose.yaml" ]] || fail "compose.yaml was not found in $ROOT."
detect_python || PYTHON_BIN=""

if [[ ! -f "$ENV_FILE" ]]; then
    [[ -n "$PYTHON_BIN" ]] || \
        fail "Python 3 is required once to generate .env via scripts/init_env.py." \
             "Install Python 3 or copy .env.example to .env and fill in random secrets."
    log "Generating private .env configuration..."
    "$PYTHON_BIN" "$ROOT/scripts/init_env.py" || fail "Failed to generate .env."
else
    log "Preserving existing .env configuration."
fi

resolve_url

if ! cfg_err=$(compose_cmd --profile bootstrap --profile application config -q 2>&1); then
    fail "compose.yaml or .env validation failed." \
         "Check .env against .env.example (keep existing database passwords if volumes already exist)." \
         "Details: $(printf '%s' "$cfg_err" | head -n 6 | tr '\n' ' ')"
fi

fe_id=$(compose_cmd --profile application ps -q frontend 2>/dev/null | head -n 1 || true)
fe_state=""
if [[ -n "$fe_id" ]]; then
    fe_state=$("${DOCKER[@]}" inspect --format '{{.State.Status}}' "$fe_id" 2>/dev/null || true)
fi
if [[ "$fe_state" != "running" ]]; then
    check_port_free "$BIND_IP" "$APP_PORT"
fi

need_setup=0
need_bench_build=0
need_app_build=0
if [[ "$SKIP_SETUP" == 0 ]]; then
    if [[ "$FORCE_SETUP" == 1 ]] || ! handoff_ready; then
        need_setup=1
    else
        ok "Existing Frappe/Helpdesk bootstrap found (skipping setup; pass --setup to re-run)."
    fi
fi
if [[ "$NO_BUILD" == 0 ]]; then
    if [[ "$need_setup" == 1 ]] && { [[ "$FORCE_REBUILD" == 1 ]] || ! image_exists "campus-helpdesk-bench:local"; }; then
        need_bench_build=1
    fi
    if [[ "$FORCE_REBUILD" == 1 ]] || ! app_images_exist; then
        need_app_build=1
    else
        ok "Existing application images found (skipping rebuild; pass --rebuild to rebuild)."
    fi
fi

if [[ "$need_bench_build" == 1 ]]; then
    log "Building Frappe/Helpdesk base image (first run only; takes several minutes)..."
    run_docker_step "build setup image" compose_cmd --profile bootstrap build setup
fi
if [[ "$need_setup" == 1 ]]; then
    log "Running Frappe/Helpdesk site bootstrap (first run clones pinned sources and builds UI assets)..."
    run_docker_step "bootstrap Frappe/Helpdesk site" compose_cmd --profile bootstrap run --rm -T setup
fi

log "Starting Campus Helpdesk services..."
if [[ "$need_app_build" == 1 ]]; then
    run_docker_step "start application containers" compose_cmd --profile application up -d --build
elif [[ "$NO_BUILD" == 1 ]]; then
    run_docker_step "start application containers" compose_cmd --profile application up -d --no-build
else
    run_docker_step "start application containers" compose_cmd --profile application up -d
fi

wait_for_login

mkdir -p "$ROOT/private"
chmod 700 "$ROOT/private" 2>/dev/null || true
if ! compose_cmd --profile application cp django:/var/lib/campus/demo-accounts.json ./private/demo-accounts.json; then
    show_service_logs "django" 40
    fail "Could not copy demo credentials from the django container."
fi
if [[ "$USE_SUDO" == 1 && -f "$CREDENTIALS_DEST" ]]; then
    sudo chown "$(id -u):$(id -g)" "$CREDENTIALS_DEST" 2>/dev/null || true
fi
chmod 600 "$CREDENTIALS_DEST" 2>/dev/null || true

if [[ "$NO_ROSTER" == 0 ]]; then
    if compose_cmd --profile application exec -T django \
        python backend/manage.py shell -c \
        "import sys; from accounts.models import CampusEnrollment; sys.exit(0 if CampusEnrollment.objects.exists() else 1)" \
        >/dev/null 2>&1; then
        log "Existing campus roster preserved."
    else
        log "Loading fictional demo campus roster..."
        if ! compose_cmd --profile application exec -T django \
            python backend/manage.py import_campus_roster /dev/stdin < "$ROSTER_CSV"; then
            show_service_logs "django" 30
            fail "Failed to import scripts/fixtures/demo-campus-roster.csv."
        fi
    fi
fi

if [[ "$NO_SEED" == 0 ]]; then
    log "Loading repeatable fictional reviewer scenario..."
    if ! compose_cmd --profile application exec -T \
        -e CAMPUS_TEST_ORIGIN=http://127.0.0.1:8081 \
        -e CAMPUS_DEMO_CREDENTIAL_FILE=/var/lib/campus/demo-accounts.json \
        django python scripts/supplement/seed_demo.py; then
        show_service_logs "django" 30
        show_service_logs "web" 30
        fail "Failed to load the fictional reviewer scenario via scripts/supplement/seed_demo.py."
    fi
fi

printf '\n%sCampus Helpdesk is ready at %s%s\n' "$C_GREEN" "$APP_URL" "$C_RESET"
printf '%sFictional demo credentials (private file):%s %s\n' "$C_DIM" "$C_RESET" "$CREDENTIALS_DEST"
printf '%sAccounts (fictional local demo only):%s\n' "$C_BOLD" "$C_RESET"
if [[ -n "${PYTHON_BIN:-}" && -f "$CREDENTIALS_DEST" ]]; then
    "$PYTHON_BIN" - "$CREDENTIALS_DEST" "$C_CYAN" "$C_GREEN" "$C_DIM" "$C_RESET" <<'PY'
import json, pathlib, sys
creds = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
c_email, c_pw, c_dim, c_reset = sys.argv[2:6]
for key, label in [
    ("student01", "Student"),
    ("student02", "Student - isolation check"),
    ("staff01",   "Staff - shared requester UI"),
    ("support01", "Support"),
    ("admin01",   "Admin at /admin/"),
]:
    pw = creds.get(key, "<missing>")
    print(f"  - {c_email}{key}@example.com{c_reset}  |  password: {c_pw}{pw}{c_reset}  {c_dim}({label}){c_reset}")
PY
else
    cat <<'EOF'
  - student01@example.com (Student)
  - student02@example.com (Student - isolation check)
  - staff01@example.com   (Staff - shared requester UI)
  - support01@example.com (Support)
  - admin01@example.com   (Admin at /admin/)
  (Open private/demo-accounts.json to view passwords.)
EOF
fi
printf '%sStop:%s bash scripts/start-linux-docker.sh --stop\n' "$C_YELLOW" "$C_RESET"
