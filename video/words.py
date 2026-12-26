#!/usr/bin/env python3
"""Lay headline, captions and part names over the clean picture, and add the sound. Once per cut, no 3D rendering.
  python3 video/words.py CLEAN.mp4 audio/beats.json     OUT.mp4 --audio mix.mp3
  python3 video/words.py CLEAN.mp4 jam/beats.json        OUT.mp4 --audio jam/mix.mp3
--size 360x640 --rate 330k makes a small preview; --crop makes the 4:5 version (1080x1350). A part name is orange inside the
caption when it is spoken; "combustor" and "film cooling" get their own line above, unless this cut says them."""
import argparse, json, os, re, subprocess as sp, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shots, text
from scene import Timeline

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('clean'); ap.add_argument('beats'); ap.add_argument('out'); ap.add_argument('--audio'); ap.add_argument('--size'); ap.add_argument('--rate', default='14M')
ap.add_argument('--crop', action='store_true'); ap.add_argument('--abr', default='256k'); ap.add_argument('--stills', help='seconds, comma separated: write PNGs into the folder OUT instead')
a = ap.parse_args(); D = json.load(open(a.beats)); B = {b['n']: b for b in D['beats']}
W, H, N = (int(x) for x in sp.run(['ffprobe', '-v', 'error', '-count_packets', '-select_streams', 'v', '-show_entries', 'stream=width,height,nb_read_packets', '-of', 'csv=p=0', a.clean], check=True, capture_output=True, text=True).stdout.strip().strip(',').split(','))
if N != D['frames'] and not a.stills: sys.exit(f'{N} frames in the picture, {D["frames"]} in {a.beats}')
said = ' '.join(c['text'].lower() for c in D['captions'])
hot = [(4, 'compressor'), (7, 'turbine'), (17, 'turbine'), (17, 'fan')]+[(n, w) for n, w in ((10, 'combustor'),) if w in said]
amber = [(B[n]['start'], B[n]['end']+.2, w) for n, w in hot]
names = [q for q in shots.NAMES if q[2] not in said]
T = Timeline([(0, None)], captions=[(c['start'], c['end'], c['text']) for c in D['captions']], names=names, headlines=[(0., 3., D['headline'])], amber=amber)


def words(t): return dict(headline=T._pick(T.head, t, 1), name=T._pick(T.nam, t, 1), caption=T._pick(T.cap, t, 0), amber=tuple(w for x, y, w in T.amb if x <= t < y))


if a.stills:
    from PIL import Image
    os.makedirs(a.out, exist_ok=True)
    for t in map(float, a.stills.split(',')):
        r = sp.run(['ffmpeg', '-v', 'error', '-ss', f'{t:.3f}', '-i', a.clean, '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], check=True, capture_output=True).stdout
        Image.fromarray(text.overlay(np.frombuffer(r, np.uint8).reshape(H, W, 3), words(t))).save(f'{a.out}/t{t:06.2f}.png')
    sys.exit()
vf = (['crop=iw:iw*5/4:0:(ih-iw*5/4)/2'] if a.crop else [])+([f'scale={a.size.replace("x", ":")}:flags=lanczos'] if a.size else [])+['scale=out_color_matrix=bt709:out_range=tv']
src = sp.Popen(['ffmpeg', '-v', 'error', '-i', a.clean, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=sp.PIPE)
r = float(re.sub('[^0-9.]', '', a.rate)); u = a.rate.lstrip('0123456789.')
enc = sp.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', '30', '-i', '-']+(['-i', a.audio, '-map', '0:v', '-map', '1:a', '-c:a', 'aac', '-b:a', a.abr] if a.audio else [])+
               ['-vf', ','.join(vf), '-c:v', 'libx264', '-preset', 'medium', '-b:v', a.rate, '-maxrate', f'{r*1.6:g}{u}', '-bufsize', f'{r*3:g}{u}', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-movflags', '+faststart', a.out], stdin=sp.PIPE)
for f in range(N):
    q = src.stdout.read(W*H*3)
    if len(q) < W*H*3: sys.exit(f'picture ends at frame {f}')
    enc.stdin.write(text.overlay(np.frombuffer(q, np.uint8).reshape(H, W, 3), words(f/30)).tobytes())
enc.stdin.close(); sys.exit(enc.wait() or src.wait())
