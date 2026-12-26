"""Mesh builders. A mesh is (V, I): V float32 [n,9] = position, normal, (u, v, m); m=1 marks a cut face.
Engine frame: x = axis (inlet to exhaust), y/z across. Angle a: y = r cos a, z = r sin a."""
import numpy as np


def merge(*ms):
    vs, is_, n = [], [], 0
    for v, i in ms:
        vs.append(v); is_.append(i + n); n += len(v)
    return np.concatenate(vs), np.concatenate(is_)


def _area(p):
    x, y = p[:, 0], p[:, 1]
    return .5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)


def chamfer(p, d):
    """Cut every sharp corner of a closed polygon by d (never more than 35% of an edge)."""
    out = []; n = len(p)
    for i in range(n):
        a, b, c = p[i - 1], p[i], p[(i + 1) % n]
        u, v = a - b, c - b
        lu, lv = np.hypot(*u), np.hypot(*v)
        if lu < 1e-9 or lv < 1e-9: continue
        cs = u @ v / lu / lv
        if cs < -.9: out.append(b); continue
        k = min(d, .35 * lu, .35 * lv)
        out += [b + u / lu * k, b + v / lv * k]
    return np.array(out)


def earclip(p):
    n = len(p); idx = list(range(n)); tris = []
    if _area(p) < 0: idx.reverse()
    cr = lambda a, b, c: (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])
    guard = 0
    while len(idx) > 3 and guard < 5000:
        guard += 1; best = None
        for k in range(len(idx)):
            i, j, l = idx[k-1], idx[k], idx[(k+1) % len(idx)]
            a, b, c = p[i], p[j], p[l]
            if cr(a, b, c) <= 1e-14: continue
            q = p[[m for m in idx if m not in (i, j, l)]]
            s1 = (b[0]-a[0])*(q[:,1]-a[1]) - (b[1]-a[1])*(q[:,0]-a[0])
            s2 = (c[0]-b[0])*(q[:,1]-b[1]) - (c[1]-b[1])*(q[:,0]-b[0])
            s3 = (a[0]-c[0])*(q[:,1]-c[1]) - (a[1]-c[1])*(q[:,0]-c[0])
            if np.any((s1 > 1e-13) & (s2 > 1e-13) & (s3 > 1e-13)): continue
            best = k; break
        if best is None: best = 0
        k = best
        tris.append((idx[k-1], idx[k], idx[(k+1) % len(idx)])); idx.pop(k)
    tris.append(tuple(idx))
    return np.array(tris)


