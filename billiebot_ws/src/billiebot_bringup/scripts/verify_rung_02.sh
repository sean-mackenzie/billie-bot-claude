#!/bin/bash
# Verify Rung 02: robot_state_publisher.
# Expected: /robot_description and the static TF tree. The legacy ladder starts no base driver since
# INC-3 (base_bridge retired), so /odom, /joint_states, /battery_state and /e_stop are not expected.

echo "=== Rung 02: Description Verification ==="

PASS=0
FAIL=0

for TOPIC in /robot_description /tf_static; do
    if ros2 topic info "$TOPIC" 2>/dev/null | grep -q "Type:"; then
        echo "[PASS] $TOPIC exists"
        PASS=$((PASS + 1))
    else
        echo "[FAIL] $TOPIC not found"
        FAIL=$((FAIL + 1))
    fi
done

if ros2 service list 2>/dev/null | grep -q "/e_stop"; then
    echo "[FAIL] retired service /e_stop is present"
    FAIL=$((FAIL + 1))
else
    echo "[PASS] no retired /e_stop service"
    PASS=$((PASS + 1))
fi

echo ""
echo "Results: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ] && exit 0 || exit 1
