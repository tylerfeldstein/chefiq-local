"""Bones, for the descriptions in foods/: cut through by the knife, and standing out of the food."""
from meat import *

BONE = [[35, '#d9c3b4'], [120, '#d6c0aa'], [150, '#cdb596'], [205, '#bda27f']]


def path(points, n=120):
    """A smooth open line through the points, evenly divided."""
    p = np.array(points, float); q = np.concatenate([[2 * p[0] - p[1]], p, [2 * p[-1] - p[-2]]]); m = len(p) - 1; t = np.linspace(0, m, m * 60 + 1)[:-1]; i = t.astype(int); f = (t - i)[:, None]; a, b, c, d = (q[i + k] for k in range(4))
    s = .5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f ** 2 + (3 * b - a - 3 * c + d) * f ** 3); s = np.concatenate([s, p[-1:]]); far = np.r_[0, np.cumsum(np.linalg.norm(np.diff(s, axis=0), axis=1))]; u = np.linspace(0, far[-1], n); return np.stack([np.interp(u, far, s[:, k]) for k in range(s.shape[1])], 1)


def round_(s, x, z, a, b, seed):
    """How far inside a round bone each place lies, in cm; a, b: its half width and height."""
    n = .10 * fbm([s.X * 1.1, s.Z * 1.1], 2, seed) + .03 * fbm([s.X * 4, s.Z * 4], 2, seed + 1); q = np.hypot((s.X - x) / a, (s.Z - z) / b); return (1 - q) * min(a, b) + n * smooth(0, .4, q)


def strip(s, points, wide, seed):
    """The same for a bone cut along its length: `wide` its half width at each point."""
    p = path(points, 500); w = np.interp(np.linspace(0, len(wide) - 1, 500), range(len(wide)), wide); X, Z = s.X[::5, ::5], s.Z[::5, ::5]; best = np.full(X.shape, -9., 'f')
    for (x, z), r in zip(p, w): best = np.maximum(best, r - np.hypot(X - x, Z - z))
    best = grow(best, s.shape)
    return best + .03 * fbm([s.X * 2.2, s.Z * 2.2], 3, seed)


def sawn(s, m, inside, seed, wall=.16, marrow=.45):
    """Paints a bone into the maps of a cut: a dense pale wall, and in it a net of fine bone with red marrow, which turns brown with the meat. inside: from round_() or strip(). marrow: how much bone the net shows (0 to 1)."""
    N = lambda f, o, k: fbm([s.X * f, s.Z * f], o, seed + k); on = smooth(-.012, .022, inside); w = wall * (1 + .5 * N(1.7, 2, 5)); core = smooth(w - .03, w + .08, inside); _, e, i = cells(s.X / .075 + 1.3 * N(3.2, 3, 6), s.Z / .055 + 1.3 * N(3.2, 3, 10), seed + 7); net = smooth(.05 + .22 * i, .0, e) * np.clip(.75 + .9 * N(6, 2, 11), .1, 1); net = np.maximum(net, .8 * smooth(.25, .6, N(9, 3, 12)))
    fat, extra, rim = m['mask']; solid = 1 - core * (1 - marrow) * (1 - .75 * net); ring = smooth(.05, .0, np.abs(inside + .015)); mask = (fat * (1 - on), np.maximum(extra, on * solid), rim * (1 - on)); out = dict(m, mask=mask)
    for k, dark in (('raw', .24), ('cooked', .34)):
        h, t, r = m[k]; tone = 1.02 - core * (dark - .20 * net) + .05 * N(3, 3, 8) * (1 - core) + .03 * N(24, 2, 9); out[k] = (h * (1 - on) + on * (1.2 - 1.3 * core * (1 - net)), (t * (1 - on) + on * tone) * (1 - .30 * ring), r * (1 - on) + on * (.42 + .22 * core))
    return dict(out, brown=m['brown'] * (1 - .6 * on), drift=m['drift'] * (1 - on))


def rib(b, name, points, radii, mat, flat=.72, seed=0, m=40):
    """A scraped bone along the points (x, y, z) with these radii, flatter across, closed and rounded at both ends."""
    c = path(points, 160); r = np.interp(np.linspace(0, len(radii) - 1, 160), range(len(radii)), radii); d = np.gradient(c, axis=0); d /= np.linalg.norm(d, axis=1)[:, None]; a = np.cross(d, [0, 1, 0]); a /= np.linalg.norm(a, axis=1)[:, None]; e = np.cross(d, a); far = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]; end = np.minimum(far, far[-1] - far); r = r * np.sqrt(np.clip(1 - (1 - np.clip(end / (r * .42), 0, 1)) ** 2, .0004, 1))
    t = np.arange(m) * 2 * np.pi / m; v = c[:, None] + r[:, None, None] * (flat * a[:, None] * np.cos(t)[None, :, None] + e[:, None] * np.sin(t)[None, :, None]); q = [v[..., k] for k in range(3)]; v = v + (.055 * fbm([w * 1.3 for w in q], 3, seed) + .014 * fbm([w * 6 for w in q], 2, seed + 1))[..., None] * (v - c[:, None]) / np.maximum(r, .01)[:, None, None]
    return b.mesh(name, v.reshape(-1, 3), b.rows(m, len(c)), mat, along=np.repeat(far / far[-1], m))


def scraped(Mat, state):
    """The outside of a bone that stands in the heat: raw pinkish white with rests of skin, later ivory, browned towards its end."""
    g = Mat('bone'); p = g.place(); n = g.noise(p, 1.6, 6, .62); fine = g.noise(p, 9., 4, .6); u = g.attr('along')
    if state == 'raw': c = g.mix(g.step(g.add(n, g.mul(u, -.10)), .48, .62), (.50, .36, .29), (.34, .105, .095)); c = g.mix(g.mul(g.step(u, .975, .99), .7), c, (.22, .045, .040)); wet = .42
    else: k = g.add(g.add(g.mul(n, .55), g.mul(fine, .16)), g.mul(g.step(u, .55, 1.), .28)); c = g.ramp(k, [(.34, (.44, .31, .19)), (.47, (.33, .195, .098)), (.58, (.14, .064, .026)), (.70, (.028, .012, .006))]); wet = .50
    return g.set(Base_Color=c, Roughness=g.step(fine, .3, .7, wet - .08, wet + .12), Specular_IOR_Level=.4, Subsurface_Weight=.35, Subsurface_Radius=(1., .5, .3), Subsurface_Scale=.10, Normal=g.bump(g.add(n, g.mul(fine, .4)), .03, .7))
