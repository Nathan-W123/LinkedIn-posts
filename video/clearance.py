"""python3 video/clearance.py [step] : signed clearance (mm) between the threads as drawn (centre line and drawn radius) and every solid as drawn, over the whole video.
Solids are sampled densely on their surface (nearest sample + outward normal). Negative = thread skin inside the solid. Cloth: only outside the stitch holes."""
import json, os, sys, base64
import numpy as np
from scipy.spatial import cKDTree
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import shots
BUILD = os.environ.get("SEWING_BUILD", os.path.join(HERE, "..", "build"))
IDX = json.load(open(f"{BUILD}/parts/parts.json")); RAW = open(f"{BUILD}/parts/parts.bin", "rb").read()
SOLID = {"case_notch": .05, "needle": .035, "needle_tail": .035, "hand_needle": .05, "hook": .1, "case": .1, "case_eyelet": .05, "bobbin_core": .1, "finger": .05, "plate_back": .07, "dog_front": .1, "dog_back": .1, "dog_link": .15,
         "bar": .15, "bar_tail": .15, "bar_guide": .05, "bushing": .2, "guide_face": .1, "guide_top": .1, "lever": .12, "crank": .25, "conrod": .25, "rocker": .15, "foot": .2, "disc_a": .2, "disc_b": .2}
TOUCH = {"case_eyelet", "bar_guide", "guide_face", "guide_top", "lever", "disc_a", "disc_b"}      # thread is meant to rest on these
_c = {}


def cloud(p):
    if p not in _c:
        d = IDX[p]; n = d["n"]; V = np.frombuffer(RAW, np.float32, n * 3, d["off"]).reshape(-1, 3, 3).astype(float); N = np.frombuffer(RAW, np.int16, n * 3, d["off"] + n * 12).reshape(-1, 3, 3) / 32767.
        A = np.linalg.norm(np.cross(V[:, 1] - V[:, 0], V[:, 2] - V[:, 0]), axis=1) / 2
        r = np.random.default_rng(0); k = r.choice(len(V), int(A.sum() / SOLID[p] ** 2 * 1.5) + 100, p=A / A.sum()); b = r.dirichlet((1, 1, 1), len(k))
        P = (V[k] * b[..., None]).sum(1); Q = (N[k] * b[..., None]).sum(1); Q /= np.linalg.norm(Q, axis=1, keepdims=True) + 1e-9
        _c[p] = (cKDTree(P), P, Q)
    return _c[p]


def main(step):
    worst = {}
    for f in range(0, shots.FRAMES, step):
        n, t, D = shots.shot_of(f); _, ps = shots.pose(f)
        for name, tb in ps["tubes"].items():
            P = np.frombuffer(base64.b64decode(tb["p"]), np.float32).reshape(-1, 3).astype(float); R = np.frombuffer(base64.b64decode(tb["r"]), np.float32)
            k = np.r_[True, np.linalg.norm(np.diff(P, axis=0), axis=1) > .02]; P, R = P[k], R[k]
            if name == "blue": pass
            for key, o in ps["objs"].items():
                p = o["part"]
                q = "needle" if p.startswith("morph") else p
                if q not in SOLID or key == "needle_straight" or (o.get("a", 1) < .05): continue
                M = np.array(o["m"]).reshape(4, 4); L = (P - M[:3, 3]) @ np.linalg.inv(M[:3, :3]).T
                if "bend" in o: L = L.copy(); L[:, 0] -= np.interp(L[:, 2], np.linspace(0, 30, 31), o["bend"])
                T, S, N = cloud(q); d, i = T.query(L, k=9, distance_upper_bound=2.0); ok = np.isfinite(d).all(1)
                if not ok.any(): continue
                v = L[ok][:, None] - S[i[ok]]; s = np.where(((v * N[i[ok]]).sum(2) < 0).mean(1) > .85, -d[ok][:, 0], d[ok][:, 0]) - R[ok]      # inside only if (nearly) all near samples agree
                j = s.argmin(); K = (n, name if not name.startswith("mess") else "mess", q)
                if K not in worst or s[j] < worst[K][0]: worst[K] = (s[j], f, np.round(P[ok][j], 2).tolist(), round(float(R[ok][j]), 2))
            for ck, c in ps["cloth"].items():
                if c["side"] < 0: continue
                H = np.array(c["holes"] or [[1e9, 0]]); e = c.get("edge", 1e9)
                b = (P[:, 2] > .5) & (P[:, 2] < 2.5) & (np.abs(P[:, 0]) < min(e, 60)) & (P[:, 1] < c["depth"])
                if not b.any(): continue
                Q = P[b]; r = R[b]; dx = np.abs(Q[:, None, 0] - H[None, :, 0]); a = np.maximum(H[None, :, 1] + .32 - dx, -9).max(1)       # inside a hole's reach
                s = np.where(a > 0, 9, np.minimum(.2 - Q[:, 1], 9) - r); s = np.where(s < 9, np.maximum(s, -np.minimum(Q[:, 2] - .5, 2.5 - Q[:, 2]) - r), s); j = s.argmin(); K = (n, name if not name.startswith("mess") else "mess", "cloth")
                if s[j] < 5 and (K not in worst or s[j] < worst[K][0]): worst[K] = (s[j], f, np.round(Q[j], 2).tolist(), round(float(r[j]), 2))
    for K, v in sorted(worst.items()):
        if v[0] < -.03: print(f"shot {K[0]:2d} {K[1]:8s} {K[2]:12s} {v[0]:6.2f} mm  frame {v[1]} at {v[2]} r {v[3]}{'  (rests on it)' if K[2] in TOUCH else ''}")
    print("pairs checked", len(worst), " clear or touching < 0.03:", sum(v[0] >= -.03 for v in worst.values()))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 6)
