#!/usr/bin/env bash
set -eo pipefail

source /opt/ros/humble/setup.bash
set -u
exec python3 /opt/rover/scripts/drive_rover_probe.py "$@"
