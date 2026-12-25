"""Render shot frames: python3.13 video/render.py --shot A [--frames a:b] [--scale 1.0] [--samples N] [--out DIR] [--force]
Resumable: a frame whose file exists is skipped (files are written to a temp name, then renamed). --shot may be 'A,B' or 'all'."""
import argparse, json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy, scene
def lerp(p, u):
    a, b = p; return [x + (y - x) * u for x, y in zip(a, b)] if isinstance(a, list) else a + (b - a) * u
def setup(S, sh, f, fps):
    n = sh["frames"]; u = f / max(n - 1, 1)                      # constant-speed camera moves: no stops at cuts
    scene.load_run(sh.get("run", "results/span_run.csv")); S.camera(lerp(sh["pos"], u), lerp(sh["look"], u), lerp(sh["lens"], u), sh.get("shift_y", 0))
    S.set_sun(*sh.get("sun", scene.SUN_LAMP)); S.pose(sh["t0"] + sh["speed"] * f / fps); S.show_bridge(not sh.get("no_bridge"))
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--shot", default="all"); ap.add_argument("--frames"); ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--config", default="shots.json"); ap.add_argument("--samples", type=int); ap.add_argument("--out", default=f"{HERE}/frames"); ap.add_argument("--force", action="store_true"); ap.add_argument("--step", type=int, default=1)
    a = ap.parse_args(); cfg = json.load(open(f"{HERE}/{a.config}"))
    names = list(cfg["shots"]) if a.shot == "all" else a.shot.split(",")
    S = scene.Scene(cfg["width"], cfg["height"]); r = S.sc.render; r.resolution_percentage = round(100 * a.scale); S.sc.cycles.samples = a.samples or cfg["samples"]
    for nm in names:
        sh = cfg["shots"][nm]; lo, hi = 0, sh["frames"]
        if a.frames:
            p = a.frames.split(":"); lo = int(p[0] or 0); hi = min(hi, int(p[1]) if len(p) > 1 and p[1] else (hi if len(p) > 1 else lo + 1))
        os.makedirs(f"{a.out}/{nm}", exist_ok=True)
        for f in range(lo, hi, a.step):
            out = f"{a.out}/{nm}/{f:05d}.png"
            if os.path.exists(out) and not a.force: continue
            t = time.time(); setup(S, sh, f, cfg["fps"]); t1 = time.time()
            r.filepath = out[:-4] + ".tmp.png"; bpy.ops.render.render(write_still=True); os.replace(r.filepath, out)
            print(f"{nm} {f:05d} pose {t1 - t:.1f}s total {time.time() - t:.1f}s", file=sys.stderr, flush=True)
if __name__ == "__main__": main()
