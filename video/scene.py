"""Blender scene of the watch: every part from src/geometry.py, materials, light rig, toy swings, case.

Scene().apply(pose, pose_a, pose_b) moves everything to a pose made by shots.pose(); nothing is rebuilt.
Object colour carries the per-part look: R = arriving (orange), G = dimmed, B = warm glow.
"""
import os, sys, math
import bpy, numpy as np
from mathutils import Vector, Matrix
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import geometry as G
from scene_const import SW, MARK
from shapely.geometry import Point, Polygon, box
from shapely import affinity
from shapely.ops import unary_union

AMBER, HOT = (1.0, .36, .035), (1.0, .27, .004)       # orange metal, and the light it gives off; deeper than #FFBA6E because AgX pales bright colours
BACK = (.011, .012, .015)
CENTRE_Y = 757/1920                # the target of every camera lands here, above the captions
MAT = dict(                        # colour, metallic, roughness, brushing
    brass=((.86, .56, .22), 1, .24, 1), gold=((.95, .66, .30), 1, .18, 0), steel=((.72, .74, .77), 1, .20, 1),
    polished=((.80, .81, .83), 1, .10, 0), blued=((.035, .11, .52), 1, .20, 0), plate=((.105, .112, .13), 1, .36, 1),
    bridge=((.20, .21, .235), 1, .27, 2), dial=((.84, .84, .82), .70, .38, 3), roller=((.16, .165, .18), 1, .30, 1), stage=((.020, .021, .025), 0, .42, 0),
    ruby=((.80, .008, .035), 0, .05, 0), frame=((.80, .44, .16), .55, .34, 0), dull=((.42, .39, .35), .9, .55, 0), ghost=((0, 0, 0), 0, 1., 0), ink=((.03, .035, .05), .2, .4, 0), wood=((.95, .42, .12), 0, .35, 0), arc=((.5, .5, .55), 0, .6, 0), trail=((.5, .5, .5), 0, .6, 0))

def group_of(n):
    for k in ('barrel', 'third', 'fork', 'escape', 'balance_wheel'):
        if n.startswith(k): return k.replace('_wheel', '')
    if n in ('center_post', 'fourth_post'): return 'posts'
    if n.startswith('center'): return 'center'
    if n.startswith('fourth'): return 'fourth'
    if n.startswith('stone') or n == 'guard_pin': return 'fork'
    if n.startswith('banking'): return 'banking'
    if n == 'impulse_pin': return 'pin'
    if n.startswith(('timing', 'balance_staff', 'collet', 'roller', 'hairspring')): return 'balance'
    if n == 'main_plate': return 'plate'
    if n.startswith('bridge_balance'): return 'bridge_balance'
    if n.startswith('bridge'): return 'bridges'
    if n.startswith(('cannon', 'minute_wheel', 'minute_p', 'hour_wheel', 'hour_tube')): return 'motionwork'
    if n.endswith('hand'): return n
    return n

