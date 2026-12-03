#!/bin/sh
set -eu

if [ "$#" -ne 2 ]; then
  echo "Usage: $0 WHEEL_DIRECTORY EMPTY_PRIVATE_SCRATCH_DIRECTORY" >&2
  exit 2
fi

repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd -P)
wheels_arg=$1
scratch=$2
if [ -L "$wheels_arg" ]; then
  echo "Wheel directory must not be a symlink: $wheels_arg" >&2
  exit 2
fi
if [ -L "$scratch" ]; then
  echo "Scratch directory must not be a symlink: $scratch" >&2
  exit 2
fi
if ! wheels=$(CDPATH= cd -- "$wheels_arg" && pwd -P); then
  echo "Wheel directory must exist: $wheels_arg" >&2
  exit 2
fi
if [ ! -d "$scratch" ] || [ -n "$(find "$scratch" -mindepth 1 -maxdepth 1 -print -quit)" ]; then
  echo "Scratch directory must already exist and be empty: $scratch" >&2
  exit 2
fi
scratch=$(CDPATH= cd -- "$scratch" && pwd -P)
contains_path() {
  parent=$1
  child=$2
  if [ "$parent" = / ]; then
    return 0
  fi
  case "$child/" in
    "$parent/"* ) return 0 ;;
    * ) return 1 ;;
  esac
}
case "$repo$wheels$scratch" in
  *,* ) echo "Docker bind mount paths cannot contain commas: $wheels $scratch" >&2; exit 2 ;;
esac
host_home=$(CDPATH= cd -- ~ && pwd -P)
if contains_path "$repo" "$wheels"; then
  echo "Wheel directory must be outside the repository: $wheels" >&2
  exit 2
fi
if contains_path "$wheels" "$host_home"; then
  echo "Wheel directory must not contain the host home: $wheels" >&2
  exit 2
fi
if contains_path "$wheels" "$repo"; then
  echo "Wheel directory must not contain the repository: $wheels" >&2
  exit 2
fi
if contains_path "$repo" "$scratch"; then
  echo "Scratch directory must be outside the repository: $scratch" >&2
  exit 2
fi
if contains_path "$scratch" "$repo"; then
  echo "Scratch directory must not contain the repository: $scratch" >&2
  exit 2
fi
if contains_path "$scratch" "$host_home"; then
  echo "Scratch directory must not contain the host home: $scratch" >&2
  exit 2
fi
if contains_path "$scratch" "$wheels" || contains_path "$wheels" "$scratch"; then
  echo "Scratch and wheel directories must be separate: $scratch" >&2
  exit 2
fi
if [ "$(uname -s)" = Darwin ]; then
  scratch_owner=$(stat -f '%u' "$scratch")
  scratch_group=$(stat -f '%g' "$scratch")
  scratch_mode=$(stat -f '%Lp' "$scratch")
else
  scratch_owner=$(stat -c '%u' "$scratch")
  scratch_group=$(stat -c '%g' "$scratch")
  scratch_mode=$(stat -c '%a' "$scratch")
fi
runner_uid=$(id -u)
runner_gid=$(id -g)
if [ "$scratch_owner" != "$runner_uid" ] || [ "$scratch_group" != "$runner_gid" ] || [ "$scratch_mode" != 700 ]; then
  echo "Scratch directory must be owned by the current UID:GID with mode 0700: $scratch" >&2
  exit 2
fi
if [ ! -r "$wheels" ] || [ ! -x "$wheels" ]; then
  echo "Wheel directory must be readable and traversable by the current user: $wheels" >&2
  exit 2
fi
wheel_parent=$wheels
while [ "$wheel_parent" != / ]; do
  if [ ! -x "$wheel_parent" ]; then
    echo "Wheel path is not traversable by the current user: $wheel_parent" >&2
    exit 2
  fi
  wheel_parent=$(dirname -- "$wheel_parent")
done
for wheel in "$wheels"/*.whl; do
  [ -e "$wheel" ] || continue
  if [ -L "$wheel" ] || [ ! -f "$wheel" ] || [ ! -r "$wheel" ]; then
    echo "Wheel must be a readable regular file for the current user: $wheel" >&2
    exit 2
  fi
done

if ! docker_security_options=$(docker info --format '{{json .SecurityOptions}}'); then
  echo "Cannot verify Docker daemon mode; refusing to mount private work paths" >&2
  exit 1
fi
case "$docker_security_options" in
  *rootless*|*userns* )
    echo "Rootless Docker and user-namespace remapping are unsupported; use rootful Docker without userns remapping" >&2
    exit 1
    ;;
esac

probe_name=".blackwall-uid-check-$$"
probe_path="$scratch/$probe_name"
cleanup_probe() {
  if [ -d "$probe_path" ]; then
    rmdir "$probe_path" 2>/dev/null || true
  fi
}
trap cleanup_probe EXIT HUP INT TERM
if ! docker run --rm --pull=never --platform linux/arm64 --network none \
  --read-only --tmpfs /tmp:rw,nosuid,nodev,size=128m \
  --cap-drop ALL --security-opt no-new-privileges --user "$runner_uid:$runner_gid" \
  --mount "type=bind,source=$repo,target=/workspace,readonly" \
  --mount "type=bind,source=$wheels,target=/wheels,readonly" \
  --mount "type=bind,source=$scratch,target=/scratch" \
  python@sha256:c5ba3deef00c7758561a0f03c26f44f10589263d40e732b8748e0d1f38f6dd89 \
  sh -eu -c '
    probe_name=$1
    sh /workspace/tools/check_linux_test_mounts.sh /workspace /wheels /scratch "$probe_name"
  ' sh "$probe_name"; then
  echo "Docker cannot access repository, wheels, or private scratch as the current UID:GID; refusing to run tests" >&2
  exit 1
fi
if [ "$(uname -s)" = Darwin ]; then
  probe_owner=$(stat -f '%u' "$probe_path")
  probe_group=$(stat -f '%g' "$probe_path")
  probe_mode=$(stat -f '%Lp' "$probe_path")
else
  probe_owner=$(stat -c '%u' "$probe_path")
  probe_group=$(stat -c '%g' "$probe_path")
  probe_mode=$(stat -c '%a' "$probe_path")
fi
if [ "$probe_owner" != "$runner_uid" ] || [ "$probe_group" != "$runner_gid" ] || [ "$probe_mode" != 700 ]; then
  echo "Docker UID:GID mapping does not preserve private scratch ownership; refusing to leave root-owned output" >&2
  exit 1
fi
cleanup_probe
trap - EXIT HUP INT TERM

docker run --rm --pull=never --platform linux/arm64 --network none \
  --read-only --tmpfs /tmp:rw,nosuid,nodev,size=128m \
  --memory 2g --cpus 2 --pids-limit 256 --cap-drop ALL \
  --security-opt no-new-privileges --user "$runner_uid:$runner_gid" \
  --mount "type=bind,source=$repo,target=/workspace,readonly" \
  --mount "type=bind,source=$wheels,target=/wheels,readonly" \
  --mount "type=bind,source=$scratch,target=/scratch" \
  -e TMPDIR=/scratch/tmp \
  python@sha256:c5ba3deef00c7758561a0f03c26f44f10589263d40e732b8748e0d1f38f6dd89 \
  sh -eu -c '
    mkdir -p /scratch/tmp
    cd /workspace
    python /workspace/tools/setup_simulator.py --target linux-arm64-musl-py312 \
      --wheels /wheels --output /scratch/venv
    /scratch/venv/bin/python -B -m unittest discover -s tests
  '
