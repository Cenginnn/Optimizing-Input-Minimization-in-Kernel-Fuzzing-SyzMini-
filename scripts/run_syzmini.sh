#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${ROOT}/configs/v515.env"
if [[ -f "$ENV_FILE" ]]; then
  set -a
  source "$ENV_FILE"
  set +a
else
  echo "ERROR: Environment file not found: $ENV_FILE"
  exit 1
fi
: "${SYZKALLER_DIR:=${ROOT}/syzmini}"
: "${INFLUENCE_FILE:=${ROOT}/influencev5.15.txt}"

"${ROOT}/scripts/check_env.sh"
python3 "${ROOT}/scripts/generate_config.py"

MANAGER="${SYZKALLER_DIR}/bin/syz-manager"
CONFIG="${ROOT}/configs/generated/v515.cfg"
RUN_ID="${RUN_ID:-$(date +%Y%m%d-%H%M%S)}"
RUN_DURATION="${RUN_DURATION:-24h}"

# Validate experiment ID.
if [[ ! "$RUN_ID" =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]]; then
    echo "ERROR: Invalid RUN_ID: $RUN_ID"
    exit 1
fi

RESULT_DIR="${ROOT}/experiments/results/${RUN_ID}"

# Refuse to overwrite existing experiments.
if [[ -e "$RESULT_DIR" ]]; then
    echo "ERROR: Experiment directory already exists:"
    echo "$RESULT_DIR"
    exit 1
fi

mkdir -p "$RESULT_DIR/workdir"
cp "$CONFIG" "$RESULT_DIR/manager.cfg"


# 修改本次实验的 manager.cfg
python3 - "$RESULT_DIR/manager.cfg" "$RESULT_DIR/workdir" <<'PY'
import json
import sys

config_path = sys.argv[1]
workdir = sys.argv[2]

with open(config_path, "r", encoding="utf-8") as f:
    config = json.load(f)

config["workdir"] = workdir

with open(config_path, "w", encoding="utf-8") as f:
    json.dump(config, f, indent=2)
    f.write("\n")
PY

STARTED_AT="$(date --iso-8601=seconds)"
STARTED_EPOCH="$(date +%s)"

if [[ -n "$(git -C "$ROOT" status --porcelain)" ]]; then
    REPOSITORY_DIRTY=true
else
    REPOSITORY_DIRTY=false
fi

{
    printf 'run_id=%s\n' "$RUN_ID"
        printf 'host_kernel=%s\n' "$(uname -a)"

    printf 'host_os=%s\n' \
        "$(. /etc/os-release; echo "${PRETTY_NAME:-unknown}")"

    printf 'go_version=%s\n' "$(go version)"

    printf 'gcc_version=%s\n' \
        "$(gcc --version | head -n 1)"

    printf 'qemu_version=%s\n' \
        "$(qemu-system-x86_64 --version | head -n 1)"

    printf 'manager_version=%s\n' \
        "$("$MANAGER" -version 2>&1 | head -n 1)"
    printf 'started_at=%s\n' "$STARTED_AT"
    printf 'planned_duration=%s\n' "$RUN_DURATION"

    printf 'repository_commit=%s\n' \
        "$(git -C "$ROOT" rev-parse HEAD)"

    printf 'repository_dirty=%s\n' "$REPOSITORY_DIRTY"

    printf 'influence_sha256=%s\n' \
        "$(sha256sum "$INFLUENCE_FILE" | awk '{print $1}')"

    printf 'manager_config_sha256=%s\n' \
        "$(sha256sum "$RESULT_DIR/manager.cfg" | awk '{print $1}')"

    printf 'kernel_config_sha256=%s\n' \
        "$(sha256sum "$KERNEL_DIR/.config" | awk '{print $1}')"

} > "$RESULT_DIR/run-info.txt"

echo "Starting SyzMini..."
echo "Config: $RESULT_DIR/manager.cfg"
echo "Log: $RESULT_DIR/manager.log"

cd "$SYZKALLER_DIR"

set +e
timeout --signal=INT --kill-after=60s "$RUN_DURATION" "$MANAGER" \
    -config "$RESULT_DIR/manager.cfg" \
    -influence_read "$(realpath "$INFLUENCE_FILE")" \
    2>&1 | tee "$RESULT_DIR/manager.log"

status=${PIPESTATUS[0]}
set -e

FINISHED_AT="$(date --iso-8601=seconds)"
FINISHED_EPOCH="$(date +%s)"
ELAPSED_SECONDS=$((FINISHED_EPOCH - STARTED_EPOCH))

{
    printf 'exit_code=%s\n' "$status"
    printf 'finished_at=%s\n' "$FINISHED_AT"
    printf 'elapsed_seconds=%s\n' "$ELAPSED_SECONDS"

    case "$status" in
    0)
        printf 'exit_class=normal_exit\n'
        ;;
    124)
        printf 'exit_class=timeout_reached\n'
        ;;
    137)
        printf 'exit_class=sigkill_or_timeout_kill\n'
        ;;
    130)
        printf 'exit_class=interrupted_by_sigint\n'
        ;;
    *)
        printf 'exit_class=abnormal_exit\n'
        ;;
esac
} >> "$RESULT_DIR/run-info.txt"

exit "$status"
