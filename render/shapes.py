"""Noise and the pattern of a cut, as pictures in numpy: what a painter would draw by hand. No Blender in here. Lengths are centimetres."""
import numpy as np

F = np.float32


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def _hash(*ij, seed=0):
    h = np.uint32(seed * 7919 + 17) * np.ones_like(ij[0], np.uint32)
    for v, k in zip(ij, (374761393, 668265263, 2147483647 - 1234567)): h = (h ^ (v.astype(np.int64) & 0xffffffff).astype(np.uint32)) * np.uint32(k); h ^= h >> np.uint32(13)
    h = h * np.uint32(1274126177); return h ^ (h >> np.uint32(16))


def rand(*ij, seed=0): return (_hash(*ij, seed=seed) & np.uint32(0xffffff)).astype(F) / F(0xffffff)


def noise(p, seed=0):
    """Gradient noise, about -1 to 1. p: list of 2 or 3 coordinate arrays."""
    i = [np.floor(v).astype(np.int32) for v in p]; f = [(v - w).astype(F) for v, w in zip(p, i)]; u = [v * v * v * (v * (v * 6 - 15) + 10) for v in f]
    out = 0
    for c in range(1 << len(p)):
        b = [(c >> k) & 1 for k in range(len(p))]; h = _hash(*[a + q for a, q in zip(i, b)], seed=seed); w = 1; d = [x - q for x, q in zip(f, b)]
        for q, s in zip(b, u): w = w * (s if q else 1 - s)
        if len(p) == 2: a = (h & np.uint32(1023)).astype(F) * F(2 * np.pi / 1024); g = np.cos(a) * d[0] + np.sin(a) * d[1]
        else: z = (h & np.uint32(1023)).astype(F) / 511.5 - 1; a = ((h >> np.uint32(10)) & np.uint32(1023)).astype(F) * F(2 * np.pi / 1024); r = np.sqrt(1 - np.minimum(1, z * z)); g = r * np.cos(a) * d[0] + r * np.sin(a) * d[1] + z * d[2]
        out = out + w * g
    return (out * F(1.5)).astype(F)


def fbm(p, octaves=4, seed=0, gain=.5):
    out, a, all_ = 0, 1., 0
    for k in range(octaves): out = out + a * noise([v * F(2.03 ** k) for v in p], seed + k * 31); all_ += a; a *= gain
    return out / all_ * F(1.5)


def ridge(p, octaves=4, seed=0):
    out, a, all_ = 0, 1., 0
    for k in range(octaves): out = out + a * (1 - np.abs(noise([v * F(2.1 ** k) for v in p], seed + k * 31)) * 2); all_ += a; a *= .5
    return out / all_


def cells(x, y, seed=0, jitter=.9):
    """Scattered points: distance to the nearest, distance to the border with the next one, a random number for each cell."""
    i, j = np.floor(x).astype(np.int32), np.floor(y).astype(np.int32); best = np.full(x.shape, 9e9, F); ox = np.zeros_like(best); oy = np.zeros_like(best); who = np.zeros(x.shape, F); bi = np.zeros_like(i); bj = np.zeros_like(j); P = {}
    for b in (-1, 0, 1):
        for a in (-1, 0, 1):
            dx = i + a + .5 + (rand(i + a, j + b, seed=seed) - .5) * jitter - x; dy = j + b + .5 + (rand(i + a, j + b, seed=seed + 1) - .5) * jitter - y; d = dx * dx + dy * dy
            n = d < best; best = np.where(n, d, best); ox = np.where(n, dx, ox); oy = np.where(n, dy, oy); bi = np.where(n, i + a, bi); bj = np.where(n, j + b, bj)
    edge = np.full(x.shape, 9e9, F)
    for b in (-2, -1, 0, 1, 2):
        for a in (-2, -1, 0, 1, 2):
            if not (a or b): continue
            dx = bi + a + .5 + (rand(bi + a, bj + b, seed=seed) - .5) * jitter - x; dy = bj + b + .5 + (rand(bi + a, bj + b, seed=seed + 1) - .5) * jitter - y
            ex, ey = dx - ox, dy - oy; n = np.sqrt(ex * ex + ey * ey); edge = np.minimum(edge, ((ox + dx) * ex + (oy + dy) * ey) / (2 * n))
    return np.sqrt(best), edge.astype(F), rand(bi, bj, seed=seed + 2)


def spline(points, n=1400):
    """A closed smooth line through the given points, evenly divided."""
    P = np.array(points, float); m = len(P); t = np.linspace(0, m, m * 80, endpoint=False); i = t.astype(int); f = (t - i)[:, None]
    a, b, c, d = (P[(i + k) % m] for k in (-1, 0, 1, 2)); q = .5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f ** 2 + (3 * b - a - 3 * c + d) * f ** 3)
    s = np.r_[0, np.cumsum(np.hypot(*(np.roll(q, -1, 0) - q).T))]; q = np.r_[q, q[:1]]; u = np.linspace(0, s[-1], n, endpoint=False); return np.stack([np.interp(u, s, q[:, k]) for k in (0, 1)], 1)


