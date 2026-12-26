"""Accumulation renderer. Renderer(w, h).frame(scene, t, sub) -> uint8 RGB array. See context.md for the scene format."""
import fnmatch, math, os
import moderngl, numpy as np
from anim import val
import shaders as S


def normalize(v): v = np.asarray(v, float); return v/np.linalg.norm(v)


def look(eye, tgt, roll, up=(0, 1, 0)):
    f = normalize(np.subtract(tgt, eye)); r = normalize(np.cross(f, up)); u = np.cross(r, f)
    c, s = math.cos(roll), math.sin(roll); r, u = c*r+s*u, -s*r+c*u
    M = np.eye(4); M[0, :3], M[1, :3], M[2, :3] = r, u, -f; M[:3, 3] = -M[:3, :3] @ eye
    return M


def persp(fovy, asp, n, f):
    t = 1/math.tan(math.radians(fovy)/2); P = np.zeros((4, 4))
    P[0, 0] = t/asp; P[1, 1] = t; P[2, 2] = (f+n)/(n-f); P[2, 3] = 2*f*n/(n-f); P[3, 2] = -1
    return P


def rx(a): c, s = math.cos(a), math.sin(a); return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def halton(i, b):
    f, r = 1., 0.
    while i: f /= b; r += f*(i % b); i //= b
    return r


def noise3(n=64, seed=3):
    """Tileable 3-channel fractal noise with mean .5 and full contrast."""
    rng = np.random.default_rng(seed); out = np.zeros((n, n, n, 3), np.float32)
    k = np.fft.fftfreq(n)*n; kk = np.sqrt(k[:, None, None]**2+k[None, :, None]**2+k[None, None, :]**2)
    amp = np.where(kk > 0, np.maximum(kk, 1e-3)**-2.35, 0)*(kk < 26)*(kk > 1.5)
    for c in range(3):
        f = np.fft.ifftn(np.fft.fftn(rng.standard_normal((n, n, n)))*amp).real
        r = f.ravel().argsort().argsort().reshape(f.shape)/f.size     # rank -> uniform histogram
        out[..., c] = .35*r + .65*np.clip(.5+f/f.std()*.17, 0, 1)
    return (np.clip(out, 0, 1)*255).astype(np.uint8)


class Mesh:
    def __init__(s, r, data):
        V, I = data; s.tris = len(I)//3
        vb = r.ctx.buffer(V.astype('f4').tobytes()); ib = r.ctx.buffer(np.asarray(I, 'u4').tobytes())
        mk = lambda p, f, *a: r.ctx.vertex_array(p, [(vb, f, *a)], ib)
        s.g = mk(r.p_g, '3f 3f 3f', 0, 1, 2); s.s = mk(r.p_s, '3f 3x4 3f', 0, 2); s.h = mk(r.p_h, '3f 3f 3f', 0, 1, 2)
        lo, hi = V[:, :3].min(0), V[:, :3].max(0); s.x = (lo[0], hi[0]); s.rmax = float(np.hypot(V[:, 1], V[:, 2]).max())


