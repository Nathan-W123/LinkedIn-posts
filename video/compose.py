"""Text, vignette, encode.
  python compose.py still IN.png T OUT.jpg            one frame with its text
  python compose.py video FRAMES_DIR mix.mp3 OUT.mp4  whole Reel (H.264, 30 fps)
Font: Inter (installed, SIL Open Font License)."""
import json, os, sys, subprocess, functools
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__)); B = json.load(open(os.path.join(HERE, '..', 'audio', 'beats.json')))
F = '/usr/share/fonts/opentype/inter/'; BOLD, HEAVY = F+'Inter-Bold.otf', F+'InterDisplay-ExtraBold.otf'
WHITE, ORANGE, DARK = (255, 255, 255), (255, 186, 110), (8, 9, 12)
CAP_Y, NAME_Y, HEAD_Y = 1385, 1290, 345
NAMES = [(3.02, 4.62, 'mainspring'), (14.48, 16.66, 'pallet fork'), (27.46, 29.48, 'balance wheel'), (38.65, 40.65, 'jewels'), (54.75, 57.42, '5 ticks = 1 second')]
HEAD_END = 3.0
@functools.lru_cache(None)
def font(p, px): return ImageFont.truetype(p, px)

def headline():
    h = B['headline']; w = h.split(); best = None                       # balance the two lines, prefer to break after a full stop
    for i in range(1, len(w)):
        a, b = ' '.join(w[:i]), ' '.join(w[i:]); c = abs(len(a)-len(b))-(6 if a[-1] in '.?!' else 0)
        if best is None or c < best[0]: best = (c, a, b)
    return best[1:]
def text(d, k, y, t, size, col, path, alpha=1., stroke=.085, maxw=880):
    f = font(path, round(size*k))
    while d.textlength(t, font=f) > maxw*k: size -= 2; f = font(path, round(size*k))
    c = lambda q, a=alpha: (*q, int(255*a)); d.text((540*k, y*k), t, font=f, fill=c(col), anchor='mm', stroke_width=max(1, round(size*stroke*k)), stroke_fill=c(DARK, alpha*.92))
def fade(v, a, b, x=.12, y=.12): return min(1, max(0, (v-a)/x+(1 if a <= 0 else 0)))*min(1, max(0, (b-v)/y))
def overlay(v, W, H):
    S = 2 if W < 800 else 1; k = W*S/1080; L = Image.new('RGBA', (W*S, H*S), (0, 0, 0, 0)); d = ImageDraw.Draw(L)
    if v < HEAD_END:
        a = fade(v, 0, HEAD_END, .1, .25)
        for i, t in enumerate(headline()): text(d, k, HEAD_Y+i*104, t, 88, WHITE, HEAVY, a, .06, 960)
    for a, b, t in NAMES:
        if a <= v < b: text(d, k, NAME_Y, t, 66, ORANGE, BOLD, fade(v, a, b), .07)
    for c in B['captions']:
        if c['start'] <= v < c['end']: text(d, k, CAP_Y, c['text'], 72, WHITE, BOLD)
    L = L.resize((W, H), Image.LANCZOS) if S > 1 else L
    sh = L.getchannel('A').filter(ImageFilter.GaussianBlur(W*.020)); sh = sh.point(lambda q: min(255, int(q*1.25)))       # soft shadow, for text over the bright dial
    B_ = Image.new('RGBA', (W, H), (*DARK, 0)); B_.putalpha(sh.point(lambda q: int(q*.62))); return Image.alpha_composite(B_, L)
@functools.lru_cache(None)
def _vig(W, H):
    y, x = np.mgrid[0:H, 0:W]; r = np.hypot((x/W-.5)*1.05, (y/H-.40)*1.25); v = 1-.34*np.clip((r-.36)/.55, 0, 1)**1.6
    return v[..., None].astype('f4')
def finish(img, v):
    W, H = img.size; a = np.asarray(img.convert('RGB'), 'f4')/255*_vig(W, H)
    hi = np.clip(a-.62, 0, 1)*2; hi = Image.fromarray((np.clip(hi, 0, 1)*255).astype('u1')).resize((W//4, H//4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(W*.006))
    a = a+.16*np.asarray(hi.resize((W, H), Image.BICUBIC), 'f4')/255*(1-a)         # slight bloom on highlights
    a += np.random.default_rng(int(v*30)).normal(0, .5/255, a.shape[:2]+(1,))   # dither against banding
    return Image.alpha_composite(Image.fromarray((np.clip(a, 0, 1)*255+.5).astype('u1')).convert('RGBA'), overlay(v, W, H)).convert('RGB')

def video(src, mp3, out, W=1080, H=1920, size=None):
    n, fps = B['frames'], B['fps']
    cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(fps), '-i', '-', '-i', mp3, '-t', str(n/fps), '-c:v', 'libx264', '-preset', 'slow', '-crf', '17',
           '-pix_fmt', 'yuv420p', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-vf', 'scale=out_color_matrix=bt709:out_range=tv', '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart', out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(n):
        im = Image.open(os.path.join(src, f'f{f:04d}.png')).convert('RGB')
        if im.size != (W, H): im = im.resize((W, H), Image.LANCZOS)
        p.stdin.write(np.asarray(finish(im, f/fps)).tobytes())
    p.stdin.close(); assert p.wait() == 0
if __name__ == '__main__':
    if sys.argv[1] == 'still': finish(Image.open(sys.argv[2]), float(sys.argv[3])).save(sys.argv[4], quality=93)
    else: video(*sys.argv[2:5])
