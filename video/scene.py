"""Materials, light, camera and pose(state): puts every part where src.engine says it is."""
import os
import sys
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import parts  # noqa: E402
from parts import S, e  # noqa: E402

FLOOR_Z = -1.66
N_PUFF = 150
GAS_KEYS = ("fresh", "fire", "burnt", "front", "time", "glow", "thin")
CYL = list(range(4))
CANNON = 38.0                             # tilt of the bare tube, deg above level
CANNON_C = (0.0, 0.0, 1.25)               # where its middle sits


# ------------------------------------------------------------------- node helper
class Nodes:
    def __init__(self, tree):
        self.t = tree
        tree.nodes.clear()

    def n(self, kind, **kw):
        x = self.t.nodes.new(kind)
        for k, v in kw.items():
            setattr(x, k, v)
        return x

    def link(self, a, b):
        self.t.links.new(a, b)

    def put(self, sock, v):
        if hasattr(v, "links") or isinstance(v, bpy.types.NodeSocket):
            self.link(v, sock)
        else:
            sock.default_value = v

    def m(self, op, a, b=0.0, c=0.0, clamp=False):
        x = self.n("ShaderNodeMath", operation=op, use_clamp=clamp)
        for s, v in zip(x.inputs, (a, b, c)):
            self.put(s, v)
        return x.outputs[0]

    def v(self, op, a, b=(0, 0, 0), scale=None):
        x = self.n("ShaderNodeVectorMath", operation=op)
        self.put(x.inputs[0], a)
        if op == "SCALE":
            self.put(x.inputs["Scale"], scale)
        elif op not in ("LENGTH", "NORMALIZE", "ABSOLUTE"):
            self.put(x.inputs[1], b)
        return x.outputs["Value" if op in ("LENGTH", "DOT_PRODUCT", "DISTANCE") else "Vector"]

    def smooth(self, x, a, b, lo=0.0, hi=1.0):
        r = self.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        for s, v in zip(r.inputs, (x, a, b, lo, hi)):
            self.put(s, v)
        return r.outputs[0]

    def mix(self, f, a, b):
        x = self.n("ShaderNodeMix", data_type="RGBA")
        self.put(x.inputs[0], f)
        for s, v in ((x.inputs[6], a), (x.inputs[7], b)):
            self.put(s, (*v, 1) if isinstance(v, tuple) and len(v) == 3 else v)
        return x.outputs[2]

    def ramp(self, f, stops):
        x = self.n("ShaderNodeValToRGB")
        el = x.color_ramp.elements
        while len(el) < len(stops):
            el.new(0.5)
        for k, (p, c) in zip(el, stops):
            k.position, k.color = p, (*c, 1)
        self.put(x.inputs[0], f)
        return x.outputs[0]

    def value(self, name, v=0.0):
        x = self.n("ShaderNodeValue", name=name, label=name)
        x.outputs[0].default_value = v
        return x.outputs[0]

    def noise(self, vec, scale, detail=2.0, rough=0.5):
        x = self.n("ShaderNodeTexNoise")
        self.put(x.inputs["Vector"], vec)
        x.inputs["Scale"].default_value = scale
        x.inputs["Detail"].default_value = detail
        x.inputs["Roughness"].default_value = rough
        return x.outputs[0]

    def out(self, shader, kind="ShaderNodeOutputMaterial"):
        o = self.n(kind)
        self.link(shader, o.inputs["Surface"])


def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, Nodes(m.node_tree)


