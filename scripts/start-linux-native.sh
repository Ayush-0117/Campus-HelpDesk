#!/usr/bin/env bash
# Campus Helpdesk native launcher for Linux (Fedora 45 x86_64, non-container).
# Checks every required native runtime upfront and lists any missing software.
# For Docker startup on Linux, use: bash scripts/start-linux-docker.sh
# Never prints .env values or API tokens. Displays fictional local demo passwords from demo-accounts.json.
set -euo pipefail

ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"

ENV_FILE="$ROOT/.env"
COMPILED=0
RUNTIME="runtime-m1"
NO_ROSTER=0
NO_SEED=0
MISSING=()
MISSING_PKGS=()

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
add_missing() { MISSING+=("$1"); }
add_pkg() {
    local pkg="$1" existing
    if ((${#MISSING_PKGS[@]} > 0)); then
        for existing in "${MISSING_PKGS[@]}"; do
            [[ "$existing" == "$pkg" ]] && return 0
        done
    fi
    MISSING_PKGS+=("$pkg")
}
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
Usage: bash scripts/start-linux-native.sh [options]

Start Campus Helpdesk natively on Fedora 45 Linux x86_64 (without Docker).
Checks all required native runtimes first; if any are missing, it lists them
and suggests running scripts/start-linux-docker.sh instead.

Options:
  --compiled        Build and serve frontend/dist instead of the Vite dev server.
  --runtime NAME    Use a specific local runtime name (default: runtime-m1).
  --no-roster       Skip loading the fictional demo roster when empty.
  --no-seed         Skip loading the repeatable fictional reviewer scenario.
  -h, --help        Show this help message.
EOF
}

while (($# > 0)); do
    case "$1" in
        --compiled) COMPILED=1 ;;
        --runtime)
            (($# >= 2)) || fail "Missing value for --runtime." "Example: bash scripts/start-linux-native.sh --runtime runtime-demo"
            shift
            RUNTIME="$1"
            ;;
        --runtime=*) RUNTIME="${1#--runtime=}" ;;
        --no-roster) NO_ROSTER=1 ;;
        --no-seed) NO_SEED=1 ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            fail "Unknown option: $1" \
                 "Run 'bash scripts/start-linux-native.sh --help' to see supported options." \
                 "For Docker startup, use: bash scripts/start-linux-docker.sh"
            ;;
    esac
    shift
done

case "$RUNTIME" in
    runtime) ;;
    runtime-[a-z0-9-]*)
        suffix="${RUNTIME#runtime-}"
        [[ -n "$suffix" && "$suffix" != *[!a-z0-9-]* ]] || \
            fail "Invalid --runtime name: $RUNTIME" "Use 'runtime' or 'runtime-<lowercase-letters-digits-hyphens>'."
        ;;
    *)
        fail "Invalid --runtime name: $RUNTIME" "Use 'runtime' or 'runtime-<lowercase-letters-digits-hyphens>'."
        ;;
esac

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

has_libmariadb() {
    if command -v ldconfig >/dev/null 2>&1; then
        if ldconfig -p 2>/dev/null | grep -q 'libmariadb\.so\.3'; then
            return 0
        fi
    fi
    [[ -f /usr/lib64/libmariadb.so.3 || -f /usr/lib/x86_64-linux-gnu/libmariadb.so.3 || -f /usr/lib/libmariadb.so.3 ]]
}

detect_pkg_manager() {
    PKG_MANAGER=""
    PKG_FAMILY="other"
    if [[ -r /etc/os-release ]]; then
        local os_id="" os_like=""
        # shellcheck disable=SC1091
        os_id=$(. /etc/os-release && printf '%s' "${ID:-}")
        os_like=$(. /etc/os-release && printf '%s' "${ID_LIKE:-}")
        case " $os_id $os_like " in
            *" fedora "*|*" rhel "*) PKG_FAMILY="fedora" ;;
            *" debian "*|*" ubuntu "*) PKG_FAMILY="debian" ;;
        esac
    fi
    if [[ "$PKG_FAMILY" == "fedora" ]] && command -v dnf >/dev/null 2>&1; then
        PKG_MANAGER="dnf"
    elif [[ "$PKG_FAMILY" == "debian" ]] && command -v apt-get >/dev/null 2>&1; then
        PKG_MANAGER="apt"
    fi
}

