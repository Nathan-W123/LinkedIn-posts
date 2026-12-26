"""python3 video/render.py --out DIR [--frames A:B[:STEP]] [--stills] [--list 0,75,..] [--scale 1.0] [--passes 8]
Writes DIR/f0000.jpg (picture without text, already mirrored). Resumable: existing frames are skipped (use --force to redo).
Needs: pip install playwright pillow scikit-image fast_simplification; `npm i three` (found through $THREE_DIR or installed into the build folder)."""
import argparse, http.server, json, os, subprocess, sys, threading, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import shots
from PIL import Image

BUILD = os.environ.get("SEWING_BUILD", os.path.join(HERE, "..", "build"))
LAST = {}
REUSE = int(os.environ.get("SHADOW_REUSE", 2))      # shadow map and depth are redrawn every 2nd pass (4 light positions per frame); 1 = every pass


def three_dir():
    d = os.environ.get("THREE_DIR") or os.path.join(BUILD, "npm", "node_modules", "three", "build")
    if not os.path.exists(os.path.join(d, "three.module.js")):
        os.makedirs(os.path.join(BUILD, "npm"), exist_ok=True)
        subprocess.check_call(["npm", "i", "--prefix", os.path.join(BUILD, "npm"), "three@0.188.0"])
    return d


def ensure():
    """solids and three.js in the build folder; returns the parts folder"""
    parts = os.path.join(BUILD, "parts"); three_dir()
    if not os.path.exists(os.path.join(parts, "parts.json")):
        subprocess.check_call([sys.executable, os.path.join(HERE, "scene.py"), parts])
    return parts


class Srv(http.server.SimpleHTTPRequestHandler):
    roots = {}
    def translate_path(s, p):
        p = p.split("?")[0]
        for k, v in s.roots.items():
            if p.startswith(k): return os.path.join(v, p[len(k):])
        return "/nonexistent"
    def do_POST(s):
        n = int(s.headers["Content-Length"]); LAST["px"] = s.rfile.read(n)
        s.send_response(204); s.end_headers()
    def log_message(s, *a): pass


class Renderer:
    def __init__(self):
        Srv.roots = {"/video/": HERE, "/three/": three_dir(), "/parts/": ensure()}
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Srv); port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        from playwright.sync_api import sync_playwright
        self.pw = sync_playwright().start()
        self.b = self.pw.chromium.launch(args=["--use-angle=swiftshader", "--use-gl=angle", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--js-flags=--max-old-space-size=3000"])
        self.pg = self.b.new_page(); self.err = []
        self.pg.on("console", lambda c: (self.err.append(c.text), print("JS:", c.text[:1500], flush=True)) if c.type == "error" and len(self.err) < 3 else None)
        self.pg.on("pageerror", lambda e: print("JS!", e, flush=True))
        self.pg.goto(f"http://127.0.0.1:{port}/video/page.html"); self.pg.wait_for_function("window.ready", timeout=120000)

    def frame(self, f, scale=1.0, passes=8, sm=1536):
        w, h = int(round(1080 * scale / 4)) * 4, int(round(1920 * scale / 4)) * 4
        j = shots.job(f, passes); j.update(w=w, h=h, sm=sm, url="/px", reuse=REUSE)
        self.pg.evaluate("j=>renderFrame(j)", j)
        return Image.frombytes("RGBA", (w, h), LAST["px"]).transpose(Image.FLIP_TOP_BOTTOM).convert("RGB")

    def close(self):
        self.b.close(); self.pw.stop(); self.srv.shutdown()


def still_frames():
    """start / key moment / end of every shot"""
    out = []
    for i in range(18):
        a, b = shots.CUTS[i], shots.CUTS[i + 1]
        out += [a + 6, int(a + (b - a) * KEY[i]), b - 4]
    return out


KEY = [.36, .55, .64, .55, .60, .66, .72, .52, .45, .55, .6, .42, .5, .35, .66, .45, .55, .5]

if __name__ == "__main__":
    A = argparse.ArgumentParser(); A.add_argument("--out", required=True); A.add_argument("--frames", default=f"0:{shots.FRAMES}"); A.add_argument("--list"); A.add_argument("--shots")
    A.add_argument("--stills", action="store_true"); A.add_argument("--scale", type=float, default=1.0); A.add_argument("--passes", type=int, default=8); A.add_argument("--force", action="store_true"); A.add_argument("--sm", type=int, default=1536); A.add_argument("--workers", type=int, default=2, help="processes; one uses about one CPU core"); A.add_argument("--part", help=argparse.SUPPRESS)
    a = A.parse_args(); os.makedirs(a.out, exist_ok=True)
    fr = still_frames() if a.stills else [int(x) for x in a.list.split(",")] if a.list else list(range(*[int(x) for x in a.frames.split(":")]))
    if a.shots:
        k = {int(x) for x in a.shots.split(",")}; fr = [f for f in fr if shots.shot_of(f)[0] in k]
    ALL = list(fr)
    fr = [f for f in fr if a.force or not os.path.exists(os.path.join(a.out, f"f{f:04d}.jpg"))]
    if a.part is None and a.workers > 1 and len(fr) > 3:
        ensure()
        P = [subprocess.Popen([sys.executable, os.path.abspath(__file__)] + sys.argv[1:] + ["--part", f"{i}/{a.workers}"]) for i in range(a.workers)]
        sys.exit(max(p.wait() for p in P))
    if a.part: i, n = map(int, a.part.split("/")); mine = set(ALL[i::n]); fr = [f for f in fr if f in mine]
    R = Renderer(); T = time.time()
    for i, f in enumerate(fr):
        t = time.time(); im = R.frame(f, a.scale, a.passes, a.sm); p = os.path.join(a.out, f"f{f:04d}.jpg")
        im.save(p + ".tmp", "JPEG", quality=96, subsampling=0); os.replace(p + ".tmp", p)
        if i % 20 == 0 or a.stills or a.list: print(f"frame {f} shot {shots.shot_of(f)[0]} {time.time() - t:.2f}s  avg {(time.time() - T) / (i + 1):.2f}s  left {(time.time() - T) / (i + 1) * (len(fr) - i - 1) / 60:.0f} min", flush=True)
    R.close()
