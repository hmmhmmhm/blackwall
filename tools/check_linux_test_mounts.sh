#!/bin/sh
set -eu

if [ "$#" -ne 4 ]; then
  echo "Usage: $0 WORKSPACE WHEEL_DIRECTORY SCRATCH_DIRECTORY PROBE_NAME" >&2
  exit 2
fi
workspace=$1
wheels=$2
scratch=$3
probe_name=$4

if [ ! -r "$workspace/tools/setup_simulator.py" ] || [ ! -r "$workspace/tests" ] || [ ! -x "$workspace/tests" ]; then
  echo "Workspace is not readable by the container UID:GID" >&2
  exit 2
fi
if [ ! -r "$wheels" ] || [ ! -x "$wheels" ]; then
  echo "Wheel directory is not readable by the container UID:GID" >&2
  exit 2
fi

found_wheel=0
for wheel in "$wheels"/*.whl; do
  [ -e "$wheel" ] || continue
  if [ -L "$wheel" ]; then
    echo "Wheel mount contains a symlink: $wheel" >&2
    exit 2
  fi
  if [ ! -f "$wheel" ]; then
    echo "Wheel mount contains a non-regular .whl path: $wheel" >&2
    exit 2
  fi
  if [ ! -r "$wheel" ]; then
    echo "Wheel is not readable by the container UID:GID: $wheel" >&2
    exit 2
  fi
  found_wheel=1
done
if [ "$found_wheel" -eq 0 ]; then
  echo "Wheel mount contains no readable .whl files" >&2
  exit 2
fi

if [ ! -d "$scratch" ] || [ ! -w "$scratch" ] || [ ! -x "$scratch" ]; then
  echo "Scratch mount is not writable by the container UID:GID" >&2
  exit 2
fi
if [ -e "$scratch/$probe_name" ]; then
  echo "Scratch UID:GID probe already exists" >&2
  exit 2
fi
umask 077
mkdir "$scratch/$probe_name"
