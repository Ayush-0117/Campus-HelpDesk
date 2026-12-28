#!/usr/bin/env bash
set -euo pipefail
project=$(cd "$(dirname "$0")/../.." && pwd)
if (($#)); then
    [[ $1 == -- && $# -ge 2 ]] || { echo 'Usage: run.sh [-- command ...]' >&2; exit 1; }
    shift
fi
export CAMPUS_RUNTIME=${CAMPUS_RUNTIME:-runtime-m1}
export CAMPUS_WORKFLOW=1
exec bash "$project/scripts/m0/run.sh" -- bash "$project/scripts/m1/start_app.sh" "$@"
