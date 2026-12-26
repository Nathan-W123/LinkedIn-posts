"""Blender (bpy) scene of the 1940 Tacoma Narrows Bridge. Units: metres, z = 0 at the water, x along the span, wind +y.

All bridge motion comes from results/span_run.csv at TRUE scale: no keyframes, no gain, no smoothing.
  h(x,t) = sum hj sin(j pi x/L),  a(x,t) = a02 sin(2 pi x/L)   (see INTERFACE.md)
Each deck cross-section moves as a rigid slice: lift h, then rotation a about the span axis.
Hangers keep a fixed length, so each main cable point rises and falls with the deck edge under it (dz = h -/+ B/2 sin a).
Side spans are held still (the simulation covers the main span only).
"""
import math, os
import bpy, numpy as np
from mathutils import Vector
import env_maps
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
PRM = {l.split()[0]: float(l.split()[1]) for l in open(f"{ROOT}/data/params.cfg") if l.strip() and l[0] != "#"}
L, B, D, SAG = PRM["L"], PRM["B"], PRM["D"], PRM["sag"]
SIDE, ROAD_Z, TOP_Z, GAP = 335.3, 59.4, 135.0, 15.24     # side span, deck height, tower top, hanger spacing
HB = B / 2
SUN_AZ = math.radians(-10)                                # centre of the low sun break, beyond the far tower
SUN_LAMP = (-42, 14)                                     # key light (az, el deg): same side, wider so girders catch it
# ------------------------------------------------------------------ simulation data
RUNS = {}
def load_run(path):
    """Make a results CSV the current motion (cached). Same columns as results/span_run.csv."""
    global _dat, _cols, _hc, T_END
    if path not in RUNS:
        raw = [l for l in open(f"{ROOT}/{path}") if l[0] != "#"]; cols = raw[0].strip().split(",")
        dat = np.array([[float(v) for v in l.split(",")] for l in raw[1:]])
        RUNS[path] = dat, cols, [(int(c[1:]), cols.index(c)) for c in cols if c[0] == "h" and c[1:].isdigit()]
    _dat, _cols, _hc = RUNS[path]; T_END = _dat[-1, 0]
load_run("results/span_run.csv")
def modes(t):
    """Linear interpolation between the 1/30 s simulation rows."""
    if t > T_END + 1e-6: raise ValueError(f"sim time {t:.3f} is past the end of the data ({T_END:.3f} s)")
    g = lambda c: float(np.interp(t, _dat[:, 0], _dat[:, c]))
    return {j: g(c) for j, c in _hc}, g(_cols.index("a02"))
def shape(x, t):
    h, a = modes(t); x = np.asarray(x, float); on = (x > 0) & (x < L)
    return (on * sum(v * np.sin(j * np.pi * x / L) for j, v in h.items()), on * a * np.sin(2 * np.pi * x / L))
def deform(rest, h, a):
    """rest: Nx3 with z measured from the deck axis. + a lifts the windward edge (y = -B/2)."""
    y, z, c, s = rest[:, 1], rest[:, 2], np.cos(a), np.sin(a)
    return np.column_stack([rest[:, 0], y * c + z * s, ROAD_Z + h - y * s + z * c])
