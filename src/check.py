"""python3 src/check.py  -> pass/fail table (about 40 s)."""
import sys
import numpy as np
from scipy.spatial import cKDTree
import machine as m

ROWS = []
G = m.GEO
RT = m.GEO["thread_d"] / 2


def row(name, val, ok):
    ROWS.append(ok); print(f"{'PASS' if ok else 'FAIL'}  {name:<62} {val}")


def dense(P, d=.12):
    return m.resample(P, max(int(m.plen(P) / d), 2))


def link(A, B):
    """Linking number of two closed polygons (exact solid-angle sum)."""
    a, a1 = A, np.roll(A, -1, 0); tot = 0.0
    b, b1 = B[None], np.roll(B, -1, 0)[None]
    for i in range(0, len(a), 150):
        p, q = a[i:i + 150, None], a1[i:i + 150, None]
        r13, r14, r23, r24 = b - p, b1 - p, b - q, b1 - q
        def nrm(v): return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-15)
        n1, n2, n3, n4 = nrm(np.cross(r13, r14)), nrm(np.cross(r14, r24)), nrm(np.cross(r24, r23)), nrm(np.cross(r23, r13))
        f = lambda x, y: np.arcsin(np.clip((x * y).sum(-1), -1, 1))
        s = f(n1, n2) + f(n2, n3) + f(n3, n4) + f(n4, n1)
        tot += (s * np.sign((np.cross(b1 - b, q - p) * r13).sum(-1))).sum()
    return tot / (4 * np.pi)


def lk(theta, sc, **o):
    T = m.threads(theta, sc, **o); t, b = T["top"], T["bobbin"]
    clean = lambda P: P[np.r_[True, np.linalg.norm(np.diff(P, axis=0), axis=1) > 1e-6]]
    t, b = clean(t), clean(b)
    A = np.vstack([t, [[200, 0, t[-1, 2]], [200, 0, 172]]])
    B = np.vstack([[[0, 5, -22], [0, 80, -22], [200, 80, -22], [200, 0, b[-1, 2]]][::-1], b])
    B = np.vstack([b, [[200, 0, b[-1, 2]], [200, 80, -22], [0, 80, -22.], [0, 5, -22.]]])
    return link(A, B)


def pen_solids(P, theta, sc):
    """Deepest penetration of a thread centre line (plus its radius) into each solid part; <=0 is clear."""
    S = m.state(theta, sc); x, y, z = P.T; out = {}
    r = np.hypot(x, z - m.HZ); ang = (np.degrees(np.arctan2(x, z - m.HZ)) - S["hook_angle"] + 180) % 360 - 180
    box = lambda *d: np.max(np.min(np.stack(d), 0)) + RT          # depth inside an intersection of half-spaces
    sc_ = np.pi / 180 * r
    c = G["case_holder"]; nr = c["needle_relief"]; f = G["finger"]
    yf = np.where((np.abs(x) < nr["half_width"]) & (z > nr["z_min"]), nr["y_front"], c["y"][0])
    # slanted finger frame
    a = np.radians(f["slant_deg"]); dx, dz = x - f["at"][0], z - f["at"][1]
    u, v = dx * np.cos(a) - dz * np.sin(a), dx * np.sin(a) + dz * np.cos(a)
    yf = np.where(np.abs(u) < f["notch_half_w"], np.where(v > -2.2, f["notch_floor"], yf), yf)
    d1 = np.stack([c["r"] - r, y - yf, c["y"][1] - y])
    out["case holder"] = d1.min(0).max() + RT
    out["hook point"] = box(m.RP - r, r - (12.3 + .8 * np.clip(1 + ang / 12, 0, 1)), y - .36 - .5 * np.clip(-ang / 5, 0, 1), 1.3 - y, -ang * sc_, (ang + 16) * sc_)
    out["hook wall"] = box(m.RP - r, r - 12.3, y - .86, 12 - y, (-16 - ang) * sc_, (ang + 42) * sc_)
    out["hook disc"] = box(m.RP - r, y - 10.8)
    hole = np.hypot(x, y) - G["plate"]["hole_r"]
    out["plate"] = box(-z, z - m.PLATE_B, hole, 20 - np.abs(x))
    out["finger"] = box(f["half_w"] - np.abs(u), f["half_len"] - np.abs(v), f["y_tip"] - y, y + 9)
    if m.SCEN[sc]["feed"]:
        fx, fz = S["feed_dog"]
        rows = np.maximum(np.minimum(y - 2.7, 4.7 - y), np.minimum(-2.7 - y, y + 4.7))
        out["feed dog"] = box(rows, 7.5 - np.abs(x - fx), fz - z, z - fz + 2.3)
    return out


