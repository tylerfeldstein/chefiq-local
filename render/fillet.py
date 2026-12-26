"""Fillets of fish, for the descriptions in foods/: leaves of muscle with thin white skins between them, which part when the fish is cooked."""
from meat import *


SEEN = (1., .45, 1.)   # the upper side is seen at a flat angle: what should look round is drawn out to the back


class Leaves:
    """The leaves of a fish are hollow cones, one in the other, that open towards the tail. The cut shows them as arches, the upper side as chevrons.
    tips: (x, z) of the cones, on the skin. wide: how thick a leaf is in cm, slope: how fast the arches move on from one cm to the next behind the cut."""
    def __init__(o, seed, tips, wide=.62, slope=.75, tall=1.25): o.seed, o.tips, o.wide, o.slope, o.tall = seed, tips, wide, slope, tall

    def phase(o, x, y, z):
        w = [.16 * fbm([v * .55 for v in (x, y, z)], 2, o.seed + k) + .035 * fbm([v * 2.4 for v in (x, y, z)], 2, o.seed + k + 1) for k in (160, 163)]; r = np.stack([np.hypot(x + w[0] - a, (z + w[1] - b) * o.tall) for a, b in o.tips]); k = 2.6; r = -np.log(np.exp(-k * r).sum(0)) / k
        r = r + o.slope * y; return r / o.wide + .22 * fbm([r * 1.3, r * 0 + 2], 2, o.seed + 166)

    def at(o, x, y, z):
        """How far a place is from the skin between two leaves (cm, below 0 on the side of the cone's tip), how far it is through its leaf (0 to 1), and the number of the leaf."""
        p = o.phase(x, y, z); h = .02; g = np.sqrt(sum(((o.phase(*[v + h * (k == n) for n, v in enumerate((x, y, z))]) - p) / h) ** 2 for k in ((0, 1, 2) if np.ndim(y) else (0, 2)))); n = np.floor(p); return ((p - np.floor(p + .5)) / np.maximum(g, .4)).astype(F), (p - n).astype(F), n


def across(leaves, x, z, seed):
    """Fibres run from one skin to the next, across the leaf: short strokes, -1 to 1."""
    out = []; far = []
    for k, (a, b) in enumerate(leaves.tips): r = np.hypot(x - a, (z - b) * leaves.tall); t = np.arctan2((z - b) * leaves.tall, x - a) * 4.; out.append(.6 * fbm([t / .055, r / .5 + 9 * k], 2, seed + 185 + k) + .5 * fbm([t / .15, r / .9 + 9 * k], 2, seed + 187 + k)); far.append(r)
    w = smooth(-.4, .4, far[0] - far[-1]); return out[0] * (1 - w) + out[-1] * w


def whole(z, x, low, side=-7.3, up=1.): return np.minimum(1, smooth(low + .35, low + .10, z) + smooth(side + .22, side, x) * smooth(up, up - .5, z))   # where the skin is: below, and up the round back


def slice_(s, leaves, seed, low, line=.05, white=1., glass=0., skin=.06, dark=None, open_=1., crisp=.05, brown=.35):
    """The maps of the cut. line: how thick the white skins are, white: how strong. glass: how much more light the thin borders let through while it is raw. dark: (x, half width, height) of the brown flesh above the skin. open_: how far the leaves part when cooked. crisp: thickness of the browned upper side."""
    N = lambda f, o, q: fbm([s.X * f, s.Z * f], o, seed + q); d, through, n = leaves.at(s.X, 0., s.Z); own = rand(n.astype(np.int32), n.astype(np.int32) * 0, seed=seed + 5) - .5; n0, n1, n2, n3 = N(.45, 3, 40), N(1.1, 4, 41), N(6, 3, 42), N(24, 2, 43)
    wide = line * np.clip(1 + .9 * N(.8, 3, 170) + .4 * N(3, 2, 171) + .10 * (s.X + 2) * .6, .30, 2.1) * .5; fat = white * smooth(wide + .022, wide * .35, np.abs(d)) * np.clip(.85 + .5 * N(1.3, 2, 172), .35, 1)
    fat = np.maximum(fat, .18 * white * smooth(.16, .0, np.abs(d)) * smooth(-.3, .3, n1))   # it fades into the flesh
    fibre = .4 * fbm([(s.X + .05 * n2) * 9, s.Z * 9], 3, seed + 173) + across(leaves, s.X + .03 * n2 + .12 * n1, s.Z, seed) * (.4 + .6 * smooth(-.3, .3, N(.9, 2, 178))); lay = (1 - through) ** .8
    below = whole(s.Z, s.X, low); skin = skin * np.clip(1 + .5 * N(1.2, 3, 177), .5, 1.6); under = smooth(skin + .015, skin - .015, s.out) * below; top = smooth(crisp + .015, crisp - .015, s.out / np.clip(1 + .9 * N(1.6, 3, 174), .3, 2)) * (1 - below); rim = np.maximum(under, top)
    # brown flesh lies under the skin, most of it along the middle of the side
    a = 0 * s.X
    if dark: x, w, h = dark; a = below * smooth(skin - .01, skin + .02, s.out) * smooth(1.25, .55, (s.out - skin) / (.09 + h * np.exp(-((s.X - x) / w) ** 2) * np.clip(1 + .5 * n1, .5, 1.5)))
    gap = open_ * smooth(1, .0, np.abs(d - .02) / np.clip(.050 + .055 * N(1.0, 3, 176), .018, .11)) * smooth(.05 - .45 * open_, .70 - .45 * open_, N(.75, 3, 175) + .5 * own) * smooth(.1, .5, s.out); step = open_ * own * .8 * smooth(.0, .06, np.abs(d)); fat = fat * (1 - .8 * a); lean = 1 - fat; damp = smooth(-.30, .35, N(.65, 3, 49)); v = (s.X * .25 + s.Z * .97 + .3 * n0) / 1.3; stroke = .7 * np.abs((v % 1) * 2 - 1) ** 1.6 * smooth(-.4, .4, N(.35, 2, 48))
    fat = np.where(rim > .5, np.where(under > .5, 1., .5 * np.clip(1 - s.out / crisp, 0, 1)), fat)   # in the rim: which of the two it is
    return dict(mask=(fat, a, rim), brown=brown * np.exp(-(np.maximum(s.out - crisp, 0) / .12) ** 1.2) * (1 - below), drift=np.clip(.25 * n0 + .3 * n1 + 1.1 * own, -1.4, 1.4),
                raw=(stroke + .35 * fat + .10 * fibre + .3 * n1, 1 + lean * (.12 * own + .045 * fibre + .10 * (lay - .5)) + glass * (np.exp(-np.maximum(s.out, 0) / .35) - .45 + 1.0 * N(.7, 2, 179)) + .07 * n1 + .05 * n0, .42 - .28 * damp + .05 * n1),
                cooked=(stroke + .9 * step + .30 * fibre + .35 * n1 + .9 * lay * open_ - 3.2 * gap, 1 + lean * (.12 * open_ * own + .045 * (1 + open_) * fibre + .20 * open_ * (lay - .5)) + .06 * n1 + .05 * n0 + .025 * n3 - .46 * np.minimum(gap, 1.5), .56 - .28 * damp + .05 * n1))