# ------------------------------------------------------------------ mesh helpers
class Geo:
    def __init__(s): s.v, s.f, s.m, s.n = [], [], [], 0
    def add(s, v, f, m):
        v = np.asarray(v, float); f = np.asarray(f, int)
        s.v.append(v); s.f.append(f + s.n); s.m.append(np.full(len(f), m)); s.n += len(v)
    def box(s, x0, x1, y0, y1, z0, z1, m):
        s.add([[x, y, z] for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)],
              [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]], m)
    def frustum(s, c0, h0, c1, h1, m):
        """Box between two centred rectangles: c = (x,y,z), h = (half x, half y)."""
        v = [[c[0] + i * h[0], c[1] + j * h[1], c[2]] for c, h in ((c0, h0), (c1, h1)) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        s.add(v, [[3, 2, 1, 0], [4, 5, 6, 7]] + [[i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4] for i in range(4)], m)
    def sweep(s, xs, y0, y1, z0, z1, m):
        n = len(xs); p = [(y0, z0), (y1, z0), (y1, z1), (y0, z1)]
        v = [[x, *q] for x in xs for q in p]
        f = [[4 * i + k, 4 * i + 4 + k, 4 * i + 4 + (k + 1) % 4, 4 * i + (k + 1) % 4] for i in range(n - 1) for k in range(4)]
        s.add(v, f + [[0, 1, 2, 3], [4 * n - 1, 4 * n - 2, 4 * n - 3, 4 * n - 4]], m)
    def tube(s, pts, r, m, sides=8):
        s.add(tube_pts(np.asarray(pts, float), r, sides), tube_faces(len(pts), sides), m)
    def obj(s, name, mats, smooth=False):
        me = bpy.data.meshes.new(name); f = np.vstack(s.f)
        me.from_pydata(np.vstack(s.v).tolist(), [], f.tolist())
        for m in mats: me.materials.append(m)
        me.polygons.foreach_set("material_index", np.concatenate(s.m).astype(np.int32))
        if smooth: me.polygons.foreach_set("use_smooth", np.ones(len(f), bool))
        o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o
def tube_faces(n, k): return [[i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j] for i in range(n - 1) for j in range(k)]
def tube_pts(p, r, k):
    """Rings normal to a polyline that runs mostly along x."""
    t = np.gradient(p, axis=0); t /= np.linalg.norm(t, axis=1)[:, None]
    n = np.cross(t, [0, 1, 0]); n /= np.linalg.norm(n, axis=1)[:, None]; b = np.cross(t, n)
    r = np.broadcast_to(np.asarray(r, float), len(p))[:, None]; a = np.arange(k) * 2 * np.pi / k
    return np.stack([p + r * (n * math.cos(q) + b * math.sin(q)) for q in a], 1).reshape(-1, 3)
def set_co(o, v):
    o.data.vertices.foreach_set("co", np.asarray(v, np.float32).ravel()); o.data.update()
# ------------------------------------------------------------------ materials
class N:
    """Tiny node builder."""
    def __init__(s, tree): s.t = tree
    def __call__(s, kind, _out=0, _set=None, **inp):
        n = s.t.nodes.new(kind)
        for k, v in (_set or {}).items(): setattr(n, k, v)
        for k, v in inp.items():
            i = n.inputs[int(k[1:])] if k[0] == "i" and k[1:].isdigit() else n.inputs[k.replace("_", " ")]
            if isinstance(v, bpy.types.NodeSocket): s.t.links.new(v, i)
            else: i.default_value = v
        return n.outputs[_out]
    def math(s, op, a, b=0.0, c=0.0): return s("ShaderNodeMath", _set={"operation": op}, i0=a, i1=b, i2=c)
    def ramp(s, x, a, b, lo=0.0, hi=1.0): return s("ShaderNodeMapRange", _set={"interpolation_type": "SMOOTHSTEP"}, i0=x, i1=a, i2=b, i3=lo, i4=hi)
    def mix(s, f, a, b):
        n = s.t.nodes.new("ShaderNodeMix"); n.data_type = "RGBA"
        for i, v in ((0, f), (6, a), (7, b)):
            if isinstance(v, bpy.types.NodeSocket): s.t.links.new(v, n.inputs[i])
            else: n.inputs[i].default_value = v
        return n.outputs[2]
HAZE_D = 5200.0
def haze_color(n, dirv):
    """Same analytic horizon colour as env_maps._sky_rgb, so distant objects melt into the painted sky."""
    d = n("ShaderNodeVectorMath", _set={"operation": "NORMALIZE"}, i0=n("ShaderNodeVectorMath", _set={"operation": "MULTIPLY"}, i0=dirv, i1=(1, 1, 0)))
    c = n("ShaderNodeVectorMath", 1, _set={"operation": "DOT_PRODUCT"}, i0=d, i1=(math.cos(SUN_AZ), math.sin(SUN_AZ), 0))
    w = n.math("EXPONENT", n.math("MULTIPLY", n.math("SUBTRACT", c, 1.0), env_maps.HAZE_K))
    v = n("ShaderNodeVectorMath", _set={"operation": "SCALE"}, i0=tuple(.24 * c for c in env_maps.HAZE_WARM), Scale=w)
    return n("ShaderNodeVectorMath", _set={"operation": "ADD"}, i0=v, i1=env_maps.HAZE_COOL)
def view_dir(n): return n("ShaderNodeVectorMath", _set={"operation": "SCALE"}, i0=n("ShaderNodeNewGeometry", 4), Scale=-1.0)
def material(name, build, haze=HAZE_D):
    """Surface shader + aerial haze that grows with distance (no volumetrics). `build` returns a shader, or a colour for self-lit
    (pre-shaded) far scenery and water, which then costs one ray and carries no light-sampling noise."""
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); n = N(t); m.cycles.emission_sampling = "NONE"
    surf = build(n); col = haze_color(n, view_dir(n))
    f = n.math("SUBTRACT", 1.0, n.math("EXPONENT", n.math("DIVIDE", n("ShaderNodeCameraData", 1), -haze)))
    if surf.type == "SHADER":
        lp = t.nodes.new("ShaderNodeLightPath"); f = n.math("MULTIPLY", f, lp.outputs["Is Camera Ray"])
        out = n("ShaderNodeMixShader", i0=f, i1=surf, i2=n("ShaderNodeEmission", Color=col, Strength=1.0))
    else: out = n("ShaderNodeEmission", Color=n.mix(f, surf, col), Strength=1.0)
    o = t.nodes.new("ShaderNodeOutputMaterial"); t.links.new(out, o.inputs[0]); return m
