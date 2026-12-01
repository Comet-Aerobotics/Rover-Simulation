#!/usr/bin/env bash
# Export an actual polygon mesh from a completed RTAB-Map database.
set -euo pipefail

database="${1:-/workspace/work/rtabmap.db}"
output_dir="${2:-/workspace/work}"
if [[ ! -f "$database" ]]; then
  printf 'RTAB-Map database not found: %s\n' "$database" >&2
  exit 1
fi
if ! command -v rtabmap-export >/dev/null 2>&1; then
  printf 'rtabmap-export is unavailable; install the ROS image dependencies.\n' >&2
  exit 1
fi
mkdir -p "$output_dir"
rtabmap-export --mesh --output reconstructed --output_dir "$output_dir" "$database"
printf 'Exported mesh to %s/reconstructed.ply\n' "$output_dir"
