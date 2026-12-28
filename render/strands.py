"""Meat that is cooked until it falls apart, for brisket and shoulder: long strands along the grain. `raw` is the firm cut with its grain, `cooked` the same place when it
is very hot: the bundles have let go of each other, with dark gaps between them. The page fades from one to the other over TURNS, so that the strands loosen with the heat."""
from meat import *


def along(s, parts, which, seed, width, long, bend=.34):
    """Bundles `width` cm wide and about `long` cm long, thinner strands inside them, and threads. parts: as in muscles(), the direction of the grain bends gently.
    gap: 1 between two bundles, split: between strands, own: number of a bundle, one: of a strand (0 to 1), round: how a strand curves away from the middle, thread: -1 to 1, fleck: marbling."""
    out = {k: np.zeros(s.shape, F) for k in ('gap', 'split', 'own', 'one', 'round', 'thread', 'fleck')}; bx, bz = (bend * fbm([s.X * .30, s.Z * .30], 2, seed + k) + .10 * fbm([s.X * 1.2, s.Z * 1.2], 2, seed + k + 2) for k in (11, 12)); dens = fbm([s.X * .55, s.Z * .55], 3, seed + 15)
    for n, (_, _, angle, _, lie) in enumerate(parts):
        m = (which == n) & (s.out > -.3)
        if not m.any(): continue
        a = np.radians(angle); x, z, k = (s.X + bx)[m], (s.Z + bz)[m], seed + n * 101; U = x * np.cos(a) + z * np.sin(a); V = z * np.cos(a) - x * np.sin(a); L, w = long * (.35 + .65 * lie), width * (1.15 - .15 * lie)
        V = V + .016 * fbm([U * 1.3, V * 3.], 2, k + 5); _, e, i = cells(U / L, V / w, k + 20); u = U + 5 * i; v = V + .045 * fbm([U * .8 + 40 * i, V * .4], 2, k + 6)   # each bundle lies a little aslant
        _, e2, i2 = cells(u / (L * .62), v / (w * .34), k + 24); out['gap'][m] = smooth(.085, .012, e * (1 + .8 * fbm([U * 1.3, V * 5], 2, k + 30))); out['split'][m] = smooth(.17, .02, e2); out['own'][m] = i; out['one'][m] = i2; out['round'][m] = smooth(0, .42, e2)
        out['thread'][m] = .6 * fbm([u / .8, v / .030], 2, k + 31) + .4 * fbm([u / .35, v / .055], 2, k + 32); f = fbm([U / .75, V / .11], 3, k + 40, .45); out['fleck'][m] = smooth(0, .22, f - .60 + .38 * dens[m])
    return out


