#!/usr/bin/env python3
"""Gazebo Fortress smoke tests SIM-01..09 for the BillieBot candidate description.

Runs INSIDE the billiebot-sim image with the staged workspace built and sourced. Starts a headless
Gazebo server with test_world.sdf, spawns the robot from the expanded URDF (use_sim:=true), bridges
the topics with ros_gz_bridge, runs robot_state_publisher, drives the robot and writes
/out/results.json. Acceptance criteria are stated in each check's detail. This is a smoke test of
the nominal model, not a quantitative physics validation against the real robot.
"""

from __future__ import annotations

import json
import math
import os
import re
import subprocess
import threading
import time
import xml.etree.ElementTree as ET

import numpy as np
import yaml

OUT = "/out"
SIM_DIR = os.path.dirname(os.path.abspath(__file__))
WORLD = os.path.join(SIM_DIR, "test_world.sdf")
SPAWN_Z = 0.044            # base_link 10 mm above its resting height (axle height 0.034 m)
procs: list[subprocess.Popen] = []
checks: list[dict] = []


def add(cid, title, status, detail, **data):
    checks.append({"id": cid, "title": title, "status": status, "detail": detail, "data": data})
    print(f"[{status}] {cid} {title}: {detail}", flush=True)


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=kw.pop("timeout", 120), **kw)


def start(cmd, log):
    p = subprocess.Popen(cmd, stdout=open(os.path.join(OUT, log), "w"), stderr=subprocess.STDOUT, preexec_fn=os.setsid)
    procs.append(p)
    return p


def stop_all():
    import signal
    for p in procs:
        try:
            os.killpg(p.pid, signal.SIGINT)
        except ProcessLookupError:
            pass
    time.sleep(2)
    for p in procs:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def quat_to_rpy(x, y, z, w):
    roll = math.atan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y))
    pitch = math.asin(max(-1.0, min(1.0, 2 * (w * y - z * x))))
    yaw = math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))
    return roll, pitch, yaw


def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


# --------------------------------------------------------------------------------------------
# Static inspection of the description Gazebo loads (URDF -> SDF by sdformat, as gz does)
# --------------------------------------------------------------------------------------------


def inspect_sdf(sdf_text, geom):
    root = ET.fromstring(sdf_text)
    model = root.find("model")
    links = {}
    collisions = []
    for link in model.findall("link"):
        inertial = link.find("inertial")
        mass = float(inertial.find("mass").text) if inertial is not None and inertial.find("mass") is not None else None
        links[link.get("name")] = mass
        for col in link.findall("collision"):
            g = col.find("geometry")[0]
            pose = col.find("pose")
            pose_v = [float(v) for v in pose.text.split()] if pose is not None and pose.text else [0.0] * 6
            surf = col.find("surface")
            mu = None
            if surf is not None:
                m = surf.find("friction/ode/mu")
                mu = float(m.text) if m is not None else None
            dims = {k: [float(x) for x in (g.find(k).text.split())] for k in ("size", "radius", "length") if g.find(k) is not None}
            collisions.append({"link": link.get("name"), "name": col.get("name"), "type": g.tag, "dims": dims, "pose": pose_v, "mu": mu})
    joints = {j.get("name"): j.get("type") for j in model.findall("joint")}
    return links, collisions, joints


# --------------------------------------------------------------------------------------------


