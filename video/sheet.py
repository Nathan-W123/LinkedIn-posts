"""python sheet.py RAW_DIR   : composite the two stills of every shot into stills/, and contact sheets of 8.
python sheet.py --times      : print the times, for render.py --times"""
import os, sys, glob
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
T = [(.5, 1.7), (2.9, 4.1), (6.5, 7.3), (8.6, 9.5), (10.8, 12.9), (15.3, 16.5), (17.0, 18.6), (19.3, 21.3), (22.3, 24.6), (26.6, 28.9), (30.5, 32.95), (33.8, 36.4),
     (38.7, 40.5), (41.2, 43.4), (43.8, 45.9), (47.2, 49.2), (50.5, 51.6), (52.9, 55.1), (55.6, 57.9), (59.6, 61.4), (62.4, 64.1)]
if __name__ == '__main__':
    if sys.argv[1] in ('--a', '--b'): print(','.join(str(q[sys.argv[1] == '--b']) for q in T)); sys.exit()
    if sys.argv[1] == '--times': print(','.join(str(t) for q in T for t in q)); sys.exit()
    import compose
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, 'stills'); os.makedirs(out, exist_ok=True); L = []
    for i, q in enumerate(T):
        for c, t in zip('ab', q):
            f = round(t*30); src = os.path.join(sys.argv[1], f'f{f:04d}.png'); dst = os.path.join(out, f's{i+1:02d}_{c}.jpg')
            if os.path.exists(src): compose.finish(compose.enlarge(Image.open(src).convert('RGB'), (1080, 1920)), f/30).resize((540, 960), Image.LANCZOS).save(dst, quality=93)
            if os.path.exists(dst): L.append(dst)
    for k in range(0, len(L), 8):
        S = Image.new('RGB', (4*366, 2*646), (60, 60, 60))
        for j, p in enumerate(L[k:k+8]): S.paste(Image.open(p).resize((360, 640), Image.LANCZOS), (3+j % 4*366, 3+j//4*646))
        S.save(os.path.join(out, f'sheet{k//8+1}.jpg'), quality=92)
