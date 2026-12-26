"""Do any drawn parts cut through each other?  python3 video/check_parts.py   (about a minute, no rendering)
Tests every pair of meshes at many crank angles, on the finished engine and the one-cylinder machine.
Pairs in JOINTS are meant to touch: pressed, bolted or sliding fits."""
import os
import re
import sys
import numpy as np
import bpy  # noqa: F401  (gives mathutils)
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scene  # noqa: E402
import shots  # noqa: E402

JOINTS = {frozenset(x.split()) for x in (
    "rod throw", "rod piston", "throw flywheel", "throw crank_pulley", "cam cam_pulley", "throw throw", "cam cam",
    "bucket cam", "bucket valve", "spring bucket", "spring head", "head guide", "head plug", "head lug", "lug plug", "lug guide", "lug_s guide", "lug head_s", "lug_s head_s", "lug_s plug", "head stub", "head trumpet",
    "guide stub", "block block", "block head", "block case", "case case", "case sump", "head head", "sump feet", "roller roller_hub",
    "roller_hub block", "roller_hub tube", "roller_hub case", "guide valve", "stand shells", "stand tube", "cap tube", "cap plug_s", "head_s tube",
    "block plug", "tube plug", "belt crank_pulley", "belt cam_pulley", "belt roller", "case throw", "guide spring", "water block")}


def kind(n):
    n = re.sub(r"_(intake|exhaust)", "", n)
    return n if n in ("head_s", "plug_s", "lug_s") else re.sub(r"\d$", "", n)


def tree(o):
    m = o.matrix_world
    return BVHTree.FromPolygons([m @ v.co for v in o.data.vertices], [p.vertices[:] for p in o.data.polygons])


def test(S, states, label):
    bad, joints = {}, set()
    still = {}
    for st in states:
        S.pose(st)
        S.sc.view_layers[0].update()
        obs = [o for n, o in S.P.items() if n in st["parts"] and n not in ("jet", "blast")]
        box, tr = {}, {}
        for o in obs:
            key = (o.name, tuple(np.round([v for r in o.matrix_world for v in r], 6))) if o.name != "belt" else None
            if key not in still:
                still[key] = tree(o)
            tr[o.name] = still[key]
            c = np.array([(o.matrix_world @ Vector(q))[:] for q in o.bound_box])
            box[o.name] = c.min(0), c.max(0)
        names = list(tr)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                if (box[a][0] > box[b][1]).any() or (box[b][0] > box[a][1]).any():
                    continue
                k = frozenset((kind(a).replace("head_s", "head_s"), kind(b)))
                k2 = frozenset(x.replace("head_s", "head").replace("plug_s", "plug") for x in k)
                n = len(tr[a].overlap(tr[b]))
                if n and (k in JOINTS or k2 in JOINTS or (len(k) == 1 and k in JOINTS)):
                    joints.add(k)
                elif n:
                    q = bad.setdefault((a, b), [0, []])
                    q[0] = max(q[0], n)
                    q[1].append(round(float(st["theta"])))
    print(f"{label}: {len(states)} positions, {len(joints)} kinds of joint, {len(bad)} unwanted crossings")
    for (a, b), (n, th) in bad.items():
        print("   ", a, "x", b, n, "faces, theta", th[:6])
    return bad


if __name__ == "__main__":
    JOINTS |= {frozenset([x]) for x in ("throw", "cam", "block", "case", "head")}
    S = scene.Scene()
    c = shots.LOOP
    full = [dict(theta=t, parts=shots.on(shots.FULL), gas={}, cam=c) for t in np.arange(0, 720, 22.5)]
    one = [dict(theta=t, parts=shots.on(shots.ONE_D), gas={}, cam=c, fly_x=shots.FLY_X1) for t in np.arange(0, 720, 22.5)]
    lid = [dict(theta=t, parts=shots.on(shots.ONE_B + ["flywheel"]), gas={}, cam=c, fly_x=shots.FLY_X1) for t in np.arange(0, 360, 22.5)]
    early = [shots.state(f) for f in range(shots.frames_of("early")[0], shots.frames_of("weak")[1], 5)]
    bad = [test(S, *x) for x in ((full, "finished engine"), (one, "one-cylinder machine"), (lid, "with the plain lid"), (early, "valve opened early"))]
    sys.exit(any(bad))