class Renderer:
    def __init__(s, w=1080, h=1920, shadow=2048):
        s.ctx = c = moderngl.create_context(standalone=True, backend='egl'); s.w, s.h = w, h
        pr = lambda v, f: c.program(vertex_shader=v, fragment_shader=f)
        gb = S.GBUF_FS.replace('COOLS', 'cools').replace('COOLR', 'coolr').replace('uniform sampler3D nz;', 'uniform sampler3D nz; uniform float cools,coolr;')
        s.p_g = pr(S.MESH_VS, gb); s.p_s = pr(S.MESH_VS, S.SHADOW_FS); s.p_h = pr(S.MESH_VS, S.GHOST_FS)
        s.p_l = pr(S.FS_VS, S.LIGHT_FS); s.p_f = pr(S.FLOW_VS, S.FLOW_FS); s.p_fire = pr(S.FS_VS, S.FIRE_FS)
        s.p_b = pr(S.FS_VS, S.BLIT_FS); s.p_a = pr(S.FS_VS, S.ACC_FS); s.p_d = pr(S.FS_VS, S.DOWN_FS); s.p_u = pr(S.FS_VS, S.UP_FS); s.p_p = pr(S.FS_VS, S.POST_FS)
        s.va = {p: c.vertex_array(p, []) for p in (s.p_l, s.p_f, s.p_fire, s.p_b, s.p_a, s.p_d, s.p_u, s.p_p)}
        T = lambda size, n, d='f2', filt=moderngl.NEAREST: s._tex(size, n, d, filt)
        s.tA, s.tN, s.tE = T((w, h), 4, 'f1'), T((w, h), 4), T((w, h), 4); s.tZ = c.depth_texture((w, h)); s.tZ.compare_func = ''; s.tZ.filter = (moderngl.NEAREST,)*2; s.tZ.repeat_x = s.tZ.repeat_y = False
        s.fG = c.framebuffer([s.tA, s.tN, s.tE], s.tZ)
        s.tL = T((w, h), 4, 'f2', moderngl.LINEAR); s.fL = c.framebuffer([s.tL]); s.fLz = c.framebuffer([s.tL], s.tZ)
        s.tP = T((w, h), 4, 'f2', moderngl.LINEAR); s.fP = c.framebuffer([s.tP])
        s.tS = T((w, h), 4, 'f4'); s.fS = c.framebuffer([s.tS]); s.fO = c.framebuffer([T((w, h), 3, 'f1')])
        s.tSh = c.depth_texture((shadow, shadow)); s.tSh.compare_func = '<='; s.tSh.filter = (moderngl.LINEAR,)*2; s.tSh.repeat_x = s.tSh.repeat_y = False; s.fSh = c.framebuffer(depth_attachment=s.tSh)
        fw, fh = w//2, h//2; s.tF = T((fw, fh), 4, 'f2', moderngl.LINEAR); s.fF = c.framebuffer([s.tF])
        s.bl = []; a, b = w//2, h//2
        for _ in range(6): x = T((a, b), 4, 'f2', moderngl.LINEAR); s.bl.append((x, c.framebuffer([x]))); a, b = max(a//2, 2), max(b//2, 2)
        nz = noise3(); s.nz = c.texture3d((64, 64, 64), 3, nz.tobytes(), alignment=1); s.nz.repeat_x = s.nz.repeat_y = s.nz.repeat_z = True; s.nz.filter = (moderngl.LINEAR,)*2
        s._env(); s.meshes = {}; s.cache = {}

    def _tex(s, size, n, d, filt):
        t = s.ctx.texture(size, n, dtype=d); t.filter = (filt, filt); t.repeat_x = t.repeat_y = False; return t

    def _env(s, W=384, H=192, L=8):
        p = s.ctx.program(vertex_shader=S.FS_VS, fragment_shader=S.ENV_FS); va = s.ctx.vertex_array(p, []); out = []
        for i in range(L):
            q = 1 if i < 3 else 4; t = s.ctx.texture((W//q, H//q), 4, dtype='f4'); f = s.ctx.framebuffer([t]); f.use(); s.ctx.viewport = (0, 0, W//q, H//q)
            p['R'] = (i/(L-1))**2 if i else 0.; va.render(vertices=3); a = np.frombuffer(t.read(), 'f4').reshape(H//q, W//q, 4)
            if q > 1:
                from scipy.ndimage import zoom
                b = np.pad(a, ((2, 2), (2, 2), (0, 0)), 'wrap'); b[:2] = b[2]; b[-2:] = b[-3]
                z = zoom(b, (q, q, 1), order=1, grid_mode=True, mode='nearest'); a = z[2*q:-2*q, 2*q:-2*q]
            out.append(a)
        E = np.stack(out)[..., :3].astype('f2'); s.env = s.ctx.texture3d((W, H, L), 3, E.tobytes(), alignment=1, dtype='f2'); s.env.filter = (moderngl.LINEAR,)*2
        s.env.repeat_x = True; s.env.repeat_y = s.env.repeat_z = False

    def mesh(s, name, data):
        if name not in s.meshes: s.meshes[name] = Mesh(s, data)
        return s.meshes[name]

    def set(s, p, **k):
        for n, v in k.items():
            u = p.get(n, None)
            if u is None: continue
            if isinstance(v, np.ndarray) and v.ndim == 2: u.write(v.T.astype('f4').tobytes())
            else: u.value = tuple(float(x) for x in v) if isinstance(v, (tuple, list, np.ndarray)) else v

    # ---- one finished frame, linear light accumulated over sub-frames
    def frame(s, scene, t, sub=8, fps=30):
        ctx = s.ctx; g = scene.globals(t); s.fS.use(); s.fS.clear(); asp = s.w/s.h
        if any(.001 < q < .999 for p in scene.parts(t) for q in (p['fade'], p['ghost'] if p['ghost'] < .5 else 1)): sub *= 2      # parts dissolving: twice the samples, no visible dither
        shut = g['shutter']/fps
        for i in range(sub):
            ts = t+((i+.5)/sub-.5)*shut; s._sub(scene, ts, i, sub, asp, scene.globals(ts))
            s.fS.use(); ctx.enable(moderngl.BLEND); ctx.blend_func = moderngl.ONE, moderngl.ONE; ctx.disable(moderngl.DEPTH_TEST); s.tL.use(0); s.p_a['t'] = 0; s.va[s.p_a].render(vertices=3); ctx.disable(moderngl.BLEND)
        return s._post(g, sub, t)

    def _post(s, g, sub, t):
        k = 1/sub; src, first = s.tS, 1.
        s.tS.filter = (moderngl.LINEAR,)*2
        for x, f in s.bl:
            f.use(); src.use(0); s.set(s.p_d, t=0, px=(.5/src.width*1.0, .5/src.height*1.0) if first else (1/src.width, 1/src.height), k=k if first else 1., first=first); s.va[s.p_d].render(vertices=3); src, first = x, 0.
        s.ctx.enable(moderngl.BLEND); s.ctx.blend_func = moderngl.ONE, moderngl.ONE
        for j in range(len(s.bl)-1, 0, -1):
            s.bl[j-1][1].use(); x = s.bl[j][0]; x.use(0); s.set(s.p_u, t=0, px=(1/x.width, 1/x.height), k=.95); s.va[s.p_u].render(vertices=3)
        s.ctx.disable(moderngl.BLEND); s.fO.use(); s.tS.use(0); s.bl[0][0].use(1); s.tN.use(2); s.tZ.use(3)
        s.set(s.p_p, gN=2, gZ=3, clean=g['clean'], res=(s.w, s.h), t=0, bl=1, k=k, expo=g['exposure'], bloom=g['bloom'], sat=g['saturation'], contrast=g['contrast'], vig=g['vignette'], grain=g['grain'], seed=float((t*30) % 97))
        s.va[s.p_p].render(vertices=3)
        return np.frombuffer(s.fO.read(components=3, alignment=1), 'u1').reshape(s.h, s.w, 3)[::-1]

    def _sub(s, scene, t, i, sub, asp, g):
        ctx = s.ctx; ph = halton(i+1, 2), halton(i+1, 3)
        # camera with pixel jitter and a small lens
        eye, tgt = np.asarray(g['eye'], float), np.asarray(g['target'], float); V = look(eye, tgt, math.radians(g['roll']), g['up']); dist = g['focus'] or np.linalg.norm(tgt-eye)
        P = persp(g['fov'], asp, g['near'], g['far']); P[0, 2] += (ph[0]-.5)*2/s.w; P[1, 2] += (ph[1]-.5)*2/s.h
        la, lr = 2.39996*i+.4, math.sqrt((i+.5)/sub)*g['lens']; dx, dy = lr*math.cos(la), lr*math.sin(la)
        Sh = np.eye(4); Sh[0, 2], Sh[1, 2] = -dx/dist, -dy/dist; Sh[0, 3], Sh[1, 3] = -dx, -dy; P = P@Sh; eye2 = eye+V[0, :3]*dx+V[1, :3]*dy
        VP = P@V; iVP = np.linalg.inv(VP); parts = scene.parts(t); R3 = scene.studio                         # engine -> studio rotation
        # light: soft box sampled per sub-frame
        q = 2.39996*i; rr = math.sqrt((i+.5)/sub)*g['key_size']; Ls = normalize(g['key_dir']); a = normalize(np.cross(Ls, [0, 1, .01])); b = np.cross(Ls, a)
        Lw = R3.T@normalize(Ls+rr*(math.cos(q)*a+math.sin(q)*b)); c, rad = np.asarray(g['shadow_center'], float), g['shadow_radius']
        LV = look(c+Lw*rad*2, c, 0, up=(.3, .1, .9)); LP = np.diag([1/rad, 1/rad, -1/(rad*1.5), 1.]); LP[2, 3] = -2/1.5; SM = LP@LV
        # shadow
        ctx.enable(moderngl.DEPTH_TEST); ctx.disable(moderngl.BLEND | moderngl.CULL_FACE)
        if i % 2: SM = s.SM                                   # one light sample serves two sub-frames
        else: s.SM = SM; s.fSh.use(); s.fSh.clear(depth=1.)
        for p in parts if i % 2 == 0 else ():
            if p['ghost'] < .5 and p['fade'] > .5 and p['shadow']: s._draw(s.p_s, 's', p, SM)
        parts = sorted(parts, key=lambda p: float(np.linalg.norm(eye2-np.array([.5*sum(s.mesh(p['mesh_id'], p['mesh']).x)+p['offset'][0], 0, 0]))-.8*s.mesh(p['mesh_id'], p['mesh']).rmax*(1 if p['spool'] else -1)))      # near first: hidden pixels are never shaded
        # g-buffer
        s.fG.use(); s.fG.clear(0, 0, 0, 0, depth=1.); s.nz.use(0)
        s.set(s.p_g, nz=0, eye=eye2, V3=V[:3, :3], subk=float(i), subf=(i+.5)/sub+(int(t*30+.5)*.61803) % 1, ftime=t)
        for p in parts:
            if p['fade']*(1-p['ghost']) > .001: s._draw(s.p_g, 'g', p, VP, True)
        # light
        s.fL.use(); ctx.disable(moderngl.DEPTH_TEST)
        for k, x in enumerate((s.tA, s.tN, s.tE, s.tZ, s.tP, s.env, s.tSh)): x.use(k)
        lights = g['lights'][:6]
        s.set(s.p_l, gA=0, gN=1, gE=2, gZ=3, prev=4, env=5, sh=6, iVP=iVP, SM=SM, P=P, V2S=R3@V[:3, :3].T, V2W=V[:3, :3].T, nb=.0045*rad, Lv=V[:3, :3]@Lw, Lcol=np.asarray(g['key_color'])*g['key'], envk=g['env'], aoR=g['ao'], subk=float(i), dim=g['dim'], havePrev=float(i > 0),
              res=(s.w, s.h), bg0=g['bg'][0], bg1=g['bg'][1], bgc=g['bg_center'], nl=len(lights), flr=g['light_reach'], nao=g['nao'], nssr=g['nssr'])
        if lights:
            pad = lights+[((0, 0, 0), 0, (0, 0, 0))]*(6-len(lights))
            s.p_l['fl'].value = [(*map(float, (V@np.r_[np.asarray(l[0], float), 1])[:3]), float(l[1])) for l in pad]; s.p_l['flc'].value = [tuple(map(float, l[2])) for l in pad]
        s.va[s.p_l].render(vertices=3)
        s.fP.use(); s.tL.use(0); s.p_a['t'] = 0; s.va[s.p_a].render(vertices=3)      # solid surfaces only: what the next sub-frame reflects
        # transparent layers: all order independent (ONE, SRC_ALPHA)
        s.fLz.use(); s.fLz.depth_mask = False; ctx.enable(moderngl.BLEND | moderngl.DEPTH_TEST); ctx.blend_func = moderngl.ONE, moderngl.SRC_ALPHA; s.env.use(0)
        s.set(s.p_h, eye=eye2, env=0, W2S=R3, dim=g['dim'])
        for p in parts:
            if p['ghost'] > .001 and p['fade'] > .001: s._draw(s.p_h, 'h', p, VP)
        for f in scene.flows(t):
            if f['alpha'] <= 0: continue
            A = f['paths']; key = ('flow', A.shape); tx = s.cache.get(key)
            if tx is None: tx = s.cache[key] = s.ctx.texture((A.shape[1], A.shape[0]), 4, dtype='f4'); tx.repeat_x = tx.repeat_y = False
            tx.write(A.astype('f4').tobytes()); tx.filter = (moderngl.LINEAR,)*2; tx.use(0); per = max(f['count']/A.shape[0], 1)
            s.set(s.p_f, paths=0, VP=VP, eye=eye2, time=f['phase'], rate=1., len=f['length'], width=f['width'], npath=float(A.shape[0]), per=per, pxs=(2*math.tan(math.radians(g['fov'])/2)/s.h, 0), segs=f['segs'], alpha=f['alpha'], reveal=f['reveal'], clipx=(*f['clip'], 0, 0), dim=g['dim']*f['dimmed'])
            s.va[s.p_f].render(moderngl.TRIANGLE_STRIP, vertices=2*f['segs']+2, instances=int(f['count']))
        ctx.disable(moderngl.DEPTH_TEST)
        for f in scene.fires(t):
            if f['density'] <= .001: continue
            A = np.asarray(f['table'], 'f4'); tx = s.cache.get('fire')
            if tx is None or tx.width != len(A): tx = s.cache['fire'] = s.ctx.texture((len(A), 1), 4, dtype='f4'); tx.repeat_x = False
            tx.write(A.tobytes()); tx.filter = (moderngl.LINEAR,)*2
            s.fF.use(); ctx.disable(moderngl.BLEND); s.tZ.use(0); s.nz.use(1); tx.use(2)
            s.set(s.p_fire, gZ=0, nz=1, tab=2, iVP=iVP, eye=eye2, box=(f['x0'], f['x1'], float(A[:, 1].max()*1.25), f['source']), ft=f['travel'], clock=f['clock'], smoke=f['smoke'], subk=float(i), scale=f['scale'], stretch=f['stretch'], swirl=f['swirl'], erode=f['erode'], dens=f['density'], bright=f['bright'], two=float(f['both']), steps=f['steps'], dim=g['dim']*f['dimmed'], sect=f['sector'], cells=f['cells'], wall=f['wall'], jres=(s.w, s.h))
            s.va[s.p_fire].render(vertices=3)
            s.fL.use(); ctx.enable(moderngl.BLEND); s.tF.use(0); s.set(s.p_b, t=0, k=1.); s.va[s.p_b].render(vertices=3)
        ctx.disable(moderngl.BLEND); s.fLz.depth_mask = True

    def _draw(s, prog, which, p, VP, gb=False):
        m = s.mesh(p['mesh_id'], p['mesh']); n = p['n']; M = p['mat']
        s.set(prog, VP=VP, a0=p['angle']+p['spin'], da=p['da'], off=p['offset'], grow=p.get('grow', 1.), flare=p['flare'], bend=p.get('bend', (0, 0, 7.64, 8.43)), nholes=len(M.get('holes', ())))
        if M.get('holes') and 'holes' in prog: prog['holes'].value = [tuple(map(float, h)) for h in (list(M['holes'])+[(0, 1, 0, 0)]*8)[:8]]
        if gb:
            c = M.get('cut', CUT)
            s.set(prog, mat=(*M['color'], M['metal']), rough=M['rough'], brush=M.get('brush', 0.), brushf=M.get('brushf', 500.), smudge=M.get('smudge', .4), cmat=(*c['color'], c['metal']), crough=c['rough'],
                  accent=p['accent'], glow=p['glow'], fade=p['fade'], ghost=p['ghost'], gdir=p['glow_dir'], drill=p['drill'], edge=p['edge'], feat=M.get('feat', 0), film=p['film'], firelit=M.get('firelit', 1.)*p['firelit'], cools=M.get('cools', 1.), coolr=M.get('coolr', .01))
            if 'film_rows' in M: prog['frow'].value = [tuple(map(float, q)) for q in M['film_rows']]
        elif which == 'h':
            if 'film_rows' in M: prog['frow'].value = [tuple(map(float, q)) for q in M['film_rows']]
            s.set(prog, feat=M.get('feat', 0), cools=M.get('cools', 1.), coolr=M.get('coolr', .01), ghost=p['ghost'], fade=p['fade'], gcol=M.get('ghost_color', (.35, .55, .85)))
        getattr(m, which).render(instances=n)


CUT = dict(color=(.80, .79, .77), metal=.35, rough=.42)
