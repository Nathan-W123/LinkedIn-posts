"""On-screen text, drawn with PIL on top of the finished frame. words = dict(headline=(str, alpha), caption=str, name=(str, alpha))."""
import functools
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

D = '/usr/share/fonts/opentype/inter/'                     # Inter, SIL Open Font License
FONT = dict(head=D+'InterDisplay-ExtraBold.otf', cap=D+'InterDisplay-ExtraBold.otf', name=D+'InterDisplay-Bold.otf')
AMBER = (255, 186, 110)


@functools.lru_cache(256)
def layer(s, kind, W, H, size, color, y, anchor='mm', maxw=.80):
    k = W/1080; f = ImageFont.truetype(FONT[kind], int(size*k)); L = Image.new('RGBA', (W, H)); d = ImageDraw.Draw(L)
    lines = []
    for para in s.split('\n'):
        cur = ''
        for w in para.split():
            q = (cur+' '+w).strip()
            if cur and d.textlength(q, f) > maxw*W: lines.append(cur); cur = w
            else: cur = q
        lines.append(cur)
    lh = size*k*1.12; y0 = y*k-(0 if kind == 'cap' else (len(lines)-1)*lh/2)       # long captions grow downward, clear of the name
    sh = Image.new('L', (W, H)); ds = ImageDraw.Draw(sh)
    for i, l in enumerate(lines): ds.text((W/2, y0+i*lh), l, 255, f, 'mm', stroke_width=int(10*k))
    sh = np.asarray(sh.filter(ImageFilter.GaussianBlur(14*k)), np.float32)*.55
    for i, l in enumerate(lines): d.text((W/2, y0+i*lh), l, color+(255,), f, 'mm', stroke_width=max(int((7 if kind == 'cap' else 4)*k), 1), stroke_fill=(8, 10, 14, 255))
    A = np.asarray(L, np.float32); a = A[..., 3]/255; box = np.where((sh > 1).any(1))[0]
    if len(box) == 0: return None
    lo, hi = box[0], box[-1]+1; a, sh, c = a[lo:hi], sh[lo:hi]/255, A[lo:hi, :, :3]
    return lo, hi, (a+sh*(1-a))[..., None], c*a[..., None]       # premultiplied over a soft dark halo


def overlay(im, w):
    H, W = im.shape[:2]; im = im.copy()
    def put(L, al):
        if L is None or al <= 0: return
        lo, hi, a, c = L; im[lo:hi] = np.clip(im[lo:hi]*(1-a*al)+c*al+.5, 0, 255).astype(np.uint8)
    if w.get('headline') and w['headline'][0]: put(layer(w['headline'][0], 'head', W, H, 92, (255, 255, 255), w.get('headline_y', 420)), w['headline'][1])
    if w.get('name') and w['name'][0]: put(layer(w['name'][0], 'name', W, H, 62, AMBER, 1300), w['name'][1])
    if w.get('caption'): put(layer(w['caption'], 'cap', W, H, 72, (255, 255, 255), 1385), 1.)
    return im
