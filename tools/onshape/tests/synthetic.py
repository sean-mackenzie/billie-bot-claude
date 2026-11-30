"""Synthetic Onshape responses with the structure verified against the live API.

These are NOT recorded API responses (raw responses are never committed). They reproduce the
schema features the pipeline depends on, with BillieBot-like geometry and deliberately awkward
details: wheel hubs and wheels at arbitrary spin angles, a nested caster sub-assembly, sensors
mounted at angles, a material-based part, owner-confirmed override masses (PD board, two hubs),
both named chassis plates (with B-rep face boxes) and NO NoIR camera (excluded hardware, D-2).
"""

from __future__ import annotations

import copy
import math
from typing import Any

import numpy as np

from billiebot_onshape.fetch import ElementRef, PartKey, RawData
from billiebot_onshape.urls import OnshapeRef

DID = "0123456789abcdef01234567"
VID = "89abcdef0123456789abcdef"
EID = "fedcba9876543210fedcba98"
PEID = "00112233445566778899aabb"   # part studio
SEID = "aabbccddeeff001122334455"   # caster sub-assembly element
MM = 0.001


def rx(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], float)


def ry(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], float)


def rz(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], float)


def T16(R=np.eye(3), t_mm=(0, 0, 0)) -> list[float]:
    T = np.eye(4)
    T[:3, :3] = R
    T[:3, 3] = np.asarray(t_mm, float) * MM
    return [float(v) for v in T.reshape(-1)]  # row-major, metres


def cs(origin_mm, x, z) -> dict[str, Any]:
    x, z = np.asarray(x, float), np.asarray(z, float)
    return {"origin": [v * MM for v in origin_mm], "xAxis": x.tolist(), "yAxis": np.cross(z, x).tolist(), "zAxis": z.tolist()}


# (instance id, name, part id, transform, mass kg or None, bbox mm (low, high), material density or None)
PARTS = [
    ("Ichassis", "BillieBot - Chassis Base 3D Print <1>", "Pchassis", T16(rz(math.pi / 2), (120, 0, 20)), 0.300, ((-135, -160, 0), (135, 160, 4)), None),
    ("Itop", "BillieBot - Chassis Top - Center Piece <1>", "Ptop", T16(rz(math.pi / 2), (47.5, 0, 144)), 0.120, ((-122.5, -152.5, 0), (122.5, 80, 4)), None),
    ("Ipd", "GeekPi PD Board <1>", "Ppd", T16(np.eye(3), (60, 40, 30)), 0.060, ((-20, -25, 0), (20, 25, 10)), None),
    ("Ihub1", "JGA25_ShaftMount <1>", "Phub", T16(rx(math.pi / 2) @ rz(math.radians(37)), (0, 149, 0)), 0.030, ((-6, -6, -9), (6, 6, 9)), None),
    ("Ihub2", "JGA25_ShaftMount <2>", "Phub", T16(rx(-math.pi / 2) @ rz(math.radians(-81)), (0, -149, 0)), 0.030, ((-6, -6, -9), (6, 6, 9)), None),
    ("Iwheel1", "JGA25_Wheel <1>", "Pwheel", T16(rx(math.pi / 2) @ rz(math.radians(35)), (0, 156.5, 0)), 0.034, ((-34, -34, -11.5), (34, 34, 14.5)), None),
    ("Iwheel2", "JGA25_Wheel <2>", "Pwheel", T16(rx(-math.pi / 2) @ rz(math.radians(121)), (0, -156.5, 0)), 0.034, ((-34, -34, -11.5), (34, 34, 14.5)), None),
    ("Ilidar", "RPLidar_A1 <1>", "Plidar", T16(rz(-math.pi / 2), (134, 0, 197)), 0.170, ((-35, -35, -25), (35, 64.75, 29.5)), None),
    ("Ioakd", "OAK-D Lite <1>", "Poakd", T16(ry(math.radians(5)) @ rz(math.pi / 2), (255, 0, 101.5)), 0.061, ((-45.5, -14, 0), (45.5, 3.5, 28)), None),
    ("Itherm", "MLX90640 <1>", "Ptherm", T16(ry(math.radians(5)) @ np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0]], float), (257, 0, 148)), 0.0035, ((-12, -9, 0), (13.7, 8.7, 15.75)), None),
    ("Imic", "reSpeaker <1>", "Pmic", T16(rz(math.pi / 2), (97.5, 0, 150)), 0.178, ((-53.5, -53.5, 0), (53.5, 53.5, 18.5)), None),
    ("Iimu", "IMU <1>", "Pimu", T16(rz(-math.pi / 2), (161.5, -99, 24)), 0.005, ((-16, -13.5, 0), (16, 13.5, 7.2)), None),
    ("Ispacer", "M5_Spacer_10mmOD_120mmLong <1>", "Pspacer", T16(np.eye(3), (-25, 115, 24)), None, ((-5, -5, 0), (5, 5, 120)), 2720.0),
]

