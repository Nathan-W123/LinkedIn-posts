"""Mission checks on results/baseline.json. Limits are on predictions that nothing was fitted to."""
import json, sys
from pathlib import Path
R = Path(__file__).resolve().parents[1] / "results"
b = json.loads((R / "baseline.json").read_text()); a = json.loads((R / "analysis.json").read_text()); u, d = b["unfitted"], b["documented"]
checks = [
    ("closest approach, km", u["B_free_return_as_radioed"]["perilune_km"], d["perilune_km"], 20),   # ~2 sd of input rounding
    ("closest approach time, s", u["B_free_return_as_radioed"]["perilune_t"], d["perilune_t"], 120),
    ("closest approach without the burn, nmi", u["A_before_free_return"]["perilune_km"] / 1.852, d["perilune_before_nmi"], 10),
    ("entry time after radioed burn, s", u["C_speed_up_as_radioed"]["entry"]["t"], d["pad_ei_t"], 120),
    ("perigee after radioed burn, nmi", u["C_speed_up_as_radioed"]["perigee_nmi"], d["pad_perigee_nmi"], 15),
    ("perigee as flown, nmi", u["D_speed_up_as_flown"]["perigee_nmi"], d["flown_perigee_nmi"], 15),
    ("burn size from the two states, ft/s", u["F_speed_up_dv_from_states_fps"], d["speed_dv_fps"], 1),
    ("entry speed, ft/s", u["E_after_last_correction"]["entry"]["speed_fps"], d["ei_speed_fps"], 10),
    ("linear error growth vs full run, km", a["growth"]["one_hour_before_entry"]["linear_km"], a["growth"]["one_hour_before_entry"]["full_km"], 2),
]
bad = 0
for n, s, w, tol in checks:
    ok = abs(s - w) <= tol; bad += not ok; print(f"{'ok  ' if ok else 'FAIL'} {n}: {s:.2f} vs {w:.2f} (allowed {tol})")
ok = u["D_speed_up_as_flown"]["entry"] is None; bad += not ok; print("ok  " if ok else "FAIL", "burn as flown gives no entry, as documented")
sys.exit(bad > 0)
