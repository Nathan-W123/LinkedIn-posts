"""Every part of the engine as a mesh, built from src.engine dimensions.

Modelled in mm, stored at 1 unit = 100 mm. Each object's origin sits on its own axis of motion, so
scene.pose() only sets location / rotation / scale. The camera side is -Y: the block is cut open at
y = CUT_BLOCK and the head at y = 0; cut faces get the cream "section" material.
"""
import os
import sys
import bpy
import bmesh
import numpy as np
from mathutils import Matrix
from scipy.spatial import ConvexHull

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from src import engine as e  # noqa: E402

S = 0.01                                  # mm to scene units
CUT_BLOCK = -28.0                         # section plane of the cylinder block
R = e.BORE / 2
TUBE_R = 54.0                             # outer radius of the free-standing first tube
LINER_R = R + e.CYL_WALL
JZ = e.WATER_JACKET_Z
PORT_R = 13.0
GUIDE_Z = (252.0, 278.0)
SPRING_Z0 = 274.0
SPRING_L = e.VALVE_SEAT_Z + e.VALVE_L - SPRING_Z0 - 0.5
IN_PATH = [(0, 229.5), (0, 238), (4, 248), (14, 256), (32, 265), (62, 280)]
IN_STUB = [(62, 280), (78, 288), (94, 297), (104, 304)]
EX_PATH = [(0, 229.5), (0, 240), (-5, 250), (-17, 257.5), (-34, 259), (-52, 254), (-68, 246)]
CAP_TOP = e.ROOF_Z + 15.0
TOWER_W = 12.0
PLUG = (1.5, -17.0)                       # spark plug from the cylinder axis: on the open side, between the valves
FLY_HUB = e.FLYWHEEL_X - (e.CYL_X[3] + 62.0)      # flywheel centre to the end of the crank
FLY_X1 = e.CYL_X[0] + 62.0 + FLY_HUB              # flywheel behind cylinder 1 alone


# ------------------------------------------------------------------ mesh tools
def raw(name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in np.asarray(verts, float)], [], [tuple(int(i) for i in f) for f in faces])
    me.validate()
    return me


def grid_faces(n, m, closed_n=True, closed_m=True):
    """Quads for m rings of n points."""
    f = []
    for j in range(m if closed_m else m - 1):
        for i in range(n if closed_n else n - 1):
            a, b = j * n + i, j * n + (i + 1) % n
            c, d = ((j + 1) % m) * n + (i + 1) % n, ((j + 1) % m) * n + i
            f.append((a, b, c, d))
    return f


def lathe(profile, seg=96, axis="Z"):
    """Closed (r, h) profile, listed so the outside is on the right going up. r = 0 points become poles."""
    p = np.array(profile, float)
    t = np.arange(seg) * 2 * np.pi / seg
    verts, idx = [], []
    for r, h in p:
        if r < 1e-6:
            idx.append([len(verts)] * seg)
            verts.append((0, 0, h))
        else:
            idx.append(list(range(len(verts), len(verts) + seg)))
            verts += [(r * np.cos(a), r * np.sin(a), h) for a in t]
    faces = []
    m = len(p)
    for j in range(m):
        k = (j + 1) % m
        for i in range(seg):
            q = [idx[j][i], idx[j][(i + 1) % seg], idx[k][(i + 1) % seg], idx[k][i]]
            q = [v for n, v in enumerate(q) if v not in q[:n]]
            if len(q) >= 3:
                faces.append(q)
    v = np.array(verts)
    if axis == "X":                       # h runs along X
        v = np.stack([v[:, 2], v[:, 0], v[:, 1]], 1)
    return clean(raw("l", v, faces))


def extrude(outline, lo, hi, axis="X"):
    """Closed 2D outline pushed along an axis. X: (y, z); Y: (x, z); Z: (x, y)."""
    o = np.array(outline, float)
    n = len(o)
    a, b = np.full(n, float(lo)), np.full(n, float(hi))
    st = {"X": lambda h: np.stack([h, o[:, 0], o[:, 1]], 1),
          "Y": lambda h: np.stack([o[:, 0], h, o[:, 1]], 1),
          "Z": lambda h: np.stack([o[:, 0], o[:, 1], h], 1)}[axis]
    f = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    f += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return clean(raw("x", np.concatenate([st(a), st(b)]), f))


def box(x, y, z):
    return extrude([(x[0], y[0]), (x[1], y[0]), (x[1], y[1]), (x[0], y[1])], z[0], z[1], "Z")


def cyl(r, lo, hi, axis="Z", c=(0, 0), seg=96):
    t = np.arange(seg) * 2 * np.pi / seg
    return extrude(np.stack([c[0] + r * np.cos(t), c[1] + r * np.sin(t)], 1), lo, hi, axis)


def sweep(path, radius, seg=40, x=0.0, inner=None):
    """Round tube along a (y, z) path; radius is a number or a list per point. inner gives a pipe wall."""
    P = np.array(path, float)
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
    n = 40
    u = np.linspace(0, s[-1], n)
    from scipy.interpolate import PchipInterpolator, CubicSpline
    c = CubicSpline(s, P)(u)
    d = np.gradient(c, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]

    def rings(rad):
        r = np.full(n, float(rad)) if np.isscalar(rad) else PchipInterpolator(np.linspace(0, s[-1], len(rad)), rad)(u)
        t = np.arange(seg) * 2 * np.pi / seg
        out = []
        for k in range(n):
            nrm = np.array([-d[k, 1], d[k, 0]])
            out.append(np.stack([x + r[k] * np.cos(t), c[k, 0] + r[k] * np.sin(t) * nrm[0],
                                 c[k, 1] + r[k] * np.sin(t) * nrm[1]], 1))
        return out
    o = rings(radius)
    if inner is None:
        f = grid_faces(seg, n, True, False) + [tuple(range(seg)), tuple(range(n * seg - 1, (n - 1) * seg - 1, -1))]
        return clean(raw("s", np.concatenate(o), f))
    i = rings(inner)[::-1]
    return clean(raw("s", np.concatenate(o + i), grid_faces(seg, 2 * n, True, True)))