# --------------------------------------------------------------------- materials
def solid(name, col, metal, rough, heat=None, coat=0.0, grain=0.0, spec=0.5, fade=False, tint=.52):
    """Engine material. Object colour carries effects: R arriving, G dimmed, B heat."""
    m, N = new_mat(name)
    info = N.n("ShaderNodeObjectInfo")
    sep = N.n("ShaderNodeSeparateColor")
    N.link(info.outputs["Color"], sep.inputs[0])
    arrive, dim, hot = sep.outputs[0], sep.outputs[1], sep.outputs[2]
    base = N.mix(N.m("MULTIPLY", arrive, tint), col, (1.0, .30, .04))
    b = N.n("ShaderNodeBsdfPrincipled")
    lw = N.n("ShaderNodeLayerWeight")
    lw.inputs[0].default_value = .5
    rim = N.m("ADD", .035, N.m("MULTIPLY", N.m("POWER", lw.outputs["Facing"], 2.6), .85))
    emis = N.v("SCALE", (1.0, .33, .05), scale=N.m("MULTIPLY", arrive, rim))
    if heat == "rim":                                      # hot edge glow, the metal itself keeps its look
        glow = N.m("ADD", .02, N.m("MULTIPLY", N.m("POWER", lw.outputs["Facing"], 2.0), 1.25))
        emis = N.v("ADD", emis, N.v("SCALE", (1.25, .34, .03), scale=N.m("MULTIPLY", hot, glow)))
    elif heat:
        co = N.n("ShaderNodeTexCoord").outputs["Object"]
        xyz = N.n("ShaderNodeSeparateXYZ")
        N.link(co, xyz.inputs[0])
        x, y, z = xyz.outputs
        if heat == "wall":
            r = N.m("SQRT", N.m("ADD", N.m("MULTIPLY", x, x), N.m("MULTIPLY", y, y)))
            d = N.m("ADD", N.m("MULTIPLY", N.m("MAXIMUM", N.m("SUBTRACT", r, .43), 0), 1.6),
                    N.m("ADD", N.m("MULTIPLY", N.m("MAXIMUM", N.m("SUBTRACT", 2.15, z), 0), .42),
                        N.m("MULTIPLY", N.m("MAXIMUM", N.m("SUBTRACT", z, 2.295), 0), 1.2)))
        else:                              # piston: from the crown down
            d = N.m("MULTIPLY", N.m("SUBTRACT", .32, z), 1.0)
        wob = N.m("MULTIPLY", N.m("SUBTRACT", N.noise(co, 5.0, 0.0), .5), .12)
        fall = N.m("EXPONENT", N.m("DIVIDE", N.m("MULTIPLY", N.m("ADD", d, wob), -1.0),
                                   N.m("ADD", N.m("MULTIPLY", hot, .42), .03)))
        if heat == "wall":                                 # 1 - alpha carries the water level / 4: cooler below it
            wet = N.m("SUBTRACT", N.m("MULTIPLY", N.m("SUBTRACT", 1.0, info.outputs["Alpha"]), 4.0), z)
            fall = N.m("MULTIPLY", fall, N.m("SUBTRACT", 1.0, N.m("MULTIPLY", N.smooth(wet, -.03, .42), .80)))
        h = N.m("MULTIPLY", hot, fall, clamp=True)
        glow = N.ramp(h, [(0, (0, 0, 0)), (.12, (.03, .001, 0)), (.32, (.30, .010, 0)), (.58, (.85, .075, .002)), (.82, (1.1, .30, .008)), (1, (1.3, .68, .06))])
        emis = N.mix(N.m("GREATER_THAN", h, .001), emis, glow)
        base = N.mix(N.m("MULTIPLY", h, 3.5, clamp=True), base, (.05, .012, .008))
    k = N.m("SUBTRACT", 1.0, N.m("MULTIPLY", dim, .74))
    base = N.v("SCALE", base, scale=k)
    N.put(b.inputs["Base Color"], base)
    N.put(b.inputs["Metallic"], metal)
    if grain:
        co = N.n("ShaderNodeTexCoord").outputs["Object"]
        N.put(b.inputs["Roughness"], N.m("ADD", rough, N.m("MULTIPLY", N.m("SUBTRACT", N.noise(co, 9.0, 0.0), .5), grain)))
    else:
        b.inputs["Roughness"].default_value = rough
    N.put(b.inputs["Specular IOR Level"], N.m("MULTIPLY", spec, k))
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = .12
    if name == "rubber":                                   # a cool edge keeps the belt off the dark background
        edge = N.m("MULTIPLY", N.m("POWER", lw.outputs["Facing"], 2.2), .16)
        emis = N.v("ADD", emis, N.v("SCALE", (.62, .82, 1.0), scale=N.m("ADD", edge, .004)))
    if name == "paint":
        emis = N.mix(dim, (.22, .21, .19), (0, 0, 0))      # marks stay readable in shadow
    N.put(b.inputs["Emission Color"], emis)
    b.inputs["Emission Strength"].default_value = 1.0
    if fade:                                               # object alpha: lets a part appear softly
        tp, mx = N.n("ShaderNodeBsdfTransparent"), N.n("ShaderNodeMixShader")
        N.link(info.outputs["Alpha"], mx.inputs[0])
        N.link(tp.outputs[0], mx.inputs[1])
        N.link(b.outputs[0], mx.inputs[2])
        N.out(mx.outputs[0])
    else:
        N.out(b.outputs[0])
    return m


def gas_material(i):
    """Glow or smoke seen through the whole depth of the cylinder, worked out on its front surface only."""
    m, N = new_mat(f"gas{i}")
    P = {k: N.value(k) for k in GAS_KEYS}
    geo = N.n("ShaderNodeNewGeometry")
    co = N.n("ShaderNodeTexCoord").outputs["Object"]
    facing = N.m("ABSOLUTE", N.v("DOT_PRODUCT", geo.outputs["Normal"], geo.outputs["Incoming"]))
    tr = N.n("ShaderNodeVectorTransform", vector_type="VECTOR", convert_from="WORLD", convert_to="OBJECT")
    N.link(geo.outputs["Incoming"], tr.inputs[0])
    mid = N.v("SUBTRACT", co, N.v("SCALE", tr.outputs[0], scale=N.m("MULTIPLY", facing, .40)))
    rot = N.n("ShaderNodeVectorRotate", rotation_type="Z_AXIS")            # slow swirl round the cylinder
    N.link(mid, rot.inputs["Vector"])
    N.put(rot.inputs["Angle"], N.m("MULTIPLY", P["time"], .55))
    comb = N.n("ShaderNodeCombineXYZ")
    N.put(comb.inputs[2], N.m("MULTIPLY", P["time"], -.45))
    drift = N.v("ADD", rot.outputs[0], comb.outputs[0])
    n1 = N.noise(drift, 2.7, 1.5, .45)
    n2 = N.noise(N.v("ADD", rot.outputs[0], N.v("SCALE", comb.outputs[0], scale=2.6)), 3.4, 1.0, .5)
    heart = N.m("POWER", facing, 1.3)                                      # 1 looking through the middle, 0 at the wall
    dist = N.v("DISTANCE", mid, (parts.PLUG[0] * S, parts.PLUG[1] * S, e.ROOF_Z * S))
    edge = N.m("ADD", dist, N.m("MULTIPLY", N.m("SUBTRACT", n2, .5), .30))
    lit = N.m("MULTIPLY", N.smooth(edge, P["front"], N.m("SUBTRACT", P["front"], .12)), N.m("MINIMUM", P["fire"], 1.0), clamp=True)
    q = N.m("DIVIDE", N.m("SUBTRACT", edge, N.m("SUBTRACT", P["front"], .09)), .07)
    rim = N.m("MULTIPLY", N.m("EXPONENT", N.m("MULTIPLY", N.m("MULTIPLY", q, q), -1.0)), .30)      # bright flame front
    core = N.m("ADD", N.m("ADD", N.m("MULTIPLY", N.m("SUBTRACT", n2, .5), 1.7), N.m("ADD", -.02, N.m("MULTIPLY", heart, .80))), rim, clamp=True)
    fire = N.ramp(N.m("MULTIPLY", core, P["glow"], clamp=True),
                  [(0, (.42, .030, .0)), (.2, (.92, .15, .002)), (.45, (1.12, .44, .008)), (.72, (1.5, .95, .06)), (1, (2.3, 2.0, .85))])
    blue = N.mix(N.m("ADD", N.m("MULTIPLY", N.smooth(n1, .30, .68), .72), N.m("MULTIPLY", N.m("POWER", heart, 1.8), .38)), (.004, .060, .33), (.045, .36, 1.05))
    grey = N.mix(N.m("ADD", N.m("MULTIPLY", N.smooth(n1, .30, .68), .85), N.m("MULTIPLY", N.m("POWER", heart, 1.8), .28)), (.024, .018, .014), (.215, .168, .128))
    wsum = N.m("MAXIMUM", N.m("ADD", P["fresh"], P["burnt"]), 1e-4)
    cold = N.mix(N.m("DIVIDE", P["burnt"], wsum), blue, grey)
    col = N.mix(lit, cold, fire)
    dens = N.m("ADD", N.m("MULTIPLY", P["fresh"], N.m("ADD", .45, N.m("MULTIPLY", n1, .75))),
               N.m("MULTIPLY", P["burnt"], N.m("ADD", 1.0, N.m("MULTIPLY", n1, 1.7))))
    k = N.m("ADD", N.m("MULTIPLY", dens, N.m("SUBTRACT", 1.0, lit)), N.m("MULTIPLY", lit, 2.6))
    alpha = N.m("SUBTRACT", 1.0, N.m("EXPONENT", N.m("MULTIPLY", N.m("MULTIPLY", N.m("MULTIPLY", k, P["thin"]), N.m("ADD", heart, .03)), -1.0)))
    alpha = N.m("MULTIPLY", alpha, N.m("SUBTRACT", 1.0, geo.outputs["Backfacing"]))
    em, tp, mx = N.n("ShaderNodeEmission"), N.n("ShaderNodeBsdfTransparent"), N.n("ShaderNodeMixShader")
    N.link(col, em.inputs[0])
    N.link(alpha, mx.inputs[0])
    N.link(tp.outputs[0], mx.inputs[1])
    N.link(em.outputs[0], mx.inputs[2])
    N.out(mx.outputs[0])
    m.cycles.emission_sampling = "NONE"
    return m