SUB_PARTS = [  # inside the caster sub-assembly (element SEID); transforms are root-relative
    ("Imount", "Caster_WheelMount <1>", "Pmount", T16(np.array([[0, -1, 0], [-1, 0, 0], [0, 0, -1]], float), (240, 0, 1)), 0.018, ((-18.75, -16.25, 0), (18.75, 16.25, 27)), None),
    ("Icw", "Caster_Wheel <1>", "Pcw", T16(np.array([[0, 1, 0], [0, 0, -1], [-1, 0, 0]], float), (240, 0, -22)), 0.018, ((-12, -12, -11), (12, 12, 11)), None),
]
SUB_INSTANCE = ("Isub", "SubAssm_CasterWheel <1>", T16(np.array([[0, -1, 0], [-1, 0, 0], [0, 0, -1]], float), (240, 0, 1)))

CONNECTORS = [  # (name, owner path, cs)
    ("frame_base_link", [], cs((0, 0, 0), (1, 0, 0), (0, 0, 1))),
    ("frame_chassis", [], cs((0, 0, 0), (1, 0, 0), (0, 0, 1))),
    ("frame_base_footprint", [], cs((0, 0, -34), (1, 0, 0), (0, 0, 1))),
    ("mount_chassis_axle_midpoint", ["Ichassis"], cs((0, 120, 4), (0, -1, 0), (0, 0, 1))),
    ("datum_left_axle", ["Ihub1"], cs((0, 0, -6), (1, 0, 0), (0, 0, -1))),
    ("datum_right_axle", ["Ihub2"], cs((0, 0, -6), (1, 0, 0), (0, 0, -1))),
    ("frame_left_wheel", ["Ihub1"], cs((0, 0, -6), (1, 0, 0), (0, 0, -1))),
    ("frame_right_wheel", ["Ihub2"], cs((0, 0, -6), (1, 0, 0), (0, 0, -1))),
    ("frame_caster_wheel", ["Isub", "Imount"], cs((0, 0, 23), (0, -1, 0), (0, 0, -1))),
    ("frame_laser_frame", ["Ilidar"], cs((0, 0, 21), (0, 1, 0), (0, 0, 1))),
    ("frame_oakd_link", ["Ioakd"], cs((0, -7.25, 19), (0, -1, 0), (0, 0, 1))),
    ("frame_oakd_link_optical", ["Ioakd"], cs((0, -7.25, 19), (-1, 0, 0), (0, -1, 0))),
    ("frame_oakd_left_optical", ["Ioakd"], cs((37.5, -7.25, 19), (-1, 0, 0), (0, -1, 0))),
    ("frame_oakd_right_optical", ["Ioakd"], cs((-37.5, -7.25, 19), (-1, 0, 0), (0, -1, 0))),
    ("frame_thermal_link", ["Itherm"], cs((0, 0, 4.3), (0, 0, 1), (0, 1, 0))),
    ("frame_thermal_link_optical", ["Itherm"], cs((0, 0, 4.3), (-1, 0, 0), (0, 0, 1))),
    ("frame_imu_link", ["Iimu"], cs((0, 0, 1.6), (1, 0, 0), (0, 0, 1))),
    ("frame_mic_link", ["Imic"], cs((0, 0, 16.5), (0, -1, 0), (0, 0, 1))),
    ("frame_mic_0", ["Imic"], cs((32.5, -32.5, 16.5), (0, -1, 0), (0, 0, 1))),
    ("frame_mic_1", ["Imic"], cs((32.5, 32.5, 16.5), (0, -1, 0), (0, 0, 1))),
    ("frame_mic_2", ["Imic"], cs((-32.5, 32.5, 16.5), (0, -1, 0), (0, 0, 1))),
    ("frame_mic_3", ["Imic"], cs((-32.5, -32.5, 16.5), (0, -1, 0), (0, 0, 1))),
]