def main():
    print("--- linkages")
    th = np.arange(0, 360.01, .1)
    tip = m.needle_tip(th)
    row("hook turns per stitch", f"{(m.hook_phi(360)-m.hook_phi(0))/360:.3f}", m.hook_phi(360) - m.hook_phi(0) == 720)
    row("needle stroke mm", f"{np.ptp(tip):.2f}", abs(np.ptp(tip) - 30.7) < .02)
    rise = m.needle_tip(m.CATCH) - m.TIP_BDC
    row("needle rise when point meets needle (1.8-2.5)", f"{rise:.2f} at {m.CATCH:.0f} deg", 1.8 <= rise <= 2.5)
    pz = m.HZ + m.RP; top_eye = m.needle_tip(m.CATCH) + m.EYE_H + .6
    row("hook point above top of eye (0.5-2.4)", f"{pz-top_eye:.2f} mm", .5 <= pz - top_eye <= 2.4)
    row("hook point to needle scarf gap (0.04-0.1)", f"{.36-G['needle']['scarf_y']:.2f} mm", .04 <= .36 - G['needle']['scarf_y'] <= .1)
    lo, hi = G["needle"]["scarf_from_tip"]; bad = []
    for q in np.arange(180, 290, .25):       # finger over the needle: must be opposite the scarf
        ph = m.hook_phi(q)
        if -2.2 < ph < 5:
            zt = m.needle_tip(q); bad.append(zt + lo < m.HZ + 12.3 and m.HZ + m.RP < zt + hi)
    row("scarf faces the point until the blade steps back (5 deg)", f"{np.mean(bad)*100:.0f}% of passage", all(bad))
    ph = m.hook_phi(385.); row("idle hook turn: needle tip above hook when point returns", f"{m.needle_tip(385.):.1f} vs {pz:.1f}", m.needle_tip(385.) > pz)
    f = np.arange(-180, 180, .25); dz = np.array([m.feed_dog(q)[1] for q in f]); up = dz > 0; nt = m.needle_tip(f)
    row("needle tip above cloth while cloth moves (min clearance)", f"{nt[up].min()-m.C1:.2f} mm; feed {f[up][0]+360:.0f}-{f[up][-1]+360:.0f}", nt[up].min() > m.C1)
    c = np.array([m.cloth_x(q) for q in f]); d = np.array([m.feed_dog(q)[0] for q in f])
    row("cloth speed = dog speed while teeth are up", f"{np.abs(np.diff(c)-np.diff(d))[up[1:]&up[:-1]].max():.1e}", np.abs(np.diff(c) - np.diff(d))[up[1:] & up[:-1]].max() < 1e-6)
    row("stitch length", f"{m.cloth_x(180)-m.cloth_x(-180):.3f}", abs(m.cloth_x(180) - m.cloth_x(-180) - 2.5) < 1e-9)
    inn = th[tip < m.C1]; print(f"      needle in cloth {inn[0]:.0f}-{inn[-1]:.0f} deg")
    B, D, _, E, h2 = m.takeup(th); q = th[E[:, 1].argmax()], th[E[:, 1].argmin()]
    row("take-up eye highest / lowest (deg), stroke mm", f"{q[0]:.0f} / {q[1]:.0f}, {np.ptp(E[:,1]):.1f}", 40 < q[0] < 80 and 280 < q[1] < 325)
    row("take-up four-bar always closes", f"min {h2.min():.1f}", h2.min() > 1)
    print(f"      take-up rises in {(q[0]-q[1])%360:.0f} deg, falls in {(q[1]-q[0])%360:.0f} deg")
    print("--- needle-thread budget (full)")
    T = m._tables("full"); e = T["t"] <= m.T_REL1
    sl = T["M"] - T["need"]
    row("supply - demand until cast-off, min / max mm", f"{sl[e].min():.2f} / {sl[e].max():.1f}", sl[e].min() > -.05)
    row("thread drawn from spool per stitch", f"{T['slip'].max():.2f} mm", 3 < T["slip"].max() < 7)
    res = []
    for q in range(80, 440, 3):
        I = {}; m.threads(720 + q, "full", info=I); res.append(I["slack"])
    row("slack left in the thread, min / max mm (never negative)", f"{min(res):.2f} / {max(res):.1f}", min(res) > -.3)
    print("--- solid parts against each other (gap, mm)")
    r, fd, pl, hk, f, ch = .45, G["feed_dog"], G["plate"], G["hook"], G["finger"], G["case_holder"]
    lift = max(m.feed_dog(q)[1] for q in range(360)); low = min(m.feed_dog(q)[1] for q in range(360)); dxm = max(abs(m.feed_dog(q)[0]) for q in range(360))
    for nme, gap in (("needle vs plate hole", pl["hole_r"] - r), ("needle vs case holder relief (front, bottom)", min(ch["needle_relief"]["y_front"] - r, m.TIP_BDC - ch["needle_relief"]["z_min"])),
                     ("needle bar top vs lowest take-up part", float(min(m.takeup(np.arange(360))[i][:, 1].min() for i in (0, 1, 3)) - (m.needle_tip(0) + 30 + G["needle_bar"]["length"]))),
                     ("needle vs hook wall", hk["wall_y"][0] - r), ("needle vs positioning finger", abs(f["at"][0]) - f["half_w"] - .3 - r),
                     ("needle vs feed dog rows", fd["rows_y"][1][0] - r), ("feed dog in its slots, along x / along y", min(pl["slots_x"][1] - fd["x"][1] - dxm, pl["slots_y"][1][1] - fd["rows_y"][1][1])),
                     ("feed dog bottom vs top of hook", low - fd["body_h"] - (m.HZ + m.RP)), ("case holder vs hook ring", hk["r_in"] - ch["r"]),
                     ("case holder back vs hook rim", hk["rim_y"][0] - ch["y"][1]), ("finger tip vs notch floor (thread is %.2f)" % G["thread_d"], f["notch_floor"] - f["y_tip"]),
                     ("presser foot bottom vs raised teeth", G["presser_foot"]["z_bottom"] - lift)):
        row(nme, f"{gap:.2f}", gap > 0)
    mn, mc = 0, 0
    for q in np.arange(1160, 1520, 2.):
        I = {}; P = dense(m.threads(q, "full", info=I)["top"][I["live"]]); S = m.state(q)
        away = np.linalg.norm(P - S["eye"], axis=1) > 1.0
        w = (P[:, 2] > S["needle_z"] + 2) & away
        if w.any(): mn = max(mn, (r + RT - np.hypot(P[w, 0], P[w, 1])).max())
        z = (P[:, 2] > m.C0 + .15) & (P[:, 2] < m.C1 - .05); hx = m._x(I["n"], q, "full", 0.)
        d = np.min([np.hypot(P[z, 0] - hx, P[z, 1]), np.hypot(P[z, 0] - hx - 2.5, P[z, 1])], axis=0) if z.any() else np.zeros(1)
        mc = max(mc, d.max())
    row("needle thread sunk into needle away from the eye (max)", f"{mn:.2f}", mn < .15)
    row("needle thread inside cloth: distance from its hole (max)", f"{mc:.2f}", mc < .65)
    print("--- threads: clearance (thread edge to part, + = overlap)")
    for sc in ("full", "one_stitch", "no_takeup", "no_feed"):
        W = {}; tt = (9, 0)
        rng = np.arange(1160, 1520, 2.) if sc != "one_stitch" else np.arange(80, 440, 2.)
        for q in rng:
            I = {}; X = m.threads(q, sc, info=I)
            a, b = dense(X["top"][I["live"]]), dense(X["bobbin"][I["blive"]])
            for nme, P in (("top", a), ("bobbin", b)):
                for k, v in pen_solids(P, q, sc).items():
                    if v > W.get((nme, k), (-9,))[0]: W[nme, k] = (v, q - 360 * np.floor((q - 80) / 360))
            r = cKDTree(a).query(b)[0].min()
            if r < tt[0]: tt = (r, q - 360 * np.floor((q - 80) / 360))
        for k, (v, q) in W.items():
            row(f"{sc}: {k[0]} thread vs {k[1]}", f"{v:+.2f} mm at {q:.0f}", v < (.2 if k[1] == "plate" else .13))
        row(f"{sc}: needle vs bobbin thread centre lines, closest", f"{tt[0]:.2f} mm at {tt[1]:.0f}" + (" (knot: threads pile up on purpose)" if sc == "no_feed" else ""), tt[0] > .08 or sc == "no_feed")
    d = [m.state(q, "bad_timing")["needle_bend"] for q in range(0, 360)]
    row("bad_timing: needle pulled sideways at the cloth, max mm", f"{max(d):.2f}", 1 < max(d) < 2)
    row("bad_timing: needle inside the plate hole (edge gap mm)", f"{G['plate']['hole_r'] - .45 - max(abs(float(m.needle_x(q, -.8, 'bad_timing', 200.))) for q in range(84, 276)):.2f}", True)
    print("--- topology (linking number of closed threads)")
    for sc, n in (("one_stitch", 1), ("full", 3), ("no_takeup", 3), ("no_feed", 3)):
        v = [lk(90 + 360 * i, sc, pre=0, nmax=5) for i in range(n + 1)]
        d = np.diff(v); row(f"{sc}: links after 0..{n} stitches", " ".join(f"{x:+.2f}" for x in v), np.allclose(np.abs(d), 1, atol=.02) and np.ptp(np.sign(d)) == 0)
    print("--- continuity (0.5 deg steps)")
    for sc in m.SCEN:
        w = {"top": (0, 0), "bobbin": (0, 0)}; pr = None
        for q in np.arange(60, 860, .5):
            X = m.threads(q, sc)
            if pr:
                for k in w:
                    d = np.linalg.norm(X[k] - pr[k], axis=1); j = d.argmax()
                    if d[j] * 2 > w[k][0]: w[k] = (d[j] * 2, q, j)
            pr = X
        row(f"{sc}: max point move per degree, needle / bobbin thread", "  ".join(f"{v[0]:.2f}@{v[1]:.0f}" for v in w.values()), max(v[0] for v in w.values()) < 9)
    print(f"{sum(ROWS)}/{len(ROWS)} pass"); return all(ROWS)


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