def flame_material(name):
    """Jet of flame: white-yellow where it starts, then orange, then smoke; streaks run along the flow."""
    m, N = new_mat(name)
    power, time, reach = N.value("power"), N.value("time"), N.value("reach", 1.0)
    geo = N.n("ShaderNodeNewGeometry")
    f = N.m("ABSOLUTE", N.v("DOT_PRODUCT", geo.outputs["Normal"], geo.outputs["Incoming"]))
    at = N.n("ShaderNodeAttribute", attribute_name="flow")
    sep = N.n("ShaderNodeSeparateXYZ")
    N.link(at.outputs["Vector"], sep.inputs[0])
    u = sep.outputs[0]
    c = N.n("ShaderNodeCombineXYZ")
    N.put(c.inputs[0], N.m("SUBTRACT", N.m("MULTIPLY", u, 3.6), N.m("MULTIPLY", time, 9.0)))
    N.put(c.inputs[1], N.m("MULTIPLY", sep.outputs[1], 1.0))
    N.put(c.inputs[2], N.m("ADD", N.m("MULTIPLY", sep.outputs[2], 1.0), N.m("MULTIPLY", time, 1.3)))
    n = N.noise(c.outputs[0], 1.7, 2.0, .55)
    way = N.m("DIVIDE", u, reach)
    heat = N.m("ADD", N.m("SUBTRACT", 1.02, N.m("MULTIPLY", way, .92)), N.m("ADD", N.m("MULTIPLY", N.m("SUBTRACT", n, .5), 1.1), N.m("MULTIPLY", N.m("SUBTRACT", f, .6), .45)), clamp=True)
    col = N.ramp(heat, [(0, (.075, .058, .045)), (.16, (.42, .06, .008)), (.36, (1.05, .24, .006)), (.64, (1.25, .56, .02)), (.86, (1.6, 1.15, .14)), (1, (2.3, 2.0, .8))])
    tail = N.smooth(N.m("ADD", way, N.m("MULTIPLY", N.m("SUBTRACT", n, .5), .42)), 1.0, .50)
    a = N.m("MULTIPLY", N.m("MULTIPLY", N.smooth(f, .10, .85), tail), N.m("ADD", .80, N.m("MULTIPLY", n, .5)))
    a = N.m("MULTIPLY", N.m("MULTIPLY", a, power, clamp=True), N.m("SUBTRACT", 1.0, geo.outputs["Backfacing"]))
    em, tp, mx = N.n("ShaderNodeEmission"), N.n("ShaderNodeBsdfTransparent"), N.n("ShaderNodeMixShader")
    N.link(col, em.inputs[0])
    N.link(a, mx.inputs[0])
    N.link(tp.outputs[0], mx.inputs[1])
    N.link(em.outputs[0], mx.inputs[2])
    N.out(mx.outputs[0])
    m.cycles.emission_sampling = "NONE"
    return m


def puff_material():
    """Soft disc that always faces the camera: colour from the object, edge fades out, broken up by noise."""
    m, N = new_mat("puff")
    info = N.n("ShaderNodeObjectInfo")
    obj = N.n("ShaderNodeTexCoord").outputs["Object"]
    f = N.m("SUBTRACT", 1.0, N.m("MULTIPLY", N.v("DOT_PRODUCT", obj, obj), 1.0), clamp=True)     # 1 in the middle, 0 at the rim
    co = N.v("ADD", obj, N.v("SCALE", (1, 1, 1), scale=N.m("MULTIPLY", info.outputs["Random"], 40.0)))
    n = N.smooth(N.noise(co, 1.5, 2.0), .25, .70)
    a = N.m("MULTIPLY", N.m("MULTIPLY", N.m("POWER", f, 1.4), N.m("ADD", .35, N.m("MULTIPLY", n, .75))), info.outputs["Alpha"], clamp=True)
    em, tp, mx = N.n("ShaderNodeEmission"), N.n("ShaderNodeBsdfTransparent"), N.n("ShaderNodeMixShader")
    N.link(info.outputs["Color"], em.inputs[0])
    N.link(a, mx.inputs[0])
    N.link(tp.outputs[0], mx.inputs[1])
    N.link(em.outputs[0], mx.inputs[2])
    N.out(mx.outputs[0])
    m.cycles.emission_sampling = "NONE"
    return m


