"""Makes the files of the page from the renders: python pack.py <folder of renders> <frontend/img> [food ...]   (numpy, ffmpeg, cwebp)

One WebP per food holds all its pictures one below the other, foods.js says where they are. See README.md for the format."""
import fcntl, hashlib, importlib.util, json, math, os, re, subprocess as sp, sys
import numpy as np
sys.dont_write_bytecode = True; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
W, H = 1200, 640; FINE = 1600; WIDE = 1600; KEY = np.array([1.05, 1., .93]); EXPOSURE = 1.5; DRIFT = 5; GROUND = 7 / 255   # KEY: the colour of the window, for what shines
lin = lambda c: np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))


def exr(path, w=W):
    """A render, made `w` wide."""
    b, h = map(int, sp.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', path], stdout=sp.PIPE, check=True).stdout.decode().strip().split(',')[:2])
    a = np.frombuffer(sp.run(['ffmpeg', '-v', 'error', '-i', path, '-f', 'rawvideo', '-pix_fmt', 'gbrapf32le', '-'], stdout=sp.PIPE, check=True).stdout, '<f4').reshape(4, h, b); a = np.nan_to_num(np.stack([a[2], a[0], a[1], a[3]], -1))
    if b < w: k = -(-w // b); a = a.repeat(k, 0).repeat(k, 1)
    return a if a.shape[1] == w else small(a, w, round(w * H / W))


def tone(c, exposure=EXPOSURE):
    """The film: bright parts bend over softly, dark ones stay dark. food.js has the same line."""
    x = np.maximum(c, 0) * exposure; y = np.clip(x * (2.51 * x + .03) / (x * (2.43 * x + .59) + .14), 0, 1); return np.where(y < .0031308, 12.92 * y, 1.055 * y ** (1 / 2.4) - .055)


def webp(a, path, q, *more):
    a = (np.clip(a, 0, 1) * 255 + .5).astype('u1'); h, w, c = a.shape
    png = sp.run(['ffmpeg', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgba' if c == 4 else 'rgb24', '-s', f'{w}x{h}', '-i', '-', '-f', 'image2pipe', '-c:v', 'png', '-'], input=a.tobytes(), stdout=sp.PIPE, check=True).stdout
    sp.run(['cwebp', '-quiet', '-q', str(q), '-m', '6', '-sharp_yuv', *more, '-o', path, '--', '-'], input=png, check=True); return hashlib.sha256(open(path, 'rb').read()).hexdigest()[:10]


def blur(a, r):
    for ax in (0, 1):
        for _ in range(2): c = np.cumsum(np.pad(a, [(r + 1, r) if k == ax else (0, 0) for k in (0, 1)], mode='edge'), ax, dtype='f8'); n = c.shape[ax]; a = (np.take(c, range(2 * r + 1, n), ax) - np.take(c, range(0, n - 2 * r - 1), ax)) / (2 * r + 1)
    return a


def small(a, w, h=None):
    """Made smaller by averages (area)."""
    def one(a, n):
        m = a.shape[0]; c = np.concatenate([np.zeros((1, *a.shape[1:])), np.cumsum(a, 0, dtype='f8')]); e = np.linspace(0, m, n + 1); i = np.minimum(e.astype(int), m - 1); v = c[i] + (c[i + 1] - c[i]) * (e - i).reshape(-1, *[1] * (a.ndim - 1)); return np.diff(v, axis=0) * n / m
    return one(one(a, h or round(a.shape[0] * w / a.shape[1])).swapaxes(0, 1), w).swapaxes(0, 1)


def describe(name): s = importlib.util.spec_from_file_location(name, f'{HERE}/foods/{name}.py'); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
hexes = lambda ramp: np.array([[int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)] for _, c in ramp])
def colour(ramp, t): c = lin(hexes(ramp)); x = [a for a, _ in ramp]; return np.stack([np.interp(t, x, c[:, k]) for k in range(3)], -1)


STEEL = lambda x: math.tan(math.radians(3)) * (x + .4)   # needle_z() of studio.py
BROWN = (.60, .40, .26)   # what the browning of the crust leaves of the light, food.js has the same
damp = lambda t: (1 + .9 * smooth(98, 128, t)) * (1 - .50 * np.clip((t - 140) / 22, 0, 1) - .20 * np.clip((t - 162) / 25, 0, 1))   # the juice comes to the surface, and well done meat is drier, but never dry


def box(m, pad=6):
    if not m.any(): return [0, 0, 8, 8]   # two pictures that are the same
    y, x = np.where(m); return [max(0, int(x.min()) - pad), max(0, int(y.min()) - pad), min(W, int(x.max()) + pad + 1), min(H, int(y.max()) + pad + 1)]


def lay(a, sheet, X, Z, out=1.):
    """A map of the cut as the camera sees it. X, Z: which place every pixel looks at."""
    L, R, LO, HI = sheet; h, w = a.shape; x = (X - L) / (R - L) * w - .5; y = (HI - Z) / (HI - LO) * h - .5; ok = (x > 0) & (y > 0) & (x < w - 1) & (y < h - 1); x = np.clip(x, 0, w - 1.001); y = np.clip(y, 0, h - 1.001); i, j = x.astype(int), y.astype(int); f, g = x - i, y - j; v = (a[j, i] * (1 - f) + a[j, i + 1] * f) * (1 - g) + (a[j + 1, i] * (1 - f) + a[j + 1, i + 1] * f) * g; return np.where(ok, v, out)


def larger(a, h, w):
    """Enlarge a smooth picture, pixel centre on pixel centre."""
    for n in (h, w): x = np.clip((np.arange(n) + .5) * a.shape[0] / n - .5, 0, a.shape[0] - 1.001); i = x.astype(int); f = (x - i)[:, None]; a = (a[i] * (1 - f) + a[i + 1] * f).T
    return a


def food(src, dst, name, view):
    d = describe(name); r = lambda n: exr(f'{src}/{name}/{n}.exr'); z = np.load(f'{src}/{name}/sheet.npz'); X, Z = view['X'], view['Z']
    onto = lambda a, out: lay(a, z['sheet'], X, Z, out)
    sharp = exr(f'{src}/{name}/base-cooked.exr', WIDE)[..., :3]; base = {'cooked': small(sharp, W, H), 'raw': r('base-raw')[..., :3]}; done, closed = r('done')[..., :3], r('set')[..., :3]; fine = lambda n: exr(f'{src}/{name}/{n}.exr', FINE); mask = fine('mask'); share = lambda m, k: np.clip(m[..., k] / np.maximum(m[..., 0], .05), 0, 1); FAT, EXTRA = share(mask, 1), share(mask, 2); FACE = mask[..., 0].clip(0, 1); mask = small(mask, W, H); face = mask[..., 0].clip(0, 1); solid = mask[..., 3].clip(0, 1); fat, extra = share(mask, 1), share(mask, 2)
    depth = np.clip(onto(z['depth'], 0), 0, 1); drift = np.clip(onto(z['drift'], 0) / 2.8 + .5, 0, 1); brown = np.clip(onto(z['brown'], 0), 0, 1)
    light = {s: fine('light-' + s)[..., :3] / .5 for s in base}; gloss = {s: fine('gloss-' + s)[..., :3].mean(-1) for s in base}; on = FACE > .5; warm = np.mean([light[s][on].mean(0) for s in base], 0); warm = warm / warm.mean(); light = {s: v.mean(-1) for s, v in light.items()}
    FX, FZ = (larger(v, *FACE.shape) for v in (X, Z)); threads = {s: lay(z[s + 'Fine'].astype('f4'), z['sheet'], FX, FZ) for s in base}; light = {s: v * threads[s] for s, v in light.items()}; gloss = {s: v * np.clip(threads[s], .5, 1.4) ** 3 for s, v in gloss.items()}
    top = {'light': float(np.percentile(np.stack(list(light.values()))[:, on], 99.9)), 'gloss': float(np.percentile(np.stack(list(gloss.values()))[:, on], 99.95))}; f = box(face > .02); lum = lambda a: a.mean(-1); f = [f[0] // 3 * 3, f[1] // 3 * 3, -(-f[2] // 3) * 3, min(H // 3, -(-f[3] // 3)) * 3]
    # what the needle takes from the light and gives back, as a factor (stored as half of it)
    e = .012; dark = blur((lum(r('shadow')[..., :3]) + e) / (lum(base['cooked']) + e), 1); dark = 1 + (dark - 1) * smooth(.02, .07, np.abs(dark - 1)); below = smooth(0, .12, STEEL(X) - Z) * smooth(1.1, .5, STEEL(X) - Z); dark = dark * (1 - below) + below * dark ** .4 * blur(np.minimum(dark, 1), 6) ** 1.1;   # the light comes from above: the shadow below the steel is the wider one
    sh = box(np.abs(blur(dark, 3) - 1) > .06, 10)
    def differs(a, *b, over=.03): m = np.max([lum(np.abs(tone(a) - tone(q))) for q in b], 0) > over; m[:, :10] = m[:, -10:] = False; return box(blur(m.astype(float), 4) > .12, 8)
    o = differs(base['cooked'], base['raw'], closed); no = 1 - (face > .5)[..., None]; dn = differs(base['cooked'] * no, done * no, over=.012); hidden = blur(face, 5)[..., None] > .97; outer = (solid > .8) & (face < .05); young = lum(tone(base['cooked']))[outer]; bare = lambda a: np.where(hidden, tone(a)[hidden[..., 0]].mean(0), tone(a))   # the page paints the cut itself
    grey = lambda a: np.repeat(a[..., None], 3, -1); crop = lambda a, b: a[b[1]:b[3], b[0]:b[2]]; F = [v * FINE // W for v in f]; panels = [('cooked', tone(sharp), [0, 0, W, H]), ('raw', crop(bare(base['raw']), o), o), ('set', crop(bare(closed), o), o), ('done', crop(bare(done), dn), dn)]
    inside = lambda a, fill, m=FACE: np.where(blur(m, 2) > .02, a, fill)   # nothing outside the cut costs bytes
    for k, s in (('light', 'raw'), ('light', 'cooked'), ('gloss', 'raw'), ('gloss', 'cooked')): v = {'light': light, 'gloss': gloss}[k][s] / top[k]; panels.append((k + s.title(), grey(crop(inside(np.sqrt(np.clip(v, 0, 1)), .7 if k == 'light' else .1), F)), f))
    panels += [('fat', grey(crop(inside(FAT, 0), F)), f), ('face', grey(crop(FACE, F)), f)]
    if extra.max() > .1: panels.append(('extra', grey(crop(inside(extra, 0, face), f)), f))
    body = box(solid > .02); third = lambda a, b, k=3: grey(small(crop(a, b), (b[2] - b[0]) // k)); panels += [('shadow', grey(crop(np.clip(dark / 2, 0, 1), sh)), sh), ('solid', grey(crop(solid, body)), body), ('depth', third(depth, f), f), ('drift', third(drift, f, 2), f)]
    if brown.max() > .1: panels.append(('brown', third(brown, f), f))
    # rows of the sheet, tallest first
    x = y = tall = 0; at = {}; order = [panels[0], *sorted(panels[1:], key=lambda p: -p[1].shape[0])]; places = []
    for n, a, b in order:
        h, w = a.shape[:2]; free = next((q for q in places if q[2] >= w and q[3] >= h), None)
        if free: px, py = free[0], free[1]; places.remove(free); places += [[px + w, py, free[2] - w, h], [px, py + h, free[2], free[3] - h]]
        else: px, py = 0, y; y += h; places += [[w, py, WIDE - w, h]]
        at[n] = [px, py, w, h, *b[:2], round(w / (b[2] - b[0]), 5)]
    sheet = np.zeros((y, WIDE, 3))
    for n, a, b in panels: px, py, w, h = at[n][:4]; sheet[py:py + h, px:px + w] = a
    q = getattr(d, 'QUALITY', 88); mark = webp(sheet, f'{dst}/{name}.webp', q); size = os.path.getsize(f'{dst}/{name}.webp')
    # a finished small picture, for tiles and for browsers without WebGL
    light, gloss = ({s: small(v[..., None], W, H)[..., 0] for s, v in x.items()} for x in (light, gloss)); t = d.STILL + (min(208, d.STILL + 85) - d.STILL) * (1 - depth) ** 2.2 + (drift - .5) * 2.8 * DRIFT; k = smooth(d.TURNS[0], d.TURNS[1], t)[..., None]; c = colour(d.LEAN, t); melt = fat * (1 - .4 * smooth(128, 170, t) * smooth(.95, .86, fat)); c = c + (colour(d.FAT, t) - c) * melt[..., None]
    if 'extra' in at: c = c + (colour(d.EXTRA, t) - c) * extra[..., None]
    mix = lambda a: a['raw'][..., None] * (1 - k) + a['cooked'][..., None] * k; burnt = 1 - (1 - np.array(BROWN)) * (brown * smooth(120, 160, t))[..., None]; dry = damp(t); dry = dry + (1 - dry) * .7 * fat; c = tone(c * burnt * mix(light) * warm + mix(gloss) * d.SHINE * dry[..., None] * KEY); still = tone(base['cooked']) * (1 - face[..., None]) + c * face[..., None]; still = GROUND + still * (1 - GROUND) * np.maximum(window(), solid)[..., None]
    # what the lean of the middle looks like at each degree, measured: the page uses it for its swatches
    spot = (face > .9) & (fat < .15) & (np.abs(Z - STEEL(X)) > .35) & (depth > .6) & (X < 3); light_, gloss_ = ({s: float(np.median(v[spot])) for s, v in x.items()} for x in (light, gloss)); swatch = []
    for t_ in sorted({35, 45, 208} | {a for a, _ in d.LEAN} | {(a[0] + b[0]) / 2 for a, b in zip(d.LEAN, d.LEAN[1:])}):
        k_ = float(smooth(d.TURNS[0], d.TURNS[1], t_)); m_ = lambda v: v['raw'] * (1 - k_) + v['cooked'] * k_; l_ = m_(light_); v = tone(colour(d.LEAN, np.array(float(t_))).ravel() ** (1 + .12 * np.clip(1 - l_, -.3, .8)) * l_ * warm + m_(gloss_) * d.SHINE * float(damp(t_)) * KEY); swatch.append([t_, *(int(round(255 * q)) for q in v)])
    tile = webp(small(still, 640), f'{dst}/{name}-small.webp', 88); X0 = [np.array(s['px']) for s in view['felt']]; deep = [round(float(depth[int(p[1]), int(p[0])]), 3) for p in X0]
    print(name, 'sheet', sheet.shape[:2], size // 1024, 'KB, small', os.path.getsize(f'{dst}/{name}-small.webp') // 1024, 'KB, depth of the sensors', deep, 'top', top)
    return dict(file=mark, small=tile, size=[WIDE, y], at=at, deep=deep, light=round(top['light'], 3), gloss=round(top['gloss'] * d.SHINE, 3), warm=[round(float(v), 3) for v in warm], tones=[round(float(np.percentile(young, q)), 3) for q in (12, 88)], turns=d.TURNS, lean=d.LEAN, fat=d.FAT, swatch=swatch, top=round(float(np.where(solid.max(1) > .3)[0].min()) / H, 3), **(dict(extra=d.EXTRA) if 'extra' in at else {}), **(dict(browns=d.BROWNS) if hasattr(d, 'BROWNS') else {}), **(dict(through=d.THROUGH) if hasattr(d, 'THROUGH') else {}), line=d.LINE, still=d.STILL)


def window():
    """The board falls off by its light; only at the borders of the picture it goes over into the ground of the page. food.js has the same."""
    x = (np.arange(W) + .5) / W; y = ((np.arange(H) + .5) / H)[:, None]; return smooth(0, .13, x) * smooth(1, .87, x) * smooth(.97, .74, y) * smooth(0, .12, y)


if __name__ == '__main__':
    src, dst, *names = sys.argv[1:]; os.makedirs(dst, exist_ok=True); view = json.load(open(f'{src}/view.json')); g = np.load(f'{src}/view.npz'); view.update(X=g['X'], Z=g['Z']); path = f'{dst}/foods.js'
    made = {}
    for n in names:
        if n == 'probes':
            made['probes'] = {}; still = tone(exr(f'{src}/probes/idle.exr')[..., :3], 1.45); made['probes']['idle'] = webp(GROUND + still * (1 - GROUND) * window()[..., None], f'{dst}/idle.webp', 90); print('idle', os.path.getsize(f'{dst}/idle.webp') // 1024, 'KB')
            for c in ('black', 'yellow'):
                a = exr(f'{src}/probes/{c}.exr'); al = a[..., 3:].clip(0, 1); x0, y0, x1, y1 = b = box(al[..., 0] > .004, 2); cut = np.sqrt(np.clip(exr(f'{src}/probes/{c}-cut.exr')[..., :1] / np.maximum(al, .02) / 1.4, 0, 1)); cut = np.concatenate([cut] * 3 + [cut * 0 + 1], -1); rgb = tone(a[..., :3] / np.maximum(al, .02), .95); made['probes'][c] = dict(file=webp(np.concatenate([np.concatenate([rgb, al], -1)[y0:y1, x0:x1], cut[y0:y1, x0:x1]]), f'{dst}/{c}.webp', 90, '-alpha_q', '100'), at=[x0, y0, x1 - x0, y1 - y0]); print(c, os.path.getsize(f'{dst}/{c}.webp') // 1024, 'KB')
        else: made[n] = food(src, dst, n, view)
    needle = dict(tips=[t['at'] for t in view['tips']], felt=[t['at'] for t in view['felt']], air=view['air']['at'])
    with open(f'{src}/lock', 'w') as lock:   # several foods may be packed at the same time
        fcntl.flock(lock, fcntl.LOCK_EX); have = json.loads(re.search(r'FOODS = (\{.*\});', open(path).read(), re.S)[1]) if os.path.exists(path) else {}
        have |= made; text = '// Written by render/pack.py: where the pictures are in the files, and the colours of each food.\nexport const NEEDLE = ' + json.dumps(needle) + f', EXPOSURE = {EXPOSURE}, DRIFT = {DRIFT};' + '\nexport const FOODS = {\n' + ',\n'.join(f'"{k}": ' + json.dumps(v) for k, v in sorted(have.items())) + '\n};\n'
        with open(path, 'w') as f: f.write(text)