def clean(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    return me


def _eval(me, *mods):
    """Mesh after modifiers; mods are (type, {attr: value})."""
    o = bpy.data.objects.new("tmp", me)
    bpy.context.scene.collection.objects.link(o)
    for t, kw in mods:
        m = o.modifiers.new(t, t)
        for k, v in kw.items():
            setattr(m, k, v)
    dg = bpy.context.evaluated_depsgraph_get()
    out = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    bpy.data.objects.remove(o)
    return out


def boolean(a, cutters, op="DIFFERENCE"):
    for c in cutters:
        co = bpy.data.objects.new("c", c)
        bpy.context.scene.collection.objects.link(co)
        co.hide_render = True
        a = _eval(a, ("BOOLEAN", dict(operation=op, object=co, solver="MANIFOLD")))
        bpy.data.objects.remove(co)
    return a


def bevel(me, w, seg=2, angle=35):
    if not w:
        return me
    return _eval(me, ("BEVEL", dict(width=w, segments=seg, limit_method="ANGLE", angle_limit=np.radians(angle),
                                    use_clamp_overlap=True, miter_outer="MITER_ARC")))


def join(meshes, slots=None):
    """One mesh from several; slots gives each piece's material slot."""
    bm = bmesh.new()
    for k, me in enumerate(meshes):
        n = len(bm.faces)
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        if slots is not None:
            for f in bm.faces[n:]:
                f.material_index = slots[k]
    out = bpy.data.meshes.new("j")
    bm.to_mesh(out)
    bm.free()
    return out


def section(me, axis, value, slot, sign=-1, tol=0.35):
    """Paint the flat faces lying on a cut plane."""
    for p in me.polygons:
        if abs(p.center[axis] - value) < tol and p.normal[axis] * sign > 0.95:
            p.material_index = slot
    return me


def add(name, me, mats, smooth=32, parent=None):
    """Finished object from a mm mesh."""
    me.transform(Matrix.Scale(S, 4))
    me.name = name
    slot = np.zeros(len(me.polygons), int)
    me.polygons.foreach_get("material_index", slot)
    me.materials.clear()                              # this resets the slots
    for m in mats:
        me.materials.append(m)
    me.polygons.foreach_set("material_index", slot)
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    me.set_sharp_from_angle(angle=np.radians(smooth))
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def copy(name, src):
    o = bpy.data.objects.new(name, src.data)
    bpy.context.scene.collection.objects.link(o)
    return o


def rot2(p, deg):
    a = np.radians(deg)
    p = np.asarray(p, float)
    return np.stack([p[:, 0] * np.cos(a) - p[:, 1] * np.sin(a), p[:, 0] * np.sin(a) + p[:, 1] * np.cos(a)], 1)


def circle(r, c=(0, 0), n=72):
    t = np.arange(n) * 2 * np.pi / n
    return np.stack([c[0] + r * np.cos(t), c[1] + r * np.sin(t)], 1)


def hexbolt(r, h, axis="X", at=(0, 0, 0)):
    """Bolt head with a washer, growing along +axis from at."""
    t = np.arange(6) * np.pi / 3
    a = bevel(extrude(np.stack([r * np.cos(t), r * np.sin(t)], 1), h * 0.25, h, axis), r * 0.12, 1)
    w = bevel(cyl(r * 1.35, 0, h * 0.25, axis, seg=32), 0.2, 1)
    m = join([a, w])
    m.transform(Matrix.Translation(at))
    return m


# ------------------------------------------------------------------- the parts
def web_outline():
    """Crank web: rounded round the pin, wide counterweight opposite. Pin at +Z."""
    pts = np.concatenate([circle(e.CRANK_CHEEK_R, (0, e.CRANK_R)), circle(38.0)])
    h = pts[ConvexHull(pts).vertices]
    phi = np.radians(np.arange(0, 360, 2.0))     # from +Z
    d = np.stack([-np.sin(phi), np.cos(phi)], 1)
    a, b = h, np.roll(h, -1, 0)
    rad = np.zeros(len(phi))
    for k, u in enumerate(d):
        ed = b - a
        den = u[0] * ed[:, 1] - u[1] * ed[:, 0]
        with np.errstate(all="ignore"):
            t = (a[:, 0] * ed[:, 1] - a[:, 1] * ed[:, 0]) / den
            s = (a[:, 0] * u[1] - a[:, 1] * u[0]) / den
        ok = (np.abs(den) > 1e-9) & (t > 0) & (s >= -1e-9) & (s <= 1 + 1e-9)
        rad[k] = t[ok].max()
    away = np.abs(np.degrees(phi) - 180)
    cw = 38 + (e.COUNTERWEIGHT_R - 38) * np.clip((74 - away) / 12, 0, 1) ** 0.6
    rad = np.where(away < 74, np.maximum(rad, cw), rad)
    return d * rad[:, None]


def rod_mesh():
    L, hb, hs = e.ROD_L, e.ROD_SHANK_HALF, e.ROD_SHANK_HALF * 0.86
    big = bevel(cyl(e.ROD_BIG_END_R - 1.5, -e.ROD_W / 2, e.ROD_W / 2, "X"), 1.2)
    small = bevel(cyl(e.ROD_SMALL_END_R, -11, 11, "X", (0, L)), 1.0)
    # shank with a flared foot, cut to an I section
    z = np.linspace(18, L - 8, 24)
    foot = np.clip((52 - z) / 34, 0, 1)
    w = hb + (hs - hb) * (z - 18) / (L - 26) + 14 * foot**2
    o = np.concatenate([np.stack([w, z], 1), np.stack([-w, z], 1)[::-1]])
    shank = extrude(o, -9, 9, "X")
    zi = np.linspace(46, L - 22, 16)
    wi = np.interp(zi, z, w) - 3.6
    i = np.concatenate([np.stack([wi, zi], 1), np.stack([-wi, zi], 1)[::-1]])
    shank = bevel(boolean(shank, [extrude(i, 4, 20, "X"), extrude(i, -20, -4, "X")]), 0.8)
    parts = [big, small, shank]
    # split line and cap bolts
    lug = bevel(extrude([(-33.5, -9), (33.5, -9), (33.5, 9), (-33.5, 9)], -10, 10, "X"), 1.0)
    groove = cyl(e.ROD_BIG_END_R - 1.2, -e.ROD_W / 2 - .05, e.ROD_W / 2 + .05, "X")
    groove = boolean(groove, [box((-20, 20), (-50, 50), (0.35, 50)), box((-20, 20), (-50, 50), (-50, -0.35))])
    parts += [lug, groove]
    return join(parts, [0, 0, 0, 0, 1])


def piston_mesh():
    r, top, bot = e.PISTON_D / 2, e.PISTON_COMP_H, -e.PISTON_SKIRT_BELOW_PIN
    prof = [(0, top), (0, 22), (30, 22), (36, 17), (36.5, -6), (38.5, bot), (r - 1.0, bot), (r, bot + 1.2)]
    for zc, h in sorted(zip(e.RING_Z_FROM_CROWN, e.RING_H), reverse=True):
        a, b = top - zc - h / 2 - .1, top - zc + h / 2 + .1
        prof += [(r, a - .25), (r - .25, a), (r - 3, a), (r - 3, b), (r - .25, b), (r, b + .25)]
    prof += [(r, top - 1.2), (r - 1.2, top)]
    body = lathe(prof, 128)
    rings = [lathe([(r - 3.2, top - zc - h / 2), (r + .02, top - zc - h / 2), (r + .02, top - zc + h / 2),
                    (r - 3.2, top - zc + h / 2)], 128) for zc, h in zip(e.RING_Z_FROM_CROWN, e.RING_H)]
    pin = bevel(cyl(e.PISTON_PIN_D / 2, -e.PISTON_PIN_L / 2, e.PISTON_PIN_L / 2, "X", seg=48), .8)
    return join([body] + rings + [pin], [0, 1, 1, 1, 1])


def valve_mesh(d):
    r, s, L = d / 2, e.VALVE_STEM_D / 2, e.VALVE_L
    prof = [(0, 0), (r - .6, 0), (r, .5), (r, 1.6), (r - 2.4, 4.0)]
    for t in np.linspace(0.08, 1, 12):
        prof.append((s + (r - 2.4 - s) * (1 - t)**2.6, 4 + 20 * t))
    prof += [(s, L - .6), (s - .6, L), (0, L)]
    return lathe(prof, 64)


def spring_mesh(turns=5.5, wire=1.6, rad=12.2, n=220, seg=10):
    u = np.linspace(0, 1, n)
    # closed flat ends
    ang = u * turns * 2 * np.pi
    h = wire + (SPRING_L - 2 * wire) * np.clip((u * turns - .6) / (turns - 1.2), 0, 1)
    c = np.stack([rad * np.cos(ang), rad * np.sin(ang), h], 1)
    d = np.gradient(c, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]
    out = np.stack([np.cos(ang), np.sin(ang), 0 * ang], 1)
    b = np.cross(d, out)
    t = np.arange(seg) * 2 * np.pi / seg
    v = c[:, None] + wire * (np.cos(t)[None, :, None] * out[:, None] + np.sin(t)[None, :, None] * b[:, None])
    f = grid_faces(seg, n, True, False) + [tuple(range(seg)), tuple(range(n * seg - 1, (n - 1) * seg - 1, -1))]
    return clean(raw("spring", v.reshape(-1, 3), f))


def bucket_mesh():
    r, h = e.BUCKET_D / 2 - .15, e.BUCKET_H
    return lathe([(0, 0), (r - .9, 0), (r, -.9), (r, 1 - h), (r - .6, -h), (r - 1.8, -h), (r - 1.8, -e.BUCKET_CROWN),
                  (0, -e.BUCKET_CROWN)], 72)


def valley(side, end=False, cutter=False, n=24):
    """(x, y) outline of the water gap beside one bore (local x); side -1 / +1, end = next to an end wall."""
    r = LINER_R if cutter else LINER_R + .12
    xe = 52.0 if end else 48.0
    if end and not cutter:
        xe -= .12
    y0 = CUT_BLOCK if cutter else CUT_BLOCK + .5
    a = np.linspace(np.arcsin(y0 / r), 0.0 if end else -np.arccos(47.6 / r), n)
    arc = np.stack([r * np.cos(a), r * np.sin(a)], 1)
    head = [(xe, y0 - 6), (arc[0, 0], y0 - 6)] if cutter else [(xe, y0)]
    o = np.concatenate([head, arc, [(xe, arc[-1, 1])]])
    o[:, 0] *= side
    return o


def block_slice(i):
    lo, hi = (-57 if i == 0 else -48), (57 if i == 3 else 48)
    b = box((lo, hi), (CUT_BLOCK, e.BLOCK_HALF_Y), (e.BORE_BOTTOM_Z, e.ROOF_Z))
    cut = [cyl(R, 0, 400, "Z", seg=128)]
    for s, end in ((-1, i == 0), (1, i == 3)):
        cut.append(extrude(valley(s, end, True), JZ[0], JZ[1], "Z"))
    m = bevel(boolean(b, cut), .7, 2)
    return section(m, 1, CUT_BLOCK, 1)


def case_slice(i, top=88.0):
    """Upper crankcase behind the crank, with the bearing walls."""
    lo, hi = (-57 if i == 0 else -48), (57 if i == 3 else 48)
    b = box((lo, hi), (0, 94), (-36, top))
    a, c = (-37 if i == 0 else -37), (37 if i == 3 else 37)
    cut = [box((a, c), (-5, 85), (-60, top - 9)), box((a + 4, c - 4), (-5, 60), (top - 20, top + 10))]
    cut += [cyl(e.MAIN_D / 2 + 3, lo - 9, hi + 9, "X"), cyl(R + 1, 78, 120, "Z", seg=128)]   # room for the skirt at the bottom
    m = bevel(boolean(b, cut), .7)
    m = section(m, 1, 0.0, 1)
    shells = []
    for s in (-1, 1):
        x0, x1 = (s * 48 - 11, s * 48) if s > 0 else (-48, -37)
        if i == 0 and s < 0:
            x0 = -57
        if i == 3 and s > 0:
            x1 = 57
        sh = lathe([(28.15, x0), (31, x0), (31, x1), (28.15, x1)], 72, "X")
        shells.append(boolean(sh, [box((-90, 90), (-60, 0), (-60, 60))]))
    return join([m] + shells, None), len(m.polygons)


def sump_mesh():
    b = box((-201, 201), (0, 94), (-106, -36))
    m = bevel(boolean(b, [box((-193, 193), (-5, 86), (-98, 0))]), 1.2)
    return section(m, 1, 0.0, 1)


def head_mesh(lo, hi, towers):
    b = box((lo, hi), (0, e.BLOCK_HALF_Y), (e.ROOF_Z, e.HEAD_TOP_Z))
    cut = []
    for w, path in (("intake", IN_PATH), ("exhaust", None)):
        x = e.VALVES[w]["dx"]
        rv = e.VALVES[w]["d"] / 2
        cut.append(cyl(e.BUCKET_D / 2 + .15, 300.5, 400, "Z", (x, 0), 72))
        cut.append(cyl(14.6, SPRING_Z0, 304, "Z", (x, 0), 64))
        cut.append(cyl(3.2, 230, 280, "Z", (x, 0), 24))
        cut.append(lathe([(0, 225), (rv + .4, 225), (rv + .4, 231.5), (PORT_R + 1, 236.5), (PORT_R, 243), (0, 243)], 64))
        cut[-1].transform(Matrix.Translation((x, 0, 0)))
        if path:
            ext = path[:-1] + [path[-1], (75, 286.2)]
            cut.append(sweep(ext, PORT_R, x=x))
        else:
            cut.append(sweep([(0, 236), (0, 240), (-5, 250), (-17, 257.5), (-34, 259)], PORT_R, x=x))
            cut.append(lathe([(0, 235), (PORT_R, 235), (PORT_R, 249), (9, 256), (0, 258)], 48))
            cut[-1].transform(Matrix.Translation((x, 0, 0)))
    m = bevel(boolean(b, cut), .6, 2, 40)
    m = section(m, 1, 0.0, 1)
    out = [m]
    for x in towers:
        z0, zc, r = e.HEAD_TOP_Z - .5, e.CAM_Z, 25.0
        t = np.linspace(-np.pi / 2, np.pi / 2, 24)[::-1]
        o = [(0, z0), (36, z0), (r + 3, z0 + 9)] + [(r * np.cos(q), zc + r * np.sin(q)) for q in np.linspace(0, np.pi / 2, 16)]
        k = extrude(o, x - TOWER_W / 2, x + TOWER_W / 2, "X")
        k = bevel(boolean(k, [cyl(15.2, x - 20, x + 20, "X", (0, zc), 64)]), .7)
        out.append(section(k, 1, 0.0, 1))
    return join(out)


def lug_mesh():
    """Boss that carries the spark plug in front of the cut."""
    lug = extrude([(.9, 1.5), (.9, PLUG[1] + 6)] + [(PLUG[0] + 6.6 * np.cos(q), PLUG[1] + 6.6 * np.sin(q))
                  for q in np.radians(np.linspace(110, 430, 40))] + [(4.6, PLUG[1] + 6), (4.6, 1.5)], e.ROOF_Z + 4.0, e.ROOF_Z + 19.4, "Z")
    return bevel(boolean(lug, [cyl(4.95, 200, 300, "Z", PLUG, 32)]), .6)


def seat_guide(which):
    """Bronze valve guide and steel seat ring, cut at y = 0 with the head."""
    rv = e.VALVES[which]["d"] / 2
    g = lathe([(3.1, GUIDE_Z[0]), (5.2, GUIDE_Z[0]), (6.4, GUIDE_Z[0] + 6), (6.4, GUIDE_Z[1]), (3.1, GUIDE_Z[1])], 40)
    s = lathe([(rv + .05, e.ROOF_Z), (rv + 2.6, e.ROOF_Z), (rv + 2.6, e.ROOF_Z + 5), (rv - 2, e.ROOF_Z + 5),
               (rv + .05, e.ROOF_Z + 1.8)], 64)
    c = box((-40, 40), (-60, 0), (200, 400))
    return bevel(boolean(join([g]), [c]), .25), bevel(boolean(s, [c]), .25)


def exhaust_stub():
    """Half of a bent pipe: the half away from the camera, so the flow inside shows."""
    P = np.array(EX_PATH, float)
    o = sweep(P, [20, 18, 17, 17, 17, 17, 18])
    i = sweep(np.concatenate([[[0, 226]], P[1:-1], [(-74, 242.8)]]), [16.9, 14, 13, 13, 13, 13, 13])
    rv = e.EXHAUST_D / 2
    seat = lathe([(0, 225), (rv + .4, 225), (rv + .4, 231.5), (PORT_R + 1.6, 236.5), (PORT_R, 243), (0, 243)], 64)
    m = boolean(o, [i, seat, cyl(3.4, 220, 300, seg=32), box((-60, 0), (-200, 200), (100, 400)), box((-60, 60), (-.05, 200), (100, 400)),
                    box((-60, 60), (-200, 200), (100, e.ROOF_Z))])
    m = bevel(m, .5)
    return section(m, 0, 0.0, 1)


def spark_plug():
    """Origin at the roof, electrode just below it."""
    thread = lathe([(0, .5), (4.6, .5), (4.6, 5)] + [(4.8 - .7 * (k % 2), 5 + k) for k in range(1, 14)] + [(4.6, 21), (0, 21)], 32)
    t = np.arange(6) * np.pi / 3
    seat = bevel(cyl(7.4, 19.5, 22.5, seg=40), .4)
    hexa = bevel(extrude(np.stack([8.3 * np.cos(t), 8.3 * np.sin(t)], 1), 22, 31, "Z"), .7)
    cer = lathe([(0, 30), (5.8, 30), (5.7, 38), (4.7, 39.5), (5.3, 42), (4.4, 43.5), (4.9, 46), (4.0, 47.5), (4.5, 50), (3.7, 51.5), (3.5, 60),
                 (0, 60)], 32)
    band = lathe([(5.0, 33.5), (5.95, 33.5), (5.95, 35.5), (5.0, 35.5)], 32)
    term = lathe([(0, 58), (2, 58), (2, 62), (3.2, 62.5), (3.2, 67), (2.2, 68), (0, 68)], 24)
    el = lathe([(0, 1), (0, -2.4), (1.1, -2.4), (1.1, 1)], 16)
    gnd = join([box((3, 4.6), (-1.2, 1.2), (-4.6, 1)), box((-1, 4.6), (-1.2, 1.2), (-5.6, -4.4))])
    return join([thread, seat, hexa, cer, band, term, el, gnd], [0, 0, 0, 1, 2, 0, 0, 0])


def cap_mesh():
    """Plain lid of the bare tube."""
    d = bevel(cyl(60, e.ROOF_Z, CAP_TOP, seg=128), 2.0, 3)
    d = boolean(d, [cyl(5.0, 200, 300, "Z", PLUG, 32)])
    b = [hexbolt(4.6, 6, "Z", (50.5 * np.cos(a), 50.5 * np.sin(a), CAP_TOP)) for a in np.radians(np.arange(0, 360, 60) + 30)]
    return join([d] + b, [0] + [1] * 6)


def tube_mesh():
    """The first tube: thick wall, front window, full ring left at the open end."""
    zb, zt = e.BORE_BOTTOM_Z, e.ROOF_Z
    t = lathe([(R, zb), (TUBE_R, zb), (TUBE_R, zt), (R, zt)], 160)
    m = bevel(boolean(t, [box((-80, 80), (-80, CUT_BLOCK), (zb + 15, zt + 9))]), .9, 2)
    return section(section(m, 1, CUT_BLOCK, 1), 2, zb, 1)


def stand_meshes():
    """Feet that carry the one-cylinder machine: two bearing plates, a shelf and a base."""
    out = []
    zb = -152.0
    arc = lambda a0, a1, r=42.0: [(r * np.cos(np.radians(q)), r * np.sin(np.radians(q))) for q in np.linspace(a0, a1, 40)]
    front = [(-44, zb), (52, zb)] + arc(-25, 205)          # slim post, so the crank circle shows
    rear = [(-44, zb), (92, zb), (80, -40), (72, 89), (6, 89)] + arc(70, 205)
    for x, o in ((-48.0, front), (48.0, rear)):
        k = boolean(extrude(o, x - 9, x + 9, "X"), [cyl(e.MAIN_D / 2 + 3, x - 20, x + 20, "X"), cyl(R + 1, 78, 120, "Z", seg=128)])
        out.append(bevel(k, .9))
    out.append(bevel(box((-57, 57), (82, 92), (zb - 1, 98)), .9))
    shelf = boolean(box((-59, 59), (-44, 92), (88, 99)), [cyl(TUBE_R + .05, 0, 200, "Z", seg=128)])
    out.append(bevel(shelf, .9))
    out.append(bevel(box((-84, 116), (-92, 104), (zb - 12, zb)), 2.0, 3))
    sh = [lathe([(28.15, x - 9.3), (31, x - 9.3), (31, x + 9.3), (28.15, x + 9.3)], 72, "X") for x in (-48, 48)]
    return join(out), join(sh)


def throw_mesh(i):
    """One crank throw, pin already at this cylinder's angle; each carries the journal on its right."""
    w = web_outline()
    h = e.CRANK_PIN_W / 2
    c = e.CRANK_CHEEK_W
    parts = [bevel(extrude(w, -h - c, -h, "X"), 2.2, 3), bevel(extrude(w, h, h + c, "X"), 2.2, 3),
             cyl(e.CRANK_PIN_D / 2, -h - 1, h + 1, "X", (0, e.CRANK_R))]
    parts.append(cyl(e.MAIN_D / 2, h + c - 1, h + c + e.MAIN_W - 1, "X"))
    if i == 0:
        parts.append(cyl(e.MAIN_D / 2, -63, -h - c + 1, "X"))
        parts.append(bevel(cyl(13, -98, -60, "X", seg=48), .8))
    m = join(parts, [0] * len(parts))
    m.transform(Matrix.Rotation(np.radians(-e.FIRE_OFFSET[i]), 4, "X"))
    return m


def cam_mesh(i):
    lo, hi = -48.0, 48.0
    parts = [cyl(e.CAM_SHAFT_R, lo, hi, "X", seg=64)]
    ends = [(-1 if i else 0)]
    parts.append(bevel(cyl(15, -48 - TOWER_W / 2 - 1 - (6 if i == 0 else 0), -48 + TOWER_W / 2 + 1, "X", seg=64), .5))
    if i in (0, 3):
        parts.append(bevel(cyl(14.95, 48 - TOWER_W / 2 - 1, 48 + TOWER_W / 2 + 3, "X", seg=64), .5))
    if i == 0:
        parts.append(bevel(cyl(11, -98, -50, "X", seg=48), .8))
    for w in ("intake", "exhaust"):
        o = rot2(e.lobe_outline(w, 180), e.lobe_phase(i, w))
        x = e.VALVES[w]["dx"]
        parts.append(bevel(extrude(o, x - e.CAM_LOBE_W / 2, x + e.CAM_LOBE_W / 2, "X"), .5, 2, 50))
    return join(parts)


def pulley_mesh(which):
    N, Rp = (e.CRANK_TEETH, e.CRANK_PULLEY_R) if which == "crank" else (e.CAM_TEETH, e.CAM_PULLEY_R)
    tip, root = Rp - e.BELT_PLD, Rp - e.BELT_PLD - e.BELT_TOOTH_H - .35
    q = 2 * np.pi / N
    f = np.array([-.5, -.32, -.27, -.20, -.10, 0, .10, .20, .27, .32])
    depth = np.array([0, 0, .18, .78, 1, 1, 1, .78, .18, 0])
    o = []
    g0 = np.radians(e.pulley_groove_angle(which))
    for k in range(N):
        a = g0 + (k + f) * q
        r = tip - (tip - root) * depth
        o.append(np.stack([-r * np.sin(a), r * np.cos(a)], 1))
    o = np.concatenate(o)
    h = e.BELT_W / 2 + 1
    body = extrude(o, -h, h, "X")
    if which == "cam":
        holes = [cyl(10.5, -30, 30, "X", (31 * np.cos(a), 31 * np.sin(a)), 40) for a in np.radians(np.arange(0, 360, 60) + 30)]
        body = boolean(body, holes + [boolean(cyl(45, -h - 1, -h + 5, "X"), [cyl(18, -30, 30, "X")])])
        mark = bevel(box((-h - .6, -h + .5), (-4, 4), (-54.5, -43)), .3)
        lip = bevel(cyl(17.5, -h - 3, -h + 1, "X", seg=48), .6)
        bolt = hexbolt(9, 8, "X")
    else:
        lip = bevel(cyl(31.5, h - .5, h + 2, "X"), .5)
        mark = bevel(box((-h - .6, -h + .5), (-3.4, 3.4), (11.5, 26.6)), .3)
        bolt = hexbolt(8, 7, "X")
    bolt.transform(Matrix.Scale(-1, 4, (1, 0, 0)))
    bolt.flip_normals()
    bolt.transform(Matrix.Translation((-h - (3 if which == "cam" else 0), 0, 0)))
    return join([bevel(body, .3, 1, 50), lip, bolt, mark], [0, 0, 1, 2])


def flywheel_mesh():
    Ro, w = e.FLYWHEEL_D / 2, e.FLYWHEEL_W / 2
    prof = [(0, -w * .55), (34, -w * .55), (36, -w * .30), (92, -w * .30), (96, -w), (Ro - 1.5, -w), (Ro, -w + 1.5), (Ro, w - 1.5),
            (Ro - 1.5, w), (96, w), (92, w * .30), (36, w * .30), (34, w * .55), (0, w * .55)]
    b = lathe(prof[::-1], 160, "X")
    holes = [cyl(17, -40, 40, "X", (64 * np.cos(a), 64 * np.sin(a)), 48) for a in np.radians(np.arange(0, 360, 60))]
    b = bevel(boolean(b, holes), .9, 2, 40)
    # starter ring teeth
    n = 120
    q = 2 * np.pi / n
    f, r = [-.5, -.22, -.12, .12, .22], [Ro - .1, Ro - .1, Ro + 3.4, Ro + 3.4, Ro - .1]
    o = np.concatenate([[(rr * np.cos((k + ff) * q), rr * np.sin((k + ff) * q)) for ff, rr in zip(f, r)] for k in range(n)])
    ring = boolean(extrude(o, 1, w - 2, "X"), [cyl(Ro - 2, -30, 30, "X", seg=160)])
    mark = [bevel(boolean(boolean(cyl(Ro - 5, x0, x1, "X", seg=160), [cyl(100, -40, 40, "X")]),
                          [box((-40, 40), (-200, -9), (-200, 200)), box((-40, 40), (9, 200), (-200, 200)),
                           box((-40, 40), (-200, 200), (-200, 0))]), .2) for x0, x1 in ((-w - .5, -w + 1),)]
    rim = lathe([(Ro - 1, -w + 4), (Ro + .25, -w + 4), (Ro + .25, 0), (Ro - 1, 0)], 160, "X")
    rim = boolean(rim, [box((-40, 40), (-200, -9), (-200, 200)), box((-40, 40), (9, 200), (-200, 200)),
                        box((-40, 40), (-200, 200), (-200, 0))])
    hub = bevel(cyl(29.0, -FLY_HUB, 0, "X"), 1.0)        # flange that meets the end of the crank
    return join([b, ring] + mark + [rim, hub], [0, 1, 2, 2, 1])


BELT_SUB = np.array([-.5, -.34, -.29, -.22, -.12, 0, .12, .22, .29, .34])
BELT_D = np.array([0, 0, .15, .75, 1, 1, 1, .75, .15, 0])


def belt_vertices(theta, tooth=1.0):
    """(4 rings) x (teeth * samples) points in scene units, for any crank angle; tooth < 1 makes the teeth shallower."""
    g = e.belt_geometry()
    s = ((np.arange(g["teeth"])[:, None] + BELT_SUB) * e.BELT_PITCH).ravel() + e.belt_travel(theta)
    p = e.belt_point(s)
    d = np.tile(BELT_D, g["teeth"])
    left = np.stack([-p[:, 3], p[:, 2]], 1)
    inner = p[:, :2] + left * (e.BELT_PLD + e.BELT_TOOTH_H * tooth * d)[:, None]
    outer = p[:, :2] - left * e.BELT_BACK
    h = e.BELT_W / 2
    rings = [np.column_stack([np.full(len(p), x), q]) for x, q in ((-h, outer), (h, outer), (h, inner), (-h, inner))]
    return np.concatenate(rings) * S


def belt_mesh():
    n = e.belt_geometry()["teeth"] * len(BELT_SUB)
    f = []
    for a in range(4):
        b = (a + 1) % 4
        f += [(a * n + i, a * n + (i + 1) % n, b * n + (i + 1) % n, b * n + i) for i in range(n)]
    me = raw("belt", belt_vertices(0.0), f)
    idx = np.arange(n) // len(BELT_SUB)
    slot = np.where(idx % 30 == 0, 1, 0)              # paint marks to follow the travel
    face = np.zeros(4 * n, int)
    face[0:n] = slot
    face[3 * n:] = slot
    me.polygons.foreach_set("material_index", face)
    return me


def tensioner_meshes():
    ty, tz = e.belt_geometry()["tensioner"]
    r = e.TENSIONER_R
    roll = lathe([(9, -12), (r - 5, -12), (r - 4, -13), (r - .8, -13), (r, -12), (r, 12), (r - .8, 13), (9, 13)], 72, "X")
    hub = [bevel(cyl(8.8, -12.5, 36, "X", seg=40), .5)]
    b = hexbolt(6.5, 6, "X")
    b.transform(Matrix.Scale(-1, 4, (1, 0, 0)))
    b.flip_normals()
    b.transform(Matrix.Translation((-12.5, 0, 0)))
    return roll, join(hub + [b])


def water_mesh(gap):
    """Water in the gap left of cylinder `gap` (0..4), origin on that gap's centre line."""
    if gap in (0, 4):
        o = valley(-1 if gap == 0 else 1, True) + [48 if gap == 0 else -48, 0]
    else:
        a = valley(1)[1:-1] - [48, 0]                 # right side of the left bore, then its mirror
        o = np.concatenate([a, (a * [-1, 1])[::-1]])
    return bevel(extrude(o, JZ[0] + .1, JZ[1] - .1, "Z"), .8)


FLAME_EX = [(0, 223)] + EX_PATH[1:] + [(-92, 236), (-130, 228), (-172, 228), (-216, 238)]
FLAME_GUN = [(0, 92), (0, 70), (0, 30), (0, -20), (0, -80), (0, -140)]


def flame_mesh(path, radius, seg=40):
    """Tapered tube along a flow path; attribute "flow" = (share of the way, cos, sin) for the shader."""
    me = sweep(path, radius, seg)
    n = 40
    c = np.array([v.co[:] for v in me.vertices])
    # nearest path sample gives the share of the way
    P = np.array(path, float)
    q = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
    from scipy.interpolate import CubicSpline
    u = np.linspace(0, 1, 400)
    line = CubicSpline(q, P)(u * q[-1])
    d = ((c[:, None, 1:] - line[None]) ** 2).sum(-1)
    k = d.argmin(1)
    ang = np.arctan2(c[:, 0], (c[:, 1] - line[k, 0]) + (c[:, 2] - line[k, 1]))
    at = me.attributes.new("flow", "FLOAT_VECTOR", "POINT")
    at.data.foreach_set("vector", np.stack([u[k], np.cos(ang), np.sin(ang)], 1).astype(np.float32).ravel())
    return me


def build(M):
    """Make every part. M: dict of materials. Returns dict name -> object."""
    P = {}
    piston = add("piston", piston_mesh(), [M["alu"], M["ring"]])
    rod = add("rod", rod_mesh(), [M["steel"], M["black"]])
    val = {w: add(f"valve_{w}", valve_mesh(e.VALVES[w]["d"]), [M["valve"]]) for w in ("intake", "exhaust")}
    spring = add("spring", spring_mesh(), [M["spring"]])
    bucket = add("bucket", bucket_mesh(), [M["steel"]])
    plug = add("plug", spark_plug(), [M["steel"], M["ceramic"], M["band"]])
    lug = add("lug", lug_mesh(), [M["head"]])
    sg = {w: seat_guide(w) for w in ("intake", "exhaust")}
    guide = {w: add(f"guide_{w}", join(list(sg[w]), [0, 1]), [M["bronze"], M["ring"]]) for w in sg}
    stub = add("stub", exhaust_stub(), [M["cast"], M["cut"]])
    trum = add("trumpet", bevel(sweep(IN_STUB, [17, 17, 18, 23], inner=[13, 13.2, 14.5, 21.5]), .5), [M["alu"]])
    gas = add("gas", bevel(cyl(R - .25, 0, 100, seg=96), 0), [M["gas0"]])
    protos = [lug, piston, rod, spring, bucket, plug, stub, trum, gas, *val.values(), *guide.values()]
    for i in range(4):
        P[f"piston{i}"] = copy(f"piston{i}", piston)
        P[f"rod{i}"] = copy(f"rod{i}", rod)
        P[f"throw{i}"] = add(f"throw{i}", throw_mesh(i), [M["crank"]])
        P[f"cam{i}"] = add(f"cam{i}", cam_mesh(i), [M["cam"]])
        P[f"block{i}"] = add(f"block{i}", block_slice(i), [M["block"], M["cut"]])
        m, n = case_slice(i)
        for q in m.polygons[n:]:
            q.material_index = 2
        P[f"case{i}"] = add(f"case{i}", m, [M["block"], M["cut"], M["bronze"]])
        lo, hi = (-57 if i == 0 else -48), (57 if i == 3 else 48)
        tw = [-50 if i == 0 else -48] + ([50] if i == 3 else [])
        P[f"head{i}"] = add(f"head{i}", head_mesh(lo, hi, tw), [M["head"], M["cut"]])
        P[f"lug{i}"] = copy(f"lug{i}", lug)
        P[f"plug{i}"] = copy(f"plug{i}", plug)
        P[f"trumpet{i}"] = copy(f"trumpet{i}", trum)
        P[f"stub{i}"] = copy(f"stub{i}", stub)
        g = bpy.data.objects.new(f"gas{i}", gas.data.copy())
        g.data.materials[0] = M[f"gas{i}"]
        bpy.context.scene.collection.objects.link(g)
        P[f"gas{i}"] = g
        for w in ("intake", "exhaust"):
            P[f"valve_{w}{i}"] = copy(f"valve_{w}{i}", val[w])
            P[f"guide_{w}{i}"] = copy(f"guide_{w}{i}", guide[w])
            P[f"spring_{w}{i}"] = copy(f"spring_{w}{i}", spring)
            P[f"bucket_{w}{i}"] = copy(f"bucket_{w}{i}", bucket)
    for o in protos:
        bpy.data.objects.remove(o)
    for k in range(5):
        P[f"water{k}"] = add(f"water{k}", water_mesh(k), [M["water"]])
    P["sump"] = add("sump", sump_mesh(), [M["sump"], M["cut"]])
    P["head_s"] = add("head_s", head_mesh(-57, 57, [-50, 50]), [M["head"], M["cut"]])
    P["lug_s"] = copy("lug_s", P["lug0"])
    P["tube"] = add("tube", tube_mesh(), [M["tube"], M["cut"]])
    P["plug_s"] = add("plug_s", spark_plug(), [M["steel"], M["ceramic"], M["band"]])
    P["jet"] = add("jet", flame_mesh(FLAME_EX, [18.5, 12, 11.5, 12, 13, 20, 28, 30, 24, 10]), [M["jet"]], 180)
    P["blast"] = add("blast", flame_mesh(FLAME_GUN, [41, 42, 50, 60, 62, 48, 14]), [M["blast"]], 180)
    P["cap"] = add("cap", cap_mesh(), [M["head"], M["steel"]])
    st, sh = stand_meshes()
    P["stand"] = add("stand", st, [M["stand"]])
    P["shells"] = add("shells", sh, [M["bronze"]])
    P["flywheel"] = add("flywheel", flywheel_mesh(), [M["fly"], M["steel"], M["paint"]])
    P["crank_pulley"] = add("crank_pulley", pulley_mesh("crank"), [M["wheel"], M["wheel"], M["paint"]])
    P["cam_pulley"] = add("cam_pulley", pulley_mesh("cam"), [M["wheel"], M["wheel"], M["paint"]])
    P["belt"] = add("belt", belt_mesh_mm(), [M["rubber"], M["paint"]], 40)
    r, h = tensioner_meshes()
    P["roller"] = add("roller", r, [M["wheel"]])
    P["roller_hub"] = add("roller_hub", h, [M["wheel"]])
    return P


def belt_mesh_mm():
    me = belt_mesh()
    me.transform(Matrix.Scale(1 / S, 4))
    return me