map_pkg() {
    local key="$1"
    case "$PKG_MANAGER:$key" in
        dnf:python3)     printf 'python3' ;;
        dnf:python3.14)  printf 'python3.14' ;;
        dnf:node)        printf 'nodejs' ;;
        dnf:npm)         printf 'nodejs-npm' ;;
        dnf:curl)        printf 'curl' ;;
        dnf:flock)       printf 'util-linux-core' ;;
        dnf:libmariadb)  printf 'mariadb-connector-c' ;;
        dnf:git)         printf 'git' ;;
        dnf:gcc)         printf 'gcc' ;;
        dnf:make)        printf 'make' ;;
        dnf:ar)          printf 'binutils' ;;
        dnf:tar)         printf 'tar' ;;
        dnf:xz)          printf 'xz' ;;
        dnf:rpm)         printf 'rpm' ;;
        dnf:rpm2cpio)    printf 'rpm' ;;
        dnf:cpio)        printf 'cpio' ;;
        dnf:sha256sum)   printf 'coreutils' ;;
        apt:python3)     printf 'python3' ;;
        apt:python3.14)  printf 'python3.14' ;;
        apt:node)        printf 'nodejs' ;;
        apt:npm)         printf 'npm' ;;
        apt:curl)        printf 'curl' ;;
        apt:flock)       printf 'util-linux' ;;
        apt:libmariadb)  printf 'libmariadb3' ;;
        apt:git)         printf 'git' ;;
        apt:gcc)         printf 'gcc' ;;
        apt:make)        printf 'make' ;;
        apt:ar)          printf 'binutils' ;;
        apt:tar)         printf 'tar' ;;
        apt:xz)          printf 'xz-utils' ;;
        apt:rpm)         printf 'rpm' ;;
        apt:rpm2cpio)    printf 'rpm2cpio' ;;
        apt:cpio)        printf 'cpio' ;;
        apt:sha256sum)   printf 'coreutils' ;;
        *)               printf '' ;;
    esac
}

record_missing() {
    local key="$1" label="$2" pkg
    add_missing "$label"
    if [[ -n "${PKG_MANAGER:-}" ]]; then
        pkg=$(map_pkg "$key")
        [[ -n "$pkg" ]] && add_pkg "$pkg"
    fi
}