def main():
    os.makedirs(OUT, exist_ok=True)
    share = run(["ros2", "pkg", "prefix", "billiebot_description"]).stdout.strip() + "/share/billiebot_description"
    geom = yaml.safe_load(open(os.path.join(share, "config", "geometry.yaml")))
    urdf = run(["xacro", os.path.join(share, "urdf", "billiebot.urdf.xacro"), "use_sim:=true"]).stdout
    open(os.path.join(OUT, "robot_sim.urdf"), "w").write(urdf)
    sdf = run(["ign", "sdf", "-p", os.path.join(OUT, "robot_sim.urdf")])
    open(os.path.join(OUT, "robot_sim.sdf"), "w").write(sdf.stdout)
    links, collisions, joints = inspect_sdf(sdf.stdout, geom)
    total_sdf = sum(m for m in links.values() if m)

    # ---- start Gazebo + bridge + robot_state_publisher -------------------------------------------
    start(["ign", "gazebo", "-s", "-r", "-v", "3", "--headless-rendering", WORLD], "gazebo.log")
    t0 = time.time()
    while time.time() - t0 < 60:
        if "/world/empty/create" in run(["ign", "service", "-l"], timeout=20).stdout:
            break
        time.sleep(1)
    rsp_params = os.path.join(OUT, "rsp_params.yaml")
    yaml.safe_dump({"robot_state_publisher": {"ros__parameters": {"robot_description": urdf, "use_sim_time": True}}}, open(rsp_params, "w"))
    start(["ros2", "run", "ros_gz_bridge", "parameter_bridge",
           "/clock@rosgraph_msgs/msg/Clock[ignition.msgs.Clock",
           "/model/billiebot/cmd_vel@geometry_msgs/msg/Twist]ignition.msgs.Twist",
           "/model/billiebot/odometry@nav_msgs/msg/Odometry[ignition.msgs.Odometry",
           "/model/billiebot/joint_states@sensor_msgs/msg/JointState[ignition.msgs.Model",
           "/model/billiebot/tf@tf2_msgs/msg/TFMessage[ignition.msgs.Pose_V",
           "/scan@sensor_msgs/msg/LaserScan[ignition.msgs.LaserScan",
           "/world/empty/pose/info@tf2_msgs/msg/TFMessage[ignition.msgs.Pose_V",
           "--ros-args", "-r", "/model/billiebot/tf:=/tf", "-r", "/model/billiebot/joint_states:=/joint_states"], "bridge.log")
    start(["ros2", "run", "robot_state_publisher", "robot_state_publisher", "--ros-args", "--params-file", rsp_params], "rsp.log")
    spawn = run(["ros2", "run", "ros_gz_sim", "create", "-world", "empty", "-file", os.path.join(OUT, "robot_sim.urdf"),
                 "-name", "billiebot", "-z", str(SPAWN_Z)], timeout=90)
    open(os.path.join(OUT, "spawn.log"), "w").write(spawn.stdout + spawn.stderr)

    import rclpy
    from geometry_msgs.msg import Twist
    from nav_msgs.msg import Odometry
    from rclpy.executors import MultiThreadedExecutor
    from rclpy.node import Node
    from rclpy.parameter import Parameter
    from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
    from sensor_msgs.msg import JointState, LaserScan
    from tf2_msgs.msg import TFMessage

    rclpy.init()

    class Probe(Node):
        def __init__(self):
            super().__init__("billiebot_sim_probe", parameter_overrides=[Parameter("use_sim_time", Parameter.Type.BOOL, True)])
            self.lock = threading.Lock()
            self.pose = []        # (t, x, y, z, roll, pitch, yaw)
            self.odom = []
            self.joints = []      # (t, {name: (pos, vel)})
            self.scan = None
            self.tf = {}
            self.tf_static = {}
            self.cmd = self.create_publisher(Twist, "/model/billiebot/cmd_vel", 10)
            self.create_subscription(TFMessage, "/world/empty/pose/info", self.on_pose, 50)
            self.create_subscription(Odometry, "/model/billiebot/odometry", self.on_odom, 50)
            self.create_subscription(JointState, "/joint_states", self.on_js, 50)
            self.create_subscription(LaserScan, "/scan", self.on_scan, 10)
            self.create_subscription(TFMessage, "/tf", self.on_tf, 100)
            self.create_subscription(TFMessage, "/tf_static", self.on_tf_static,
                                     QoSProfile(depth=10, durability=DurabilityPolicy.TRANSIENT_LOCAL, reliability=ReliabilityPolicy.RELIABLE))

        def now(self):
            return self.get_clock().now().nanoseconds * 1e-9

        def on_pose(self, msg):
            for tr in msg.transforms:
                if tr.child_frame_id == "billiebot":
                    q = tr.transform.rotation
                    r = quat_to_rpy(q.x, q.y, q.z, q.w)
                    p = tr.transform.translation
                    with self.lock:
                        self.pose.append((self.now(), p.x, p.y, p.z, *r))

        def on_odom(self, msg):
            q = msg.pose.pose.orientation
            with self.lock:
                self.odom.append((self.now(), msg.pose.pose.position.x, msg.pose.pose.position.y, quat_to_rpy(q.x, q.y, q.z, q.w)[2]))

        def on_js(self, msg):
            with self.lock:
                self.joints.append((self.now(), {n: (msg.position[i] if i < len(msg.position) else None,
                                                     msg.velocity[i] if i < len(msg.velocity) else None) for i, n in enumerate(msg.name)}))

        def on_scan(self, msg):
            with self.lock:
                self.scan = msg

        def on_tf(self, msg):
            with self.lock:
                for tr in msg.transforms:
                    self.tf.setdefault(tr.child_frame_id, set()).add(tr.header.frame_id)

        def on_tf_static(self, msg):
            with self.lock:
                for tr in msg.transforms:
                    self.tf_static.setdefault(tr.child_frame_id, set()).add(tr.header.frame_id)

    node = Probe()
    ex = MultiThreadedExecutor()
    ex.add_node(node)
    threading.Thread(target=ex.spin, daemon=True).start()

    def wait_sim(seconds, publish=None, wall_limit=120):
        start_t = node.now()
        w0 = time.time()
        while node.now() - start_t < seconds and time.time() - w0 < wall_limit:
            if publish is not None:
                node.cmd.publish(publish)
            time.sleep(0.05)
        return node.now() - start_t

    def last_pose():
        with node.lock:
            return node.pose[-1] if node.pose else None

    def twist(v, w):
        t = Twist()
        t.linear.x, t.angular.z = float(v), float(w)
        return t

    # ---- SIM-01 / SIM-09: model loading and loaded collision geometry -----------------------------
    w0 = time.time()
    while last_pose() is None and time.time() - w0 < 40:
        time.sleep(0.2)
    loaded = last_pose() is not None
    glog = open(os.path.join(OUT, "gazebo.log")).read()
    errs = [ln for ln in glog.splitlines() if "[Err]" in ln or "[error]" in ln.lower()]
    relevant = [e for e in errs if re.search(r"inertia|mass|collision|joint|urdf|sdf|billiebot", e, re.I)]
    have_js = False
    w0 = time.time()
    while time.time() - w0 < 20 and not have_js:
        with node.lock:
            have_js = any("left_wheel_joint" in j[1] and "right_wheel_joint" in j[1] for j in node.joints)
        time.sleep(0.2)
    names = sorted(c["name"] for c in collisions)
    # sdformat renames collisions: <link>_collision / <parent>_fixed_joint_lump__<name>_collision_<n>
    plates_present = all(any(p in n for n in names) for p in ("chassis_bottom_plate_collision", "chassis_top_plate_collision"))
    ok = loaded and have_js and not relevant and plates_present and all(m and m > 0 for m in links.values())
    add("SIM-01", "Gazebo model loading (valid mass, inertia, collision and joints)", "PASS" if ok else "FAIL",
        f"spawned: {loaded}; links after fixed-joint lumping {sorted(links)} with masses {[round(m, 6) for m in links.values()]} kg "
        f"(sum {total_sdf:.6f} kg); joints {joints}; wheel joint states received: {have_js}; both plate collisions present: {plates_present}; "
        f"Gazebo errors mentioning inertia/mass/collision/joints: {len(relevant)} (total [Err] lines {len(errs)}). "
        "Acceptance: model spawns, positive masses, joint states for both wheels, both plate boxes loaded, no such errors.",
        errors=relevant[:10])
    exp = (geom.get("collision_geometry") or {}).get("primitives") or {}
    rows, problems = [], []
    for c in collisions:
        rows.append(f"{c['link']}/{c['name']}: {c['type']} {c['dims']} pose {[round(v, 4) for v in c['pose']]}" + (f" mu {c['mu']}" if c["mu"] is not None else ""))
    if len(collisions) != 5:
        problems.append(f"{len(collisions)} collisions loaded (expected 5)")
    for key, e in exp.items():
        match = [c for c in collisions if key in c["name"]]
        if len(match) != 1:
            problems.append(f"{key}: {len(match)} loaded")
            continue
        c = match[0]
        if c["type"] != e["type"]:
            problems.append(f"{key}: type {c['type']} != {e['type']}")
        want = {"size": e.get("size")} if e["type"] == "box" else {"radius": [e["radius"]], **({"length": [e["length"]]} if e["type"] == "cylinder" else {})}
        for k, v in want.items():
            if max(abs(a - b) for a, b in zip(c["dims"].get(k, [float("nan")]), v)) > 1e-6:
                problems.append(f"{key}: {k} {c['dims'].get(k)} != {v}")
    caster = [c for c in collisions if "caster_wheel_collision" in c["name"]]
    if caster and caster[0]["mu"] not in (0.0,):
        problems.append(f"caster friction mu {caster[0]['mu']} (expected 0: frictionless swivel-caster idealisation)")
    add("SIM-09", "Loaded collision geometry inspection", "FAIL" if problems else "PASS",
        ("; ".join(problems) + ". ") if problems else
        "exactly five collisions after URDF->SDF conversion (sdformat, as loaded by Gazebo); plate boxes keep their independent sizes and "
        "origins (lumped into base_link with the chassis joint pose), wheels remain cylinders on their links, caster remains a frictionless "
        "sphere. " + " | ".join(rows), collisions=collisions)

    # ---- SIM-02: ground contact -------------------------------------------------------------------
    wait_sim(3.0, twist(0, 0))
    with node.lock:
        settle = [p for p in node.pose if p[0] >= node.now() - 0.5]
    z = float(np.mean([p[3] for p in settle])) if settle else float("nan")
    roll = max((abs(p[4]) for p in settle), default=float("nan"))
    pitch = max((abs(p[5]) for p in settle), default=float("nan"))
    plate_bottom = z + float(exp["chassis_bottom_plate_collision"]["xyz"][2]) - float(exp["chassis_bottom_plate_collision"]["size"][2]) / 2
    ok = abs(z - 0.034) <= 0.002 and math.degrees(max(roll, pitch)) <= 0.5 and plate_bottom > 0.04
    add("SIM-02", "Ground contact after settling", "PASS" if ok else "FAIL",
        f"spawned 10 mm high; after 3 s base_link z = {z * 1000:.2f} mm (expected 34.0 +/- 2: both wheels and the caster support the robot), "
        f"|roll| {math.degrees(roll):.3f} deg, |pitch| {math.degrees(pitch):.3f} deg (<= 0.5); bottom plate clearance {plate_bottom * 1000:.1f} mm "
        f"(> 40, CAD 54); wheel penetration {max(0.0, 0.034 - z) * 1000:.2f} mm.")

    # ---- SIM-03: static stability ---------------------------------------------------------------
    p0 = last_pose()
    wait_sim(5.0, twist(0, 0))
    with node.lock:
        window = [p for p in node.pose if p[0] >= p0[0]]
    p1 = window[-1]
    drift = math.hypot(p1[1] - p0[1], p1[2] - p0[2])
    yaw_drift = abs(wrap(p1[6] - p0[6]))
    zstd = float(np.std([p[3] for p in window]))
    tilt = max(max(abs(p[4]), abs(p[5])) for p in window)
    # Support triangle from the CAD contact points: wheel contacts (0, +/-separation/2), caster (x_caster, 0).
    sep = float(geom["drive_geometry"]["wheel_separation"]["value"])
    cx = float(geom["frames"]["caster_wheel"]["xyz"][0])
    tri = [(0.0, sep / 2), (0.0, -sep / 2), (cx, 0.0)]

    def edge_dist(p, a, b):
        return ((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) / math.hypot(b[0] - a[0], b[1] - a[1])
    com_xy = tuple(geom["inertial_model"]["total"]["com_base_link"][:2])
    margins = [edge_dist(com_xy, tri[i], tri[(i + 1) % 3]) for i in range(3)]
    inside = all(m <= 0 for m in margins) or all(m >= 0 for m in margins)
    ok = drift <= 0.002 and math.degrees(yaw_drift) <= 0.2 and zstd <= 0.0005 and math.degrees(tilt) <= 0.5 and inside
    add("SIM-03", "Static stability (no drift, bounce or tipping)", "PASS" if ok else "FAIL",
        f"5 s without command: drift {drift * 1000:.2f} mm (<= 2), yaw drift {math.degrees(yaw_drift):.3f} deg (<= 0.2), z std "
        f"{zstd * 1000:.3f} mm (<= 0.5), max tilt {math.degrees(tilt):.3f} deg (<= 0.5). Nominal COM projection "
        f"({com_xy[0]:.4f}, {com_xy[1]:.4f}) m is inside the support triangle wheels (0, +/-0.155) / caster (0.240, 0): {inside}, "
        f"margin to the nearest edge {abs(min(abs(m) for m in margins)) * 1000:.1f} mm.")

    # ---- SIM-04: straight line ------------------------------------------------------------------
    def drive(v, w, seconds):
        a = last_pose()
        with node.lock:
            o_a = node.odom[-1] if node.odom else None
            js_n = len(node.joints)
        wait_sim(seconds, twist(v, w))
        with node.lock:
            js = [j for j in node.joints[js_n:]]
        wait_sim(1.0, twist(0, 0))
        b = last_pose()
        with node.lock:
            o_b = node.odom[-1] if node.odom else None
        dx, dy = b[1] - a[1], b[2] - a[2]
        fwd = dx * math.cos(a[6]) + dy * math.sin(a[6])
        lat = -dx * math.sin(a[6]) + dy * math.cos(a[6])
        steady = js[len(js) // 3: 2 * len(js) // 3] or js
        vl = float(np.mean([j[1]["left_wheel_joint"][1] for j in steady if "left_wheel_joint" in j[1] and j[1]["left_wheel_joint"][1] is not None] or [float("nan")]))
        vr = float(np.mean([j[1]["right_wheel_joint"][1] for j in steady if "right_wheel_joint" in j[1] and j[1]["right_wheel_joint"][1] is not None] or [float("nan")]))
        return a, b, fwd, lat, wrap(b[6] - a[6]), vl, vr, o_a, o_b

    start_pose = last_pose()
    with node.lock:
        odom_start = node.odom[-1] if node.odom else None
    a, b, fwd, lat, dyaw, vl, vr, oa, ob = drive(0.15, 0.0, 3.0)
    expected = 0.15 * 3.0
    w_exp = 0.15 / 0.034
    odo = math.hypot(ob[1] - oa[1], ob[2] - oa[2]) if oa and ob else float("nan")
    ok = 0.9 * expected <= fwd <= 1.05 * expected and abs(lat) <= 0.02 and math.degrees(abs(dyaw)) <= 2 and vl > 0 and vr > 0 \
        and abs(vl - w_exp) <= 0.1 * w_exp and abs(vr - w_exp) <= 0.1 * w_exp and abs(odo - fwd) <= 0.05 * max(fwd, 1e-6)
    add("SIM-04", "Straight-line motion", "PASS" if ok else "FAIL",
        f"cmd v 0.15 m/s for 3 s: forward {fwd:.4f} m (expected {expected:.3f}, accept 90-105 %), lateral {lat * 1000:.1f} mm (<= 20), heading "
        f"change {math.degrees(dyaw):.2f} deg (<= 2); wheel joint velocities left {vl:.3f} / right {vr:.3f} rad/s (both positive = forward "
        f"rolling, expected {w_exp:.3f} +/- 10 %); odometry distance {odo:.4f} m vs ground truth (<= 5 %).")

    # ---- SIM-05: turn in place --------------------------------------------------------------------
    a, b, fwd, lat, dyaw, vl, vr, oa, ob = drive(0.0, 0.8, 3.0)
    expected = 0.8 * 3.0
    meas = dyaw if dyaw > 0 else dyaw + 2 * math.pi
    trans = math.hypot(b[1] - a[1], b[2] - a[2])
    wl_exp = -0.8 * 0.155 / 0.034
    ok = 0.85 * expected <= meas <= 1.05 * expected and trans <= 0.03 and vl < 0 < vr
    add("SIM-05", "Differential-drive turning in place", "PASS" if ok else "FAIL",
        f"cmd w 0.8 rad/s for 3 s: yaw change {math.degrees(meas):.1f} deg CCW (expected {math.degrees(expected):.1f}, accept 85-105 %; "
        f"positive = left turn as commanded), base_link translation {trans * 1000:.1f} mm (<= 30); wheel velocities left {vl:.2f} / right "
        f"{vr:.2f} rad/s (expected {wl_exp:.2f} / {-wl_exp:.2f}). The frictionless caster sphere does not impede turning.")

    # ---- SIM-06: combined --------------------------------------------------------------------------
    v, w, T = 0.10, 0.5, 4.0
    a, b, fwd, lat, dyaw, vl, vr, oa, ob = drive(v, w, T)
    R = v / w
    px = a[1] + R * (math.sin(a[6] + w * T) - math.sin(a[6]))
    py = a[2] - R * (math.cos(a[6] + w * T) - math.cos(a[6]))
    err = math.hypot(b[1] - px, b[2] - py)
    herr = abs(wrap(b[6] - (a[6] + w * T)))
    ok = err <= 0.05 and math.degrees(herr) <= 5
    add("SIM-06", "Combined translation and rotation", "PASS" if ok else "FAIL",
        f"cmd v 0.10 m/s, w 0.5 rad/s for 4 s (arc radius {R:.2f} m): final position {err * 1000:.1f} mm from the unicycle prediction "
        f"(<= 50, includes the coast-down after the stop command), heading error {math.degrees(herr):.2f} deg (<= 5).")

    # ---- SIM-07: sensor visibility ---------------------------------------------------------------------
    # Return to the start area is not needed: targets are evaluated from the CURRENT robot pose.
    wait_sim(1.0, twist(0, 0))
    with node.lock:
        scan = node.scan
    pose = last_pose()
    if scan is None:
        render = [ln for ln in glog.splitlines() if re.search(r"ogre|render|egl|gl", ln, re.I)][:5]
        add("SIM-07", "Simulated sensor visibility / artificial self-occlusion", "NOT TESTED",
            "no /scan received: the gpu_lidar rendering sensor did not run in this headless container ("
            + ("; ".join(render) or "no rendering log lines") + "). Geometric analysis: see OCC-* checks.")
    else:
        ranges = np.asarray(scan.ranges, float)
        ang = scan.angle_min + np.arange(len(ranges)) * scan.angle_increment
        self_hits = int(np.sum(np.isfinite(ranges) & (ranges < 0.30)))
        lx = pose[1] + 0.134 * math.cos(pose[6])
        ly = pose[2] + 0.134 * math.sin(pose[6])
        res = []
        good = True
        for name, (cx, cy) in {"target_front": (1.5, 0.0), "target_left": (0.134, 1.5), "target_rear_right": (-1.0, -1.0)}.items():
            d = math.hypot(cx - lx, cy - ly)
            bearing = wrap(math.atan2(cy - ly, cx - lx) - pose[6])
            exp_r = d - 0.05
            idx = int(np.argmin(np.abs(np.vectorize(wrap)(ang - bearing))))
            win = ranges[max(0, idx - 3): idx + 4]
            got = float(np.nanmin(np.where(np.isfinite(win), win, np.nan))) if np.any(np.isfinite(win)) else float("nan")
            ok_t = abs(got - exp_r) <= 0.03
            good &= ok_t
            res.append(f"{name} bearing {math.degrees(bearing):+.1f} deg expected {exp_r:.3f} m measured {got:.3f} m")
        ok = scan.header.frame_id == "laser_frame" and self_hits == 0 and good
        add("SIM-07", "Simulated sensor visibility / artificial self-occlusion", "PASS" if ok else "FAIL",
            f"/scan frame_id '{scan.header.frame_id}', {len(ranges)} beams; returns closer than 0.30 m (robot self-hits): {self_hits} "
            f"(expected 0 - the scan plane at z 0.218 m is clear of all URDF geometry); targets: " + "; ".join(res)
            + " (accept +/- 30 mm). Cameras: the repository defines no simulated OAK-D / MLX90640 sensors, so camera occlusion is "
              "assessed geometrically (OCC-oakd_rgb/stereo, OCC-thermal), not in Gazebo.")

    # ---- SIM-08: TF / joint states / odometry -------------------------------------------------------
    wait_sim(1.0, twist(0, 0))
    with node.lock:
        tf, tfs = dict(node.tf), dict(node.tf_static)
        end_pose = node.pose[-1]
        odom_end = node.odom[-1] if node.odom else None
        moved = [j for j in node.joints if "left_wheel_joint" in j[1]]
    parents = {}
    for src in (tf, tfs):
        for child, ps in src.items():
            parents.setdefault(child, set()).update(ps)
    multi = {c: sorted(p) for c, p in parents.items() if len(p) > 1}
    need = {"base_link": "odom", "left_wheel": "base_link", "right_wheel": "base_link", "chassis": "base_link", "base_footprint": "base_link",
            "laser_frame": "chassis"}
    missing = [f"{c}<-{p}" for c, p in need.items() if p not in parents.get(c, set())]
    jpos = (moved[0][1]["left_wheel_joint"][0], moved[-1][1]["left_wheel_joint"][0]) if moved else (None, None)
    gt = math.hypot(end_pose[1] - start_pose[1], end_pose[2] - start_pose[2])
    od = math.hypot(odom_end[1] - odom_start[1], odom_end[2] - odom_start[2]) if odom_start and odom_end else float("nan")
    yaw_gt = wrap(end_pose[6] - start_pose[6])
    yaw_od = wrap(odom_end[3] - odom_start[3]) if odom_start and odom_end else float("nan")
    pubs = node.count_publishers("/tf")
    ok = not multi and not missing and jpos[0] is not None and abs(jpos[1] - jpos[0]) > 1.0 and abs(od - gt) <= 0.03 \
        and abs(math.degrees(wrap(yaw_od - yaw_gt))) <= 3
    add("SIM-08", "TF, joint states and odometry consistency", "PASS" if ok else "FAIL",
        f"every TF child has exactly one parent (conflicts: {multi or 'none'}); required edges missing: {missing or 'none'}; /tf publishers "
        f"{pubs} (robot_state_publisher: wheel joints; Gazebo diff drive via bridge: odom->base_link - disjoint child frames); left wheel "
        f"joint position changed {jpos[0]:.2f} -> {jpos[1]:.2f} rad; net displacement odometry {od:.4f} m vs ground truth {gt:.4f} m "
        f"(<= 30 mm), heading odometry {math.degrees(yaw_od):.2f} vs ground truth {math.degrees(yaw_gt):.2f} deg (<= 3). On the robot the "
        "EKF owns odom->base_link; the simulation publishes it from the diff-drive system instead (no duplicate publisher).")

    node.destroy_node()
    rclpy.shutdown()


if __name__ == "__main__":
    status = 0
    try:
        main()
    except Exception as exc:  # noqa: BLE001 - record harness failures
        import traceback
        traceback.print_exc()
        checks.append({"id": "SIM-HARNESS", "title": "Simulation harness", "status": "FAIL", "detail": f"{type(exc).__name__}: {exc}"})
        status = 1
    finally:
        stop_all()
        env = {}
        try:
            env = {"gazebo": subprocess.run(["ign", "gazebo", "--versions"], capture_output=True, text=True, timeout=30).stdout.strip(),
                   "ros_gz_sim": subprocess.run(["dpkg-query", "-W", "-f=${Version}", "ros-humble-ros-gz-sim"], capture_output=True, text=True).stdout.strip(),
                   "physics": "DART (Fortress default), 1 ms step, real-time factor 1",
                   "rendering": "ogre2 headless (EGL)", "ros": "ROS 2 Humble (billiebot-sim = billiebot-dev + ros_gz)"}
        except Exception:  # noqa: BLE001
            pass
        json.dump({"environment": env, "checks": checks}, open(os.path.join(OUT, "results.json"), "w"), indent=1)
    raise SystemExit(status)
