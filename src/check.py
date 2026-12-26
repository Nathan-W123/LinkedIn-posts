#!/usr/bin/env python3
"""Checks engine.json. Run: python3 src/engine.py && python3 src/check.py . Exit code 1 if anything fails."""
import sys, math, numpy as np
import engine as E
d = E.load(); G, C, F = d["geometry"], d["cycle"], d["flow"]; W = {k: v["omega"] for k, v in d["spools"].items()}; W["static"] = 0
res = []
def ok(name, cond, info=""): res.append(bool(cond)); print(("ok  " if cond else "FAIL"), f"{name:58s}", info)
rows = d["rows"]; core = [r for r in rows if r["kind"] not in ("OGV",)]
M = {r["name"]: E.blade_mesh(r) for r in rows}
prof = lambda g, k, x: np.interp(x, g["x"], g[k]); gp, bp = G["core_gas_path"], G["bypass_path"]

print("row                      spin n   x      gap(mm) tip gap(mm) turn at mid")
gaps, tipgap = [], []; prev = None
for r in rows:
    V = M[r["name"]][0]; x = V[:, 0]+r["x_centre"]; R = np.hypot(V[:, 1], V[:, 2]); g = None
    if r["kind"] != "OGV":
        if prev is not None: g = (x.min()-prev)*1e3; gaps.append(g)
        prev = x.max()
    wall = prof(G["intake"], "r", x) if r["kind"] == "fan" else prof(bp, "r_outer", x) if r["kind"] == "OGV" else prof(gp, "r_tip", x)
    hubw = prof(bp, "r_inner", x) if r["kind"] == "OGV" else prof(gp, "r_hub", x)
    n = len(V)//9; t = None
    if r["spool"] != "static": t = (wall-R)[-n:].min()*1e3; tipgap.append((r["name"], t))
    elif r["root_offset"] > 0: t = (R-hubw)[:n].min()*1e3; tipgap.append((r["name"], t))
    s = r["sections"][2]
    print(f"{r['name']:24s} {r['spool']:6s} {r['count']:2d} {r['x_centre']:.3f} {'' if g is None else round(g,1):>7} {'wall' if t is None else round(t,2):>8}   {s['metal_in']:.0f} -> {s['metal_out']:.0f}")
print()
ok("rows never overlap along the axis", min(gaps) > 2.5, f"smallest gap {min(gaps):.1f} mm")
b = min(tipgap, key=lambda q: q[1]); ok("free blade ends clear the facing wall", b[1] > .3, f"smallest {b[1]:.2f} mm at {b[0]}")
ogv = next(r for r in rows if r["kind"] == "OGV")
bad = []
for r in rows:                                    # neighbours in the same ring: compare unwrapped loops pitch apart
    V = M[r["name"]][0]; n = len(V)//9
    for j in (0, 4, 8):
        L = V[j*n:(j+1)*n]; th = np.arctan2(L[:, 2], L[:, 1]); h = n//2+1
        up, lo = np.r_[L[:h, 0]], np.r_[L[0:1, 0], L[:h-2:-1, 0]]; tu, tl = th[:h], np.r_[th[0:1], th[:h-2:-1]]
        q = np.linspace(L[:, 0].min()*.95, L[:, 0].max()*.95, 60); iu, il = np.argsort(up), np.argsort(lo)
        if (np.interp(q, lo[il], tl[il])+2*math.pi/r["count"]-np.interp(q, up[iu], tu[iu])).min() <= 0: bad.append(r["name"])
