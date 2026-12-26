"""Checks the whole mechanism. Run from the repo root: python3 -m src.check  (exit 1 on failure)."""
import sys
import numpy as np
from . import engine as e, scenarios as s, sound, thermal

FAILS = []


def row(name, value, ok, need=""):
    print(f"{'ok  ' if ok else 'FAIL'} {name:<46} {value:<26} {need}")
    if not ok:
        FAILS.append(name)


def seg_dist(py, pz, ay, az, by, bz):
    """Distance from fixed point to moving segments."""
    dy, dz = by - ay, bz - az
    u = np.clip(((py - ay) * dy + (pz - az) * dz) / (dy**2 + dz**2), 0, 1)
    return np.hypot(py - ay - u * dy, pz - az - u * dz)


def main():
    th = np.arange(0, 720, 0.5)
    # crank and size
    disp = np.pi / 4 * e.BORE**2 * e.STROKE * 4 / 1e3
    row("displacement", f"{disp:.0f} cc", 1900 < disp < 2100)
    cr = e.volume_cc(180.0) / e.volume_cc(0.0)
    row("compression ratio", f"{cr:.3f}", abs(cr - 10) < 1e-6, "10")
    err = 0.0
    for c in range(4):
        y, z = e.crank_pin(th, c)
        err = max(err, np.abs(np.hypot(y, e.piston_pin_z(th, c) - z) - e.ROD_L).max())
        b = np.radians(e.rod_angle(th, c))
        err = max(err, np.abs(y - e.ROD_L * np.sin(b)).max())
    row("rod length kept, rod angle", f"{err:.1e} mm", err < 1e-9)
    pins = [round(float(e.crank_pin(0.0, c)[1])) for c in range(4)]
    row("throws 1 & 4 up, 2 & 3 down", str(pins), pins == [43, -43, -43, 43])
    # firing
    fires = sorted((float(o), i + 1) for i, o in enumerate(e.FIRE_OFFSET))
    row("firing order", "-".join(str(i) for _, i in fires),
        tuple(i for _, i in fires) == e.FIRING_ORDER and
        set(np.diff([a for a, _ in fires] + [720.0])) == {180.0}, "even 180 deg")
    n = sum((e.stroke_index(th, c) == 0).astype(int) for c in range(4))
    who = np.array([e.stroke_index(th, 0)[0] * 0 + np.argmax([e.stroke_index(t, c) == 0
                    for c in range(4)]) for t in th])
    row("cylinders on power stroke at any time", f"{n.min()}..{n.max()}",
        n.min() == n.max() == 1 and (who == e.power_cylinder(th)).all(), "exactly 1")
    # valves and cams
    for w in ("intake", "exhaust"):
        gaps = np.array([e.valve_piston_clearance(th, c, w) for c in range(4)])
        row(f"{w} valve to piston, minimum", f"{gaps.min():.2f} mm at {th[gaps[0].argmin()]:.0f} deg",
            gaps.min() > 2, "> 2, flat crown")
        o = e.lobe_outline(w, 3600)
        worst, side = 0.0, 0.0
        for c in range(4):
            r = np.radians(e.lobe_rotation(th, c, w))[:, None]
            low = e.CAM_Z + (o[None, :, 0] * np.sin(r) + o[None, :, 1] * np.cos(r)).min(1)
            worst = max(worst, np.abs(low - e.bucket_top_z(th, c, w)).max())
            side = max(side, np.abs(e.lobe_contact(th, c, w)[0]).max())
        row(f"{w} lobe vs bucket, turning outline", f"{worst:.1e} mm", worst < 1e-3, "touches always")
        rc = e.lobe_curvature_radius(w).min()
        row(f"{w} lobe smallest curve radius", f"{rc:.2f} mm", rc > 2, "> 2")
        edge = np.hypot(side, e.CAM_LOBE_W / 2)
        row(f"{w} contact stays on bucket", f"{edge:.1f} of {e.BUCKET_D / 2:.1f} mm", edge < e.BUCKET_D / 2)
    lap = (th > 0) & (e.valve_lift(th) + e.valve_lift(th, 0, "exhaust") > 0)
    closed = ~lap[(th < e.EVO) | (th > e.IVC)].any()
    row("both valves shut in squeeze and burn", str(bool(closed)), bool(closed))
    # spacing
    row("wall between neighbouring bores", f"{e.BORE_SPACING - e.BORE:.1f} mm", e.BORE_SPACING - e.BORE >= 7)
    dx = e.EXHAUST_DX - e.INTAKE_DX
    gap = min(dx, e.BORE_SPACING - dx) - e.BUCKET_D
    row("bucket to bucket", f"{gap:.1f} mm", gap > 3)
    row("valve head to valve head", f"{dx - (e.INTAKE_D + e.EXHAUST_D) / 2:.1f} mm",
        dx - (e.INTAKE_D + e.EXHAUST_D) / 2 > 3)
    wall = min(e.BORE / 2 + e.INTAKE_DX - e.INTAKE_D / 2, e.BORE / 2 - e.EXHAUST_DX - e.EXHAUST_D / 2)
    row("valve head to bore wall", f"{wall:.1f} mm", wall > 2)
    plug = min(np.hypot(e.SPARK_PLUG_X - v["dx"], e.SPARK_PLUG_Y) for v in e.VALVES.values())
    plug -= e.BUCKET_D / 2 + e.SPARK_PLUG_D / 2
    row("spark plug to bucket bore", f"{plug:.1f} mm", plug > 2)
    nose = e.CAM_Z - e.CAM_BASE_R - max(e.INTAKE_LIFT, e.EXHAUST_LIFT) - e.HEAD_TOP_Z
    row("cam nose above bucket guides", f"{nose:.1f} mm", nose > 1)
    # bottom end
    py, pz = e.crank_pin(th)
    skirt = e.piston_pin_z(th) - e.PISTON_SKIRT_BELOW_PIN
    row("counterweight to piston skirt", f"{skirt.min() - e.COUNTERWEIGHT_R:.1f} mm",
        skirt.min() - e.COUNTERWEIGHT_R > 3)
    row("crank pin end of web to skirt", f"{(skirt - pz).min() - e.CRANK_CHEEK_R:.1f} mm",
        (skirt - pz).min() - e.CRANK_CHEEK_R > 3)
    row("counterweight to bore bottom", f"{e.BORE_BOTTOM_Z - e.COUNTERWEIGHT_R:.1f} mm",
        e.BORE_BOTTOM_Z - e.COUNTERWEIGHT_R > 3)
    zero = np.zeros_like(py)
    g = min(seg_dist(q, e.BORE_BOTTOM_Z, py, pz, zero, e.piston_pin_z(th)).min()
            for q in (-e.BORE / 2, e.BORE / 2)) - e.ROD_SHANK_HALF
    row("rod shank to bore bottom edge", f"{g:.1f} mm", g > 2)
    g = np.hypot(np.abs(py) - e.BORE / 2, pz - e.BORE_BOTTOM_Z).min() - e.ROD_BIG_END_R
    row("rod big end to bore bottom edge", f"{g:.1f} mm", g > 2)
    fit = e.CRANK_PIN_W / 2 + e.CRANK_CHEEK_W + e.MAIN_W / 2 - e.BORE_SPACING / 2
    row("pin + web + main bearing fill the pitch", f"{fit:.1f} mm", abs(fit) < 1e-9)
    # belt
    b = e.belt_geometry()
    row("belt teeth crank : cam", f"{e.CRANK_TEETH}:{e.CAM_TEETH}", e.CAM_TEETH == 2 * e.CRANK_TEETH, "1:2")
    row("belt teeth, whole number", f"{b['teeth']}  (L {b['lengths'].sum():.3f} mm)",
        abs(b["lengths"].sum() - b["teeth"] * e.BELT_PITCH) < 1e-6)
    bend = np.degrees(b["lengths"][2] / (e.TENSIONER_R + e.BELT_BACK))
    row("belt wrap crank / cam / tensioner", f"{b['crank_wrap']:.0f}/{b['cam_wrap']:.0f}/{bend:.0f} deg",
        b["crank_wrap"] > 150 and 5 < bend < 120)
    pts = e.belt_path(3000)
    step = np.hypot(*(np.roll(pts, -1, 0) - pts).T)
    row("belt path has no jumps", f"{step.max():.3f} mm step", step.max() < b["length"] / 3000 * 1.01)
    mis = 0.0
    for t in np.linspace(0, 720, 41):
        k = e.belt_teeth(t)
        for w, C, R, N, rot in (("crank", 0, e.CRANK_PULLEY_R, e.CRANK_TEETH, t),
                                ("cam", e.CAM_Z, e.CAM_PULLEY_R, e.CAM_TEETH, t / 2)):
            on = np.abs(np.hypot(k[:, 0], k[:, 1] - C) - R) < 1e-6
            q = 360 / N
            a = np.degrees(np.arctan2(-k[on, 0], k[on, 1] - C)) - rot - e.pulley_groove_angle(w)
            mis = max(mis, np.radians(np.abs((a + q / 2) % q - q / 2)).max() * R)
    row("belt teeth sit in pulley grooves", f"{mis:.1e} mm", mis < 1e-6)
    # gas and torque
    c = e.cycle()
    row("peak pressure", f"{c['p'].max():.0f} bar at {c['a'][c['p'].argmax()]:.0f} deg", 35 < c["p"].max() < 80)
    k = thermal.numbers()
    row("peak gas temperature", f"{k['model_peak_K']:.0f} K = {k['model_peak_C']:.0f} C",
        2300 < k["model_peak_K"] < 2850, "textbooks about 2500-2800 K")
    row("ratio to aluminium's melting point", f"{k['ratio_kelvin']:.1f} (kelvin)", k["ratio_kelvin"] > 2)
    st = [e.gas_state(th, i) for i in range(4)]
    bad = max(np.abs(q["fresh"] + q["burning"] + q["burnt"] - 1).max() for q in st)
    low = min(min(q[n].min() for n in ("fresh", "burning", "burnt")) for q in st)
    row("gas shares sum to 1, none negative", f"{bad:.0e}, {low:.0e}", bad < 1e-9 and low > -1e-9)
    f = np.arange(0, 720.1, 0.25)
    W = np.trapezoid(e.gas_torque(f), dx=np.radians(0.25))
    imep = W / (disp / 4 * 1e-6) / 1e5
    row("work per cylinder and cycle", f"{W:.0f} J, imep {imep:.1f} bar", 7 < imep < 14)
    tq = sum(e.gas_torque(f, i) for i in range(4))
    row("four-cylinder gas torque dips below zero", f"{tq.min():.0f}..{tq.max():.0f} Nm", tq.min() < 0 < tq.mean())
    sp = 2 * e.STROKE / 1e3 * e.MODEL_RPM / 60
    row("mean piston speed at 3000 rpm", f"{sp:.1f} m/s", sp < 12)
    # scenarios
    for up in (False, True):
        d = s.shot(up)
        row(f"shot {'up' if up else 'down'}: leaves the tube", f"{d['v_exit']:.0f} m/s after {d['t_exit'] * 1e3:.1f} ms",
            d["i_exit"] < len(d["t"]) - 1 and 5 < d["v_exit"] < 100)
    d = s.crank_no_flywheel()
    row("no flywheel: past bottom, never to the top", f"max {d['max_theta']:.0f}, rests {d['end_theta']:.0f} deg",
        180 < d["max_theta"] < 345 and 140 < d["end_theta"] < 240 and abs(d["rpm"][-1]) < 1)
    w = s.crank_with_flywheel()
    row("flywheel: over the top", f"{w['max_theta'] / 360:.1f} turns", w["max_theta"] > 720)
    a, b4, q4 = s.one_cylinder_run(), s.four_cylinder_run(), s.four_cylinder_run(same_power=True)
    row("speed swing one / four cylinders", f"{a['fluctuation']:.2f} / {b4['fluctuation']:.2f}",
        b4["fluctuation"] < 0.7 * a["fluctuation"], "(max-min)/mean, 900 rpm")
    row("  same, four at equal total power", f"{q4['fluctuation']:.2f}", q4["fluctuation"] < 0.3 * a["fluctuation"])
    lost = s.exhaust_open_early(30)["power_stroke_work_lost"]
    row("push lost if exhaust opens at 30 deg", f"{lost:.0%}", 0.1 < lost < 0.8)
    for kind in sound.KINDS:
        x = sound.synth(kind, 2.0)
        P = np.abs(np.fft.rfft(x))**2
        fr = np.fft.rfftfreq(len(x), 1 / sound.SR)
        share = P[(fr >= 50) & (fr <= 400)].sum() / P.sum()
        row(f"sound '{kind}' energy in 50-400 Hz", f"{share:.0%}", share > 0.8 and np.isfinite(x).all())
    print("\nFAILED: " + ", ".join(FAILS) if FAILS else "\nall checks pass")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