MATES = [  # (name, type, entity paths)
    ("mate_chassis_to_base", "FASTENED", [[], ["Ichassis"]]),
    ("SM left", "CYLINDRICAL", [["Ihub1"], ["Ichassis"]]),
    ("SM right", "CYLINDRICAL", [["Ihub2"], ["Ichassis"]]),
    ("dof_left_wheel", "REVOLUTE", [["Iwheel1"], ["Ihub1"]]),
    ("dof_right_wheel", "REVOLUTE", [["Iwheel2"], ["Ihub2"]]),
    ("mate_caster", "FASTENED", [["Isub", "Imount"], ["Ichassis"]]),
    ("mate_lidar", "FASTENED", [["Ilidar"], ["Ichassis"]]),
    ("mate_oakd", "FASTENED", [["Ioakd"], ["Ichassis"]]),
    ("mate_thermal", "FASTENED", [["Itherm"], ["Ichassis"]]),
    ("mate_mic", "FASTENED", [["Imic"], ["Ichassis"]]),
    ("mate_imu", "FASTENED", [["Iimu"], ["Ichassis"]]),
    ("mate_spacer", "FASTENED", [["Ispacer"], ["Ichassis"]]),
    ("mate_top", "FASTENED", [["Itop"], ["Ichassis"]]),
    ("mate_pd", "FASTENED", [["Ipd"], ["Ichassis"]]),
]


def _instance(iid, name, pid=None, typ="Part", element=PEID):
    inst = {"id": iid, "name": name, "type": typ, "documentId": DID, "elementId": element, "configuration": "default",
            "suppressed": False, "isStandardContent": False}
    if pid:
        inst["partId"] = pid
    return inst


def _mate(name, typ, paths, fid):
    ents = [{"matedOccurrence": p, "mateConnectorCS": cs((0, 0, 0), (1, 0, 0), (0, 0, 1)),
             "matedCS": cs((0, 0, 0), (1, 0, 0), (0, 0, 1))} for p in paths]
    return {"id": fid, "featureType": "mate", "suppressed": False,
            "featureData": {"name": name, "mateType": typ, "matedEntities": ents, "mateLimits": {}}}


def box_inertia(m, low_mm, high_mm):
    d = (np.asarray(high_mm, float) - np.asarray(low_mm, float)) * MM
    return np.diag([m * (d[1] ** 2 + d[2] ** 2) / 12, m * (d[0] ** 2 + d[2] ** 2) / 12, m * (d[0] ** 2 + d[1] ** 2) / 12])