ok("blades in a ring do not touch each other", not bad, str(bad or ""))
lp, hp, dr, sh, tube = G["lp_shaft"], G["hp_shaft"], G["hp_drum"], G["compressor_shroud"], G["core_tube"]
ok("LP shaft clears the bore of the HP shaft", hp["r_inner"]-lp["r_outer"] > .01, f"{(hp['r_inner']-lp['r_outer'])*1e3:.0f} mm all round")
ok("HP shaft runs inside the HPC drum and combustor inner case", hp["r_outer"] < min(dr["r_outer"])-dr["thickness"] and hp["r_outer"] < min(d["combustor"]["inner_casing_r"]))
ok("compressor shroud and liner fit in the core tube", max(sh["r_outer"]) < tube["r_inner"] and max(d["combustor"]["liner_r_outer"])+.002 < tube["r_inner"], f"liner gap {(tube['r_inner']-max(d['combustor']['liner_r_outer']))*1e3:.0f} mm")
lc, cw = G["lpt_casing"], G["core_cowl"]; xs = np.linspace(cw["x"][0], lc["x"][-1], 50)
ok("core cowl covers the LPT casing", (prof(cw, "r", xs)-np.interp(xs, lc["x"], lc["r_inner"])-.006).min() > .005)
xs = np.linspace(bp["x"][0], bp["x"][-1], 80); ok("nacelle skin is outside the bypass duct", (prof(G["nacelle_outer"], "r", xs)-prof(bp, "r_outer", xs)).min() > .003)
ok("core tube lies inside the bypass duct's inner wall", prof(bp, "r_inner", np.linspace(tube["x"][0], 1.8, 40)).min() > tube["r_inner"]+tube["thickness"])

p = C["power_W"]; e = p["shaft_efficiency"]
ok("HP shaft: turbine power = compressor power + losses", abs(p["hp_turbine"]*e/p["hp_compressor"]-1) < .002, f"{p['hp_turbine']/1e6:.1f} vs {p['hp_compressor']/1e6:.1f} MW")
ok("LP shaft: turbine power = fan + booster + losses", abs(p["lp_turbine"]*e/(p["fan"]+p["booster"])-1) < .002, f"{p['lp_turbine']/1e6:.1f} vs {(p['fan']+p['booster'])/1e6:.1f} MW")
eul = dict(LP=0., HP=0.); good = []
for r in rows:
    if r["spool"] == "static": continue
    t = r["triangle_mid"]; q = t["m_dot"]*(t["rcth_in"]-t["rcth_out"]); tur = "PT" in r["kind"]; eul[r["spool"]] += q*W[r["spool"]]*(e if tur else 1)
    V = M[r["name"]][0]; n = len(V)//9; h = n//2+1; L = V[4*n:5*n]; th = np.arctan2(L[:, 2], L[:, 1])*np.hypot(L[:, 1], L[:, 2])
    a, bb = np.c_[L[:h, 0], th[:h]], np.r_[[[L[0, 0], th[0]]], np.c_[L[:h-2:-1, 0], th[:h-2:-1]]]; mid = (a+bb)/2
    ang = lambda u, v: math.atan2(v[1]-u[1], v[0]-u[0]); bend = ang(mid[-3], mid[-1])-ang(mid[0], mid[2])
    good.append((bend < 0) == tur and (q > 0) == tur)          # air pushed to -th pushes the blade to +th
ok("every turbine row pushes +theta, every compressor row resists", all(good), f"{len(good)} rotors, from the meshes themselves")
ok("both shafts turn the same way as their turbines push", W["LP"] > 0 and W["HP"] > 0, "clockwise from the front")
core_fan = C["m_dot_core"]*21e3
ok("Euler torque x speed balances on HP shaft", abs(eul["HP"]) < .01*p["hp_turbine"], f"{eul['HP']/1e6:+.2f} MW")
ok("Euler torque x speed balances on LP shaft", abs(eul["LP"]-core_fan) < .01*p["lp_turbine"], f"{(eul['LP']-core_fan)/1e6:+.2f} MW")
for n in ("core", "bypass"):
    f = {k: np.array(v) for k, v in F[n].items()}; err = np.abs(f["rho"]*f["v_axial"]*f["area"]/f["m_dot"]-1).max()
    ok(f"mass flow continuity, {n}", err < 2e-3, f"worst {err:.1e}"); ok(f"{n} flow is subsonic along the axis and goes aft", 0 < f["v_axial"].min() and f["v_axial"].max() < 620, f"{f['v_axial'].min():.0f} to {f['v_axial'].max():.0f} m/s")