def scenery(col, var):
    """Far land: one-sided key light from the sun side plus sky fill."""
    def b(n):
        g = n("ShaderNodeNewGeometry", 1); p = n("ShaderNodeNewGeometry", 0)
        k = n.math("MAXIMUM", n("ShaderNodeVectorMath", 1, _set={"operation": "DOT_PRODUCT"}, i0=g, i1=(.55, -.75, .35)), 0.0)
        w = n("ShaderNodeTexNoise", Vector=p, Scale=.09, Detail=2.0)
        l = n("ShaderNodeVectorMath", _set={"operation": "ADD"}, i0=n("ShaderNodeVectorMath", _set={"operation": "SCALE"}, i0=(.9, .48, .16), Scale=k), i1=(.36, .47, .60))
        c = n("ShaderNodeVectorMath", _set={"operation": "MULTIPLY"}, i0=l, i1=col)
        return n("ShaderNodeVectorMath", _set={"operation": "SCALE"}, i0=c, Scale=n.ramp(w, .3, .7, 1 - var, 1 + var))
    return b
def lit(n, col, f0=.04, fmax=.35, sun=.35):
    """Diffuse surface (ray traced light and shadow) + closed-form sheen: blurred sky picture in the mirror direction and a soft sun lobe.
    A sampled glossy lobe left speckle at 8 samples; this has none."""
    V = lambda op, a, c=(0, 0, 0), o=0: n("ShaderNodeVectorMath", o, _set={"operation": op}, i0=a, i1=c)
    I, nor = n("ShaderNodeNewGeometry", 4), n("ShaderNodeNewGeometry", 1); R = V("REFLECT", n("ShaderNodeVectorMath", _set={"operation": "SCALE"}, i0=I, Scale=-1.0), nor)
    F = n.math("ADD", f0, n.math("MULTIPLY", fmax - f0, n.math("POWER", n.math("SUBTRACT", 1.0, n.math("MAXIMUM", V("DOT_PRODUCT", I, nor, 1), 0.0)), 4.0)))
    az, el = map(math.radians, SUN_LAMP); d = (math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el))
    lobe = n.math("MULTIPLY", sun, n.math("POWER", n.math("MAXIMUM", V("DOT_PRODUCT", R, d, 1), 0.0), 24.0))
    g = V("ADD", n("ShaderNodeTexEnvironment", _set={"image": bpy.data.images["sky_light.hdr"]}, Vector=R), n("ShaderNodeVectorMath", _set={"operation": "SCALE"}, i0=(6, 4.2, 2.6), Scale=lobe))
    full = n("ShaderNodeAddShader", i0=n("ShaderNodeBsdfDiffuse", Color=col), i1=n("ShaderNodeEmission", Color=g, Strength=F))
    # Bounce rays see a flat average brightness: with 8 fixed bounce directions, sunlit parts would print ghost shapes nearby.
    lp = n.t.nodes.new("ShaderNodeLightPath")
    return n("ShaderNodeMixShader", i0=lp.outputs["Is Diffuse Ray"], i1=full, i2=n("ShaderNodeEmission", Color=col, Strength=.38))
def painted(col, var=.12, scale=.6, **k):
    def b(n):
        w = n("ShaderNodeTexNoise", Vector=n("ShaderNodeVectorMath", _set={"operation": "MULTIPLY"}, i0=n("ShaderNodeNewGeometry", 0), i1=(1, 1, .25)), Scale=scale, Detail=2.0)
        return lit(n, n.mix(n.ramp(w, .3, .7), tuple(v * (1 - var) for v in col) + (1,), tuple(v * (1 + var) for v in col) + (1,)), **k)
    return b
def concrete_road(n):
    tc = n("ShaderNodeAttribute", 1, _set={"attribute_name": "rest"})
    s = n("ShaderNodeSeparateXYZ", 0, Vector=tc); y = n("ShaderNodeSeparateXYZ", 1, Vector=tc)
    j = n.math("LESS_THAN", n.math("PINGPONG", s, 3.81), .06)                      # slab joints every 25 ft
    stain = n("ShaderNodeTexNoise", Vector=n("ShaderNodeVectorMath", _set={"operation": "MULTIPLY"}, i0=tc, i1=(.05, 1.1, 1)), Scale=1.0, Detail=4.0)
    c = n.mix(n.ramp(stain, .3, .72), (.33, .325, .31, 1), (.50, .49, .465, 1))
    lane = n.ramp(n.math("ABSOLUTE", n.math("SUBTRACT", n.math("ABSOLUTE", y), 1.9)), .2, 1.3, .84, 1.0)
    c = n("ShaderNodeVectorMath", _set={"operation": "SCALE"}, i0=c, Scale=lane)
    c = n.mix(n.math("MULTIPLY", j, n.ramp(n("ShaderNodeCameraData", 1), 60, 220, .6, 0)), c, (.10, .10, .095, 1))   # fade before they alias
    return lit(n, c, .03, .30, .15)   # damp concrete
