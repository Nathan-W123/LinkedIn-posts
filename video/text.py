"""On-screen text, drawn with PIL on top of the finished frame. words = dict(headline=(str, alpha), caption=str, name=(str, alpha))."""
import functools
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

D = '/usr/share/fonts/opentype/inter/'                     # Inter, SIL Open Font License
FONT = dict(head=D+'InterDisplay-ExtraBold.otf', cap=D+'InterDisplay-ExtraBold.otf', name=D+'InterDisplay-Bold.otf')
AMBER = (255, 186, 110)


@functools.lru_cache(256)
def layer(s, kind, W, H, size, color, y, anchor='mm', maxw=.72, amber=()):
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
    sw = max(int((7 if kind == 'cap' else 9 if kind == 'name' else 4)*k), 1); hot = [w.strip('.,?!') for w in amber]
    for i, l in enumerate(lines):
        d.text((W/2, y0+i*lh), l, color+(255,), f, 'mm', stroke_width=sw, stroke_fill=(8, 10, 14, 255)); x = W/2-d.textlength(l, f)/2; done = ''
        for w in l.split(' '):
            if w.strip('.,?!') in hot: q = w.rstrip('.,?!'); d.text((x+d.textlength(done, f), y0+i*lh), q, AMBER+(255,), f, 'lm')      # the part's name, spoken now
            done += w+' '
    A = np.asarray(L, np.float32); a = A[..., 3]/255; box = np.where((sh > 1).any(1))[0]
    if len(box) == 0: return None
    lo, hi = box[0], box[-1]+1; a, sh, c = a[lo:hi], sh[lo:hi]/255, A[lo:hi, :, :3]
    return lo, hi, (a+sh*(1-a))[..., None], c*a[..., None]       # premultiplied over a soft dark halo


def typeset(s, size, k):
    """One line of math as a mask: words upright, (1/2) as a stacked fraction, ^2 raised."""
    import re
    F = lambda q: ImageFont.truetype(FONT['name'], int(q*k)); f, sm = F(size), F(size*.70); x = 0; g = size*k*.26; items = []
    for tok in re.split(r'\s+', s):
        if tok == '(1/2)': wd = max(sm.getlength('1'), sm.getlength('2')); items.append(('frac', x+g*.3, wd)); x += wd+g*1.6; continue
        base, sup = (tok[:-2], '2') if tok.endswith('^2') else (tok, ''); items.append(('t', x, base)); x += f.getlength(base)
        if sup: items.append(('sup', x+2*k, sup)); x += sm.getlength(sup)+2*k
        x += g
    W, H = int(x-g+40*k), int(size*k*2.0); m = Image.new('L', (W, H)); d = ImageDraw.Draw(m); y = H/2; o = 20*k
    for kind, x, v in items:
        if kind == 't': d.text((o+x, y), v, 255, f, 'lm')
        elif kind == 'sup': d.text((o+x, y-size*k*.30), v, 255, sm, 'lm')
        else:
            d.text((o+x+v/2, y-size*k*.42), '1', 255, sm, 'mm'); d.text((o+x+v/2, y+size*k*.46), '2', 255, sm, 'mm'); d.rectangle((o+x-2*k, y-1.8*k, o+x+v+2*k, y+1.8*k), 255)
    return m


@functools.lru_cache(64)
def eq_layer(s, W, H, y, size=63):
    k = W/1080; m = typeset(s, size, k); big = Image.new('L', (W, m.height+int(40*k))); big.paste(m, ((W-m.width)//2, int(20*k))); a = np.asarray(big, np.float32)/255
    e = np.asarray(big.filter(ImageFilter.MaxFilter(max(int(7*k)//2*2+1, 3))), np.float32)/255; sh = np.asarray(big.filter(ImageFilter.MaxFilter(max(int(13*k)//2*2+1, 3))).filter(ImageFilter.GaussianBlur(12*k)), np.float32)/255*.6
    al = np.maximum(a, e); c = np.array(AMBER, float)*a[..., None]+np.array([8, 10, 14.])*(al-a)[..., None]; lo = int(y*k-big.height/2); return lo, lo+big.height, (al+sh*(1-al))[..., None], c


def overlay(im, w):
    H, W = im.shape[:2]; im = im.copy()
    def put(L, al):
        if L is None or al <= 0: return
        lo, hi, a, c = L; im[lo:hi] = np.clip(im[lo:hi]*(1-a*al)+c*al+.5, 0, 255).astype(np.uint8)
    if w.get('headline') and w['headline'][0]: put(layer(w['headline'][0], 'head', W, H, 92, (255, 255, 255), w.get('headline_y', 420)), w['headline'][1])
    if w.get('name') and w['name'][0]: put(layer(w['name'][0], 'name', W, H, 76, AMBER, 1292), w['name'][1])
    for s, al, y in w.get('equations', ()): put(eq_layer(s, W, H, y), al)
    if w.get('caption'): put(layer(w['caption'], 'cap', W, H, 72, (255, 255, 255), 1385, amber=w.get('amber', ())), 1.)
    return im