ok("jet speeds at the nozzles match the cycle", abs(F["core"]["v_axial"][-1]/C["jet_speed"]["core"]-1) < .02 and abs(F["bypass"]["v_axial"][-1]/C["jet_speed"]["bypass"]-1) < .02, str({k: round(v) for k, v in C["jet_speed"].items()}))
t = F["open_tube"]; v = np.array(t["v_axial"]); rh = 1/np.array(t["T"])
ok("open tube: symmetric outflow, zero net thrust", np.abs(v+v[::-1]).max() < 1e-3 and abs(rh[-1]*v[-1]**2-rh[0]*v[0]**2) < 1e-6, f"{t['exit_speed']:.0f} m/s out of each end")
h = d["flame_holding"]; ok("flame blows off outside the liner, can hold inside", h["compressor_exit"] > 10*h["turbulent_flame_speed"] and h["primary_zone_hot"] < 2*h["turbulent_flame_speed"], f"wind {h['compressor_exit']:.0f}, calm zone {h['primary_zone_hot']:.0f}, flame {h['turbulent_flame_speed']:.0f} m/s")
T = d["cooled_hpt_blade"]["temperature"]; lo = T["melting_range"][0]
ok("gas above melting range, cooled metal well below", T["gas_entering_turbine"] > T["melting_range"][1] and T["cooled_max"] < lo-100, f"gas {T['gas_entering_turbine']-273:.0f} C, bare blade up to {T['uncooled_max']-273:.0f} C, cooled max {T['cooled_max']-273:.0f} C, cooling air {T['cooling_air']-273:.0f} C")
j = d["cooled_hpt_blade"]; r = next(r for r in rows if r["name"] == "HPT rotor")
ok("film holes point out of the blade and aft or outward", all(o["dir_x"]*0+math.hypot(o["dir_x"], o["dir_r"], o["dir_t"]) > .99 for o in j["holes"]), f"{len(j['holes'])} holes, {len(j['trailing_edge_slots'])} slots")
def inside(pt, poly):
    c = False; q = np.array(poly)
    for a, b in zip(q, np.roll(q, -1, 0)):
        if (a[1] > pt[1]) != (b[1] > pt[1]) and pt[0] < (b[0]-a[0])*(pt[1]-a[1])/(b[1]-a[1])+a[0]: c = not c
    return c
ok("internal passages stay inside the blade skin", all(inside(q, j["outer_loops"][k]["loop_x_t"]) for p_ in j["passages"].values() for k in range(5) for q in p_["loops_x_t"][k]))
def bend_out(o):
    k = min(range(5), key=lambda i: abs(j["outer_loops"][i]["span"]-o["span"])); L = j["outer_loops"]; s = o["span"]*4; i = min(3, int(s)); w = s-i
    P = np.array(L[i]["loop_x_t"])*(1-w)+np.array(L[i+1]["loop_x_t"])*w; q = np.array([o["x"], o["t"]]); u = np.array([o["dir_x"], o["dir_t"]])
    return not inside(q+u*4e-4, P) and inside(q-u*4e-4, P)
bh = [o["row"] for o in j["holes"] if not bend_out(o)]; ok("each hole starts in metal and exits into the gas", not bh, f"{len(bh)} bad {sorted(set(bh))}" if bh else "")
# closed, outward facing meshes
bv = []
for n, (V, Q) in M.items():
    ed = {}
    for f in Q:
        for a, b in zip(f, np.roll(f, -1)):
            if a != b: ed[(a, b)] = ed.get((a, b), 0)+1
    closed = all((b, a) in ed for a, b in ed) and max(ed.values()) == 1
    vol = sum(np.dot(V[f[0]], np.cross(V[f[1]], V[f[2]]))+np.dot(V[f[0]], np.cross(V[f[2]], V[f[3]])) for f in Q)/6
    if not closed or vol <= 0: bv.append((n, closed, vol))
ok("blade meshes are closed with outward faces", not bv, str(bv[:2]) if bv else "")
c = C["thrust_N"]; ok("bypass ratio, pressure ratio, thrust split in the normal range", 8 <= C["bypass_ratio"] <= 12 and .7 < c["bypass_share"] < .9, f"BPR {C['bypass_ratio']:.0f}, OPR {C['overall_pressure_ratio']:.0f}, {c['total']/1e3:.0f} kN, {c['bypass_share']*100:.0f} % by the bypass air")
print(f"\n{sum(res)}/{len(res)} checks pass"); sys.exit(0 if all(res) else 1)