def water(sea_img, patch_img, light_img):
    """Sea surface shaded in closed form: Fresnel * sky picture in the mirror direction + sun lobe + body colour + foam.
    Wave slopes and foam come from the FFT sea. The bridge is not ray-traced in the water; piers get a soft dark streak instead."""
    def b(n):
        V = lambda op, a, c=(0, 0, 0), o=0: n("ShaderNodeVectorMath", o, _set={"operation": op}, i0=a, i1=c)
        S = lambda a, k: n("ShaderNodeVectorMath", _set={"operation": "SCALE"}, i0=a, Scale=k)
        p = n("ShaderNodeNewGeometry", 0); dist = n("ShaderNodeCameraData", 1); I = n("ShaderNodeNewGeometry", 4)
        uv = lambda size, rot, off=(0, 0, 0): n("ShaderNodeMapping", Vector=p, Rotation=(0, 0, rot), Scale=(1 / size, 1 / size, 1), Location=off)
        img = lambda im, v, o=0: n("ShaderNodeTexImage", o, _set={"image": im, "interpolation": "Linear"}, Vector=v)
        ch = lambda c, o: n("ShaderNodeSeparateColor", o, Color=c)
        a, c = img(sea_img, uv(420, 0)), img(sea_img, uv(1130, math.radians(-14), (.31, .17, 0))); fine = img(sea_img, uv(131, math.radians(9), (.11, .47, 0)))
        gust = ch(img(patch_img, uv(1500, .1)), 0)
        sl = V("ADD", V("ADD", a, S(c, .6)), S(fine, n.math("MULTIPLY", n.ramp(dist, 80, 900, 1, .15), .6)))
        k = n.math("MULTIPLY", n.ramp(dist, 300, 5000, 1.0, .45), n.ramp(gust, .1, .9, .75, 1.25))
        sl = V("MULTIPLY", S(sl, k), (-1, -1, 0)); nor = V("NORMALIZE", V("ADD", sl, (0, 0, 1)))
        R = V("REFLECT", S(I, -1.0), nor); rz = n("ShaderNodeSeparateXYZ", 2, Vector=R)
        R = V("NORMALIZE", V("ADD", V("MULTIPLY", R, (1, 1, 0)), n("ShaderNodeCombineXYZ", Z=n.math("ADD", n.math("ABSOLUTE", rz), .05))))   # facets hidden at grazing angles tilt the mean mirror ray up
        cosi = n.math("MAXIMUM", V("DOT_PRODUCT", I, nor, 1), .06)
        F = n.math("ADD", .02, n.math("MULTIPLY", .98, n.math("POWER", n.math("SUBTRACT", 1.0, cosi), 5.6)))
        skyc = n("ShaderNodeTexEnvironment", _set={"image": light_img}, Vector=R)
        ca, ce = SUN_AZ - .06, math.radians(12); sd = (math.cos(ce) * math.cos(ca), math.cos(ce) * math.sin(ca), math.sin(ce))
        sun = n.math("POWER", n.math("MAXIMUM", V("DOT_PRODUCT", R, sd, 1), 0.0), 170.0)
        ref = V("ADD", skyc, S((5.0, 2.7, 1.1), sun))
        body = S((.022, .062, .075), n.ramp(h_(n, sl), -.35, .35, .7, 1.5))
        # dark streaks under the towers
        eye = V("ADD", p, S(I, dist)); dark = 0.0
        for x in (0.0, L):
            T = V("SUBTRACT", (x, 0, 0), eye); q = V("MULTIPLY", S(I, -1.0), (1, 1, 0)); cr = V("CROSS_PRODUCT", V("NORMALIZE", q), V("MULTIPLY", T, (1, 1, 0)))
            lat = n.math("ABSOLUTE", n.math("ADD", n("ShaderNodeSeparateXYZ", 2, Vector=cr), n.math("MULTIPLY", n("ShaderNodeSeparateXYZ", 1, Vector=sl), 26.0)))
            sep = V("DISTANCE", p, (x, 0, 0), 1); front = n.ramp(n.math("SUBTRACT", V("LENGTH", V("MULTIPLY", T, (1, 1, 0)), o=1), dist), -10, 12)
            dark = n.math("MAXIMUM", dark, n.math("MULTIPLY", front, n.math("MULTIPLY", n.ramp(lat, 7, 17, 1, 0), n.ramp(sep, 25, 230, .8, 0))))
        ref = n.mix(dark, ref, (.05, .065, .07, 1))
        wat = n.mix(F, body, ref)
        foam = n.math("ADD", ch(a, 2), n.math("MULTIPLY", ch(c, 2), .8))
        foam = n.math("MULTIPLY", n.ramp(foam, .04, .8), n.math("MULTIPLY", n.ramp(ch(img(patch_img, uv(37, 0)), 2), .2, .75, .1, 1), n.ramp(ch(img(patch_img, uv(11, .5)), 2), .2, .7, .35, 1)))
        st = n.math("MULTIPLY", n.ramp(ch(img(patch_img, uv(260, 0)), 1), .62, .95), n.math("MULTIPLY", gust, .24))      # wind streaks
        foam = n.math("MULTIPLY", n.math("MAXIMUM", foam, st), .85)
        return n.mix(foam, wat, (.50, .53, .55, 1))
    return b