def water_material():
    """Clear cyan with bright streaks running up; level rises from the bottom."""
    m, N = new_mat("water")
    level, time, vis = N.value("level", 9.0), N.value("time"), N.value("vis", 1.0)
    info = N.n("ShaderNodeObjectInfo")
    sep = N.n("ShaderNodeSeparateColor")
    N.link(info.outputs["Color"], sep.inputs[0])
    co = N.n("ShaderNodeTexCoord").outputs["Object"]
    xyz = N.n("ShaderNodeSeparateXYZ")
    N.link(co, xyz.inputs[0])
    c = N.n("ShaderNodeCombineXYZ")
    N.put(c.inputs[0], N.m("MULTIPLY", xyz.outputs[0], 2.4))
    N.put(c.inputs[1], N.m("MULTIPLY", xyz.outputs[1], 2.4))
    N.put(c.inputs[2], N.m("MULTIPLY", N.m("SUBTRACT", xyz.outputs[2], N.m("MULTIPLY", time, 1.5)), .42))
    loc = N.v("ADD", c.outputs[0], N.v("SCALE", info.outputs["Location"], scale=3.1))
    n = N.noise(loc, 7.0, 2.0, .6)
    vo = N.n("ShaderNodeTexVoronoi")
    cv = N.v("ADD", co, N.v("SCALE", (0, 0, -1.25), scale=time))
    N.link(cv, vo.inputs["Vector"])
    vo.inputs["Scale"].default_value = 10.0
    pick = N.n("ShaderNodeSeparateColor")
    N.link(vo.outputs["Color"], pick.inputs[0])
    size = N.m("MULTIPLY", N.smooth(pick.outputs[0], .22, 1.0), .33)   # most cells have no bubble
    bub = N.smooth(vo.outputs["Distance"], size, N.m("MULTIPLY", size, .55))
    col = N.mix(N.smooth(n, .36, .66), (.0, .12, .17), (.05, .80, .86))
    col = N.mix(N.m("MULTIPLY", bub, .8), col, (.70, 1.35, 1.35))
    wave = N.n("ShaderNodeCombineXYZ")
    N.put(wave.inputs[0], xyz.outputs[0])
    N.put(wave.inputs[1], N.m("MULTIPLY", time, 2.6))
    N.put(wave.inputs[2], info.outputs["Random"])
    top = N.m("ADD", level, N.m("MULTIPLY", N.m("SUBTRACT", N.noise(wave.outputs[0], 7.0, 1.0), .5), .11))
    surf = N.smooth(N.m("SUBTRACT", top, xyz.outputs[2]), .055, .015)
    col = N.mix(surf, col, (.8, 1.7, 1.7))
    col = N.v("SCALE", col, scale=N.m("SUBTRACT", 1.0, N.m("MULTIPLY", sep.outputs[1], .7)))
    em, tp, mx, gl, ad = (N.n(k) for k in ("ShaderNodeEmission", "ShaderNodeBsdfTransparent", "ShaderNodeMixShader",
                                           "ShaderNodeBsdfGlossy", "ShaderNodeAddShader"))
    N.link(col, em.inputs[0])
    em.inputs[1].default_value = .85
    gl.inputs["Color"].default_value = (.10, .12, .12, 1)
    gl.inputs["Roughness"].default_value = .12
    N.link(em.outputs[0], ad.inputs[0])
    N.link(gl.outputs[0], ad.inputs[1])
    a = N.m("MULTIPLY", N.m("LESS_THAN", xyz.outputs[2], top), N.m("MULTIPLY", vis, .86))
    N.link(a, mx.inputs[0])
    N.link(tp.outputs[0], mx.inputs[1])
    N.link(ad.outputs[0], mx.inputs[2])
    N.out(mx.outputs[0])
    m.cycles.emission_sampling = "NONE"
    return m


def materials():
    M = dict(
        steel=solid("steel", (.62, .63, .65), 1, .20),
        crank=solid("crank", (.58, .59, .61), 1, .23, grain=.08),
        cam=solid("cam", (.55, .57, .60), 1, .17),
        valve=solid("valve", (.70, .70, .72), 1, .16, heat="rim"),
        spring=solid("spring", (.40, .46, .55), 1, .26),
        ring=solid("ring", (.16, .165, .18), 1, .30),
        alu=solid("alu", (.80, .81, .83), 1, .33, heat="piston", grain=.08),
        head=solid("head", (.50, .52, .55), 1, .40, heat="wall", grain=.10),
        block=solid("block", (.095, .122, .160), .35, .42, heat="wall", grain=.12),
        sump=solid("sump", (.030, .036, .046), .3, .38),
        cast=solid("cast", (.34, .32, .31), 1, .42, grain=.10),
        tube=solid("tube", (.46, .49, .53), 1, .30, heat="wall", grain=.08),
        cut=solid("cut", (.80, .74, .62), 0, .42, heat="wall"),
        bronze=solid("bronze", (.72, .40, .14), 1, .26),
        stand=solid("stand", (.075, .088, .110), .3, .40),
        ceramic=solid("ceramic", (.85, .85, .82), 0, .20, coat=.6),
        rubber=solid("rubber", (.012, .012, .013), 0, .52, spec=.4, fade=True, tint=.92),
        wheel=solid("wheel", (.46, .48, .53), .88, .33, grain=.06, fade=True),
        fly=solid("fly", (.30, .32, .35), 1, .27, grain=.08),
        paint=solid("paint", (.90, .88, .82), 0, .45, fade=True),
        black=solid("black", (.02, .02, .022), 0, .5),
        band=solid("band", (.02, .10, .30), 0, .3),
        jet=flame_material("jet"), blast=flame_material("blast"),
        water=water_material(), gas0=gas_material(0))
    for i in CYL[1:]:
        M[f"gas{i}"] = gas_material(i)
    return M


