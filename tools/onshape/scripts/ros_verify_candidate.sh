#!/usr/bin/env bash
# Verify the CANDIDATE robot configuration in ROS 2 Humble (billiebot-dev image) without touching
# the active packages or the committed billiebot_ws build caches.
#
# Stages a temporary workspace containing a copy of billiebot_ws/src with the candidate overlay
# (tools/onshape/ros_overlay/<package>/...) and hardware/geometry/candidate/geometry.yaml as
# billiebot_description/config/geometry.yaml, then inside the image:
#   1. colcon build of the workspace (verifies config/ incl. config/legacy is installed)
#   2. xacro expansion with Humble's xacro for five argument sets (current profile defaults,
#      IMU on, legacy NoIR opt-in, no sensors, use_sim)
#   3. check_urdf for each expansion
#   4. robot_state_publisher via description.launch.py; /tf_static captured and frames checked
#      (and NoIR frames confirmed ABSENT with the current hardware profile defaults)
#   5. launch inventory: which nodes pi / full bringup / perception would start, with defaults and
#      with use_noir:=true (nothing is started)
# Results land in tools/onshape/.cache/ros_verify/<mode>/ (git-ignored).
#
# Usage: tools/onshape/scripts/ros_verify_candidate.sh [--active]   (--active verifies the active packages instead)
set -eo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
IMAGE="${IMAGE:-billiebot-dev}"
MODE="${1:-candidate}"
OUT="$REPO/tools/onshape/.cache/ros_verify/${MODE#--}"
STAGE="$(mktemp -d "${TMPDIR:-/tmp}/billiebot_verify.XXXXXX")"
trap 'rm -rf "$STAGE"' EXIT

rm -rf "$OUT" && mkdir -p "$OUT" "$STAGE/ws/src"
( cd "$REPO/billiebot_ws/src" && tar --exclude build --exclude install --exclude log --exclude __pycache__ -cf - . ) | ( cd "$STAGE/ws/src" && tar -xf - )
cp "$REPO/tools/onshape/scripts/launch_inventory.py" "$STAGE/ws/launch_inventory.py"
if [[ "$MODE" != "--active" ]]; then
  rsync -a --exclude ".*" "$REPO/tools/onshape/ros_overlay/" "$STAGE/ws/src/"
  mkdir -p "$STAGE/ws/src/billiebot_description/config"
  cp "$REPO/hardware/geometry/candidate/geometry.yaml" "$STAGE/ws/src/billiebot_description/config/geometry.yaml"
  # Fingerprint of exactly what was staged (taken now, not after the run), so the result can only be
  # credited to these bytes; `billiebot-onshape validate` / `apply` compare it with the current candidate.
  STAGE_FP=$( cd "$REPO" && { cat hardware/geometry/candidate/geometry.yaml; find tools/onshape/ros_overlay -type f -not -name ".*" | LC_ALL=C sort | xargs cat; } | shasum -a 256 | cut -d" " -f1 )
fi

# NoIR launch expectation with default arguments: candidate = absent (current hardware profile);
# --active = any (informational) unless NOIR_DEFAULT is set (post-apply regression: NOIR_DEFAULT=absent).
if [[ "$MODE" == "--active" ]]; then NOIR_DEFAULT="${NOIR_DEFAULT:-any}"; else NOIR_DEFAULT="${NOIR_DEFAULT:-absent}"; fi

set +e
docker run --rm -e NOIR_DEFAULT="$NOIR_DEFAULT" -v "$STAGE/ws:/ws" -v "$OUT:/out" -w /ws "$IMAGE" bash -c '
source /opt/ros/humble/setup.bash  # ROS setup scripts are not "set -u" safe
fail=0
echo "xacro package: $(dpkg-query -W -f="\${Version}" ros-humble-xacro 2>/dev/null || echo unknown)" | tee /out/summary.txt
# billiebot_mission is skipped: it does not build in the billiebot-dev image (pre-existing behaviortree_cpp
# library-export error, unrelated to the geometry candidate); launch_inventory reports its include as unresolved.
if colcon build --packages-up-to billiebot_bringup billiebot_description billiebot_perception --packages-ignore billiebot_mission > /out/colcon.log 2>&1; then echo "PASS colcon build (bringup, description, perception and dependencies; billiebot_mission skipped - pre-existing image issue)" | tee -a /out/summary.txt
else echo "FAIL colcon build (see colcon.log)" | tee -a /out/summary.txt; exit 1; fi
source install/setup.bash
SHARE="$(ros2 pkg prefix billiebot_description)/share/billiebot_description"
if [ -f "$SHARE/config/geometry.yaml" ]; then
  echo "PASS installed share/billiebot_description/config/geometry.yaml" | tee -a /out/summary.txt
  if [ -f "$SHARE/config/legacy/noir_camera.yaml" ]; then echo "PASS installed share/billiebot_description/config/legacy/noir_camera.yaml" | tee -a /out/summary.txt
  else echo "FAIL legacy NoIR pose not installed" | tee -a /out/summary.txt; fail=1; fi
