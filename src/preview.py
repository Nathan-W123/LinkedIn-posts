"""Contact sheets: python3 src/preview.py [scenario ...]  ->  src/preview_<scenario>.png  (front x-z on top, side y-z below)"""
import os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle, Polygon
import machine as m

HERE = os.path.dirname(os.path.abspath(__file__))
CYCLE = [120, 180, 200, 212, 235, 262, 296, 312, 325, 340, 365, 415]
ANG = {k: CYCLE for k in m.SCEN}
ANG["no_takeup"] = [180, 212, 262, 300, 330, 400, 560, 660, 760, 1100, 1480, 1860]
ANG["no_feed"] = [262, 330, 415, 560, 620, 690, 775, 1100, 1495, 1855, 2215, 2935]
ANG["full"] = [120, 180, 205, 235, 262, 296, 312, 330, 345, 365, 415, 770]
ANG["bad_timing"] = [60, 100, 140, 180, 205, 230, 255, 270, 285, 320, 400, 620]
ANG["no_hook"] = [60, 120, 180, 190, 200, 206, 215, 225, 250, 275, 300, 360]
ANG["tail_eye"] = [0, 40, 80, 110, 140, 180, 200, 230, 260, 290, 320, 360]


def front(ax, th, sc, T, S, zoom=True):
    G = m.GEO
    hk = m.SCEN[sc]["hook"]
    if hk:
        ax.add_patch(Circle((0, m.HZ), 11.7, fc="#dfe3e8", ec="#889", lw=.8))
        ax.add_patch(Circle((0, m.HZ), 8, fc="#cfd5dc", ec="none"))
        ax.add_patch(Circle((0, m.HZ), m.RP, fc="#9aa3ad", ec="none", zorder=0))
        a = np.radians(np.linspace(S["hook_angle"] - 42, S["hook_angle"], 40))
        w = np.clip(1 - (S["hook_angle"] - np.degrees(a)) / 12, 0, 1)
        r0 = 12.3 + .8 * w
        P = np.r_[np.c_[m.RP * np.sin(a), m.HZ + m.RP * np.cos(a)], np.c_[r0 * np.sin(a), m.HZ + r0 * np.cos(a)][::-1]]
        ax.add_patch(Polygon(P, fc="#223", ec="none", zorder=3))
    for x in ((-14, -1.1), (1.1, 14)):
        ax.add_patch(Rectangle((x[0], m.PLATE_B), x[1] - x[0], -m.PLATE_B, fc="#aab", ec="none"))
    ax.add_patch(Rectangle((-14, m.C0), 28, 2, fc="#e9dcc0", ec="none", alpha=.7))
    C = S["needle_curve"]
    w = np.clip((C[:, 2] - C[-1, 2]) / 2.5, 0, 1) * .45
    ax.add_patch(Polygon(np.r_[np.c_[C[:, 0] - w, C[:, 2]], np.c_[C[:, 0] + w, C[:, 2]][::-1]], fc="#889", ec="none", alpha=.6, zorder=2))
    if hk:
        x, zf = G["finger"]["at"]
        ax.add_patch(Rectangle((x - .6, zf - .9), 1.2, 1.8, fc="#393", ec="none", zorder=6))
    for nme, c in (("top", "#d3203a"), ("bobbin", "#1667c9")):
        if nme == "bobbin" and not hk and sc != "bad_timing":
            continue
        P = T[nme]
        # draw behind-the-case parts faint
        beh = (P[:, 1] > 1.7)
        Q = P.copy(); Q[beh] = np.nan
        ax.plot(P[:, 0], P[:, 2], c=c, lw=.8, alpha=.35, zorder=1.5 if hk else 5)
        ax.plot(Q[:, 0], Q[:, 2], c=c, lw=1.5, zorder=5)
    ax.set_xlim(-15, 15); ax.set_ylim(-37, 8) if hk else ax.set_ylim(-20, 25 if sc != "tail_eye" else 50)
    ax.set_aspect("equal"); ax.set_title(f"{th}", fontsize=8); ax.axis("off")


def side(ax, th, sc, T, S):
    hk = m.SCEN[sc]["hook"]
    if hk:
        ax.add_patch(Rectangle((.9, m.HZ - 11.7), 8.5, 23.4, fc="#dfe3e8", ec="#889", lw=.6))
        p = S["hook_point"]
        ax.add_patch(Rectangle((.36, p[2] - .45), .84, .9, fc="#223"))
    ax.add_patch(Rectangle((-6, m.PLATE_B), 4.9, -m.PLATE_B, fc="#aab")); ax.add_patch(Rectangle((1.1, m.PLATE_B), 11, -m.PLATE_B, fc="#aab"))
    ax.add_patch(Rectangle((-6, m.C0), 18, 2, fc="#e9dcc0", alpha=.7))
    ax.plot([0, 0], [S["needle_z"], S["needle_z"] + 30], c="#889", lw=3, alpha=.6)
    for nme, c in (("top", "#d3203a"), ("bobbin", "#1667c9")):
        if nme == "bobbin" and not hk:
            continue
        ax.plot(T[nme][:, 1], T[nme][:, 2], c=c, lw=1)
    ax.set_xlim(-7, 13); ax.set_ylim(-37, 8) if hk else ax.set_ylim(-20, 25)
    ax.set_aspect("equal"); ax.axis("off")


if __name__ == "__main__":
    for sc in (sys.argv[1:] or list(m.SCEN)):
        f, ax = plt.subplots(2, 12, figsize=(24, 9), dpi=70)
        for i, th in enumerate(ANG[sc]):
            T, S = m.threads(th, sc), m.state(th, sc)
            front(ax[0, i], th, sc, T, S); side(ax[1, i], th, sc, T, S)
        f.suptitle(sc); f.subplots_adjust(0, 0, 1, .93, .02, .02)
        f.savefig(os.path.join(HERE, f"preview_{sc}.png")); plt.close(f)


def machine_sheet():
    """Whole machine from the front at 6 angles: linkages, take-up, thread from the spool down."""
    f, ax = plt.subplots(1, 6, figsize=(24, 10), dpi=65)
    for a, th in zip(ax, (1080, 1135, 1200, 1260, 1342, 1394)):
        S, T = m.state(th), m.threads(th)
        front(a, th, "full", T, S)
        for p, q in (("crank_center", "crank_pin"), ("crank_pin", "conrod_end"), ("takeup_B", "takeup_D"), ("takeup_D", "takeup_G"), ("takeup_B", "takeup_eye")):
            a.plot([S[p][0], S[q][0]], [S[p][2], S[q][2]], "o-", c="#456", lw=3, ms=4)
        a.plot([0, 0], [S["bar_z"], S["bar_z"] + m.GEO["needle_bar"]["length"]], c="#bbb", lw=7, zorder=0)
        a.plot(*S["crank_center"][[0, 2]], "k^"); a.plot(*S["takeup_G"][[0, 2]], "k^")
        dx, dz = S["feed_dog"]
        a.add_patch(Rectangle((-7.5 + dx, dz - 2.3), 15, 2.3, fc="#c80", alpha=.6))
        a.plot(T["top"][:, 0], T["top"][:, 2], c="#d3203a", lw=1.2)
        a.set_xlim(-32, 48); a.set_ylim(-38, 175); a.set_title(f"{th % 360} deg")
    f.savefig(os.path.join(HERE, "preview_machine.png")); plt.close(f)


if __name__ == "__main__" and len(sys.argv) == 1:
    machine_sheet()