def assembly_definition() -> dict[str, Any]:
    root_instances = [_instance(i, n, p) for i, n, p, *_ in PARTS]
    root_instances.append(_instance(SUB_INSTANCE[0], SUB_INSTANCE[1], typ="Assembly", element=SEID))
    occurrences = [{"path": [i], "transform": t, "fixed": False, "hidden": False} for i, _, _, t, *_ in PARTS]
    occurrences.append({"path": [SUB_INSTANCE[0]], "transform": SUB_INSTANCE[2], "fixed": False, "hidden": False})
    occurrences += [{"path": [SUB_INSTANCE[0], i], "transform": t, "fixed": False, "hidden": False} for i, _, _, t, *_ in SUB_PARTS]
    features = [{"id": f"Fmc{k}", "featureType": "mateConnector", "suppressed": False,
                 "featureData": {"name": n, "occurrence": o, "mateConnectorCS": c}} for k, (n, o, c) in enumerate(CONNECTORS)]
    features += [_mate(n, t, p, f"Fm{k}") for k, (n, t, p) in enumerate(MATES)]
    sub = {
        "documentId": DID, "elementId": SEID, "configuration": "default", "fullConfiguration": "default", "isRigid": False,
        "instances": [_instance(i, n, p) for i, n, p, *_ in SUB_PARTS],
        "features": [
            _mate("Fastened 1", "FASTENED", [[], ["Imount"]], "Fs1"),
            _mate("Cylindrical 1", "CYLINDRICAL", [["Icw"], ["Imount"]], "Fs2"),
            {"id": "Fs3", "featureType": "mateConnector", "suppressed": False,
             "featureData": {"name": "Mate connector 1", "occurrence": [], "mateConnectorCS": cs((0, 0, 0), (1, 0, 0), (0, 0, 1))}},
        ],
    }
    parts = []
    for _, _, pid, *_ in PARTS + SUB_PARTS:
        if all(p["partId"] != pid for p in parts):
            parts.append({"documentId": DID, "elementId": PEID, "partId": pid, "configuration": "default", "fullConfiguration": "default",
                          "isStandardContent": False, "bodyType": "solid", "documentMicroversion": "0" * 24})
    return {"rootAssembly": {"documentId": DID, "elementId": EID, "configuration": "default", "instances": root_instances,
                             "occurrences": occurrences, "features": features, "patterns": [], "parametricInstances": []},
            "subAssemblies": [sub], "parts": parts, "partStudioFeatures": []}


def _part_rows():
    rows = {}
    for _, name, pid, _, mass, bbox, density in PARTS + SUB_PARTS:
        rows[pid] = (name, mass, bbox, density)
    return rows


def mass_bulk(override: bool) -> dict[str, Any]:
    bodies = {}
    for pid, (name, mass, (low, high), density) in _part_rows().items():
        low_a, high_a = np.asarray(low, float), np.asarray(high, float)
        vol = float(np.prod((high_a - low_a) * MM))
        if density is not None:
            m = density * vol
        else:
            m = (mass if (override and mass is not None) else 0.0)
        centroid = ((low_a + high_a) / 2 * MM).tolist()
        inertia = box_inertia(m, low, high).reshape(-1).tolist()
        bodies[pid] = {"mass": [m, m, m], "volume": [vol, vol, vol], "centroid": centroid * 3, "inertia": inertia * 3,
                       "hasMass": m > 0, "massMissingCount": 0 if m > 0 else 1, "periphery": [0, 0, 0]}
    return {"bodies": bodies, "microversionId": "0" * 24}


def metadata() -> dict[str, Any]:
    items = []
    for pid, (name, mass, _, density) in _part_rows().items():
        props = [{"name": "Name", "value": name.rsplit(" <", 1)[0]}]
        if density is not None:
            props.append({"name": "Material", "value": {"displayName": "Aluminum - 6061", "id": "Aluminum - 6061",
                                                         "properties": [{"name": "DENS", "value": str(density), "units": "kg/m^3"}]}})
            props.append({"name": "Mass", "value": {"computed": 0.0255, "useOverride": False}})
        elif mass is not None:
            props.append({"name": "Material", "value": None})
            props.append({"name": "Mass", "value": {"computed": 0.0, "override": mass, "useOverride": True}})
            props.append({"name": "Center of mass", "value": {"override": [0, 0, 0], "useOverride": False}})
        else:
            props.append({"name": "Material", "value": None})
            props.append({"name": "Mass", "value": None, "computedPropertyError": "No material assigned."})
        items.append({"partId": pid, "properties": props})
    return {"items": items, "next": None}


def bboxes() -> dict[PartKey, dict[str, Any]]:
    out = {}
    for pid, (_, _, (low, high), _) in _part_rows().items():
        out[PartKey(DID, PEID, pid, "default")] = {"lowX": low[0] * MM, "lowY": low[1] * MM, "lowZ": low[2] * MM,
                                                   "highX": high[0] * MM, "highY": high[1] * MM, "highZ": high[2] * MM}
    return out