def loosened(s, parts, seams, seed, cap, width=.19, long=4.6, marble=.7, crust=.25, brown=.16, loose=1., extra=None, thin=.038, pale=.0):
    """The maps of the cut, see README. extra: a function (s) that gives the second material and how much darker and higher it is, such as bone; loose: how far the strands have let go."""
    N = lambda f, o, k: fbm([s.X * f, s.Z * f], o, seed + k); which, seam, skin = muscles(s, parts, seams, seed, thin=thin); g = along(s, parts, which, seed, width, long); n0, n1, n2, n3 = N(.45, 3, 40), N(1.1, 4, 41), N(7, 3, 42), N(26, 2, 43)
    thick = np.maximum(0, cap(s.X, s.Z)) * np.clip(1 + .9 * N(.55, 2, 45) + .25 * N(1.6, 2, 50), .35, 1.7); on = smooth(.02, .10, thick); thick = thick + on * (.06 * N(3., 3, 52) + .05 * n2); solid = smooth(thick + .06, thick - .05, s.out) * on; fat = np.clip(np.maximum(np.maximum(.92 * seam, marble * g['fleck']), .97 * solid), 0, 1)
    bone, deep, high = extra(s) if extra else (np.zeros_like(fat),) * 3; fat = fat * (1 - smooth(0, .5, bone)); lean = (1 - fat) * (1 - bone)
    _, e, i = cells((s.X + .05 * n2) / .22, (s.Z + .05 * n1) / .16, seed + 46); lobes = np.maximum(solid, smooth(.5, .9, seam)) * (.14 * (i - .5) - .12 * smooth(.09, 0, e) + .07 * n1)
    uneven = np.clip(1 + 1.0 * N(.8, 3, 55) + .7 * N(2.6, 3, 56), .45, 1.8); edge = s.out / uneven - .05 * n2 - .02 * n3; rim = smooth(crust * 1.4, crust * .6, edge); tan = np.exp(-(np.maximum(edge - crust * .7, 0) / (brown * .5)) ** 1.3) * (1 - .4 * solid)
    apart = loose * smooth(-.05, .55, n1 + .6 * n0 + .25 * N(2.2, 2, 58)) * smooth(.05, .5, s.out); gap = g['gap'] * (.14 + .86 * apart); split = g['split'] * (.20 + .80 * apart); own, one, th, rd = 2 * g['own'] - 1, 2 * g['one'] - 1, g['thread'], g['round']; damp = smooth(-.30, .35, N(.65, 3, 49)); even = .05 * n1 + .04 * n0 + lean * blur(((which * .618 + .15) % 1 - .5).astype(F), .03) * .20   # one muscle is darker than the next
    raw = 1 + lean * (.085 * own + .05 * one + .070 * th - .05 * g['gap'] - .02 * g['split']) + even + .8 * lobes + deep - .06 * skin * lean
    hot = 1 + lean * (.12 * own + .10 * one + (.17 + .05 * apart) * th + .04 * (rd - .6) - .50 * gap - .20 * split) + even + lobes + deep + .02 * n3 + pale * skin * lean
    return dict(mask=(fat, bone, rim), shield=smooth(.02, .35, thick), brown=tan, drift=np.clip(.3 * n0 + .5 * n1 + .35 * own, -1.4, 1.4),
                raw=(lean * (.05 * th + .05 * rd - .10 * g['gap']) + .5 * fat + .3 * n1 + high, raw, .50 - .28 * damp + .05 * n1), cooked=(lean * ((.25 + .4 * apart) * rd + .35 * th + .3 * own - 1.3 * gap) + .6 * fat + .4 * n1 + .15 * n2 + high, hot, .54 - .30 * damp + .08 * n1 + .1 * gap),
                dent=(lean * (.035 * gap * apart), lean * apart * (.17 * gap + .045 * own + .02 * one)))


def ringed(s, seed, wide=.42, start=.10):
    """The smoke ring: how much of the red just below the bark is at a place."""
    n = fbm([s.X * .9, s.Z * .9], 3, seed + 90); f = fbm([s.X * 5, s.Z * 5], 3, seed + 91); w = np.clip(wide * (1 + .3 * n), .12, 1.) + .03 * f; low = s.Z[s.out > 0].min(); return smooth(w + .30, w - .16, s.out) * smooth(start - .05, start + .03, s.out) * np.clip(.9 + .25 * n + .1 * f, .6, 1) * (.3 + .7 * smooth(low + .15, low + 1.1, s.Z))   # even, and little of it where it lay on the grate


BARK = [(.36, (.0030, .0019, .0015)), (.48, (.0075, .0040, .0026)), (.58, (.020, .0092, .0050)), (.72, (.062, .0260, .0120))]
BARK_FAT = [(.34, (.0050, .0028, .0018)), (.46, (.016, .0075, .0038)), (.58, (.055, .0230, .0090)), (.72, (.150, .0680, .0240))]


def bark(g, state, fat, **raw):
    """The bark where the knife went through it: black, a little red where it is thin."""
    if state == 'raw': return rim(g, state, fat, **raw)
    q = g.noise(g.place(), 6., 6, .7); return g.ramp(q, [(.38, (.0036, .0022, .0017)), (.56, (.012, .0056, .0034)), (.72, (.045, .0185, .0095))])
