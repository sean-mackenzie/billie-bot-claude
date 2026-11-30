#!/usr/bin/env bash
# Focused D-11 verification in ROS 2 Humble (billiebot-dev image): the CANDIDATE nav2_params.yaml
# (exactly as `apply` would write it) loads into a real nav2 controller_server, the configure
# transition succeeds, and DWB instantiates dwb_critics::ObstacleFootprintCritic with the CAD
# footprint. This is a configuration-loading test; it does not drive the controller against obstacles.
# Result: tools/onshape/.cache/d11_verify/ (summary.txt + sha256 of the verified nav2 file).
set -eo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="$HERE/.cache/d11_verify"; rm -rf "$OUT"; mkdir -p "$OUT"
( cd "$HERE" && .venv/bin/python - "$OUT" <<'PY'
import sys; sys.path.insert(0, ".")
from pathlib import Path
from billiebot_onshape.config import load_config
from billiebot_onshape.generate import plan_apply, sha256_text
cfg = load_config()
text = (cfg.path("candidate_dir") / "geometry.yaml").read_text()
plan, _ = plan_apply(cfg.repo_root, text, cfg.path("ros_overlay_dir"), cfg.path("description_package"), sha256_text(text), cfg.path("ros_workspace_src"))
change = next((c for c in plan if c.path.name == "nav2_params.yaml"), None)
# Before apply: the file apply would write. After apply (no pending change): the active file.
nav = change.new if change is not None else (cfg.repo_root / "billiebot_ws/src/billiebot_navigation/config/nav2_params.yaml").read_text()
Path(sys.argv[1], "nav2_params_candidate.yaml").write_text(nav)
Path(sys.argv[1], "nav2_sha256.txt").write_text(sha256_text(nav) + "\n")
PY
)
set +e
docker run --rm -v "$OUT:/d11" "${IMAGE:-billiebot-dev}" bash -c '
source /opt/ros/humble/setup.bash
S=/d11/summary.txt; fail=0
echo "dwb_critics $(dpkg-query -W -f="\${Version}" ros-humble-dwb-critics)" > $S
grep -q "dwb_critics::ObstacleFootprintCritic" /opt/ros/humble/share/dwb_critics/default_critics.xml && echo "PASS plugin dwb_critics::ObstacleFootprintCritic registered" >> $S || { echo "FAIL plugin not registered" >> $S; fail=1; }
ros2 run nav2_controller controller_server --ros-args --params-file /d11/nav2_params_candidate.yaml > /d11/controller_server.log 2>&1 &
sleep 4
ros2 lifecycle set /controller_server configure | grep -q "Transitioning successful" && echo "PASS controller_server configure with candidate nav2_params.yaml" >> $S || { echo "FAIL controller_server configure" >> $S; fail=1; }
sleep 2
grep -q "Using critic \"ObstacleFootprint\" (dwb_critics::ObstacleFootprintCritic)" /d11/controller_server.log && echo "PASS DWB loaded ObstacleFootprint critic" >> $S || { echo "FAIL ObstacleFootprint not loaded" >> $S; fail=1; }
if grep -q "Using critic \"BaseObstacle\"" /d11/controller_server.log; then echo "FAIL BaseObstacle still loaded" >> $S; fail=1; else echo "PASS BaseObstacle not loaded (no double counting)" >> $S; fi
[ "$(ros2 param get /controller_server FollowPath.ObstacleFootprint.scale)" = "Double value is: 0.02" ] && echo "PASS ObstacleFootprint.scale = 0.02" >> $S || { echo "FAIL scale" >> $S; fail=1; }
FP=$(python3 -c "import yaml; print(yaml.safe_load(open(\"/d11/nav2_params_candidate.yaml\"))[\"local_costmap\"][\"local_costmap\"][\"ros__parameters\"][\"footprint\"])")
[ -n "$FP" ] && [ "$(ros2 param get /local_costmap/local_costmap footprint)" = "String value is: $FP" ] && echo "PASS local costmap footprint = CAD polygon" >> $S || { echo "FAIL local costmap footprint differs from the verified file" >> $S; fail=1; }
kill %1 2>/dev/null; sleep 1
echo "COMPLETE" >> $S   # written last: an interrupted run never ends with this line
cat $S; exit $fail'
status=$?
set -e
echo "$status" > "$OUT/exit_status.txt"
exit $status
