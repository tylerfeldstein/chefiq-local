"""Breast of turkey and chicken, for the descriptions in foods/: pale meat with fine fibres, the skin around it with a little fat below, raw or browned."""
from meat import *

BIRD_FAT = [[35, '#e6c9ba'], [120, '#e4c8b4'], [150, '#e6d3b8'], [205, '#d8c29c']]
UNDER = [[35, '#e8cda6'], [115, '#e2c294'], [150, '#d9b67c'], [205, '#c79c5c']]   # the fat between skin and meat
SEEN = (1., .45, 1.)   # the upper side is seen at a flat angle: what should look round is drawn out to the back


def skinned(z, x, y, seed, low): return smooth(low - .12, low + .12, z + .35 * fbm([x * .6 + 3, y * .6], 2, seed + 120))


def threads(s, poles, which, seed, wide=.26):
    """Long fibres of white meat. They fan out from a far point, one for each muscle: (x, z). Gives streaks (-1 to 1), bundles (-1 to 1), and the places between bundles where cooked meat comes apart."""
    streak, tone, open_ = (np.zeros(s.shape, F) for _ in range(3)); wx, wz = (.16 * fbm([s.X * .55, s.Z * .55], 3, seed + k) + .010 * fbm([s.X * 5, s.Z * 5], 3, seed + k + 1) for k in (140, 142)); clear = .45 + .55 * smooth(-.3, .3, fbm([s.X * .7, s.Z * .9], 3, seed + 146))
    for n, (px, pz) in enumerate(poles):
        m = (which == n) & (s.out > -.3)
        if not m.any(): continue
        x, z = (s.X + wx)[m] - px, (s.Z + wz)[m] - pz; r = np.hypot(x, z); far = np.hypot(px + 2, pz); V = np.arctan2(z, -x) * far; U = r; k = seed + 150 + n * 40
        _, e, i = cells(U / 2.6, V / wide, k, .95); _, e2, i2 = cells(U / 1.5, V / (wide * .34), k + 3, .95)
        streak[m] = .62 * fbm([U / 1.1 + 5 * i, V / .055], 3, k + 6) + .5 * fbm([U / .45 + 3 * i2, V / .022], 2, k + 9); tone[m] = .55 * (2 * i - 1) + .45 * (2 * i2 - 1); open_[m] = smooth(.13, .02, e) * smooth(.30, .75, i + .5 * fbm([U * .9, V * 1.3], 2, k + 12)) + .35 * smooth(.10, .0, e2)
    return streak * clear, tone * clear, open_ * clear