install_missing_runtimes() {
    local confirm="" cmd_prefix=()
    if [[ "$(id -u)" != "0" ]]; then
        command -v sudo >/dev/null 2>&1 || \
            fail "sudo was not found. Install the packages as root, or run: bash scripts/start-linux-docker.sh"
        cmd_prefix=(sudo)
    fi
    if [[ "$PKG_MANAGER" == "dnf" ]]; then
        log "Planned command: ${cmd_prefix[*]:+${cmd_prefix[*]} }dnf install -y ${MISSING_PKGS[*]}"
        read -r -p "Proceed with installation? [y/N]: " confirm || true
        case "$confirm" in
            y|Y|yes|YES)
                if ((${#cmd_prefix[@]} > 0)); then
                    "${cmd_prefix[@]}" dnf install -y "${MISSING_PKGS[@]}" || \
                        fail "dnf install failed." "Try starting the Docker version instead: bash scripts/start-linux-docker.sh"
                else
                    dnf install -y "${MISSING_PKGS[@]}" || \
                        fail "dnf install failed." "Try starting the Docker version instead: bash scripts/start-linux-docker.sh"
                fi
                ;;
            *)
                log "Installation cancelled."
                exit 1
                ;;
        esac
    elif [[ "$PKG_MANAGER" == "apt" ]]; then
        printf '\n%sNote:%s Native mode is tested on Fedora 45 x86_64 only; python3.14 may not exist in default Debian/Ubuntu repos.\n' "$C_YELLOW" "$C_RESET"
        log "Planned command: ${cmd_prefix[*]:+${cmd_prefix[*]} }apt-get update && ${cmd_prefix[*]:+${cmd_prefix[*]} }apt-get install -y ${MISSING_PKGS[*]}"
        read -r -p "Proceed with installation? [y/N]: " confirm || true
        case "$confirm" in
            y|Y|yes|YES)
                if ((${#cmd_prefix[@]} > 0)); then
                    "${cmd_prefix[@]}" apt-get update && "${cmd_prefix[@]}" apt-get install -y "${MISSING_PKGS[@]}" || \
                        fail "apt-get install failed (python3.14 may require a separate source on this Debian/Ubuntu release)." \
                             "Recommended instead: bash scripts/start-linux-docker.sh"
                else
                    apt-get update && apt-get install -y "${MISSING_PKGS[@]}" || \
                        fail "apt-get install failed (python3.14 may require a separate source on this Debian/Ubuntu release)." \
                             "Recommended instead: bash scripts/start-linux-docker.sh"
                fi
                ;;
            *)
                log "Installation cancelled."
                exit 1
                ;;
        esac
    fi
}

check_native_runtimes() {
    local allow_prompt="${1:-1}" os_name arch m0="$ROOT/.venv/m0" need_prepare=0 tool choice="" can_install=0
    MISSING=()
    MISSING_PKGS=()
    detect_pkg_manager

    os_name=$(uname -s 2>/dev/null || printf 'unknown')
    arch=$(uname -m 2>/dev/null || printf 'unknown')

    if [[ "$os_name" != "Linux" || "$arch" != "x86_64" ]]; then
        add_missing "Supported platform: Linux x86_64 (Fedora 45 native binaries) — detected: ${os_name} ${arch}"
    fi

    PYTHON_BIN=""
    if command -v python3 >/dev/null 2>&1 && python3 -c 'import sys; sys.exit(0 if sys.version_info[0] == 3 else 1)' >/dev/null 2>&1; then
        PYTHON_BIN="python3"
    elif command -v python >/dev/null 2>&1 && python -c 'import sys; sys.exit(0 if sys.version_info[0] == 3 else 1)' >/dev/null 2>&1; then
        PYTHON_BIN="python"
    else
        record_missing python3 "Python 3 (python3)"
    fi

    if [[ ! -x "$m0/bench/env/bin/python" || ! -x "$m0/db/usr/sbin/mariadbd" || ! -x "$m0/redis-7.4.2/src/redis-server" ]]; then
        need_prepare=1
    fi

    if [[ "$need_prepare" == 1 || ! -x "$ROOT/.venv/bin/python" ]]; then
        if ! command -v python3.14 >/dev/null 2>&1; then
            record_missing python3.14 "Python 3.14 (python3.14) — required to create .venv and Frappe bench environment"
        fi
    fi

    command -v node >/dev/null 2>&1 || record_missing node "Node.js (node; version 22 recommended)"
    command -v npm >/dev/null 2>&1 || record_missing npm "npm (comes with Node.js 22)"
    command -v curl >/dev/null 2>&1 || record_missing curl "curl"
    command -v flock >/dev/null 2>&1 || record_missing flock "flock (util-linux)"
    has_libmariadb || record_missing libmariadb "MariaDB client library (libmariadb.so.3)"

    if [[ "$need_prepare" == 1 ]]; then
        for tool in git gcc make ar tar xz rpm rpm2cpio cpio sha256sum; do
            if ! command -v "$tool" >/dev/null 2>&1; then
                record_missing "$tool" "$tool (needed by scripts/m0/prepare.sh for first-time native setup)"
            fi
        done
    fi

    if ((${#MISSING[@]} == 0)); then
        return 0
    fi

    printf '\n%s[ERROR] You do not have the required runtime software to start the application natively.%s\n' "$C_E_RED" "$C_E_RESET" >&2
    printf '\n%sMissing or unavailable runtimes on this device:%s\n' "$C_E_YELLOW" "$C_E_RESET" >&2
    for tool in "${MISSING[@]}"; do
        printf '  %s-%s %s\n' "$C_E_RED" "$C_E_RESET" "$tool" >&2
    done

    if [[ "$os_name" == "Linux" && "$arch" == "x86_64" && -n "$PKG_MANAGER" && ${#MISSING_PKGS[@]} -gt 0 ]]; then
        can_install=1
    fi

    if [[ "$allow_prompt" == 1 && -t 0 ]]; then
        printf '\n%sChoose an option:%s\n' "$C_E_YELLOW" "$C_E_RESET" >&2
        if [[ "$can_install" == 1 ]]; then
            if [[ "$PKG_MANAGER" == "dnf" ]]; then
                printf '  1) Install the required runtimes with dnf (Fedora)\n' >&2
            else
                printf '  1) Install the required runtimes with apt-get (Debian/Ubuntu; native mode is tested on Fedora 45 only)\n' >&2
            fi
        else
            printf '  1) Show manual setup notes (automatic install is only mapped for Fedora/Debian x86_64)\n' >&2
        fi
        printf '  2) Run the Docker launcher instead (bash scripts/start-linux-docker.sh)\n' >&2
        printf '  3) Exit\n' >&2
        read -r -p "Enter choice [1/2/3]: " choice || choice="3"
        case "$choice" in
            1)
                if [[ "$can_install" == 1 ]]; then
                    install_missing_runtimes
                    hash -r
                    check_native_runtimes 0
                    return 0
                else
                    printf '\nNative setup uses Fedora 45 x86_64 binaries (Python 3.14, Node 22, libmariadb.so.3, rpm/rpm2cpio).\n' >&2
                    printf 'On non-Fedora or non-x86_64 Linux, install those manually or use Docker:\n' >&2
                    printf '  bash scripts/start-linux-docker.sh\n\n' >&2
                    exit 1
                fi
                ;;
            2)
                log "Switching to Docker launcher (scripts/start-linux-docker.sh)..."
                exec bash "$ROOT/scripts/start-linux-docker.sh"
                ;;
            *)
                exit 1
                ;;
        esac
    fi

    printf '\n%sOptions:%s\n' "$C_E_YELLOW" "$C_E_RESET" >&2
    if [[ "$can_install" == 1 ]]; then
        if [[ "$PKG_MANAGER" == "dnf" ]]; then
            printf '  1) Install with Fedora dnf: sudo dnf install -y %s\n' "${MISSING_PKGS[*]}" >&2
        else
            printf '  1) Install with Debian/Ubuntu apt-get (tested on Fedora 45 only): sudo apt-get update && sudo apt-get install -y %s\n' "${MISSING_PKGS[*]}" >&2
        fi
    else
        printf '  1) Native mode targets Fedora 45 x86_64; install the missing tools listed above manually.\n' >&2
    fi
    printf '  2) Try starting the Docker version instead: bash scripts/start-linux-docker.sh\n\n' >&2
    exit 1
}

check_port_free() {
    local host="$1" port="$2" label="$3" err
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
        fail "Port $port ($label) on $host is already in use or unavailable: ${err:-busy}." \
             "Stop the other process using port $port, then retry." \
             "Or try Docker with a custom CAMPUS_PORT in .env: bash scripts/start-linux-docker.sh"
    fi
}

show_log_tail() {
    local file="$1" lines="${2:-35}"
    [[ -s "$file" ]] || return 1
    printf '\n%s--- Last %s lines of %s ---%s\n' "$C_E_DIM" "$lines" "$file" "$C_E_RESET" >&2
    tail -n "$lines" "$file" >&2 || true
    return 0
}

diagnose_native() {
    local rdir="$ROOT/.venv/m0/$RUNTIME" f shown=0
    set +e
    [[ -d "$rdir" ]] || return 0
    # Never display secrets (native.cnf, init.sql, m0.env, demo-accounts.json).
    for f in site.log db.log redis.log web.log django.log vite.log worker.log scheduler.log initialize.log client.log; do
        if [[ -s "$rdir/$f" ]] && grep -qiE '(error|traceback|failed|exception|fatal|denied|refused|in use|cannot|killed)' "$rdir/$f" 2>/dev/null; then
            show_log_tail "$rdir/$f" 35
            shown=1
        fi
    done
    if [[ "$shown" == 0 ]]; then
        for f in django.log vite.log web.log site.log db.log redis.log; do
            show_log_tail "$rdir/$f" 25 && true
        done
    fi
    set -e
}

check_native_runtimes

env_bind=""
env_bind=$(read_env_setting CAMPUS_BIND_IP || true)
BIND_IP="${CAMPUS_BIND_IP:-${env_bind:-127.0.0.1}}"

check_port_free "$BIND_IP" 8080 "frontend"
[[ "$COMPILED" == 1 ]] || check_port_free 127.0.0.1 8081 "Django"
check_port_free 127.0.0.1 8082 "Frappe"
check_port_free 127.0.0.1 13306 "MariaDB"
check_port_free 127.0.0.1 16379 "Redis"

m0="$ROOT/.venv/m0"
if [[ ! -x "$m0/bench/env/bin/python" || ! -x "$m0/db/usr/sbin/mariadbd" || ! -x "$m0/redis-7.4.2/src/redis-server" ]]; then
    log "Preparing native M0 runtimes (Fedora 45 x86_64; first run downloads and builds MariaDB/Redis/Frappe)..."
    bash "$ROOT/scripts/m0/prepare.sh" || \
        fail "Native dependency setup (scripts/m0/prepare.sh) failed." \
             "Check internet access, required Fedora packages, and disk space." \
             "Or try starting the Docker version instead: bash scripts/start-linux-docker.sh"
fi

if [[ ! -x "$ROOT/.venv/bin/python" ]]; then
    log "Creating Django virtual environment with python3.14..."
    python3.14 -m venv "$ROOT/.venv" || \
        fail "Failed to create .venv using python3.14." \
             "Try starting the Docker version instead: bash scripts/start-linux-docker.sh"
fi
if ! "$ROOT/.venv/bin/python" -c 'import django' >/dev/null 2>&1; then
    log "Installing Django dependencies..."
    "$ROOT/.venv/bin/python" -m pip install -r "$ROOT/backend/requirements.txt" || \
        fail "Failed to install backend/requirements.txt into .venv." \
             "Check internet access or try: bash scripts/start-linux-docker.sh"
fi
if [[ ! -d "$ROOT/frontend/node_modules" ]]; then
    log "Installing frontend dependencies..."
    npm ci --prefix frontend || \
        fail "npm ci --prefix frontend failed." \
             "Check internet access or try: bash scripts/start-linux-docker.sh"
fi
if [[ "$COMPILED" == 1 && ! -f "$ROOT/frontend/dist/.vite/manifest.json" ]]; then
    log "Building compiled frontend assets..."
    npm run build --prefix frontend || fail "npm run build --prefix frontend failed."
fi

post_script='set -euo pipefail
py="$PWD/.venv/bin/python"'
if [[ "$NO_ROSTER" == 0 ]]; then
    post_script+='
if "$py" backend/manage.py shell -c "import sys; from accounts.models import CampusEnrollment; sys.exit(0 if CampusEnrollment.objects.exists() else 1)" >/dev/null 2>&1; then
    echo "Existing campus roster preserved."
else
    echo "Loading fictional demo campus roster..."
    "$py" backend/manage.py import_campus_roster scripts/fixtures/demo-campus-roster.csv
fi'
fi
if [[ "$NO_SEED" == 0 ]]; then
    post_script+='
echo "Loading repeatable fictional reviewer scenario..."
"$py" scripts/supplement/seed_demo.py'
fi
post_script+='
c_reset="" c_bold="" c_dim="" c_green="" c_yellow="" c_cyan=""
if [ -t 1 ] && [ -z "${NO_COLOR:-}" ] && [ "${TERM:-}" != "dumb" ]; then
    c_reset=$(printf "\033[0m"); c_bold=$(printf "\033[1m"); c_dim=$(printf "\033[2m")
    c_green=$(printf "\033[1;32m"); c_yellow=$(printf "\033[1;33m"); c_cyan=$(printf "\033[1;36m")
fi
printf "\n%sCampus Helpdesk is ready at %s%s\n" "$c_green" "$CAMPUS_TEST_ORIGIN" "$c_reset"
printf "%sFictional demo credentials (private file):%s %s\n" "$c_dim" "$c_reset" "$CAMPUS_DEMO_CREDENTIAL_FILE"
printf "%sAccounts (fictional local demo only):%s\n" "$c_bold" "$c_reset"
"$py" - "$CAMPUS_DEMO_CREDENTIAL_FILE" "$c_cyan" "$c_green" "$c_dim" "$c_reset" <<'"'"'PY'"'"'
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
printf "%sStop:%s press Ctrl+C in this terminal.\n" "$c_yellow" "$c_reset"
exec "$py" -c "import signal, sys; signal.signal(signal.SIGINT, lambda *_: sys.exit(0)); signal.signal(signal.SIGTERM, lambda *_: sys.exit(0)); signal.pause()"'

rc=0
set +e
CAMPUS_RUNTIME="$RUNTIME" CAMPUS_COMPILED="$COMPILED" CAMPUS_BIND_IP="$BIND_IP" \
    bash "$ROOT/scripts/m1/run.sh" -- bash -ec "$post_script"
rc=$?
set -e
if ((rc != 0 && rc != 130 && rc != 143)); then
    printf '\n%s[ERROR]%s Native startup exited with code %s.\n' "$C_E_RED" "$C_E_RESET" "$rc" >&2
    diagnose_native
    fail "Campus Helpdesk failed to start natively (runtime: $RUNTIME)." \
         "Inspect logs under .venv/m0/$RUNTIME/ (never share native.cnf, m0.env, or demo-accounts.json)." \
         "You can also try the Docker version: bash scripts/start-linux-docker.sh"
fi
exit "$rc"
