#!/usr/bin/env python3
"""Render stills or frames.
  python3 video/render.py --look hero --out DIR                         look-development stills
  python3 video/render.py --stills 0.5,3.2 --out DIR                    stills from shots.py (seconds)
  python3 video/render.py --frames 0:300 --scale .5 --sub 4 --out a.mp4  H.264 chunk (frame b not included)
Run two processes on two halves with LP_NUM_THREADS=1 for the best throughput on 2 cores."""
import argparse, os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--look'); ap.add_argument('--stills'); ap.add_argument('--frames'); ap.add_argument('--shots', default='shots')
ap.add_argument('--scale', type=float, default=1.); ap.add_argument('--sub', type=int, default=8); ap.add_argument('--out', default='.')
ap.add_argument('--fps', type=int, default=30); ap.add_argument('--crf', type=int, default=16); ap.add_argument('--set', action='append', default=[], help='override a scene global, e.g. --set exposure=1.2')
ap.add_argument('--threads', type=int); ap.add_argument('--clean', action='store_true', help='no headline, captions or part names (equations stay); video/words.py lays the words on afterwards')
a = ap.parse_args()
if a.threads: os.environ['LP_NUM_THREADS'] = str(a.threads)
import importlib
from PIL import Image
from gl import Renderer
import text
W, H = int(1080*a.scale)//2*2, int(1920*a.scale)//2*2
R = Renderer(W, H)
ov = {k: eval(v, {}) for k, v in (x.split('=', 1) for x in a.set)}


def draw(shot, t):
    scene, local, words = shot
    if ov: scene.g.update(ov)
    im = R.frame(scene, local, a.sub, a.fps)
    if words and a.clean: words = {'equations': words.get('equations', ())}
    return text.overlay(im, words) if words else im


if a.look:
    import look; os.makedirs(a.out, exist_ok=True)
    for n in (look.STILLS if a.look == 'all' else a.look.split(',')):
        f, t = look.STILLS[n][:2]; words = look.STILLS[n][2] if len(look.STILLS[n]) > 2 else None; sc = f(); draw((sc, t, None), t)
        q = time.time(); im = draw((sc, t, words), t); q = time.time()-q
        Image.fromarray(im).save(f'{a.out}/{n}.png'); print(n, f'{q:.2f} s/frame', sum(p["n"]*len(p["mesh"][1])//3 for p in sc.model)//1000, 'k tris', flush=True)
else:
    S = importlib.import_module(a.shots)        # needs at(t) -> (Scene, scene time, words) ; see context.md
    if a.stills:
        os.makedirs(a.out, exist_ok=True)
        for t in map(float, a.stills.split(',')): Image.fromarray(draw(S.at(t), t)).save(f'{a.out}/t{t:06.2f}.png')
    else:
        f0, f1 = map(int, a.frames.split(':')); tmp = a.out[:-4]+'.part.mp4'
        ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(a.fps), '-i', '-', '-c:v', 'libx264', '-preset', 'medium',
                               '-crf', str(a.crf), '-pix_fmt', 'yuv420p', '-vf', 'scale=out_color_matrix=bt709:out_range=tv', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', tmp], stdin=subprocess.PIPE)
        q = time.time()
        for f in range(f0, f1):
            ff.stdin.write(draw(S.at(f/a.fps), f/a.fps).tobytes())
            if (f-f0) % 30 == 29: print(f, f'{(time.time()-q)/(f-f0+1):.2f} s/frame', flush=True)
        ff.stdin.close()
        if ff.wait(): sys.exit('ffmpeg failed')
        os.replace(tmp, a.out)