class Scene:
    def __init__(s):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        s.sc = bpy.context.scene; s.sc.frame_set(1); s.groups = {}; s.moves = {}; s.home = {}; s.fc = {}; s.last = {}
        s.mats = {k: s._mat(k, *v) for k, v in MAT.items()}
        s._watch(); s._case(); s._swings(); s._springs(); s._light(); s.inner(); s._cam()
        for o in list(s.home): s._keys(o)

    # ------------------------------------------------------------ materials
    def _mat(s, name, col, metal, rough, brush):
        m = bpy.data.materials.new(name); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links
        b = N['Principled BSDF']; new = lambda t, **k: (lambda n: ([setattr(n, a, v) for a, v in k.items()], n)[1])(N.new(t))
        def math_(op, a, c, clamp=False):
            n = new('ShaderNodeMath', operation=op, use_clamp=clamp)
            for i, x in enumerate((a, c)):
                if isinstance(x, (int, float)): n.inputs[i].default_value = x
                else: L.new(x, n.inputs[i])
            return n.outputs[0]
        def mix(f, a, c):
            n = new('ShaderNodeMix', data_type='RGBA')
            L.new(f, n.inputs['Factor'])
            for i, x in ((6, a), (7, c)):
                if isinstance(x, tuple): n.inputs[i].default_value = (*x, 1)
                else: L.new(x, n.inputs[i])
            return n.outputs[2]
        oi = new('ShaderNodeObjectInfo'); sep = new('ShaderNodeSeparateColor'); L.new(oi.outputs['Color'], sep.inputs[0])
        acc, dim, glow = sep.outputs
        base = col; rnode = rough
        if brush:
            tc = new('ShaderNodeTexCoord'); xyz = new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Object'], xyz.inputs[0])
            if brush == 3:         # sunray dial
                w = math_('MULTIPLY', math_('ARCTAN2', xyz.outputs[1], xyz.outputs[0]), 38.)
            elif brush == 2:       # broad stripes on the bridges
                w = math_('ADD', math_('MULTIPLY', xyz.outputs[0], 5.), math_('MULTIPLY', xyz.outputs[1], 3.))
            else:                  # circular graining
                w = math_('MULTIPLY', math_('SQRT', math_('ADD', math_('MULTIPLY', xyz.outputs[0], xyz.outputs[0]), math_('MULTIPLY', xyz.outputs[1], xyz.outputs[1])), 0.), 26.)
            no = new('ShaderNodeTexNoise', noise_dimensions='1D'); L.new(w, no.inputs['W']); no.inputs['Scale'].default_value = 1.; no.inputs['Detail'].default_value = 1.
            v = math_('SUBTRACT', no.outputs[0], .5)
            rnode = math_('ADD', math_('MULTIPLY', v, {1: .13, 2: .16, 3: .12}[brush]), rough)
            base = mix(math_('MULTIPLY', math_('ADD', v, .5), .5), tuple(min(1, c*1.03) for c in col), tuple(c*{1: .91, 2: .74, 3: .90}[brush] for c in col))
        base = mix(math_('MULTIPLY', dim, .80), base, tuple(c*.10 for c in col))
        orange = math_('MAXIMUM', acc, glow); base = mix(math_('MULTIPLY', orange, 3., True), base, (.98, .58, .10)); base = mix(math_('SUBTRACT', math_('MULTIPLY', orange, 1.5), .5, True), base, AMBER)     # through gold, so that it never turns pink
        L.new(base, b.inputs['Base Color'])
        if metal: L.new(math_('MULTIPLY', math_('SUBTRACT', 1., math_('MULTIPLY', orange, .30)), metal), b.inputs['Metallic'])
        if isinstance(rnode, (int, float)): b.inputs['Roughness'].default_value = rnode
        else: L.new(rnode, b.inputs['Roughness'])
        em = math_('MULTIPLY', orange, math_('ADD', math_('MULTIPLY', acc, .20), math_('MULTIPLY', glow, .33)))
        if name == 'ruby':         # cheap clear stone: bright red where you look into it, dark rim, sharp highlight
            lw = new('ShaderNodeLayerWeight'); lw.inputs[0].default_value = .45
            inner = math_('MULTIPLY', math_('SUBTRACT', 1., lw.outputs['Facing']), .15)
            ec = mix(math_('MINIMUM', math_('ADD', acc, glow), 1.), (1., .012, .05), HOT)
            em = math_('ADD', em, math_('MULTIPLY', inner, math_('SUBTRACT', 1., math_('MULTIPLY', dim, .7))))
            L.new(ec, b.inputs['Emission Color']); b.inputs['Coat Weight'].default_value = 1.; b.inputs['Coat Roughness'].default_value = .03
        else: b.inputs['Emission Color'].default_value = (*HOT, 1)
        if name == 'stage':        # the floor melts into the backdrop, no horizon line
            tc = new('ShaderNodeTexCoord'); ln = new('ShaderNodeVectorMath', operation='LENGTH'); L.new(tc.outputs['Object'], ln.inputs[0])
            mr = new('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP'); L.new(ln.outputs['Value'], mr.inputs[0]); mr.inputs[1].default_value = 30; mr.inputs[2].default_value = 105
            e = new('ShaderNodeEmission'); e.inputs[0].default_value = (*BACK, 1); ms = new('ShaderNodeMixShader'); L.new(mr.outputs[0], ms.inputs[0]); L.new(b.outputs[0], ms.inputs[1]); L.new(e.outputs[0], ms.inputs[2]); L.new(ms.outputs[0], N['Material Output'].inputs[0])
        if name == 'arc':
            for l in list(b.inputs['Emission Color'].links): L.remove(l)
        if name == 'arc': b.inputs['Emission Color'].default_value = (1., .80, .55, 1); em = .40
        if name == 'trail':
            for l in list(b.inputs['Emission Color'].links): L.remove(l)
            b.inputs['Emission Color'].default_value = (1., .93, .82, 1); em = 1.1
        if name == 'ghost':
            em = .9; tr = new('ShaderNodeBsdfTransparent'); ms = new('ShaderNodeMixShader'); L.new(glow, ms.inputs[0]); L.new(tr.outputs[0], ms.inputs[1]); L.new(b.outputs[0], ms.inputs[2]); L.new(ms.outputs[0], N['Material Output'].inputs[0])
        if isinstance(em, float): b.inputs['Emission Strength'].default_value = em
        else: L.new(em, b.inputs['Emission Strength'])
        m.cycles.emission_sampling = 'NONE'                      # parts only glow a little: do not sample them as lamps
        return m

    # ------------------------------------------------------------ builders
    def _reg(s, o, group, moves='', smooth=True):
        s.groups.setdefault(group, []).append(o); s.moves[o] = moves; s.home[o] = tuple(o.location)
        o.color = (0, 0, 0, 1); return o

    def extrude(s, name, polys, z0, z1, mat, group, moves='', pivot=(0, 0), bev=.03, res=1):
        cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '2D'; cu.fill_mode = 'BOTH'
        bev = min(bev, (z1-z0)*.35); cu.extrude = (z1-z0)/2-bev; cu.bevel_depth = bev; cu.bevel_resolution = res; cu.offset = -bev
        for p in polys:
            sp = cu.splines.new('POLY'); sp.points.add(len(p)-1); sp.use_cyclic_u = True
            sp.points.foreach_set('co', np.c_[p, np.zeros(len(p)), np.ones(len(p))].ravel().astype('f'))
        t = bpy.data.objects.new('t', cu); s.sc.collection.objects.link(t)
        me = bpy.data.meshes.new_from_object(t.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        bpy.data.objects.remove(t); bpy.data.curves.remove(cu)
        return s._mesh(name, me, mat, group, moves, (*pivot, (z0+z1)/2))

    def _mesh(s, name, me, mat, group, moves, loc, angle=40):
        me.name = name; me.materials.clear(); me.materials.append(s.mats[mat]); me.shade_smooth(); me.set_sharp_from_angle(angle=math.radians(angle))
        o = bpy.data.objects.new(name, me); o.location = loc; s.sc.collection.objects.link(o)
        w = o.modifiers.new('w', 'WEIGHTED_NORMAL'); w.keep_sharp = True; w.weight = 100
        return s._reg(o, group, moves)

    def lathe(s, name, prof, mat, group, moves='', loc=(0, 0, 0), n=96, closed=True, angle=40):
        p = np.array(prof, float); k = len(p); a = np.arange(n)*2*np.pi/n
        V = np.stack([np.outer(np.cos(a), p[:, 0]), np.outer(np.sin(a), p[:, 0]), np.tile(p[:, 1], (n, 1))], -1).reshape(-1, 3)
        F = [(i*k+j, ((i+1) % n)*k+j, ((i+1) % n)*k+(j+1) % k, i*k+(j+1) % k) for i in range(n) for j in range(k if closed else k-1)]
        me = bpy.data.meshes.new(name); me.from_pydata(V.tolist(), [], F); me.validate(); me.update()
        import bmesh; bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
        return s._mesh(name, me, mat, group, moves, loc, angle)

    def rod(s, name, a, b, r, mat, group, moves='', origin=(0, 0, 0), n=16):
        a, b = Vector(a), Vector(b); L = (b-a).length
        import bmesh; bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=n, radius1=r, radius2=r, depth=L)
        bmesh.ops.transform(bm, matrix=Matrix.Translation((a+b)/2) @ (b-a).to_track_quat('Z', 'Y').to_matrix().to_4x4(), verts=bm.verts)
        me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); return s._mesh(name, me, mat, group, moves, origin)

    # ------------------------------------------------------------ the watch
    def _watch(s):
        fine = ('escape_wheel', 'fork', 'roller_table', 'seconds_hand', 'fourth_pinion', 'escape_pinion')
        for n, p in G.parts().items():
            if n == 'dial': continue
            g = group_of(n); m = p['material']
            if g.startswith('bridge'): m = 'bridge' if m == 'plate' else m
            if n == 'roller_table': m = 'roller'
            bev = .012 if n in ('stone_entry', 'stone_exit', 'impulse_pin', 'guard_pin') else .018 if n in fine else .07 if g.startswith('bridge') and 'screw' not in n else .03
            s.extrude(n, [p['outline']]+list(p['holes']), p['z0'], p['z1'], m, g, p['moves'], p['pivot'], bev, 2 if bev < .02 or bev > .05 else 1)
        for k in ('third', 'fourth', 'escape', 'fork', 'balance'):          # thin tips that run in the jewels
            r = G.R_PIVOT[k]*.93; z = 4.14
            s.lathe(k+'_tip', [(0, 3.86), (r, 3.86), (r, z-.05), (r*.6, z), (0, z)], 'polished', 'tips', k, (*G.PIVOTS[k], 0), 32)
        for j in G.jewels():
            if 'cap' in j['name']: continue
            z0, z1, h, r, c = j['z0'], j['z1'], j['r_hole'], j['r_out'], j['r_cup']; e = .035; arc = np.linspace(0, 1, 9)
            cup = [(h+(c-h)*np.sin(x*np.pi/2), z1-j['cup_depth']*np.cos(x*np.pi/2)) for x in arc]
            prof = cup+[(r-e, z1), (r-.3*e, z1-.3*e), (r, z1-e), (r, z0), (h, z0)]
            if j['cup'] < 0: prof = [(a, z0+z1-b) for a, b in prof]
            if j['cup'] < 0: s.lathe('bush_'+j['name'], prof, 'bridge', 'bushes', '', (j['x'], j['y'], 0), 72)
            if j['name'] == 'balance_front':       # the plain metal bearing of shot 12: same place, flat, no oil cup
                s.lathe('bush_front', [(h+.03, z1-.03), (h+.06, z1), (r-e, z1), (r, z1-e), (r, z0), (h+.03, z0)], 'dull', 'bush_balance', '', (j['x'], j['y'], 0), 72)
            g = 'jewel_balance' if j['name'] == 'balance_front' else 'jewels'
            s.lathe('jewel_'+j['name'], prof, 'ruby', g, '', (j['x'], j['y'], 0), 72)

    def _case(s):
        P = G.parts()['dial']; V = G.PIVOTS; d = Polygon(P['outline'], P['holes'])
        bar = Point(V['barrel']).buffer(5.05, 96); d = d.difference(bar.difference(Point(0, 0).buffer(1.6, 48)))
        d = max(d.geoms, key=lambda g: g.area) if d.geom_type != 'Polygon' else d
        o, h = G._pt(d); s.dial = d; z = 5.42
        s.extrude('dial', [o]+h, 5.30, z, 'dial', 'dial', bev=.02)
        for i, q in enumerate(h):                                            # polished frames round the openings
            a = Polygon(q)
            if a.area < 3: continue
            r = a.buffer(.20, 24).difference(a.buffer(-.0)); r = r.intersection(Point(0, 0).buffer(17.5, 128))
            f = G._pt(r); s.extrude(f'frame{i}', [f[0]]+f[1], 5.36, z+.10, 'polished', 'dial', bev=.05, res=2)
        for k in range(12):
            a = np.pi/2-k*np.pi/6; q = 2 if k == 0 else 1
            for j in range(q):
                b = affinity.translate(box(13.3, -.17, 16.6, .17), 0, 0 if q == 1 else (-.30, .30)[j]); b = affinity.rotate(b, a, origin=(0, 0), use_radians=True)
                if not d.buffer(-.25).contains(b):
                    b = affinity.rotate(box(15.9, -.17, 16.9, .17), a, origin=(0, 0), use_radians=True)
                    if not d.buffer(-.1).contains(b): continue
                s.extrude(f'marker{k}{j}', [G._clean(b.exterior.coords)], z-.01, z+.24, 'polished', 'dial', bev=.07)
        c = V['fourth']; sub = Point(c)
        s.extrude('sub', [G.circle(3.02, 128)], z-.02, z+.012, 'dial', 'dial', pivot=c, bev=.005)
        for k in range(60):
            L = 2.30 if k % 5 == 0 else 2.58; w = .034 if k % 5 == 0 else .020
            b = affinity.rotate(box(L, -w, 2.88, w), np.pi/2-k*np.pi/30, origin=(0, 0), use_radians=True)
            s.extrude(f'sec{k}', [G._clean(b.exterior.coords)], z+.008, z+.03, 'ink', 'dial', pivot=c, bev=.004, res=0)
        s.lathe('case', [(18.05, -1.6), (19.4, -1.6), (20.1, -.8), (20.3, 1), (20.3, 3.4), (20.0, 4.6), (19.75, 5.0), (19.7, 5.35), (19.45, 6.2), (19.0, 6.7), (18.6, 6.75), (17.75, 5.75), (17.7, 5.5), (18.05, 5.3)], 'polished', 'case', n=256, angle=22)
        kn = G.circle(1.75, 240); kn *= (1+.035*np.sign(np.sin(np.arange(240)*2*np.pi/240*30)))[:, None]
        cr = s.extrude('crown', [kn], 0, 2.2, 'polished', 'case', bev=.25, res=2); cr.rotation_euler = (0, math.pi/2, 0); cr.location = (21.7, 0, 2.0); s.home[cr] = (21.7, 0, 2.0)
        s.rod('crown_stem', (20, 0, 2), (21, 0, 2), .9, 'polished', 'case')
        me = bpy.data.meshes.new('stage'); R = 400; me.from_pydata([(-R, -R, 0), (R, -R, 0), (R, R, 0), (-R, R, 0)], [], [(0, 1, 2, 3)])
        s._mesh('stage', me, 'stage', 'stage', '', (0, 0, -1.65))

    # ------------------------------------------------------------ toy swings, world x = swing direction, z = up
    SW = SW; SW_L = 6.6; SW_H = 7.9
    def _swings(s):
        L, H = s.SW_L, s.SW_H
        for k, (x, amp) in s.SW.items():
            g = 'swings'; sp = 1.4
            for y in (-1.05, 1.05):
                for d in (-1, 1): s.rod(f'leg_{k}{y}{d}', (x, y, H), (x+d*sp, y*1.35, -1.65), .24, 'frame', g)
            s.rod('beam_'+k, (x, -1.35, H), (x, 1.35, H), .27, 'frame', g)
            mv = 'swing_'+k
            for y in (-.62, .62):
                q = np.linspace(0, 1, 161); z = -L*q          # ball chain: one turned string of beads
                c = s.lathe(f'chain_{k}{y}', [(.045+.075*abs(np.sin(np.pi*20*t)), a) for t, a in zip(q, z)], 'gold', g, mv, (x, 0, H), 12, False, 60)
                c.data.transform(Matrix.Translation((0, y, 0)))
            b = s.extrude('seat_'+k, [np.array([[-.95, -1.], [.95, -1.], [.95, 1.], [-.95, 1.]])], -L-.20, -L+.20, 'wood', g, mv, (x, 0), .06, 2)
            b.data.transform(Matrix.Translation((0, 0, -L))); b.location = (x, 0, H); s.home[b] = (x, 0, H)
            A = np.linspace(-amp, amp, 40); r = L+.75
            for i in range(39): s.rod(f'arc_{k}{i}', (x+r*np.sin(A[i]), 0, H-r*np.cos(A[i])), (x+r*np.sin(A[i+1]), 0, H-r*np.cos(A[i+1])), .065, 'arc', g, n=8)

    # ------------------------------------------------------------ springs: fixed topology, points rewritten
    def _springs(s):
        s.spr = {}
        for n, t, z, m, g, piv, N in (('mainspring', G.MS_T, G.MS_Z, 'blued', 'barrel', G.PIVOTS['barrel'], 1600),
                                   ('hairspring', G.HS_T, G.HS_Z, 'blued', 'balance', G.PIVOTS['balance'], 1400),
                                   ('freespring', G.MS_T, (0, 2.2), 'blued', 'freespring', (0, 0), 1600)):
            e = t*.22; c = [(-t/2+e, z[0]), (t/2-e, z[0]), (t/2, z[0]+e), (t/2, z[1]-e), (t/2-e, z[1]), (-t/2+e, z[1]), (-t/2, z[1]-e), (-t/2, z[0]+e)]
            F = [(i*8+j, i*8+(j+1) % 8, (i+1)*8+(j+1) % 8, (i+1)*8+j) for i in range(N-1) for j in range(8)]+[tuple(range(8))[::-1], tuple((N-1)*8+j for j in range(8))]
            me = bpy.data.meshes.new(n); me.from_pydata(np.zeros((N*8, 3)).tolist(), [], F); me.materials.append(s.mats[m]); me.shade_smooth()
            for ed in me.edges:                       # sharp along the length only
                a, b = ed.vertices
                if abs(a-b) % 8 == 0: ed.use_edge_sharp = True
            o = bpy.data.objects.new(n, me); o.location = (*piv, 0); s.sc.collection.objects.link(o); s._reg(o, g); s.spr[n] = (o, np.array(c), N)
        s.extrude('free_arbor', [G.circle(1.40, 96)], -.1, 2.45, 'steel', 'freespring', 'free', bev=.08, res=2)
        s.extrude('free_sq', [G._clean(G.soft(box(-.6, -.6, .6, .6), .08).exterior.coords)], 2.45, 3.3, 'polished', 'freespring', 'free', bev=.06, res=2)
        n = 64; me = bpy.data.meshes.new('trail'); me.from_pydata(np.zeros((n*2, 3)).tolist(), [], [(2*i, 2*i+1, 2*i+3, 2*i+2) for i in range(n-1)]); me.materials.append(s.mats['trail'])
        s.trail = bpy.data.objects.new('trail', me); s.trail.location = (*G.PIVOTS['balance'], 2.0); s.sc.collection.objects.link(s.trail); s._reg(s.trail, 'trail')
        a = MARK; s.extrude('mark', [G.circle(.21, 40, (4.42*math.cos(a), 4.42*math.sin(a)))], 2.09, 2.2, 'trail', 'trail', 'balance', G.PIVOTS['balance'], .04)
        t = np.linspace(0, 2*np.pi, 161)[:-1]; ring = lambda R, e: s.lathe('ghost%.1f' % R, [(R+e*math.cos(b), 1.83+e*math.sin(b)) for b in np.linspace(0, 2*np.pi, 9)[:-1]], 'ghost', 'ghost', '', (*G.PIVOTS['balance'], 0), 160); ring(4.72, .075); ring(4.12, .045)
        s.set_spring('hairspring', G.hairspring(0.)); s.set_spring('mainspring', G.mainspring(.8)); s.set_spring('freespring', G.free_spring(.8))

    def set_spring(s, n, pts):
        o, c, N = s.spr[n]; t = np.gradient(pts, axis=0); t /= np.linalg.norm(t, axis=1)[:, None]; nn = np.stack([-t[:, 1], t[:, 0]], -1)
        V = np.empty((N, 8, 3), 'f'); V[..., :2] = pts[:, None]+nn[:, None]*c[None, :, :1]; V[..., 2] = c[None, :, 1]
        o.data.vertices.foreach_set('co', V.ravel()); o.data.update()

    def set_trail(s, a0, a1):
        """tapering arc outside the rim: where the white mark has just been. Its length shrinks with the swing."""
        n = 64; a = np.linspace(a0, a1, n); w = np.linspace(.01, .15, n); V = np.zeros((n, 2, 3), 'f')
        for j, e in ((0, -1), (1, 1)): V[:, j, 0], V[:, j, 1] = (5.33+e*w)*np.cos(a), (5.33+e*w)*np.sin(a)
        s.trail.data.vertices.foreach_set('co', V.ravel()); s.trail.data.update()

    # ------------------------------------------------------------ light: a rig that turns with the camera
    def _light(s):
        w = bpy.data.worlds.new('w'); s.sc.world = w; w.use_nodes = True; N, L = w.node_tree.nodes, w.node_tree.links
        out = N['World Output']; bg = N['Background']; bg.inputs[0].default_value = (*BACK, 1)
        g = N.new('ShaderNodeBackground'); lp = N.new('ShaderNodeLightPath'); mx = N.new('ShaderNodeMixShader')
        tc = N.new('ShaderNodeTexCoord'); sx = N.new('ShaderNodeSeparateXYZ'); rp = N.new('ShaderNodeValToRGB'); L.new(tc.outputs['Generated'], sx.inputs[0]); L.new(sx.outputs[2], rp.inputs[0])
        r = rp.color_ramp; r.elements[0].position = 0; r.elements[0].color = (.10, .095, .09, 1); r.elements[1].position = 1; r.elements[1].color = (.10, .12, .16, 1)
        e = r.elements.new(.35); e.color = (.42, .40, .38, 1); e = r.elements.new(.75); e.color = (.20, .22, .26, 1)
        L.new(rp.outputs[0], g.inputs[0]); L.new(lp.outputs['Is Glossy Ray'], mx.inputs[0]); L.new(bg.outputs[0], mx.inputs[1]); L.new(g.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], out.inputs[0])
        s.wg = g; s.rig = bpy.data.objects.new('rig', None); s.sc.collection.objects.link(s.rig); s.lights = {}
        # rig frame: camera sits toward -y. (position, size, energy, colour)
        for n, loc, size, en, col in (('key', (-17, 9, 21), (20, 14), 5200, (1, .95, .88)), ('back', (9, 26, 15), (26, 9), 5200, (.90, .95, 1)),
                                      ('fill', (22, -10, 15), (8, 16), 1500, (1, .92, .82)), ('top', (-15, 7, 38), (30, 30), 4200, (1, .98, .95))):
            l = bpy.data.lights.new(n, 'AREA'); s._soft(l); l.shape = 'RECTANGLE'; l.size, l.size_y = size; l.energy = en; l.color = col
            o = bpy.data.objects.new(n, l); o.parent = s.rig; o.location = loc; o.rotation_euler = (-Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False
            s.sc.collection.objects.link(o); s.lights[n] = (o, en)

    def inner(s):
        """a light that only the works receive, so the openings in the dial are never dark"""
        l = bpy.data.lights.new('inner', 'AREA'); l.shape = 'RECTANGLE'; l.size, l.size_y = 22, 12; l.energy = 0; l.color = (1, .95, .87)
        o = bpy.data.objects.new('inner', l); o.location = (-4, 17, 15); o.rotation_euler = (Vector((-7, -3, 2))-o.location).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False; s.sc.collection.objects.link(o)
        c = bpy.data.collections.new('works')
        for g in ('barrel', 'center', 'third', 'fourth', 'escape', 'fork', 'balance', 'pin', 'tips', 'jewel_balance', 'jewels', 'bridges', 'bridge_balance', 'plate'):
            for x in s.groups[g]: c.objects.link(x)
        o.light_linking.receiver_collection = c; s.lights['inner'] = (o, 8000)

    def _soft(s, l):
        """brightest in the middle, fading to the edges: broad gradients in the metal instead of flat white"""
        l.use_nodes = True; N, L = l.node_tree.nodes, l.node_tree.links; e = N['Emission']
        g = N.new('ShaderNodeNewGeometry'); x = N.new('ShaderNodeSeparateXYZ'); L.new(g.outputs['Parametric'], x.inputs[0]); f = []
        for i in (0, 1):
            m = N.new('ShaderNodeMath'); m.operation = 'PINGPONG'; m.inputs[1].default_value = .5; L.new(x.outputs[i], m.inputs[0])
            q = N.new('ShaderNodeMath'); q.operation = 'MULTIPLY'; q.inputs[1].default_value = 2.; L.new(m.outputs[0], q.inputs[0])
            p = N.new('ShaderNodeMath'); p.operation = 'POWER'; p.inputs[1].default_value = .8; L.new(q.outputs[0], p.inputs[0]); f.append(p.outputs[0])
        m = N.new('ShaderNodeMath'); m.operation = 'MULTIPLY'; L.new(f[0], m.inputs[0]); L.new(f[1], m.inputs[1])
        k = N.new('ShaderNodeMath'); k.operation = 'MULTIPLY'; k.inputs[1].default_value = 2.6; L.new(m.outputs[0], k.inputs[0]); L.new(k.outputs[0], e.inputs['Strength'])

    def _cam(s):
        c = bpy.data.cameras.new('c'); s.cam = bpy.data.objects.new('c', c); s.sc.collection.objects.link(s.cam); s.sc.camera = s.cam
        c.sensor_width = 360; c.shift_y = -(.5-CENTRE_Y); c.clip_start = .1; c.clip_end = 2000; c.dof.use_dof = True

    def set_cam(s, c):
        """c: at (x,y,z), az, el, roll (deg), w = mm across the frame at the target, lens, blur (fstop, 0 = off)"""
        a, e = math.radians(c['az']), math.radians(c['el']); D = Vector((math.cos(e)*math.cos(a), math.cos(e)*math.sin(a), math.sin(e)))
        up = Vector((-math.sin(e)*math.cos(a), -math.sin(e)*math.sin(a), math.cos(e))); up = Matrix.Rotation(math.radians(c.get('roll', 0)), 3, D) @ up
        x = up.cross(D); d = c['lens']*c['w']/20.25; m = Matrix((x, up, D)).transposed().to_4x4(); m.translation = Vector(c['at'])+D*d
        s.cam.matrix_world = m; k = s.cam.data; k.shift_y = -(.5-CENTRE_Y)+c.get('dy', 0)/1920; k.shift_x = -c.get('dx', 0)/1920; k.lens = c['lens']*10; k.dof.use_dof = c.get('blur', 0) > 0; k.dof.focus_distance = max(.1, d+c.get('focus', 0))
        # blur = mm of smear per mm out of focus. (Lens and sensor are 10x so that f-stops stay above Blender's 0.1 limit.)
        if c.get('blur', 0) > 0: k.dof.aperture_fstop = c['lens']*10/1000/(c['blur']*d)
        s.sc.view_layers[0].update(); return d

    # ------------------------------------------------------------ keys: two per moving part, for motion blur
    def _keys(s, o):
        if s.moves[o] == '' and not any(o in s.groups.get(g, ()) for g in s.movable()): return
        cur = []
        for f in (.75, 1.25):
            o.keyframe_insert('location', frame=f); o.keyframe_insert('rotation_euler', frame=f)
        act = o.animation_data.action; bag = act.layers[0].strips[0].channelbags[0]
        for c in bag.fcurves:
            for k in c.keyframe_points: k.interpolation = 'LINEAR'
        s.fc[o] = {(c.data_path, c.array_index): c for c in bag.fcurves}
    def movable(s): return ('bush_balance', 'banking', 'barrel', 'center', 'third', 'fourth', 'escape', 'fork', 'balance', 'pin', 'tips', 'dial', 'jewel_balance', 'jewels', 'bridges', 'bridge_balance', 'hour_hand', 'minute_hand', 'seconds_hand', 'posts', 'motionwork', 'case')

    def _place(s, o, i, loc, rot, ax):
        for a in range(3):
            c = s.fc[o][('location', a)]; c.keyframe_points[i].co[1] = loc[a]
        c = s.fc[o][('rotation_euler', ax)]; c.keyframe_points[i].co[1] = rot

    def apply(s, p, pa=None, pb=None):
        blur = pa is not None; s.sc.render.use_motion_blur = blur; s.sc.render.motion_blur_shutter = .5
        for g, obs in s.groups.items():
            on = g in p['vis']
            look = (p['accent'].get(g, 0.), p['dim'].get(g, p['dim'].get('*', 0.)) if g != 'stage' else 0., p['glow'].get(g, 0.), 1.)
            for o in obs:
                if o.hide_render == on: o.hide_render = not on
                if not on: continue
                if s.last.get(o) != look: o.color = look; s.last[o] = look
                if o not in s.fc: continue
                h = s.home[o]; mv = s.moves[o]; ax = 1 if mv.startswith('swing') else 2; vals = []
                for i, q in enumerate((pa or p, pb or p)):
                    d = q['off'].get(g, (0, 0, 0)); r = q['ang'].get(mv, 0.)
                    vals.append([h[0]+d[0], h[1]+d[1], h[2]+d[2], r])
                SP = 2*math.pi/5; dr = vals[1][3]-vals[0][3]
                if mv != 'balance' and not mv.startswith('swing') and abs(dr) > SP: vals[0][3], vals[1][3] = 0., math.copysign(SP, dr)
                if s.last.get((o, 'k')) != vals:
                    for i, x in enumerate(vals): s._place(o, i, x[:3], x[3], ax)
                    s.last[(o, 'k')] = vals
                    for c in s.fc[o].values(): c.update()
        for n, key, f in (('mainspring', 'main', lambda a: G.mainspring(*a)), ('hairspring', 'hair', lambda a: G.hairspring(a)), ('freespring', 'free', lambda a: G.rot(G.free_spring(a[0]), a[1]))):
            if key in p and s.last.get(n) != p[key]: s.set_spring(n, f(p[key])); s.last[n] = p[key]
        if 'trail' in p: s.set_trail(*p['trail'])
        L = p['light']; s.rig.rotation_euler.z = math.radians(L.get('az', p['cam']['az'])+90); s.rig.location = p['cam']['at'][:2]+(0,)
        k = L.get('scale', 1.); s.rig.scale = (k, k, k)
        for n, (o, en) in s.lights.items(): o.data.energy = en*L.get(n, 0. if n == 'inner' else 1.)*(1 if n == 'inner' else k*k); o.hide_render = o.data.energy == 0
        s.wg.inputs[1].default_value = L.get('world', 1.)
        s.sc.frame_set(1); s.set_cam(p['cam'])

def settings(sc, w, h, samples):
    r, c = sc.render, sc.cycles; r.engine = 'CYCLES'; c.device = 'CPU'; r.resolution_x, r.resolution_y = w, h; r.resolution_percentage = 100
    c.samples = samples; c.use_adaptive_sampling = True; c.adaptive_threshold = .08; c.adaptive_min_samples = min(4, samples); c.max_bounces = 3; c.glossy_bounces = 3; c.diffuse_bounces = 1; c.transmission_bounces = 0
    c.use_light_tree = False; c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'; c.denoising_quality = 'FAST'; c.denoising_prefilter = 'FAST'; c.caustics_reflective = False; c.caustics_refractive = False
    c.sample_clamp_indirect = 3.; c.sample_clamp_direct = 12.; c.blur_glossy = .5; c.seed = 7; r.use_persistent_data = True; r.film_transparent = False
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = .3
    r.image_settings.file_format = 'PNG'; r.image_settings.compression = 20; sc.cycles.pixel_filter_type = 'BLACKMAN_HARRIS'; c.filter_width = 1.4