# ------------------------------------------------------------------ light, world
def room_image(w=1024, h=512):
    """What metal sees, as an equirectangular picture: a dim room with big soft panels."""
    v, u = np.meshgrid((np.arange(h) + .5) / h, (np.arange(w) + .5) / w, indexing="ij")
    ph, el = (u - .5) * -2 * np.pi, (v - .5) * np.pi             # the middle of the picture is +X
    d = np.stack([np.cos(el) * np.cos(ph), np.cos(el) * np.sin(ph), np.sin(el)], -1)
    k = d[..., 2] * .5 + .5
    img = np.stack([np.interp(k, [0, .48, 1], c) for c in ((.034, .045, .16), (.040, .055, .19), (.052, .072, .24))], -1)
    sm = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))
    # az (0 = -Y, + toward -X), el, half width and height as tangents, soft edge, colour
    for az, e_, w_, h_, soft, col in ((62, 28, .42, .85, .12, (1.55, 1.50, 1.42)), (-58, 18, .20, 1.1, .08, (.75, .95, 1.25)),
                                      (5, 72, .75, .40, .15, (1.5, 1.5, 1.5)), (150, 25, .5, .7, .2, (.5, .75, 1.2)),
                                      (12, -4, .10, .5, .06, (.55, .58, .62))):
        f = np.array(cam_dir(az, e_))
        rt = np.array([np.cos(np.radians(az)), -np.sin(np.radians(az)), 0])
        up = np.cross(rt, f)
        q = np.maximum(d @ f, 1e-3)
        a, b = np.abs(d @ rt) / q, np.abs(d @ up) / q
        img += (sm((w_ + soft - a) / (2 * soft)) * sm((h_ + soft - b) / (2 * soft)))[..., None] * np.array(col)
    im = bpy.data.images.new("room", w, h, float_buffer=True)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(np.concatenate([img, np.ones((h, w, 1))], -1).astype(np.float32).ravel())
    im.pack()
    return im


def world():
    w = bpy.data.worlds.new("studio")
    bpy.context.scene.world = w
    w.use_nodes = True
    N = Nodes(w.node_tree)
    lp = N.n("ShaderNodeLightPath")
    win = N.n("ShaderNodeTexCoord").outputs["Window"]
    sep = N.n("ShaderNodeSeparateXYZ")
    N.link(win, sep.inputs[0])
    dx = N.m("MULTIPLY", N.m("SUBTRACT", sep.outputs[0], .5), 1.0)
    dy = N.m("MULTIPLY", N.m("SUBTRACT", sep.outputs[1], .58), 1.25)
    r = N.m("SQRT", N.m("ADD", N.m("MULTIPLY", dx, dx), N.m("MULTIPLY", dy, dy)))
    bg = N.ramp(r, [(0, (.070, .112, .180)), (.30, (.032, .055, .095)), (.75, (.0075, .0125, .024))])
    tex = N.n("ShaderNodeTexEnvironment", image=room_image())
    acc = tex.outputs[0]
    bgd = N.n("ShaderNodeBackground")
    tint = N.n("ShaderNodeRGB", name="tone").outputs[0]
    N.link(N.mix(lp.outputs["Is Camera Ray"], acc, N.v("MULTIPLY", bg, tint)), bgd.inputs[0])
    N.out(bgd.outputs[0], "ShaderNodeOutputWorld")
    w.cycles.sampling_method = "NONE"


def look(loc, target, roll=0.0):
    q = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y")
    return q @ Euler((0, 0, np.radians(roll))).to_quaternion()


def area(name, az, el, dist, size, power, col, target=(0, 0, 1.3)):
    L = bpy.data.lights.new(name, "AREA")
    L.shape, L.size, L.size_y, L.energy, L.color = "RECTANGLE", size[0], size[1], power, col
    o = bpy.data.objects.new(name, L)
    bpy.context.scene.collection.objects.link(o)
    o.location = cam_dir(az, el) * dist + Vector(target)
    o.rotation_euler = look(o.location, target).to_euler()
    o.visible_glossy = False                # the world panels do the reflections
    return o


def cam_dir(az, el):
    a, b = np.radians(az), np.radians(el)
    return Vector((-np.sin(a) * np.cos(b), -np.cos(a) * np.cos(b), np.sin(b)))


def floor():
    """Soft contact shadow painted on the background: no light is sampled, so no grain."""
    me = parts.raw("floor", [(*p, 0) for p in parts.circle(4.6)], [tuple(range(72))])
    m, N = new_mat("floor")
    co = N.n("ShaderNodeNewGeometry").outputs["Position"]
    cx, sx, sy, fade = N.value("cx"), N.value("sx", 2.4), N.value("sy", 1.0), N.value("fade", 1.0)
    xyz = N.n("ShaderNodeSeparateXYZ")
    N.link(co, xyz.inputs[0])
    x, y = N.m("DIVIDE", N.m("SUBTRACT", xyz.outputs[0], cx), sx), N.m("DIVIDE", xyz.outputs[1], sy)
    d = N.m("SQRT", N.m("ADD", N.m("MULTIPLY", x, x), N.m("MULTIPLY", y, y)))
    k = N.m("ADD", N.m("MULTIPLY", N.smooth(d, 1.9, .3), .55), N.m("MULTIPLY", N.smooth(d, 1.15, .75), .25))
    em, tp, mx = N.n("ShaderNodeEmission"), N.n("ShaderNodeBsdfTransparent"), N.n("ShaderNodeMixShader")
    em.inputs[0].default_value = (.0012, .0022, .0045, 1)
    N.link(N.m("MULTIPLY", k, fade), mx.inputs[0])
    N.link(tp.outputs[0], mx.inputs[1])
    N.link(em.outputs[0], mx.inputs[2])
    N.out(mx.outputs[0])
    m.cycles.emission_sampling = "NONE"
    me.materials.append(m)
    o = bpy.data.objects.new("floor", me)
    o.location.z = FLOOR_Z
    o.visible_glossy = o.visible_diffuse = o.visible_shadow = False
    bpy.context.scene.collection.objects.link(o)
    return o


ARC_N, ARC_LINES = 13, 6