def scales(x, y, z, seed, leaves, lump=.05, step=.05):
    """How far the upper side stands out: every leaf begins a little higher than the one before ends."""
    d, u, _ = leaves.at(x, y, z); return lump * fbm([v * .7 for v in (x, y, z)], 3, seed + 180) + step * (1 - 2 * u) * smooth(.0, .10, np.abs(d)) - step * .9 * smooth(.05, .0, np.abs(d)) + .012 * fbm([v * 6 for v in (x, y, z)], 3, seed + 181)


def marks(x, y, z, leaves, line=.06):
    """For the material of the upper side: `white` where the skins between the leaves come out, `lay` how far a place is through its leaf."""
    d, u, _ = leaves.at(x, y, z); w = line * np.clip(1 + .9 * fbm([v * 1.1 for v in (x, y, z)], 2, 7), .3, 2) * .5; return dict(white=smooth(w + .03, w * .3, np.abs(d)), lay=1 - u)


def upper(Mat, state, flesh, white, skin, low, side=-7.3, browned=None, coat=.5):
    """The outside. flesh, white: two colours each, dark and bright. skin: two colours of the skin below the height `low` and at the back. browned: ramp of the seared places when it is cooked."""
    g = Mat('outside'); p = g.place(); big = g.noise(p, .7, 4, .6); mid = g.noise(p, 2.8, 6, .6, SEEN); fine = g.noise(p, 13., 4, .6, SEEN); at = g.n('SeparateXYZ', i_0=p).node.outputs; line, lay = g.attr('white'), g.attr('lay'); under = g.math('MAXIMUM', g.step(at[2], low + .35, low + .10), g.mul(g.step(at[0], side + .22, side), g.step(at[2], .9, .5)))
    col = g.mix(g.add(g.mul(mid, .7), g.mul(lay, .3)), *flesh); on = g.mul(line, 1. if state == 'raw' else .75); wet = g.step(g.noise(p, 1.4, 3), .36, .60)
    if browned:   # the heights take the colour of the pan first
        tone = g.add(g.add(g.mul(mid, .55), g.mul(big, .45)), g.add(g.mul(g.attr('height'), .16), g.mul(fine, .10))); col = g.mix(g.step(tone, .42, .66), col, g.ramp(tone, browned)); on = g.mul(on, g.step(tone, .46, .68, 1., .25))
    col = g.mix(on, col, g.mix(mid, *white)); col = g.mix(under, col, g.mix(g.step(g.noise(p, 5., 5, .6), .35, .65), *skin))
    return g.set(Base_Color=col, Roughness=g.add(.30 if state == 'raw' else .42, g.mul(fine, .2)), Coat_Weight=g.mul(wet, coat), Coat_Roughness=.12, Specular_IOR_Level=.45, Subsurface_Weight=.75, Subsurface_Radius=(1., .55, .35), Subsurface_Scale=.16, Normal=g.bump(g.add(mid, g.mul(fine, .35)), .022, .6))


def edges(g, state, which, skin, top, seared):
    """What the knife shows of the skin (which: 1) and of the browned upper side (0 to .5)."""
    q = g.noise(g.place(), 6., 5, .65); return g.mix(g.step(which, .6, .9), g.mix(q, *top) if state == 'raw' else g.ramp(g.add(g.mul(q, .7), g.mul(which, -.3)), seared), g.mix(q, *skin))