def h_(n, sl): return n("ShaderNodeSeparateXYZ", 1, Vector=sl)
# ------------------------------------------------------------------ bridge
STEEL, ROAD, PALE, LINE, DARK, CONC, LAMP = range(7)
def deck_geo():
    g = Geo(); g.thin, g.stiff = [], []                             # vertex ranges that need distance handling, see Scene.lod
    xs = np.concatenate([np.linspace(-SIDE, 0, 89), np.linspace(0, L, 57 * 6 + 1)[1:], np.linspace(L, L + SIDE, 89)[1:]])
    g.sweep(xs, -3.97, 3.97, -.22, -.02, ROAD)
    ys = np.linspace(-3.97, 3.97, 9); n = len(xs); i = np.arange(n * 9).reshape(n, 9); g.smooth = sum(len(f) for f in g.f)
    g.add([[x, y, 0] for x in xs for y in ys], np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4), ROAD)   # smooth-shaded top: flat facets of a twisted deck show as stripes
    g.smooth = (g.smooth, len(g.f[-1]))
    for s in (-1, 1):
        lo, hi = sorted((s * 3.97, s * 4.27)); g.sweep(xs, lo, hi, -.25, .24, PALE)             # curb
        lo, hi = sorted((s * 4.27, s * 5.80)); g.sweep(xs, lo, hi, -.10, .20, CONC)             # sidewalk
        lo, hi = sorted((s * HB - .02, s * HB + .02)); g.sweep(xs, lo, hi, -D / 2, D / 2, STEEL)   # solid plate girder, 8 ft
        for z in (-D / 2, D / 2):
            i = g.n; g.sweep(xs, s * HB - .26, s * HB + .26, z - .04, z + .04, PALE if z > 0 else STEEL); g.thin.append((i, g.n, z))
        lo, hi = sorted((s * 1.9 - .15, s * 1.9 + .15)); g.sweep(xs, lo, hi, -.75, -.22, DARK)     # stringers
        i = g.n
        for x in np.arange(-SIDE, L + SIDE, GAP / 8):                                              # web stiffeners
            big = abs((x / (GAP / 2)) % 1) < 1e-3
            for q in (s,):                                                                         # outer face only, the inner face is mostly hidden
                w = .20 if big else .12; lo, hi = sorted((s * HB + q * .02, s * HB + q * w)); g.box(x - .03, x + .03, lo, hi, -D / 2, D / 2, STEEL)
        g.stiff.append((i, g.n, s * HB))
    for x in np.arange(-SIDE, L + SIDE, GAP / 2): g.box(x - .12, x + .12, -HB, HB, -1.15, -.22, DARK)   # floor beams every 25 ft
    for x in np.arange(-SIDE, L + SIDE, 9.144): g.box(x, x + 3.6, -.09, .09, .0, .012, LINE)              # centre dashes
    for i, x in enumerate(np.arange(GAP * 1.5 - 2 * GAP * 11, L + SIDE, GAP * 2)):                        # lamp posts, alternate sides
        s = 1 if i % 2 else -1; y = s * 5.45
        g.box(x - .07, x + .07, y - .07, y + .07, .2, 6.6, STEEL); lo, hi = sorted((y, y - s * 1.1)); g.box(x - .05, x + .05, lo, hi, 6.45, 6.6, STEEL)
        g.box(x - .17, x + .17, y - s * 1.1 - .17, y - s * 1.1 + .17, 6.05, 6.47, LAMP)
    return g
def tower_geo(x0):
    g = Geo(); f = lambda z: HB + .05 + (TOP_Z - z) * .021          # legs lean in toward the cable planes
    base = 9.0; steps = [(base, 3.0, 2.05), (30, 2.75, 1.9), (ROAD_Z - 4, 2.45, 1.7), (ROAD_Z + 26, 2.15, 1.5), (ROAD_Z + 52, 1.85, 1.3), (TOP_Z - 1.5, 1.6, 1.12)]
    for s in (-1, 1):
        for (z0, a0, b0), (z1, a1, b1) in zip(steps, steps[1:]):      # stepped setbacks, art-deco
            g.frustum((x0, s * (f(z0) + b0 * .55), z0), (a0, b0), (x0, s * (f(z1) + b0 * .55), z1), (a0 * .97, b0 * .97), STEEL)
            for q in (-1, 0, 1):                                      # raised vertical ribs
                for e in (-1, 1): g.frustum((x0 + e * a0, s * (f(z0) + b0 * .55) + q * b0 * .62, z0), (.16, .20), (x0 + e * a0 * .97, s * (f(z1) + b0 * .55) + q * b0 * .60, z1 - .6), (.16, .20), STEEL)
                g.frustum((x0 + q * a0 * .62, s * (f(z0) + b0 * 1.55), z0), (.28, .14), (x0 + q * a0 * .6, s * (f(z1) + b0 * 1.52), z1 - .6), (.28, .14), STEEL)
            g.box(x0 - a0 * 1.03, x0 + a0 * 1.03, s * (f(z1) + b0 * .55) - b0 * 1.04, s * (f(z1) + b0 * .55) + b0 * 1.04, z1 - .7, z1, PALE)
        g.frustum((x0, s * (HB + .6), TOP_Z - 1.5), (1.3, .95), (x0, s * (HB + .3), TOP_Z + 1.3), (.8, .55), STEEL)   # saddle housing
        g.frustum((x0, s * 9.6, -6), (6.4, 5.0), (x0, s * 9.4, base), (5.4, 4.3), CONC)
    g.box(x0 - 5, x0 + 5, -9, 9, -6, base - 1.2, CONC)
    def strut(z, h, d):
        y = f(z) + .3; g.box(x0 - d, x0 + d, -y, y, z - h / 2, z + h / 2, STEEL)
        for e in (-1, 1): g.box(x0 - d - .15, x0 + d + .15, -y, y, z + e * h / 2 - .18, z + e * h / 2 + .18, PALE)
        for q in np.linspace(-.8, .8, 9): g.box(x0 - d - .12, x0 + d + .12, q * y - .12, q * y + .12, z - h / 2, z + h / 2, STEEL)
        for s in (-1, 1):                                              # stepped portal corners
            for i, w in enumerate((2.0, 1.2, .55)): g.box(x0 - d * .8, x0 + d * .8, *sorted((s * y, s * (y - w))), z - h / 2 - .8 * (i + 1), z - h / 2 - .8 * i, STEEL)
    strut(TOP_Z - 6, 5.2, 1.3); strut(ROAD_Z + 36, 4.4, 1.45)        # two above the road
    strut(ROAD_Z - 6.0, 3.6, 1.7); strut(30, 4.4, 1.9)               # two below
    return g
