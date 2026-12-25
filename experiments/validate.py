"""Full validation run. Writes results/validation.json, results/validation.md and
results/shadow_edge.npz. Run: python3 experiments/validate.py  (about 1-2 min)."""
import json
import math
import os
import sys
import time

import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [os.path.join(ROOT, "tests"), os.path.join(ROOT, "src")]
import reference as ref                                      # noqa: E402
from raymap import trace_rays                                # noqa: E402
from test_independent import compare, near_edge              # noqa: E402

RCAM, RENDER, TIGHT = 50.0, 1e-6, 1e-10
B0 = 3 * math.sqrt(3)
rows, arrays, skipped = [], {}, []


def add(check, reference, value, limit=None, text=None, below=True):
    """One result. limit None = reported number without a pass criterion."""
    ok = None if limit is None else bool(value < limit if below else value > limit)
    rows.append(dict(check=check, reference=reference, value=float(value), text=text,
                     criterion=None if limit is None else f"{'<' if below else '>'} {limit:g}", passed=ok))
    print(f"{check:72s} {value:12.4e} {'' if ok is None else 'pass' if ok else 'FAIL'}", flush=True)


def zero_spin():
    psi = (np.arange(90) + 0.5) * 2 * np.pi / 90
    for tol in (RENDER, TIGHT):
        con, ang = [], []
        for deg in (1, 30, 60, 85, 90, 120):
            e = ref.shadow_edge(trace_rays, 0.0, RCAM, math.radians(deg), psi, tol)
            con.append(np.sqrt(e["lam"]**2 + e["eta"]) - B0)
            ang.append(np.sin(np.arctan(np.hypot(e["sx"], e["sy"]))) * RCAM / math.sqrt(1 - 2 / RCAM) - B0)
        lim = 1e-5 if tol == RENDER else 1e-7
        n = np.size(con)
        add(f"zero spin, edge impact parameter, {n} points, tol {tol:g}, max error (M)",
            "3 sqrt(3) = 5.196152", np.abs(con).max(), lim)
        add(f"zero spin, edge from screen angle, tol {tol:g}, max error (M)",
            "static observer relation", np.abs(ang).max(), lim)


def spinning_shadow():
    psi = (np.arange(720) + 0.5) * 2 * np.pi / 720
    for a in (0.5, 0.9, 0.998):
        for deg in (85, 40):
            th = math.radians(deg)
            curve = ref.critical_curve(a, th)
            for tol in (RENDER, TIGHT):
                e = ref.shadow_edge(trace_rays, a, RCAM, th, psi, tol)
                pts = np.column_stack([e["alpha"], e["beta"]])
                d = ref.distance_to_curve(np.abs(pts * [0, 1]) + pts * [1, 0], curve)
                # widest horizontal extent, from the two rays with sy = 0
                x = ref.shadow_edge(trace_rays, a, RCAM, th, np.array([0, np.pi]), tol)
                right, left = x["alpha"]
                lim = 1e-5 if tol == RENDER else 1e-7
                tag = f"spin {a:g}, {deg} deg, tol {tol:g}"
                add(f"{tag}: edge vs critical curve, 720 points, max (M)", "Bardeen 1973", d.max(), lim,
                    text=f"rms {math.sqrt((d**2).mean()):.2e} M, max is "
                         f"{100 * d.max() / (right - left):.1e}% of the shadow width")
                if tol == TIGHT:
                    cl, cr = curve[:, 0].min(), curve[:, 0].max()
                    add(f"{tag}: shadow centre shift (M)", f"curve {(cl + cr) / 2:.6f}", (left + right) / 2,
                        text=f"left {left:.6f}, right {right:.6f}")
                    add(f"{tag}: shadow width (M)", f"curve {cr - cl:.6f}; zero spin {2 * B0:.6f}", right - left,
                        text=f"{100 * (1 - (right - left) / (2 * B0)):.3f}% narrower than zero spin")
                    add(f"{tag}: shadow height (M)", f"curve {2 * curve[:, 1].max():.6f}", 2 * abs(e["beta"]).max())
                    key = f"a{a:g}_inc{deg}"
                    arrays[f"edge_{key}"] = pts
                    arrays[f"screen_{key}"] = np.column_stack([e["sx"], e["sy"]]) * RCAM
                    arrays[f"curve_{key}"] = np.vstack([curve[::100], curve[::-100] * [1, -1]])
    # power of the check: the measured 0.998 edge against the curve for spin 0.997
    e = arrays["edge_a0.998_inc85"]
    d = ref.distance_to_curve(np.abs(e * [0, 1]) + e * [1, 0], ref.critical_curve(0.997, math.radians(85)))
    add("sensitivity: 0.998 edge vs 0.997 curve, max (M)", "must be large", d.max(), 1e-3, below=False)