def arc_points(size, seed):
    """Jagged lines of an electric arc in the picture plane: (lines, points, 2) and widths."""
    r = np.random.default_rng(9000 + seed)
    out, wid = [], []

    def jag(a, b, rough):
        u = np.linspace(0, 1, ARC_N)
        d = np.subtract(b, a)
        side = np.array([-d[1], d[0]])
        k = r.normal(size=ARC_N) * rough
        k[0] = k[-1] = 0
        return np.asarray(a) + u[:, None] * d + (np.convolve(k, [.25, .5, .25], "same") + .5 * k)[:, None] * side
    main = jag((0, 0), size * np.array([r.uniform(-.75, .75), r.uniform(-.95, -.6)]), .12)
    second = jag((0, 0), size * np.array([r.uniform(-1.1, 1.1), r.uniform(-.7, -.1)]), .12)
    out += [main, second]
    wid += [1.0, .75]
    for k in range(ARC_LINES - 2):
        base = (main, second)[k % 2][r.integers(3, ARC_N - 2)]
        a = r.uniform(-np.pi, 0)
        out.append(jag(base, base + size * r.uniform(.22, .5) * np.array([np.cos(a), np.sin(a) * .8]), .14))
        wid.append(.42)
    return np.array(out), np.array(wid)


def arc_object():
    n = ARC_LINES * ARC_N
    f = [(l * ARC_N * 2 + 2 * i, l * ARC_N * 2 + 2 * i + 1, l * ARC_N * 2 + 2 * i + 3, l * ARC_N * 2 + 2 * i + 2)
         for l in range(ARC_LINES) for i in range(ARC_N - 1)]
    me = bpy.data.meshes.new("arc")
    me.from_pydata([(0, 0, 0)] * (2 * n), [], f)
    m, N = new_mat("arc")
    em = N.n("ShaderNodeEmission")
    em.inputs[0].default_value = (2.6, 3.2, 5.0, 1)
    N.out(em.outputs[0])
    m.cycles.emission_sampling = "NONE"
    me.materials.append(m)
    o = bpy.data.objects.new("arc", me)
    o.visible_shadow = o.visible_diffuse = o.visible_glossy = False
    bpy.context.scene.collection.objects.link(o)
    return o


