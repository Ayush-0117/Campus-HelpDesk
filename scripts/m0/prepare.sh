#!/usr/bin/env bash
# Download the exact sources and local-only tools used by the Fedora 45 M0 check.
set -euo pipefail
umask 077
if [[ "$(uname -s)" != "Linux" || "$(uname -m)" != "x86_64" ]]; then
    echo "scripts/m0/prepare.sh supports Linux x86_64 (Fedora 45 native binaries) only." >&2
    echo "On macOS, Windows, or ARM64 hosts, use Docker Compose: see README.md." >&2
    exit 1
fi
project=$(cd "$(dirname "$0")/../.." && pwd)
scripts=$project/scripts/m0
cd "$project"
if [[ ! -f .env ]]; then python3 scripts/init_env.py; fi
if [[ ! -x .venv/bin/python ]]; then python3.14 -m venv .venv; fi
mkdir -p .venv/m0
cd .venv/m0
fetch() {
    if [[ ! -f "$1" ]]; then
        curl --http1.1 -fsSL --retry 2 "$2" -o "$1.part"
        mv "$1.part" "$1"
    fi
}
debian=https://deb.debian.org/debian/pool/main
for package in mariadb-server mariadb-server-core mariadb-client-core; do
    fetch "$package.deb" "$debian/m/mariadb/${package}_11.8.9+ds-0+deb13u1_amd64.deb"
done
fetch dev.deb "$debian/m/mariadb/libmariadb-dev_11.8.9+ds-0+deb13u1_amd64.deb"
aio=libaio1t64_0.3.113-8+b1_amd64.deb
edit=libedit2_3.1-20250104-1_amd64.deb
fetch "$aio" "$debian/liba/libaio/$aio"
fetch "$edit" "$debian/libe/libedit/$edit"
fetch pydev.rpm https://dl.fedoraproject.org/pub/fedora/linux/updates/45/Everything/x86_64/Packages/p/python3.14-devel-3.14.11-1.fc45.x86_64.rpm
fetch redis.tgz https://download.redis.io/releases/redis-7.4.2.tar.gz
fetch frappe.tgz https://codeload.github.com/frappe/frappe/tar.gz/1e59ebb8121933131de8bea83d58e8e6c80ac43b
fetch helpdesk.tgz https://codeload.github.com/frappe/helpdesk/tar.gz/251c77ee432d943c5bba371a517c7b3c858e8346
fetch telephony.tgz https://codeload.github.com/frappe/telephony/tar.gz/ce3eed5283b4145c4d9fd9e79f3fc24aff0a5896
sha256sum -c "$scripts/SHA256SUMS"
mkdir -p db bench/apps
for package in mariadb-server.deb mariadb-server-core.deb mariadb-client-core.deb dev.deb "$aio" "$edit"; do
    ar p "$package" data.tar.xz | tar xJ -C db
done
rpm -K pydev.rpm
rpm2cpio pydev.rpm | (cd db && cpio -idmu --quiet './usr/include/*')
if [[ ! -x redis-7.4.2/src/redis-server || ! -x redis-7.4.2/src/redis-cli ]]; then
    tar xzf redis.tgz
    make -C redis-7.4.2 -j3 MALLOC=libc OPTIMIZATION=-O1 redis-server redis-cli >redis-build.log 2>&1
fi
for app in frappe telephony helpdesk; do
    if [[ ! -d "$app" ]]; then
        mkdir "$app"
        tar xzf "$app.tgz" --strip-components=1 -C "$app"
    fi
    if [[ ! -e "bench/apps/$app" ]]; then ln -s "../../$app" "bench/apps/$app"; fi
done
export MYSQLCLIENT_CFLAGS="-I$PWD/db/usr/include/mariadb"
export MYSQLCLIENT_LDFLAGS="-l:libmariadb.so.3"
export C_INCLUDE_PATH="$PWD/db/usr/include/python3.14"
export UV_CACHE_DIR=$PWD/cache UV_SYSTEM_CERTS=true UV_HTTP_TIMEOUT=300 UV_DEFAULT_INDEX=https://pypi.org/simple
if [[ ! -d tools ]]; then python3.14 -m venv tools; fi
if [[ ! -d bench/env ]]; then python3.14 -m venv bench/env; fi
tools/bin/python -m pip install --no-cache-dir --index-url https://pypi.org/simple uv==0.14.0
tools/bin/uv pip install --python "$project/.venv/bin/python" -r "$scripts/django.txt"
tools/bin/uv pip install --python bench/env/bin/python -r "$scripts/requirements.txt"
tools/bin/uv pip install --python bench/env/bin/python --no-deps --no-build-isolation -e frappe -e telephony -e helpdesk
tools/bin/uv pip check --python bench/env/bin/python
