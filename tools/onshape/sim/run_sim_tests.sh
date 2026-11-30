#!/usr/bin/env bash
# Gazebo Fortress smoke tests (SIM-01..09) of the CANDIDATE (default) or ACTIVE (--active) robot
# description, in the local billiebot-sim image (billiebot-dev + ros_gz; see Dockerfile.sim).
# Nothing in billiebot_ws is modified: a temporary workspace is staged and built in the container.
# Results: tools/onshape/.cache/sim_verify/<mode>/ ; the candidate run also writes the fingerprint
# that `billiebot-onshape validate` uses to credit the SIM-* checks to this exact candidate.
#
# Usage: tools/onshape/sim/run_sim_tests.sh [--active]
set -eo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
IMAGE="${IMAGE:-billiebot-sim}"
MODE="${1:-candidate}"
OUT="$REPO/tools/onshape/.cache/sim_verify"
[[ "$MODE" == "--active" ]] && OUT="$OUT/active"
STAGE="$(mktemp -d "${TMPDIR:-/tmp}/billiebot_sim.XXXXXX")"
trap 'rm -rf "$STAGE"' EXIT
if ! docker image inspect "$IMAGE" > /dev/null 2>&1; then
  echo "building $IMAGE (Gazebo Fortress + ros_gz on billiebot-dev)"
  docker build -t "$IMAGE" -f "$REPO/tools/onshape/sim/Dockerfile.sim" "$REPO/tools/onshape/sim"
fi
rm -rf "$OUT/results.json" "$OUT/stage_sha256.txt"; mkdir -p "$OUT" "$STAGE/ws/src" "$STAGE/sim"
( cd "$REPO/billiebot_ws/src" && tar -cf - billiebot_description ) | ( cd "$STAGE/ws/src" && tar -xf - )
rm -rf "$STAGE/ws/src/billiebot_description/build" "$STAGE/ws/src/billiebot_description/install"
if [[ "$MODE" != "--active" ]]; then
  rsync -a --exclude ".*" "$REPO/tools/onshape/ros_overlay/billiebot_description/" "$STAGE/ws/src/billiebot_description/"
  mkdir -p "$STAGE/ws/src/billiebot_description/config"
  cp "$REPO/hardware/geometry/candidate/geometry.yaml" "$STAGE/ws/src/billiebot_description/config/geometry.yaml"
fi
cp "$REPO/tools/onshape/sim/sim_tests.py" "$REPO/tools/onshape/sim/test_world.sdf" "$STAGE/sim/"
set +e
docker run --rm -v "$STAGE/ws:/ws" -v "$STAGE/sim:/sim" -v "$OUT:/out" -w /ws "$IMAGE" bash -c '
source /opt/ros/humble/setup.bash
colcon build --packages-select billiebot_description > /out/colcon.log 2>&1 || { echo "colcon build failed"; exit 1; }
source install/setup.bash
python3 /sim/sim_tests.py
'
status=$?
set -e
if [[ "$MODE" != "--active" ]]; then
  STAGE_FP=$( cd "$REPO" && { cat hardware/geometry/candidate/geometry.yaml; find tools/onshape/ros_overlay -type f -not -name ".*" | LC_ALL=C sort | xargs cat; } | shasum -a 256 | cut -d" " -f1 )
  ( cd "$REPO" && { printf "%s" "$STAGE_FP"; find tools/onshape/sim -type f -not -name ".*" -not -path "*/__pycache__/*" | LC_ALL=C sort | xargs cat; } | shasum -a 256 | cut -d" " -f1 ) > "$OUT/stage_sha256.txt"
fi
echo "results: $OUT (exit $status)"
exit $status