def breast(s, parts, seed, seams={}, poles=((13, -7),), skin=.13, low=-1.5, under=.10, brown=.5, wide=.26):
    """Pale meat with skin instead of a crust: `skin` cm thick above the height `low`, below it up to twice `under` cm of fat. In the skin the map of the fat says how far outside a place lies (1 is the surface), for rim()."""
    N = lambda f, o, q: fbm([s.X * f, s.Z * f], o, seed + q); which, seam, _ = muscles(s, parts, seams, seed, .35, .03); streak, tone, gap = threads(s, poles, which, seed, wide); n0, n1, n2, n3 = N(.45, 3, 40), N(1.1, 4, 41), N(7, 3, 42), N(26, 2, 43)
    on = skinned(s.Z, s.X, 0 * s.X, seed, low); thick = np.maximum(.028, on * skin * np.clip(1 + .8 * N(1.1, 3, 121) + .25 * N(5, 2, 122), .55, 1.8)); rim = smooth(thick + .018, thick - .018, s.out)
    layer = on * under * np.clip(.55 + 2.4 * N(.7, 3, 123) + .5 * N(3, 2, 124), 0, 2.2); d = s.out - thick + .02 * N(9, 2, 125); extra = smooth(layer + .03, layer * .5, d) * smooth(.0, .03, layer); lean = 1 - extra
    split = smooth(.35, .9, seam) * smooth(-.35, .15, N(.8, 2, 126)); tan = np.exp(-(np.maximum(s.out - thick, 0) / (brown * .5 * np.clip(1 + N(1.2, 3, 127), .3, 2))) ** 1.2)   # when it is cooked the muscles part a little
    fat = np.where(s.out < thick, np.clip(1 - s.out / thick, 0, 1), np.maximum(.75 * seam, .30 * smooth(.45, .9, streak) * smooth(-.1, .4, n1)) * lean); damp = smooth(-.30, .35, N(.65, 3, 49)); v = (s.X * .3 + s.Z * .95 + .35 * n0) / 1.5 + .4 * n1; stroke = .8 * np.abs((v % 1) * 2 - 1) ** 1.6 * smooth(-.4, .4, N(.35, 2, 48))
    return dict(mask=(fat, extra, rim), brown=.6 * tan, drift=np.clip(.2 * n0 + .3 * n1 + .5 * tone, -1.4, 1.4),
                raw=(stroke + lean * (.22 * streak + .12 * tone - .15 * gap) + .6 * n1, 1 + lean * (.070 * streak + .075 * tone - .11 * gap) + .12 * n1 + .08 * n0, .36 - .24 * damp + .05 * n1),
                cooked=(stroke + lean * (.55 * streak + .45 * tone - 1.7 * gap) + .3 * n1 - 2.6 * split, 1 + lean * (.135 * streak + .115 * tone - .32 * gap) + .07 * n1 + .05 * n0 + .02 * n3 - .34 * split, .60 - .26 * damp + .06 * n1))


def bumps(x, y, z, seed, low, lump=.10, wrinkle=.05, blister=0., pore=.018, gap=.30):
    """How far the skin stands out: soft lumps, wrinkles across, the bumps where the feathers were, and blisters."""
    on = skinned(z, x, y, seed, low); w = [x + .12 * fbm([x * 1.2, y * 1.2], 2, seed + 130), y + .12 * fbm([x * 1.2, y * 1.2 + 9], 2, seed + 131)]; h = lump * fbm([v * .6 for v in (x, y, z)], 3, seed + 132) + wrinkle * ridge([x * .9 + .4 * y, y * .8, z * 1.1], 3, seed + 133)
    d, _, i = cells(w[0] / gap, (w[1] + z * .8) / gap, seed + 134, .55); h = h + pore * smooth(.34, .05, d) * (.5 + i)
    if blister: d, _, i = cells(w[0] / .55, (w[1] + z * .8) / .55, seed + 135, .95); h = h + blister * np.sqrt(np.clip(1 - (d / (.18 + .34 * i)) ** 2, 0, 1)) * (i > .35) * smooth(-.25, .2, fbm([x * .8, y * .8], 2, seed + 136))
    return .04 * fbm([v * 1.6 for v in (x, y, z)], 3, seed + 137) * (1 - on) + on * (.06 + h)


ROASTED = [(.30, (.030, .0075, .0020)), (.42, (.105, .0290, .0060)), (.53, (.250, .0860, .0165)), (.64, (.410, .1750, .0400)), (.78, (.560, .3000, .0900))]


def roasted(Mat, low, tones=ROASTED, dark=0., coat=.8, meat=((.30, .16, .075), (.52, .36, .21))):
    """Browned skin: amber where it lies low, deeper brown on the heights and in patches, smooth and shining with fat. Below the height `low` bare meat."""
    g = Mat('outside'); p = g.place(); big = g.noise(p, .42, 3, .55); mid = g.noise(p, 1.3, 5, .52, SEEN); fine = g.noise(p, 9., 4, .6, SEEN); at = g.n('SeparateXYZ', i_0=p).node.outputs; high = g.attr('height'); on = g.step(g.add(at[2], g.mul(big, .3)), low, low + .35)
    # the top is nearer to the heat than the sides
    tone = g.add(g.add(g.add(g.mul(big, .45), g.mul(mid, .47)), g.mul(fine, .08)), g.add(g.mul(high, -.050), .06 - dark)); tone = g.add(tone, g.mul(g.step(at[2], .5, 3.4), -.06)); wet = g.step(g.noise(p, 1.6, 3, .55), .36, .58)
    return g.set(Base_Color=g.mix(on, g.mix(mid, *meat), g.ramp(tone, tones)), Roughness=g.add(.34, g.mul(fine, .16)), Coat_Weight=g.mul(g.mul(wet, on), coat), Coat_Roughness=.10, Specular_IOR_Level=.45, Subsurface_Weight=.25, Subsurface_Radius=(1., .45, .15), Subsurface_Scale=.08, Normal=g.bump(g.add(g.mul(mid, .4), g.mul(fine, .18)), .035, .7))