CX = np.arange(0, L + 1, L / 224); HX = np.arange(GAP, L - 1, GAP)
SX = [np.linspace(-SIDE, 0, 45), np.linspace(L, L + SIDE, 45)]; SAD = TOP_Z + 1.0
def cable_z(x): return SAD - SAG + SAG * (1 - 2 * np.asarray(x) / L) ** 2      # static parabola over the main span
def side_z(x):
    u = np.where(x < 0, (x + SIDE) / SIDE, (L + SIDE - x) / SIDE); return ROAD_Z - 1 + (SAD - ROAD_Z + 1) * u - 30 * u * (1 - u)
# ------------------------------------------------------------------ land
def land(mats):
    rng = np.random.default_rng(4); g = Geo(); tr = Geo()
    def hill(x0, x1, y0, y1, n, m, f):
        x, y = np.meshgrid(np.linspace(x0, x1, n), np.linspace(y0, y1, m), indexing="ij"); z = f(x, y)
        i = np.arange(n * m).reshape(n, m); q = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
        g.add(np.stack([x, y, z], -1).reshape(-1, 3), q, 0); return f
    wob = lambda y, p: 38 * np.sin(y / 310 + p) + 22 * np.sin(y / 127 + 2 * p) + 9 * np.sin(y / 47 + 5 * p)
    for sgn, edge, p in ((1, L + SIDE - 25, 1.0), (-1, -SIDE + 25, 2.6)):
        def f(x, y, sgn=sgn, edge=edge, p=p):
            u = sgn * (x - edge) - wob(y, p) * (1 - np.exp(-(y / 60) ** 2))       # distance inland from the shore
            top = ROAD_Z - 4 + 16 * np.sin(y / 420 + p) * (1 - np.exp(-(y / 160) ** 2)) + np.clip(u - 60, 0, 900) * .055
            return np.where(u < 0, -4, top * (1 - np.exp(-np.clip(u, 0, None) / 24)) - 1)
        hill(*sorted((edge - sgn * 90, edge + sgn * 900)), -3800, 3800, 70, 420, f)
        n = 8000; y = np.concatenate([rng.normal(0, 420, n // 2), rng.uniform(-3600, 3600, n - n // 2)]); u = np.where(rng.random(n) < .45, rng.exponential(14, n) + 5, rng.exponential(80, n) + 14)
        x = edge + sgn * (u + wob(y, p) * (1 - np.exp(-(y / 60) ** 2))); k = (np.abs(y) > 20) | (u > 220); x, y = x[k], y[k]; z = f(x, y)
        for a, b, c in zip(x, y, z):
            h = rng.uniform(13, 30); r = h * rng.uniform(.15, .22); th = rng.uniform(0, 6.28)
            for lo, hi, rr in ((.08, .62, 1), (.38, .86, .7), (.66, 1.0, .42)):
                w = th + np.arange(5) * 2 * np.pi / 5
                tr.add(np.vstack([np.column_stack([a + r * rr * np.cos(w), b + r * rr * np.sin(w), np.full(5, c + lo * h)]), [[a, b, c + hi * h]]]), [[i, (i + 1) % 5, 5] for i in range(5)], 0)
    g.obj("land", [mats["land"]], True); tr.obj("trees", [mats["tree"]])
    far = Geo()                                                                     # distant ridges up and down the channel
    for d, h0, sd in ((5200, 150, 1), (9000, 330, 2)):
        a = np.linspace(-np.pi, np.pi, 900); r2 = np.random.default_rng(sd)
        z = h0 * (.62 + sum(np.sin(a * k + r2.uniform(0, 6.3)) / k ** .8 for k in (3, 7, 13, 29, 61, 127)) * .22)
        c = np.column_stack([L / 2 + d * np.cos(a), d * np.sin(a)]); v = np.vstack([np.column_stack([c, np.full(900, -5)]), np.column_stack([c, z])])
        far.add(v, [[i, i + 1, 901 + i, 900 + i] for i in range(899)], 0)
    far.obj("ridges", [mats["tree"]])
# ------------------------------------------------------------------ scene
class Scene:
    def __init__(s, width=1080, height=1350):
        s.height = height; bpy.ops.wm.read_factory_settings(use_empty=True); s.sc = sc = bpy.context.scene
        os.makedirs(f"{HERE}/cache", exist_ok=True); sp, sl, pp = f"{HERE}/cache/sky_sharp.hdr", f"{HERE}/cache/sky_light.hdr", f"{HERE}/cache/patches.png"
        if not os.path.exists(sp): env_maps.sky(sp, sl, SUN_AZ)
        if not os.path.exists(pp): env_maps.patches(pp)
        sky, light = bpy.data.images.load(sp), bpy.data.images.load(sl); pat = bpy.data.images.load(pp); pat.colorspace_settings.name = "Non-Color"
        s.sea = env_maps.Sea(); s.sea_img = bpy.data.images.new("sea", s.sea.n, s.sea.n, float_buffer=True, is_data=True)
        mk = material
        green = (.150, .200, .180)
        steel = mk("steel", painted(green, .14)); pale = mk("pale", painted((.46, .48, .43), .08)); line = mk("line", painted((.80, .77, .66), .06, 3))
        dark = mk("dark", painted((.10, .125, .11))); conc = mk("conc", painted((.37, .365, .34), .14, .35, fmax=.12, sun=.05)); lamp = mk("lamp", painted((.75, .73, .66)))
        road = mk("road", concrete_road); wire = mk("wire", painted((.20, .235, .215)))
        s.mats = [steel, road, pale, line, dark, conc, lamp]
        g = deck_geo(); s.geo = g; s.deck_rest = np.vstack(g.v); s.deck = g.obj("deck", s.mats)
        sm = np.zeros(len(s.deck.data.polygons), bool); sm[g.smooth[0]:sum(g.smooth)] = True; s.deck.data.polygons.foreach_set("use_smooth", sm)
        at = s.deck.data.attributes.new("rest", "FLOAT_VECTOR", "POINT"); at.data.foreach_set("vector", s.deck_rest.astype(np.float32).ravel())
        for i, x in enumerate((0, L)): tower_geo(x).obj(f"tower{i}", s.mats)
        s.wire_mat = wire; s.cables = None
        w = Geo(); w.add([[-9000, -12000, 0], [12000, -12000, 0], [12000, 12000, 0], [-9000, 12000, 0]], [[0, 1, 2, 3]], 0)
        w.obj("water", [mk("water", water(s.sea_img, pat, light), haze=7000)])
        land({"land": mk("land", scenery((.060, .070, .045), .35), haze=3300), "tree": mk("tree", scenery((.026, .046, .034), .6), haze=3300)})
        wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; t = wd.node_tree; t.nodes.clear(); n = N(t)
        d = n("ShaderNodeVectorMath", _set={"operation": "SCALE"}, i0=n("ShaderNodeNewGeometry", 4), Scale=-1.0); xyz = [n("ShaderNodeSeparateXYZ", i, Vector=d) for i in range(3)]
        u = n.math("SUBTRACT", .5, n.math("DIVIDE", n.math("ARCTAN2", xyz[1], xyz[0]), 2 * env_maps.AZ_HALF))
        v = n.math("SQRT", n.math("DIVIDE", n.math("MAXIMUM", n.math("ARCSINE", xyz[2]), 1e-5), env_maps.EL_MAX))
        a = n("ShaderNodeBackground", Color=n("ShaderNodeTexEnvironment", _set={"image": light}), Strength=1.25)
        b = n("ShaderNodeBackground", Color=n("ShaderNodeTexImage", _set={"image": sky, "extension": "EXTEND"}, Vector=n("ShaderNodeCombineXYZ", X=u, Y=v)), Strength=1.0)
        bg = n("ShaderNodeMixShader", i0=t.nodes.new("ShaderNodeLightPath").outputs["Is Camera Ray"], i1=a, i2=b)   # sharp sky for the lens, blurred one for lighting
        t.links.new(bg, t.nodes.new("ShaderNodeOutputWorld").inputs[0])
        wd.cycles.sampling_method = "NONE"      # sky light comes from the single bounce ray; the sun is the only sampled light
        l = bpy.data.lights.new("sun", "SUN"); l.energy = 6.0; l.angle = math.radians(2.5); l.color = (1, .76, .50); l.cycles.use_multiple_importance_sampling = False
        so = bpy.data.objects.new("sun", l); sc.collection.objects.link(so); s.sun = so
        s.set_sun(*SUN_LAMP)
        cd = bpy.data.cameras.new("cam"); cd.sensor_fit = "VERTICAL"; cd.sensor_height = 24; cd.clip_start = .5; cd.clip_end = 40000
        s.cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(s.cam); sc.camera = s.cam
        r = sc.render; r.engine = "CYCLES"; r.resolution_x, r.resolution_y = width, height; r.use_persistent_data = True; r.film_transparent = False
        r.threads_mode = "AUTO"; r.image_settings.file_format = "PNG"; r.image_settings.compression = 25
        c = sc.cycles; c.device = "CPU"; c.max_bounces = 1; c.diffuse_bounces = 1; c.glossy_bounces = 1; c.transmission_bounces = 0; c.transparent_max_bounces = 2; c.volume_bounces = 0
        c.caustics_reflective = c.caustics_refractive = False; c.sample_clamp_indirect = 2; c.sample_clamp_direct = 12; c.use_adaptive_sampling = False; c.use_light_tree = False
        # Same sample pattern in every pixel (scrambling 0, fixed seed): 8 samples act like 8 fixed lights and 8 fixed sub-pixel offsets.
        # Result is grain-free and steady from frame to frame, so no denoiser (which smeared hangers and flickered) is needed.
        c.sampling_pattern = "TABULATED_SOBOL"; c.scrambling_distance = 0.0; c.use_denoising = False; c.light_sampling_threshold = 0.0
        c.pixel_filter_type = "BLACKMAN_HARRIS"; c.filter_width = 1.5; c.seed = 7
        v = sc.view_settings; v.view_transform = "Khronos PBR Neutral"; v.look = "None"; v.exposure = .10
        v.use_curve_mapping = True; cv = v.curve_mapping.curves[3]; [cv.points.new(*p) for p in ((.06, .042), (.25, .235), (.62, .665))]; v.curve_mapping.update()   # gentle film S-curve
    def set_sun(s, az, el):
        a, e = math.radians(az), math.radians(el)
        s.sun.rotation_euler = Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e))).to_track_quat("Z", "Y").to_euler()
    def camera(s, pos, look, lens, shift_y=0.0):
        s.cam.location = pos; s.cam.rotation_euler = (Vector(look) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        s.cam.data.lens = lens; s.cam.data.shift_y = shift_y
    def show_bridge(s, on):
        """Reel beat 10: the same water with no bridge (scenery, not a simulated collapse)."""
        for o in s.sc.objects:
            if o.name.startswith(("deck", "cables", "tower")): o.hide_render = not on
    def lod(s, eye, px):
        """Purely visual: far stiffeners sink into the web and far flange edges stay about one pixel thick, so neither shimmers."""
        r = s.deck_rest.copy(); d = np.linalg.norm(r + [0, 0, ROAD_Z] - eye, axis=1)
        for a, b, y in s.geo.stiff: r[a:b, 1] = y + (r[a:b, 1] - y) * (1 - env_maps.smooth(130, 420, d[a:b]))
        for a, b, z in s.geo.thin: r[a:b, 2] = z + np.sign(r[a:b, 2] - z) * np.maximum(.04, .6 * px * d[a:b])
        return r
    def pose(s, t, sea_t=None):
        """Deck, hangers and cables at simulated time t; sea at sea_t (the Reel runs the sea, which is scenery, in real time). Call after camera(): wires keep a minimum width of ~1 pixel."""
        eye = np.array(s.cam.location); px = 24 / s.cam.data.lens / s.height
        h, a = shape(s.deck_rest[:, 0], t); set_co(s.deck, deform(s.lod(eye, px), h, a))
        rad = lambda p, r, k: np.maximum(r, k * px * np.linalg.norm(p - eye, axis=1))
        V = []; F = []; n = 0
        def put(v, f):
            nonlocal n; V.append(v); F.append(np.asarray(f) + n); n += len(v)
        for sgn in (-1, 1):
            hh, aa = shape(CX, t); p = np.column_stack([CX, np.full(len(CX), sgn * HB), cable_z(CX) + hh - sgn * HB * np.sin(aa)])   # hangers of fixed length
            for q in [p] + [np.column_stack([x, np.full(len(x), sgn * HB), side_z(x)]) for x in SX]:
                put(tube_pts(q, rad(q, .24, .8), 8), tube_faces(len(q), 8))
            xx = np.concatenate([HX, -np.arange(GAP, SIDE - 40, GAP), L + np.arange(GAP, SIDE - 40, GAP)])
            hh, aa = shape(xx, t); top = np.where((xx > 0) & (xx < L), cable_z(np.clip(xx, 0, L)), side_z(xx)) + hh - sgn * HB * np.sin(aa)
            lo = deform(np.column_stack([xx, np.full(len(xx), sgn * (HB + .12)), np.full(len(xx), D / 2)]), hh, aa)
            hi = np.column_stack([xx, np.full(len(xx), sgn * (HB + .02)), top]); r0, r1 = rad(lo, .045, .55), rad(hi, .045, .55)
            an = np.arange(4) * np.pi / 2 + .4; ring = np.column_stack([np.cos(an), np.sin(an), 0 * an])
            v = np.stack([lo[:, None] + r0[:, None, None] * ring, hi[:, None] + r1[:, None, None] * ring], 1).reshape(-1, 3)
            put(v, [[8 * i + j, 8 * i + (j + 1) % 4, 8 * i + 4 + (j + 1) % 4, 8 * i + 4 + j] for i in range(len(xx)) for j in range(4)])
        V = np.vstack(V)
        if s.cables is None:
            g = Geo(); g.add(V, np.vstack(F), 0); s.cables = g.obj("cables", [s.wire_mat], True)
        else: set_co(s.cables, V)
        s.sea_img.pixels.foreach_set(s.sea.frame(t if sea_t is None else sea_t).ravel()); s.sea_img.update(); s.sea_img.update_tag()   # without the tag Cycles keeps the first water picture of the process
