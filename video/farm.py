#!/usr/bin/env python3
"""Render the Reel in restartable chunks (one shot or half a shot each) and join them without re-encoding.
  python3 video/farm.py OUT                       two workers, full quality; run again to resume
  python3 video/farm.py OUT --redo shot8,shot12   after a fix: render only those shots again, then join
Each chunk is OUT/chunks/<shot>_<first>_<end>.mp4 plus .done (end frame not included). The code is copied to OUT/code first,
so the repo may be edited while it runs. OUT/farm.log says what is done and when it should finish. Result: OUT/video.mp4 (silent, and clean:
equations only, no headline, captions or part names; video/words.py adds those)."""
import argparse, json, os, queue, shutil, subprocess, sys, threading, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('out'); ap.add_argument('--workers', type=int, default=2); ap.add_argument('--scale', default='1'); ap.add_argument('--sub', default='8')
ap.add_argument('--redo', default='', help='shot names to render again'); ap.add_argument('--only', default='', help='render just these shots, do not join'); ap.add_argument('--max', type=int, default=80, help='longest chunk, frames')
a = ap.parse_args(); out = os.path.abspath(a.out); cd = out+'/chunks'; code = out+'/code'; os.makedirs(cd, exist_ok=True)
skip = shutil.ignore_patterns('__pycache__', '*.wav', '*.mp3', '*.mp4')
for d in ('video', 'src', 'audio'): shutil.copytree(f'{ROOT}/{d}', f'{code}/{d}', dirs_exist_ok=True, ignore=skip)
env = {**os.environ, 'LP_NUM_THREADS': '1', 'PYTHONDONTWRITEBYTECODE': '1'}
L = json.loads(subprocess.run([sys.executable, '-c', 'import json, shots; print(json.dumps([[f.__name__, round(t*30)] for t, f in shots.SHOTS]+[["end", shots.FRAMES]]))'], cwd=code+'/video', env=env, check=True, stdout=subprocess.PIPE, text=True).stdout)
chunks = []
for (n, f0), (_, f1) in zip(L, L[1:]):
    k = -(-(f1-f0)//a.max); e = [f0+(f1-f0)*i//k for i in range(k+1)]; chunks += [(n, *q) for q in zip(e, e[1:])]
path = lambda c: f'{cd}/{c[0]}_{c[1]:04d}_{c[2]:04d}.mp4'
sig = f'{a.scale} {a.sub}'; redo, only = [set(filter(None, x.split(','))) for x in (a.redo, a.only)]
bad = (redo | only)-{n for n, _ in L}
if bad: sys.exit(f'no such shot: {bad}')


def done(c):
    p = path(c); return os.path.exists(p) and os.path.exists(p+'.done') and open(p+'.done').read().strip() == sig


for c in chunks:
    if c[0] in redo and os.path.exists(path(c)+'.done'): os.remove(path(c)+'.done')
todo = [c for c in chunks if not done(c) and (not only or c[0] in only)]
q = queue.Queue(); lock = threading.Lock(); left = [sum(c[2]-c[1] for c in todo)]; t0 = time.time(); total = left[0]; failed = []
for c in todo: q.put(c)


def log(s):
    with lock:
        with open(out+'/farm.log', 'a') as f: f.write(time.strftime('%H:%M:%S ')+s+'\n')


def work():
    while True:
        try: c = q.get_nowait()
        except queue.Empty: return
        p = path(c); t = time.time()
        with open(p+'.log', 'w') as f:
            r = subprocess.run([sys.executable, code+'/video/render.py', '--frames', f'{c[1]}:{c[2]}', '--scale', a.scale, '--sub', a.sub, '--clean', '--out', p], env=env, stdout=f, stderr=f)
        if r.returncode: failed.append(c); log(f'FAILED {os.path.basename(p)}, see {p}.log'); continue
        with open(p+'.done', 'w') as f: f.write(sig)
        left[0] -= c[2]-c[1]; eta = (time.time()-t0)/(total-left[0])*left[0]
        log(f'{os.path.basename(p)} {(time.time()-t)/(c[2]-c[1]):.1f} s/frame, {left[0]} frames left, about {time.strftime("%H:%M", time.localtime(time.time()+eta))}')


log(f'start: {len(todo)} of {len(chunks)} chunks, {total} frames, {a.workers} workers')
W = [threading.Thread(target=work) for _ in range(a.workers)]
for w in W: w.start()
for w in W: w.join()
if failed: sys.exit(f'{len(failed)} chunks failed; run again to retry them')
if only: sys.exit()
with open(out+'/list.txt', 'w') as f: f.writelines(f"file '{path(c)}'\n" for c in chunks)
subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', out+'/list.txt', '-c', 'copy', '-movflags', '+faststart', out+'/video.mp4'], check=True)
n = int(subprocess.run(['ffprobe', '-v', 'error', '-count_packets', '-select_streams', 'v', '-show_entries', 'stream=nb_read_packets', '-of', 'csv=p=0', out+'/video.mp4'], check=True, stdout=subprocess.PIPE, text=True).stdout.strip().strip(','))
if n != L[-1][1]: sys.exit(f'joined file has {n} frames, expected {L[-1][1]}')
log(f'joined: {out}/video.mp4, {n} frames')