def pale(Mat, low, skin=((.58, .36, .25), (.74, .54, .41)), blush=(.60, .27, .20), meat=((.42, .16, .13), (.55, .26, .21))):
    """Raw skin: cream, thin enough that the pink meat shows through, moist."""
    g = Mat('outside'); p = g.place(); big = g.noise(p, .7, 4, .6); mid = g.noise(p, 2.6, 6, .6, SEEN); fine = g.noise(p, 14., 4, .6, SEEN); at = g.n('SeparateXYZ', i_0=p).node.outputs; high = g.attr('height'); on = g.step(g.add(at[2], g.mul(big, .3)), low, low + .35)
    col = g.mix(g.step(mid, .35, .68), *skin); col = g.mix(g.mul(g.step(big, .42, .62), .55), col, blush); col = g.mix(g.step(high, .6, 2.2, 0., .35), col, (.80, .66, .50))
    return g.set(Base_Color=g.mix(on, g.mix(mid, *meat), col), Roughness=g.add(.34, g.mul(fine, .2)), Coat_Weight=.35, Coat_Roughness=.2, Specular_IOR_Level=.45, Subsurface_Weight=.8, Subsurface_Radius=(1., .5, .3), Subsurface_Scale=.16, Normal=g.bump(g.add(mid, g.mul(fine, .3)), .02, .6))


TIGHT = [(.30, (.40, .215, .085)), (.42, (.50, .30, .135)), (.53, (.58, .39, .20)), (.64, (.64, .47, .27)), (.78, (.70, .55, .36))]   # the skin when it has drawn tight: its fat shines through, yellow


def cut_skin(g, state, out, tones=ROASTED):
    """The skin where the knife went through it. out: 1 at the surface, 0 at the meat."""
    q = g.noise(g.place(), 6., 5, .65)
    if state == 'raw': return g.mix(g.add(g.mul(out, .6), g.mul(q, .4)), (.62, .42, .30), (.72, .56, .42))
    return g.ramp(g.add(g.mul(g.math('SUBTRACT', 1., out), .52), g.mul(q, .42)), [(.14, tones[1][1]), (.40, tones[2][1]), (.72, tones[3][1])])


def herbs(b, v, out, many=150, bits=130):
    """Thyme and cracked pepper on the skin, some of it fallen on the board."""
    up = v[10:330:3, ::5][(out[10:330:3, ::5, 1] > .25)]; r = np.random.default_rng(12); up = up[r.uniform(0, 1, len(up)) < .08 + .92 * smooth(-.1, .5, fbm([up[:, 0] * .9, up[:, 1] * .7], 3, 78))]; low = [0, 0, float(v[..., 2].min()) + .012]
    b.scatter(up, many, .034, b.plain('thyme', (.050, .058, .016), .6), 3, .45, 3.2, .3); b.scatter(up - np.array([0, 0, .01]), bits, .026, b.plain('pepper', (.016, .010, .006), .55), 5, spread=.4)
    on = np.stack([r.uniform(-7, 5, 300), r.uniform(-2.6, -.3, 300), np.zeros(300)], 1) + low; b.scatter(on, 9, .030, b.plain('leaf', (.055, .062, .018), .6), 8, .45, 3.2, .3)