def lathe(profile, a0=0., a1=2*np.pi, seg=128, bevel=.004, closed=True, crease=32):
    """Revolve an (x, r) outline. closed=True: solid outline, cut ends get flat faces (m=1) when a1-a0 < 2 pi."""
    p = np.asarray(profile, float)
    if closed and np.hypot(*(p[0]-p[-1])) < 1e-9: p = p[:-1]
    if closed and _area(p) < 0: p = p[::-1]
    if closed and bevel: p = chamfer(p, bevel)
    n = len(p); ne = n if closed else n - 1
    e = np.roll(p, -1, 0)[:ne] - p[:ne]; L = np.hypot(e[:, 0], e[:, 1]) + 1e-12
    en = np.c_[e[:, 1], -e[:, 0]] / L[:, None]            # outward for counter-clockwise outlines
    s = np.r_[0, np.cumsum(L)]
    cosc = np.cos(np.radians(crease))
    rows = []                                               # per edge: 2 points with own normals
    for i in range(ne):
        pr, nx = (i - 1) % ne, (i + 1) % ne
        na = en[i].copy(); nb = en[i].copy()
        if (closed or i > 0) and en[pr] @ en[i] > cosc: na = na*L[pr] + en[pr]*L[i]
        if (closed or i < ne-1) and en[nx] @ en[i] > cosc: nb = nb*L[nx] + en[nx]*L[i]
        rows.append((p[i], na/np.hypot(*na), s[i])); rows.append((p[(i+1) % n], nb/np.hypot(*nb), s[i+1]))
    P = np.array([r[0] for r in rows]); N = np.array([r[1] for r in rows]); U = np.array([r[2] for r in rows])
    seg = max(int(seg*(a1-a0)/(2*np.pi)), 2)
    A = np.linspace(a0, a1, seg+1); c, sn = np.cos(A), np.sin(A)
    m = len(P)
    V = np.zeros((m, seg+1, 9), np.float32)
    V[..., 0] = P[:, None, 0]; V[..., 1] = P[:, None, 1]*c; V[..., 2] = P[:, None, 1]*sn
    V[..., 3] = N[:, None, 0]; V[..., 4] = N[:, None, 1]*c; V[..., 5] = N[:, None, 1]*sn
    V[..., 6] = U[:, None]; V[..., 7] = A
    i0 = (np.arange(0, m, 2)[:, None]*(seg+1) + np.arange(seg)).ravel(); i1 = i0 + seg + 1
    I = np.stack([i0, i1, i1+1, i0, i1+1, i0+1], 1).ravel()
    out = [(V.reshape(-1, 9), I)]
    if closed and a1-a0 < 2*np.pi-1e-6:
        T = earclip(p).ravel()
        for a, sg in ((a0, -1), (a1, 1)):
            C = np.zeros((n, 9), np.float32)
            C[:, 0] = p[:, 0]; C[:, 1] = p[:, 1]*np.cos(a); C[:, 2] = p[:, 1]*np.sin(a)
            C[:, 4] = -np.sin(a)*sg; C[:, 5] = np.cos(a)*sg
            C[:, 6] = p[:, 0]; C[:, 7] = p[:, 1]; C[:, 8] = 1
            out.append((C, T.copy()))
    V, I = merge(*out)
    return V, I.astype(np.uint32)


def shell(x, ro, th, **k):
    """Lathe of a wall that follows ro(x) with thickness th (number or array; positive goes inward)."""
    x = np.asarray(x, float); ro = np.asarray(ro, float); ri = ro - th
    return lathe(np.r_[np.c_[x, ro], np.c_[x, ri][::-1]], **k)


def smooth_normals(P, I):
    T = I.reshape(-1, 3); fn = np.cross(P[T[:, 1]]-P[T[:, 0]], P[T[:, 2]]-P[T[:, 0]])
    N = np.zeros_like(P)
    for k in range(3): np.add.at(N, T[:, k], fn)
    N /= np.linalg.norm(N, axis=1)[:, None]+1e-20
    return N


def tube(pts, rad, n=10):
    """Round pipe along a 3D polyline (fuel lines)."""
    P = np.asarray(pts, float); T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]
    ref = np.array([0, 0, 1.]) if abs(T[0, 2]) < .8 else np.array([0, 1., 0])
    A = np.cross(T, ref); A /= np.linalg.norm(A, axis=1)[:, None]; B = np.cross(T, A)
    a = np.linspace(0, 2*np.pi, n, endpoint=False)
    N = A[:, None]*np.cos(a)[None, :, None] + B[:, None]*np.sin(a)[None, :, None]
    rad = np.broadcast_to(rad, len(P))
    V = np.zeros((len(P), n, 9), np.float32); V[..., :3] = P[:, None]+N*rad[:, None, None]; V[..., 3:6] = N
    i = np.arange(len(P)-1)[:, None]*n; j = np.arange(n); k = (j+1) % n
    q = [(i+j).ravel(), (i+k).ravel(), (i+n+k).ravel(), (i+n+j).ravel()]
    return V.reshape(-1, 9), np.stack([q[0], q[1], q[2], q[0], q[2], q[3]], 1).ravel().astype(np.uint32)


def bolt(x, r, size, axial=True):
    """Hex bolt head at (x, r), pointing along +x (axial) or outward."""
    prof = np.array([[0, 0], [size*.75, 0], [size*.75, size*.42], [size*.6, size*.55], [0, size*.55]])
    V, I = lathe(prof, seg=6, bevel=0, crease=5)
    V = V.copy()
    if not axial:
        V = V[:, [1, 0, 2, 4, 3, 5, 6, 7, 8]]
    V[:, 0] += x; V[:, 1] += r
    return V, I