class Scene:
    """Holds the built film set. pose(state) then render()."""

    def __init__(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.sc = bpy.context.scene
        self.M = materials()
        self.P = parts.build(self.M)
        self.rig = bpy.data.objects.new("rig", None)
        self.sc.collection.objects.link(self.rig)
        # display feet for the finished engine
        self.P["feet"] = parts.add("feet", parts.join([parts.bevel(parts.box((x - 16, x + 16), (6, 88), (-165.5, -104)), 2)
                                                       for x in (-120, 120)]), [self.M["black"]])
        for o in self.P.values():
            o.parent = self.rig
        t = np.tan(np.radians(CANNON))              # rest under the tilted tube; does not move with it
        top = lambda x: 100 * CANNON_C[2] + x * t - (parts.TUBE_R + .5) / np.cos(np.radians(CANNON))
        self.P["cradle"] = parts.add("cradle", parts.join(
            [parts.bevel(parts.extrude([(x - 9, -166), (x + 9, -166), (x + 9, top(x + 9)), (x - 9, top(x - 9))], 2, 40, "Y"), 1)
             for x in (-32, 30)] + [parts.bevel(parts.box((-62, 60), (-24, 66), (-166, -154)), 2)]), [self.M["stand"]])
        for i in CYL:
            g = self.P[f"gas{i}"]
            g.visible_shadow = False
            g.visible_diffuse = False
        for n in ["jet", "blast"] + [f"water{k}" for k in range(5)]:
            self.P[n].visible_shadow = False
        for n in ("jet", "blast"):
            self.P[n].visible_diffuse = False
        self.gas_co = [np.array([v.co[:] for v in self.P[f"gas{i}"].data.vertices]) for i in CYL]
        self.teeth, self.tooth_now = {}, {}
        for n, lo, hi in (("crank_pulley", e.CRANK_PULLEY_R - 4.8, e.CRANK_PULLEY_R - .3), ("cam_pulley", e.CAM_PULLEY_R - 4.8, e.CAM_PULLEY_R - .3),
                          ("flywheel", e.FLYWHEEL_D / 2 - .5, e.FLYWHEEL_D / 2 + 4)):
            v = np.array([v.co[:] for v in self.P[n].data.vertices])
            r = np.hypot(v[:, 1], v[:, 2])
            t_ = (r > lo * S) & (r < hi * S) & (np.abs(v[:, 0]) < .135)
            if n == "flywheel":                            # only the ring gear, not the rim
                t_ &= v[:, 0] > .005
            flat = v.copy()
            flat[t_, 1:] *= ((lo * .4 + hi * .6) * S / r[t_])[:, None]
            self.teeth[n] = (v, flat)
        self._puffs()
        world()
        self.floor = floor()
        self.arc = arc_object()
        self.key = area("key", 48, 48, 9, (5.0, 4.0), 900, (1.0, .955, .89))
        self.rim = area("rim", -128, 38, 9, (3.0, 5.0), 750, (.55, .76, 1.0))
        self.fill = area("fill", -28, 8, 10, (5.0, 5.0), 170, (.72, .85, 1.0))
        self.front = area("front", 96, 22, 8, (4.0, 5.0), 800, (1.0, .97, .93), (-2, 0, 1.6))
        self.low = area("low", 30, 4, 7, (4.0, 2.5), 0, (.95, .98, 1.0), (0, 0, -.1))
        self.fire = []
        for i in CYL:
            L = bpy.data.lights.new(f"fire{i}", "POINT")
            L.color, L.shadow_soft_size = (1.0, .46, .13), .16
            o = bpy.data.objects.new(f"fire{i}", L)
            o.visible_glossy = False
            o.parent = self.rig
            self.sc.collection.objects.link(o)
            self.fire.append(o)
        L = bpy.data.lights.new("flash", "POINT")
        L.color, L.shadow_soft_size = (1.0, .6, .28), .2
        self.flash = bpy.data.objects.new("flash", L)
        self.flash.visible_glossy = False
        self.sc.collection.objects.link(self.flash)
        self.cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        self.sc.collection.objects.link(self.cam)
        self.sc.camera = self.cam
        self.cam.data.sensor_fit = "HORIZONTAL"
        self.settings()

    def _puffs(self):
        c = parts.circle(1.0, n=28)
        me = parts.raw("puff", np.column_stack([c, 0 * c[:, 0]]), [tuple(range(28))])
        me.materials.append(puff_material())
        self.puffs = []
        for k in range(N_PUFF):
            o = bpy.data.objects.new(f"puff{k}", me)
            o.visible_shadow = o.visible_diffuse = o.visible_glossy = False
            self.sc.collection.objects.link(o)
            self.puffs.append(o)

    def settings(self, w=864, h=1536, spp=6):
        r = self.sc.render
        r.engine = "CYCLES"
        c = self.sc.cycles
        c.device, c.samples, c.use_adaptive_sampling = "CPU", spp, False
        c.use_denoising, c.denoiser, c.denoising_input_passes = True, "OPENIMAGEDENOISE", "RGB_ALBEDO_NORMAL"
        c.denoising_prefilter, c.denoising_quality = "FAST", "BALANCED"
        c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces = 3, 1, 2, 0
        c.transparent_max_bounces = 90
        c.caustics_reflective = c.caustics_refractive = False
        c.use_light_tree = False
        c.sample_clamp_indirect, c.sample_clamp_direct = 3.0, 12.0
        c.blur_glossy = 1.0
        c.pixel_filter_type, c.filter_width = "BLACKMAN_HARRIS", 1.4
        c.seed = 7
        r.use_persistent_data = True
        r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
        self.sc.view_settings.view_transform = "Khronos PBR Neutral"    # keeps fire yellow and blue blue
        self.sc.view_settings.look = "None"
        self.sc.view_settings.exposure = 0.32
        r.image_settings.file_format = "PNG"
        r.image_settings.compression = 20

    # ------------------------------------------------------------------ posing
    def fx(self, o, arrive=0.0, dim=0.0, heat=0.0, alpha=1.0):
        c = (arrive, dim, heat, alpha)
        if any(abs(a - b) > 1e-5 for a, b in zip(o.color, c)):
            o.color = c

    def show(self, o, on):
        if o.hide_render == on:
            o.hide_render = not on

    def pose(self, st):
        """st: see shots.state()."""
        P, th = self.P, float(st["theta"])
        on = st["parts"]                    # name -> dict(off, arrive, dim, heat)
        for n, o in P.items():
            self.show(o, n in on)

        def place(n, x=0.0, y=0.0, z=0.0, rx=0.0, sz=1.0):
            if n not in on:
                return
            a = on[n]
            f = a.get("off", (0, 0, 0))
            t = a.get("tilt", (0, 0, 0))
            o = P[n]
            o.location = (x * S + f[0], y * S + f[1], z * S + f[2])
            o.rotation_euler = (np.radians(rx + t[0]), np.radians(t[1]), np.radians(t[2]))
            o.scale = (1, 1, sz)
            self.fx(o, a.get("arrive", 0), a.get("dim", 0), a.get("heat", 0), 1 - a["cool"] / 4 if a.get("cool") else a.get("alpha", 1))

        cam_th = st.get("cam_theta", th)
        for i in CYL:
            x = e.CYL_X[i]
            py, pz = e.crank_pin(th, i)
            zp = st.get("piston_z", {}).get(i, float(e.piston_pin_z(th, i)))
            place(f"piston{i}", x, 0, zp)
            place(f"rod{i}", x, py, pz, e.rod_angle(th, i))
            place(f"throw{i}", x, 0, 0, th)
            place(f"cam{i}", x, 0, e.CAM_Z, e.cam_angle(cam_th))
            for n in ("block", "case", "head", "stub", "trumpet"):
                dx = {"stub": e.EXHAUST_DX, "trumpet": e.INTAKE_DX}.get(n, 0)
                place(f"{n}{i}", x + dx)
            place(f"lug{i}", x)
            place(f"plug{i}", x + parts.PLUG[0], parts.PLUG[1], e.ROOF_Z)
        place("plug_s", e.CYL_X[0] + parts.PLUG[0], parts.PLUG[1], e.ROOF_Z)
        for i in CYL:
            x = e.CYL_X[i]
            for w in ("intake", "exhaust"):
                lift = st.get("lift", {}).get((i, w))
                lift = float(e.valve_lift(cam_th, i, w)) if lift is None else lift
                vx = x + e.VALVES[w]["dx"]
                place(f"valve_{w}{i}", vx, 0, e.VALVE_SEAT_Z - lift)
                place(f"bucket_{w}{i}", vx, 0, e.VALVE_SEAT_Z + e.VALVE_L + e.BUCKET_CROWN - lift)
                place(f"spring_{w}{i}", vx, 0, parts.SPRING_Z0, sz=(parts.SPRING_L - lift) / parts.SPRING_L)
                place(f"guide_{w}{i}", vx)
        for k in range(5):
            place(f"water{k}", (k - 2) * e.BORE_SPACING)
        x1 = e.CYL_X[0]
        for n in ("tube", "cap", "head_s", "lug_s", "stand", "shells"):
            place(n, x1)
        place("jet", x1 + e.EXHAUST_DX)
        place("blast", x1)
        for n, k in (("jet", "jet"), ("blast", "blast")):
            if n in on:
                nd = P[n].data.materials[0].node_tree.nodes
                for q_, v in zip(("power", "time", "reach"), st[k]):
                    nd[q_].outputs[0].default_value = float(v)
        for n in ("sump", "feet", "cradle"):
            place(n)
        place("flywheel", st.get("fly_x", e.FLYWHEEL_X), 0, 0, th)
        place("crank_pulley", e.BELT_X, 0, 0, th)
        place("cam_pulley", e.BELT_X, 0, e.CAM_Z, e.cam_angle(cam_th))
        place("belt", e.BELT_X)
        ty, tz = e.belt_geometry()["tensioner"]
        place("roller", e.BELT_X, ty, tz, -np.degrees(e.belt_travel(st.get("belt_theta", th)) / e.TENSIONER_R))
        place("roller_hub", e.BELT_X, ty, tz)
        if "belt" in on:
            me = P["belt"].data
            me.vertices.foreach_set("co", parts.belt_vertices(st.get("belt_theta", th), 1 - .85 * st.get("soft", {}).get("belt", 0.0)).ravel())
            me.update()
            mark = self.M["rubber" if st.get("belt_plain") else "paint"]
            if me.materials[1] != mark:
                me.materials[1] = mark
        for n, (rest, flat) in self.teeth.items():         # blurred teeth: slide them to their mean radius
            k = st.get("soft", {}).get(n, 0.0)
            if n in on and abs(k - self.tooth_now.get(n, 0)) > .01:
                P[n].data.vertices.foreach_set("co", (rest * (1 - k) + flat * k).ravel())
                P[n].data.update()
                self.tooth_now[n] = k
        # whole-machine movement: rotation about a point, in scene units
        rk = st.get("rig", {})
        piv = Vector(rk.get("pivot", (0, 0, 0)))
        rot = Euler([np.radians(a) for a in rk.get("rot", (0, 0, 0))]).to_matrix().to_4x4()
        self.rig.matrix_world = Matrix.Translation(Vector(rk.get("loc", (0, 0, 0))) + piv) @ rot @ Matrix.Translation(-piv)
        rigm = self.rig.matrix_world.copy()
        # gas
        for i in CYL:
            g = st["gas"].get(i)
            L = self.fire[i]
            o = P[f"gas{i}"]
            hot = 0.0
            if g:
                z0, z1 = g["z0"], g["z1"]
                self.show(o, z1 - z0 > .05)
                co = self.gas_co[i].copy()
                co[:, 2] = np.where(co[:, 2] < .5, z0 * S, z1 * S)
                o.data.vertices.foreach_set("co", co.ravel())
                o.data.update()
                f = g.get("off", (0, 0, 0))
                o.location = (e.CYL_X[i] * S + f[0], f[1], f[2])
                nodes = o.data.materials[0].node_tree.nodes
                for k in GAS_KEYS:
                    v = float(g.get(k, 1.0 if k == "thin" else 0.0))
                    if nodes[k].outputs[0].default_value != v:
                        nodes[k].outputs[0].default_value = v
                hot = g.get("light", 0.0)
                L.location = (e.CYL_X[i] * S + f[0], f[1] - .05, (z0 + z1) / 2 * S + f[2])
            else:
                self.show(o, False)
            L.data.energy = hot
            self.show(L, hot > .01)
        c = st["cam"]
        d = self.cam.data
        d.lens = c.get("lens", 60)
        d.sensor_width = 36 * 1080 / 1920
        dist = c["w"] * d.lens / d.sensor_width
        t = Vector(c["target"])
        self.cam.location = t + cam_dir(c["az"], c["el"]) * dist
        self.cam.rotation_euler = look(self.cam.location, t, c.get("roll", 0)).to_euler()
        d.shift_x, d.shift_y = c.get("sx", 0.0), c.get("sy", -160 / 1080)
        d.clip_start, d.clip_end = .05, 200
        face = self.cam.rotation_euler.copy()
        # puffs: (x, y, z, radius, (r, g, b), alpha), in machine space
        q = st.get("puffs", [])[:N_PUFF]
        for k, o in enumerate(self.puffs):
            self.show(o, k < len(q))
            if k < len(q):
                x, y, z, r, c, a = q[k][:6]
                o.location = rigm @ Vector((x, y, z)) if len(q[k]) < 7 else Vector((x, y, z))
                o.scale = (r, r, r)
                o.rotation_euler = face
                o.color = (*c, a)
        # electric arc, drawn in the picture plane just in front of the gas
        a = st.get("arc")
        self.show(self.arc, bool(a))
        if a:
            R3 = self.cam.rotation_euler.to_matrix()
            right, up, back = (np.array(R3.col[k]) for k in range(3))
            p0 = np.array(rigm @ Vector(a["p"])) + back * a.get("out", .3)
            L_, wd = arc_points(a["size"], a["seed"])
            co = []
            for ln, w_ in zip(L_, wd):
                d_ = np.gradient(ln, axis=0)
                d_ /= np.linalg.norm(d_, axis=1)[:, None] + 1e-9
                nrm = np.stack([-d_[:, 1], d_[:, 0]], 1) * (a["width"] * w_ * np.linspace(1, .35, ARC_N))[:, None]
                for q_, n_ in zip(ln, nrm):
                    for sg in (-1, 1):
                        c2 = q_ + sg * n_
                        co.append(p0 + right * c2[0] + up * c2[1])
            self.arc.data.vertices.foreach_set("co", np.array(co).ravel())
            self.arc.data.update()
        fl = st.get("flash")
        self.show(self.flash, bool(fl))
        if fl:
            self.flash.location = rigm @ Vector(fl[0])
            self.flash.data.energy = fl[1]
            self.flash.data.color = fl[2] if len(fl) > 2 else (1.0, .6, .28)
        w = self.M["water"].node_tree.nodes
        w["level"].outputs[0].default_value = st.get("water_level", 9.0)
        w["time"].outputs[0].default_value = st.get("time", 0.0)
        # studio
        col, lv, warm = st.get("tone", ((1, 1, 1), 1.0, 0.0))
        self.sc.world.node_tree.nodes["tone"].outputs[0].default_value = (*col, 1)
        self.key.data.color = (1.0, .955 - .10 * warm, .89 - .22 * warm)
        self.show(self.front, bool(st.get("front")))
        self.show(self.low, bool(st.get("low")))
        self.low.data.energy = 1600 * st.get("low", 0.0)
        self.key.data.energy, self.rim.data.energy, self.fill.data.energy = 900 * lv, 750 * lv, 170 * lv
        fade = st.get("floor", 1.0)
        self.show(self.floor, fade > .01)
        nd = self.floor.data.materials[0].node_tree.nodes
        for k, v in zip(("fade", "cx", "sx", "sy"), (fade, *st.get("shadow", (0.0, 2.5, 1.05)))):
            nd[k].outputs[0].default_value = v

    def render(self, path):
        self.sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