def body_details(radius_mm: float, origin_z_mm: float) -> dict[str, Any]:
    def cyl(r, oz, az=-1.0):
        return {"surface": {"type": "CYLINDER", "radius": r * MM, "axis": {"x": 0.0, "y": 0.0, "z": az},
                            "origin": {"x": 0.0, "y": 0.0, "z": oz * MM}}}
    return {"bodies": [{"id": "b", "type": "SOLID", "faces": [cyl(radius_mm, origin_z_mm), cyl(radius_mm * 0.7, origin_z_mm),
                                                              cyl(2.0, -23.5, 1.0), {"surface": {"type": "PLANE"}}]}]}


def plate_body_details(low_mm, high_mm) -> dict[str, Any]:
    """Body details of a plate: planar top/bottom faces and four planar edges whose face boxes span the part box."""
    lo, hi = np.asarray(low_mm, float) * MM, np.asarray(high_mm, float) * MM

    def face(a, b):
        return {"surface": {"type": "PLANE"}, "box": {"minCorner": dict(zip("xyz", map(float, a))), "maxCorner": dict(zip("xyz", map(float, b)))}}
    faces = [face([lo[0], lo[1], lo[2]], [hi[0], hi[1], lo[2]]), face([lo[0], lo[1], hi[2]], [hi[0], hi[1], hi[2]]),
             face([lo[0], lo[1], lo[2]], [lo[0], hi[1], hi[2]]), face([hi[0], lo[1], lo[2]], [hi[0], hi[1], hi[2]]),
             face([lo[0], lo[1], lo[2]], [hi[0], lo[1], hi[2]]), face([lo[0], hi[1], lo[2]], [hi[0], hi[1], hi[2]])]
    return {"bodies": [{"id": "b", "type": "SOLID", "faces": faces}]}


def assembly_mass_for(raw: RawData) -> dict[str, Any]:
    """Onshape assembly mass properties consistent with the parts (tensor about the COM, global axes)."""
    from billiebot_onshape.assembly import AssemblyModel
    from billiebot_onshape.mass import combine, transform_body

    model = AssemblyModel.from_definition(raw.assembly)
    bulk = next(iter(raw.mass_override.values()))["bodies"]
    bodies = []
    for occ in model.part_occurrences():
        b = bulk.get(occ.instance.part_id)
        if b is None or not b["hasMass"] or occ.T is None:
            continue
        bodies.append(transform_body(b["mass"][0], np.asarray(b["centroid"][:3]), np.asarray(b["inertia"][:9]).reshape(3, 3), occ.T))
    tot = combine(bodies)
    return {"mass": [tot.mass] * 3, "centroid": tot.com.tolist() * 3, "inertia": tot.inertia.reshape(-1).tolist() * 3, "massMissingCount": 0}


def raw_data(mutate=None) -> RawData:
    ref = OnshapeRef("https://cad.onshape.com", DID, "v", VID, EID)
    asm = assembly_definition()
    if mutate:
        asm = mutate(copy.deepcopy(asm)) or asm
    el = ElementRef(DID, "v", VID, PEID, "default")
    raw = RawData(ref=ref, version_info={"name": "Synthetic v1", "createdAt": "2026-01-01T00:00:00Z", "microversion": "0" * 24},
                  assembly=asm, api_version="v17")
    raw.mass_override[el] = mass_bulk(True)
    raw.mass_plain[el] = mass_bulk(False)
    raw.metadata[el] = metadata()
    raw.bbox = bboxes()
    raw.body_details[PartKey(DID, PEID, "Pwheel", "default")] = body_details(34.0, 14.5)
    raw.body_details[PartKey(DID, PEID, "Pcw", "default")] = body_details(12.0, 6.0)
    raw.body_details[PartKey(DID, PEID, "Pchassis", "default")] = plate_body_details((-135, -160, 0), (135, 160, 4))
    raw.body_details[PartKey(DID, PEID, "Ptop", "default")] = plate_body_details((-122.5, -152.5, 0), (122.5, 80, 4))
    raw.assembly_mass = assembly_mass_for(raw)
    return raw