def grow(img, shape):
    """Enlarge, bilinear."""
    h, w = img.shape; y = np.linspace(0, h - 1, shape[0]); x = np.linspace(0, w - 1, shape[1]); r = np.stack([np.interp(x, np.arange(w), row) for row in img]); i = np.minimum(y.astype(int), h - 2); f = (y - i)[:, None]; return (r[i] * (1 - f) + r[i + 1] * f).astype(F)


class Sheet:
    """The plane of the cut as a picture: X and Z are the places of its pixels, `out` how far a place is inside the outline (negative outside)."""
    PX = 150; LEFT, RIGHT, LOW, HIGH = -8.6, 4.9, -3.9, 3.9

    def __init__(self, outline, band):
        w, h = int((self.RIGHT - self.LEFT) * self.PX), int((self.HIGH - self.LOW) * self.PX); self.shape = (h, w)
        x = self.LEFT + (np.arange(w) + .5) / self.PX; z = self.HIGH - (np.arange(h) + .5) / self.PX; self.X, self.Z = [v.astype(F) for v in np.meshgrid(x, z)]
        self.outline = outline; k = 5; cx, cz = self.X[::k, ::k], self.Z[::k, ::k]; A, B = outline, np.roll(outline, -1, 0); far = np.full(cx.shape, 9e9, F); inside = np.zeros(cx.shape, bool)
        for (ax, az), (bx, bz) in zip(A[::1], B[::1]):
            far = np.minimum(far, (cx - ax) ** 2 + (cz - az) ** 2)
            if az != bz: inside ^= ((az > cz) != (bz > cz)) & (cx < (bx - ax) * (cz - az) / (bz - az) + ax)
        d = np.sqrt(far) * np.where(inside, 1, -1); self.out = grow(d, self.shape)
        # how deep a place lies for the heat: it comes in from everywhere, and corners are warmer than flat sides
        g = 3; inside = inside[::g, ::g]; u = np.zeros(inside.shape, F); r = (band * self.PX / k / g) ** 2
        for _ in range(int(16 * r) + 200):
            s = np.zeros_like(u); s[1:-1, 1:-1] = u[2:, 1:-1] + u[:-2, 1:-1] + u[1:-1, 2:] + u[1:-1, :-2]; u = np.where(inside, (1 + r * s) / (1 + 4 * r), 0)
        deep = -np.log(np.maximum(1e-4, 1 - u)); self.depth = grow(deep / deep.max(), self.shape)

    def look(self, img, x, z):
        """The value of a map at these places, bilinear."""
        u = np.clip((x - self.LEFT) * self.PX - .5, 0, self.shape[1] - 1.001); v = np.clip((self.HIGH - z) * self.PX - .5, 0, self.shape[0] - 1.001); i, j = u.astype(int), v.astype(int); u, v = u - i, v - j; return (img[j, i] * (1 - u) + img[j, i + 1] * u) * (1 - v) + (img[j + 1, i] * (1 - u) + img[j + 1, i + 1] * u) * v


def muscles(s, parts, seams, seed=0, bend=.55, thin=.038):
    """Splits the cut into muscles. parts: (x, z, direction of the grain in degrees, size, how much the grain lies in the picture: 0 runs away from us, 1 lies flat).
    Between all of them runs a thin line of fat, `thin` cm wide, that never breaks off; seams: {(a, b): cm} where it is thicker. Gives the number of the muscle, the fat and the thin skin beside it."""
    if len(parts) == 1: return np.zeros(s.shape, int), np.zeros(s.shape, F), np.zeros(s.shape, F)
    wx = s.X + bend * fbm([s.X * .38, s.Z * .38], 2, seed + 3) + .10 * fbm([s.X * 1.5, s.Z * 1.5], 3, seed + 6, .35); wz = s.Z + bend * fbm([s.X * .38, s.Z * .38], 2, seed + 4) + .10 * fbm([s.X * 1.5, s.Z * 1.5], 3, seed + 7, .35)
    D = np.stack([np.hypot(wx - p[0], (wz - p[1]) * 1.25) - p[3] for p in parts]); order = np.argsort(D, 0); S = np.take_along_axis(D, order[:2], 0); which = order[0]; low, high = np.minimum(order[0], order[1]), np.maximum(order[0], order[1])
    border = (S[1] - S[0]) * .5; border = border / np.maximum(np.hypot(*np.gradient(border)) * Sheet.PX, .35); wide = np.full(s.shape, thin, F)
    for (a, b), w in seams.items(): wide = np.where((low == min(a, b)) & (high == max(a, b)), w, wide)
    wide = blur(wide, .12) * np.clip(.72 + 1.3 * fbm([s.X * 1.1, s.Z * 1.1], 3, seed + 9), .28, 1.8) * .5
    return which, (smooth(wide + .012, wide * .3, border) * smooth(.0, .035, wide)).astype(F), smooth(wide + .05, wide + .006, border)