def independent():
    rng = np.random.default_rng(11)
    edge = np.geomspace(1e-4, 0.3, 24)
    sets = [("random, 85 deg", 85, *rng.uniform(-0.25, 0.25, (2, 60))),
            ("random, 30 deg", 30, *rng.uniform(-0.25, 0.25, (2, 40))),
            ("through the spin axis, 85 deg", 85, rng.normal(0, 1e-4, 20), rng.uniform(-0.25, 0.25, 20)),
            ("camera 0.5 deg from the axis", 0.5, *rng.uniform(-0.25, 0.25, (2, 20))),
            ("within 1e-4 to 0.3 M of the edge", 85, *near_edge(0.998, RCAM, math.radians(85),
                                                                np.concatenate([edge, -edge])))]
    total = 0
    for tol in (RENDER, 1e-12):
        for name, deg, sx, sy in sets:
            c = compare(0.998, RCAM, math.radians(deg), sx, sy, tol)
            total += len(sx) if tol != RENDER else 0
            edge_set = "edge" in name
            lim = (None if edge_set else 1e-3) if tol == RENDER else 1e-5 if edge_set else 1e-7
            what = f"independent integrator, {name}, tol {tol:g}"
            r = "Kerr-Schild DOP853"
            add(f"{what}: {len(sx)} rays, status or crossing-count mismatches", r, (c["same"] == 0).sum(), 0.5)
            add(f"{what}: first crossing radius, max relative", r, np.nanmax(c["dr"]), lim)
            add(f"{what}: first crossing azimuth, max (rad)", r, np.nanmax(c["dphi"]), lim)
            add(f"{what}: escape direction, max (rad)", r, np.nanmax(c["dsky"]), lim)
            if tol != RENDER:
                add(f"{what}: reference's own Lz / Carter drift", "0", max(c["ref_dlam"].max(), c["ref_deta"].max()), 1e-8)
    add("independent integrator: rays compared per tolerance", "", total)


def conserved():
    n = 200000
    sx, sy = np.random.default_rng(12).uniform(-0.3, 0.3, (2, n))
    for tol, lim in ((RENDER, 1e-5), (TIGHT, 1e-9)):
        worst = dict(dE=0, dlam=0, deta=0)
        for a, deg in ((0.998, 85), (0.998, 5), (0.9, 40), (0.0, 85)):
            o = trace_rays(a, RCAM, math.radians(deg), sx, sy, tol)
            assert np.isin(o["status"], (0, 1)).all()
            worst = {k: max(v, o[k].max()) for k, v in worst.items()}
        for k, name in (("dE", "radial null condition"), ("dlam", "Lz/E"), ("deta", "Carter/E^2")):
            add(f"worst relative drift of {name}, {4 * n} rays, tol {tol:g}", "0", worst[k], lim)
    best = trace_rays(0.998, RCAM, math.radians(85), sx, sy, 1e-13)
    esc, disk = best["status"] == 1, (best["nhit"] > 0) & (best["r1"] < 30)
    for tol in (1e-4, 1e-6, 1e-8, 1e-10, 1e-12):
        o = trace_rays(0.998, RCAM, math.radians(85), sx, sy, tol)
        d = np.sqrt(sum((o[k] - best[k])[esc]**2 for k in ("sx", "sy", "sz")))
        dr = abs(o["r1"][disk] / best["r1"][disk] - 1)
        add(f"convergence, tol {tol:g}: escape direction error, median (rad)", "tol 1e-13 run", np.median(d))
        add(f"convergence, tol {tol:g}: disk hit radius (r < 30 M) error, max relative", "tol 1e-13 run", dr.max())
        add(f"convergence, tol {tol:g}: rays with a different status or crossing count", "tol 1e-13 run",
            ((o["status"] != best["status"]) | (o["nhit"] != best["nhit"])).sum())


def write():
    out = os.path.join(ROOT, "results")
    passed = sum(r["passed"] is True for r in rows)
    failed = [r["check"] for r in rows if r["passed"] is False]
    with open(os.path.join(out, "validation.json"), "w") as f:
        json.dump(dict(camera_radius=RCAM, passed=passed, failed=failed, not_run=skipped, rows=rows), f, indent=1)
    np.savez_compressed(os.path.join(out, "shadow_edge.npz"), **arrays)
    with open(os.path.join(out, "validation.md"), "w") as f:
        f.write(f"# Validation\n\n{passed} checks pass, {len(failed)} fail. Lengths in units of M, camera at "
                f"r = {RCAM:g} M. Rows without a criterion are measurements.\n\n"
                + "".join(f"NOT RUN: {k}\n\n" for k in skipped) +
                "| Check | Reference | Value | Criterion | Result |\n|---|---|---|---|---|\n")
        for r in rows:
            v = f"{r['value']:.6g}" if r["criterion"] is None else f"{r['value']:.2e}"
            f.write(f"| {r['check']} | {r['reference']} | {v}{' (' + r['text'] + ')' if r['text'] else ''} | "
                    f"{r['criterion'] or ''} | {'' if r['passed'] is None else 'pass' if r['passed'] else 'FAIL'} |\n")
    print(f"{passed} pass, {len(failed)} fail, not run: {skipped or 'none'}")
    return len(failed) + len(skipped)


if __name__ == "__main__":
    parts = [zero_spin, spinning_shadow, independent, conserved]
    if os.path.exists(os.path.join(ROOT, "src", "disk.py")):
        from validate_disk import disk_checks
        parts.append(lambda: disk_checks(add))
    else:
        skipped.append("disk checks (src/disk.py did not exist)")
    for p in parts:
        t = time.time()
        p()
        print(f"-- {time.time() - t:.1f} s")
    sys.exit(write() > 0)
