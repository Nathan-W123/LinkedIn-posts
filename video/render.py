"""Render frames: python render.py --frames 0-1892 --res 720 1280 --samples 8 --out DIR   (or --times 0.5,3.2)
Skips frames that already exist, so it can be stopped and started. One Blender process, scene built once."""
import argparse, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import shots
ap = argparse.ArgumentParser(); ap.add_argument('--frames'); ap.add_argument('--times'); ap.add_argument('--res', nargs=2, type=int, default=(1080, 1920))
ap.add_argument('--samples', type=int, default=8); ap.add_argument('--out', required=True); ap.add_argument('--force', action='store_true'); ap.add_argument('--step', type=int, default=1); ap.add_argument('--part', default='0/1', help='i/n: every n-th frame')
a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
if a.times: F = [round(float(t)*shots.FPS) for t in a.times.split(',')]
else: x, y = (a.frames.split('-')+[a.frames])[:2]; F = list(range(int(x), int(y)+1, a.step))
i, n = map(int, a.part.split('/')); F = F[i::n]
path = lambda f: os.path.join(a.out, f'f{f:04d}.png')
F = [f for f in F if a.force or not os.path.exists(path(f))]
if not F: sys.exit('nothing to do')
import scene, bpy
t0 = time.time(); S = scene.Scene(); scene.settings(S.sc, *a.res, a.samples); print('built', round(time.time()-t0, 1), flush=True)
for f in F:
    t0 = time.time(); v = f/shots.FPS; k = shots.which(v); p = shots.pose(v, k); d = .25/shots.FPS
    S.apply(p, *((shots.pose(v-d, k), shots.pose(v+d, k)) if p['mblur'] else ()))
    t1 = time.time(); tmp = path(f)[:-4]+'.tmp.png'; S.sc.render.filepath = tmp; bpy.ops.render.render(write_still=True); os.replace(tmp, path(f))
    print(f'frame {f} shot {k+1} setup {t1-t0:.2f} render {time.time()-t1:.2f}', flush=True)