def grain(s, parts, which, seed=0, bundle=.15, marble=.5, fine=.5):
    """The muscle itself: bundles of fibres about `bundle` cm wide with thin borders, polygons where the grain runs away from us, short spindles with staggered ends where it lies in the picture. Each bundle holds smaller ones.
    A knife does not treat all places alike: about a third is wiped nearly smooth, a third shows its bundles clearly, a little is torn (`torn`).
    pillow: 0 between the small bundles, tone: how bright each one is (-1 to 1), fibre: threads, line: the skin around the large bundles, turn: a number for each of them, fat: the marbling, separate flecks along the grain that
    come in clusters (marble: the larger ones, fine: the thin ones), own: each muscle by itself."""
    pillow, tone, fibre, fat, line, turn, own = (np.zeros(s.shape, F) for _ in range(7)); W = lambda f, a, o, k: a * fbm([s.X * f, s.Z * f], o, seed + k)
    bx, bz, fx, fz = W(.7, .08, 2, 11), W(.7, .08, 2, 12), W(6, .036, 4, 13), W(6, .036, 4, 14); dens = fbm([s.X * .55, s.Z * .55], 3, seed + 15); q = fbm([s.X * .9, s.Z * 1.2], 3, seed + 16); clear = .18 + .82 * smooth(-.22, .34, q); torn = smooth(.50, .72, fbm([s.X * 1.1, s.Z * 1.3], 3, seed + 17))
    for n, (_, _, angle, _, lie) in enumerate(parts):
        m = (which == n) & (s.out > -.3)
        if not m.any(): continue
        a = np.radians(angle); x, z = (s.X + bx + fx)[m], (s.Z + bz + fz)[m]; U = x * np.cos(a) + z * np.sin(a); V = -x * np.sin(a) + z * np.cos(a); k = seed + n * 101; flat = smooth(.25, .6, np.float32(lie)); w = bundle * (.8 + .5 * rand(np.array([n]), seed=seed + 8)[0]) * (1 - .25 * flat); long = 1.25 + 4.2 * flat; b = w * (.36 + .06 * flat)
        _, e2, i2 = cells(U / (w * long), V / w, k + 24); c = np.radians(11.) * (2 * i2 - 1) * flat; u, v = U * np.cos(c) + V * np.sin(c) + 7 * i2, V * np.cos(c) - U * np.sin(c) + 3 * i2   # each bundle has its own direction, and none runs on into the next
        _, e, i = cells(u / (b * (1.2 + 5.5 * flat)), v / b, k + 20)
        pillow[m] = smooth(0, .16, e); line[m] = smooth(.10, .015, e2 * (1 + 1.2 * flat)) * (.45 + .55 * smooth(-.3, .3, fbm([U * 2.3, V * 2.3], 2, k + 31))); turn[m] = i2; own[m] = (n * .618 + .15) % 1 - .5
        fibre[m] = fbm([u / (.075 + .5 * flat), v / (.075 - .04 * flat)], 3, k + 30); tone[m] = .55 * (2 * i2 - 1) + .45 * (2 * i - 1)
        # flecks: noise drawn out along the grain, of which only the tops are fat
        l = 1 + .5 * lie; c = dens[m]; f = smooth(0, .20, fbm([U / (.52 * l), V / .125], 3, k + 40, .45) - .92 + .62 * marble + .30 * c); g = smooth(0, .24, fbm([U / (.20 * l), V / .052], 2, k + 50) - .98 + .62 * fine + .34 * c); fat[m] = np.maximum(.92 * f, .60 * g)
    return dict(pillow=pillow, tone=tone, fibre=fibre, marbling=blur(np.clip(fat, 0, 1), .015), line=line, turn=blur(turn, .03), own=blur(own, .03), clear=clear.astype(F), torn=torn)


def blur(a, r):
    """Softened over r cm."""
    r = max(1, int(r * Sheet.PX))
    for ax in (0, 1, 0, 1): c = np.cumsum(np.pad(a, [(r + 1, r) if q == ax else (0, 0) for q in (0, 1)], mode='edge'), ax, dtype='f8'); n = c.shape[ax]; a = (np.take(c, range(2 * r + 1, n), ax) - np.take(c, range(0, n - 2 * r - 1), ax)) / (2 * r + 1)
    return a.astype(F)
