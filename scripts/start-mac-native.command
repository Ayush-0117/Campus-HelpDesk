#!/usr/bin/env bash
# Campus Helpdesk native runtime check/launcher for macOS (.command).
# Inspects installed runtimes, lists every missing/incompatible requirement,
# and directs the user to scripts/start-mac-docker.command.
# Bash 3.2+ compatible.
set -euo pipefail

export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

pause_on_finder() {
    if [[ -t 0 && "$0" == *.command && -z "${CI:-}" && "${TERM_PROGRAM:-}" == "Apple_Terminal" ]]; then
        printf '\n'
        read -r -p "Press Return to close this window..." _ || true
    fi
}

case "${1:-}" in
    -h|--help)
        cat <<'EOF'
Usage: bash scripts/start-mac-native.command

Checks whether this Mac has the required runtimes to start Campus Helpdesk
natively (without Docker). Native non-container setup requires Fedora 45
Linux x86_64 binaries; if anything is missing or incompatible, every missing
runtime is listed and you are directed to scripts/start-mac-docker.command.
EOF
        exit 0
        ;;
esac

MISSING=()
add_missing() { MISSING+=("$1"); }

os_name=$(uname -s 2>/dev/null || printf 'unknown')
arch=$(uname -m 2>/dev/null || printf 'unknown')

if [[ "$os_name" != "Linux" || "$arch" != "x86_64" ]]; then
    add_missing "Operating system/architecture: native installer requires Linux x86_64 (Fedora 45) — detected ${os_name} ${arch}"
fi

command -v python3.14 >/dev/null 2>&1 || add_missing "Python 3.14 (python3.14)"
command -v node >/dev/null 2>&1 || add_missing "Node.js (node; version 22 recommended)"
command -v npm >/dev/null 2>&1 || add_missing "npm (comes with Node.js 22)"
command -v curl >/dev/null 2>&1 || add_missing "curl"
command -v flock >/dev/null 2>&1 || add_missing "flock (Linux util-linux)"
command -v git >/dev/null 2>&1 || add_missing "git"
command -v gcc >/dev/null 2>&1 || add_missing "gcc compiler"
command -v make >/dev/null 2>&1 || add_missing "make"
command -v ar >/dev/null 2>&1 || add_missing "ar (GNU binutils)"
command -v tar >/dev/null 2>&1 || add_missing "tar"
command -v xz >/dev/null 2>&1 || add_missing "xz"
command -v rpm >/dev/null 2>&1 || add_missing "rpm (Fedora package tool)"
command -v rpm2cpio >/dev/null 2>&1 || add_missing "rpm2cpio (Fedora package tool)"
command -v cpio >/dev/null 2>&1 || add_missing "cpio"
command -v sha256sum >/dev/null 2>&1 || add_missing "sha256sum (GNU coreutils)"

if [[ ! -f /usr/lib64/libmariadb.so.3 && ! -f /usr/lib/x86_64-linux-gnu/libmariadb.so.3 ]]; then
    add_missing "Linux MariaDB shared library (libmariadb.so.3)"
fi

ROOT=$(cd "$(dirname "$0")/.." && pwd)
[[ -x "$ROOT/.venv/m0/db/usr/sbin/mariadbd" ]] || add_missing "MariaDB 11.8.9 native Linux x86_64 runtime (.venv/m0/db)"
[[ -x "$ROOT/.venv/m0/redis-7.4.2/src/redis-server" ]] || add_missing "Redis 7.4.2 native Linux runtime (.venv/m0/redis-7.4.2)"
[[ -x "$ROOT/.venv/m0/bench/env/bin/python" ]] || add_missing "Frappe 16.68.0 / Helpdesk 16.4.0 native Bench environment (.venv/m0/bench)"

C_E_RESET="" C_E_RED="" C_E_YELLOW=""
if [[ -t 2 && -z "${NO_COLOR:-}" && "${TERM:-}" != "dumb" ]]; then
    C_E_RESET=$'\033[0m'; C_E_RED=$'\033[1;31m'; C_E_YELLOW=$'\033[1;33m'
fi

if ((${#MISSING[@]} > 0)); then
    printf '\n%s[ERROR] You do not have the required runtime software to start the application natively on this device.%s\n' "$C_E_RED" "$C_E_RESET" >&2
    printf '\n%sMissing or incompatible runtimes:%s\n' "$C_E_YELLOW" "$C_E_RESET" >&2
    for item in "${MISSING[@]}"; do
        printf '  %s-%s %s\n' "$C_E_RED" "$C_E_RESET" "$item" >&2
    done
    if [[ -t 0 ]]; then
        printf '\n%sChoose an option:%s\n' "$C_E_YELLOW" "$C_E_RESET" >&2
        printf '  1) See how to install the required runtimes (requires Fedora 45 Linux x86_64 or a Linux VM)\n' >&2
        printf '  2) Run the Docker launcher instead (scripts/start-mac-docker.command)\n' >&2
        printf '  3) Exit\n' >&2
        read -r -p "Enter choice [1/2/3]: " choice || choice="3"
        case "$choice" in
            1)
                printf '\nNative non-container setup fetches Fedora 45 Linux x86_64 RPMs and Debian x86_64 MariaDB binaries.\n' >&2
                printf 'It cannot run directly on macOS. To run natively, use a Fedora 45 Linux x86_64 host or VM:\n' >&2
                printf '  sudo dnf install -y python3 python3.14 nodejs nodejs-npm curl util-linux-core mariadb-connector-c git gcc make binutils tar xz rpm cpio coreutils\n' >&2
                printf 'Or run Docker Desktop right here on macOS:\n' >&2
                printf '  bash scripts/start-mac-docker.command\n' >&2
                pause_on_finder
                exit 1
                ;;
            2)
                printf 'Switching to Docker launcher (scripts/start-mac-docker.command)...\n' >&2
                exec bash "$ROOT/scripts/start-mac-docker.command"
                ;;
            *)
                exit 1
                ;;
        esac
    fi
    printf '\n%sOptions:%s\n' "$C_E_YELLOW" "$C_E_RESET" >&2
    printf '  1) Native setup requires Fedora 45 Linux x86_64 (not supported directly on macOS).\n' >&2
    printf '  2) Try starting the Docker version instead: bash scripts/start-mac-docker.command\n' >&2
    pause_on_finder
    exit 1
fi

printf 'All native runtimes appear present. Handing off to scripts/start-linux-native.sh...\n'
exec bash "$ROOT/scripts/start-linux-native.sh" "$@"