fi
i=0
for args in "" "use_imu:=true" "use_imu:=true use_noir:=true" "use_lidar:=false use_oakd:=false use_noir:=false use_thermal:=false use_mic:=false" "use_sim:=true"; do
  i=$((i+1))
  if xacro "$SHARE/urdf/billiebot.urdf.xacro" $args > /out/urdf_$i.urdf 2> /out/xacro_$i.err; then
    counts=$(python3 -c "import sys,xml.etree.ElementTree as E; r=E.parse(sys.argv[1]).getroot(); print(len(r.findall(\"link\")), \"links,\", len(r.findall(\"link/collision\")), \"collisions,\", len(r.findall(\"link/inertial\")), \"inertials\")" /out/urdf_$i.urdf)
    echo "PASS xacro [${args:-defaults}] -> $counts" | tee -a /out/summary.txt
  else echo "FAIL xacro [${args:-defaults}] (see xacro_$i.err)" | tee -a /out/summary.txt; fail=1; continue; fi
  if command -v check_urdf > /dev/null; then
    if check_urdf /out/urdf_$i.urdf > /out/check_urdf_$i.txt 2>&1; then echo "PASS check_urdf [${args:-defaults}]" | tee -a /out/summary.txt
    else echo "FAIL check_urdf [${args:-defaults}]" | tee -a /out/summary.txt; fail=1; fi
  else
    echo "NOT TESTED check_urdf (liburdfdom-tools not installed in image)" | tee -a /out/summary.txt
  fi
done
( timeout 12 ros2 launch billiebot_description description.launch.py use_imu:=true > /out/rsp.log 2>&1 & )
sleep 5
timeout 5 ros2 topic echo --once --qos-durability transient_local --qos-reliability reliable /tf_static > /out/tf_static.txt 2>&1
if grep -qiE "error|exception" /out/rsp.log; then echo "FAIL robot_state_publisher reported errors (see rsp.log)" | tee -a /out/summary.txt; fail=1
else echo "PASS robot_state_publisher started without errors" | tee -a /out/summary.txt; fi
for f in chassis base_footprint caster_wheel laser_frame oakd_link oakd_link_optical thermal_link thermal_link_optical mic_link imu_link; do
  if grep -q "child_frame_id: $f$" /out/tf_static.txt; then echo "PASS /tf_static contains $f" | tee -a /out/summary.txt
  else echo "FAIL /tf_static lacks mandatory frame $f" | tee -a /out/summary.txt; fail=1; fi
done
for f in noir_link noir_link_optical; do   # current hardware profile: NoIR excluded, so absent by default
  if grep -q "child_frame_id: $f$" /out/tf_static.txt; then present=yes; else present=no; fi
  if [ "$NOIR_DEFAULT" = "any" ]; then echo "INFO /tf_static $( [ $present = yes ] && echo contains || echo has no ) $f with default arguments" | tee -a /out/summary.txt
  elif [ $present = no ]; then echo "PASS /tf_static has no $f with default arguments" | tee -a /out/summary.txt
  else echo "FAIL /tf_static contains excluded-hardware frame $f with default arguments" | tee -a /out/summary.txt; fail=1; fi
done
sleep 7
inv() {  # package launch_file label expect(absent|present) args...
  local pkg=$1 file=$2 label=$3 expect=$4; shift 4
  if python3 /ws/launch_inventory.py "$pkg" "$file" "$@" > "/out/inventory_${file%.launch.py}_$label.txt" 2> "/out/inventory_${file%.launch.py}_$label.err"; then
    local n; n=$(wc -l < "/out/inventory_${file%.launch.py}_$label.txt" | tr -d " ")
    if grep -q "noir_cam_node" "/out/inventory_${file%.launch.py}_$label.txt"; then has=present; else has=absent; fi
    if [ "$expect" = "any" ]; then echo "INFO launch-inventory $file [$label]: $n nodes, noir_cam_node $has" | tee -a /out/summary.txt
    elif [ "$has" = "$expect" ]; then echo "PASS launch-inventory $file [$label]: $n nodes, noir_cam_node $has" | tee -a /out/summary.txt
    else echo "FAIL launch-inventory $file [$label]: noir_cam_node $has (expected $expect)" | tee -a /out/summary.txt; fail=1; fi
  else echo "FAIL launch-inventory $file [$label]: could not evaluate (see inventory_*.err)" | tee -a /out/summary.txt; fail=1; fi
}
inv billiebot_bringup pi.launch.py defaults "$NOIR_DEFAULT" mock:=true
inv billiebot_bringup pi.launch.py use_noir present mock:=true use_noir:=true
inv billiebot_bringup 14_full_bringup.launch.py defaults "$NOIR_DEFAULT" mock:=true map:=/tmp/none.yaml
inv billiebot_bringup 14_full_bringup.launch.py use_noir present mock:=true map:=/tmp/none.yaml use_noir:=true
inv billiebot_perception perception.launch.py defaults "$NOIR_DEFAULT" mock:=true
inv billiebot_perception perception.launch.py use_noir present mock:=true use_noir:=true
echo "COMPLETE" >> /out/summary.txt   # written last: an interrupted run never ends with this line
exit $fail
'
status=$?
set -e
echo "$status" > "$OUT/exit_status.txt"
if [[ "$MODE" != "--active" ]]; then
  echo "$STAGE_FP" > "$OUT/stage_sha256.txt"
fi
echo "results: $OUT (exit $status)"
exit $status
