"""What several kinds of meat have in common, for the descriptions in foods/: the cut, the crust, the raw outside, juice, pepper and string."""
from shapes import *
import numpy as np

BEEF = [[35, '#6d1f25'], [90, '#7f282f'], [115, '#95303a'], [125, '#a63f41'], [133, '#ae504c'], [140, '#ad615a'], [147, '#a46d62'], [154, '#956f60'], [163, '#846756'], [178, '#735b4a'], [205, '#5f4c3f']]
BEEF_FAT = [[35, '#cfb6ac'], [110, '#ccb2a2'], [140, '#c2a78c'], [205, '#b59c78']]


def flesh(s, parts, seed, seams={}, cap=None, kernels=(), crust=.11, brown=.25, dark=1., tears=3, **grain_):
    """The maps of a cut. seams: see muscles(). cap: how thick fat lies under the surface at a place, in cm. kernels: lumps of fat (x, z, half length, half height, degrees), from which veins run out.
    mask: fat, second part (bone, skin; empty here), crust that the knife went through. raw and cooked: height, tone (1 is even), how rough it shines. drift: where it cooks sooner or later, about -1 to 1. shield: where fat keeps the heat off.
    brown: over how many cm the browning of the crust dies away in the meat, 0 to 1 as a map.
    A knife leaves a flat wet face: the fibres are drawn by their tone, hardly by their height."""
    which, seam, skin = muscles(s, parts, seams, seed); g = grain(s, parts, which, seed, **grain_); N = lambda f, o, k: fbm([s.X * f, s.Z * f], o, seed + k); r = np.random.default_rng(seed + 7); clear, torn = g['clear'], g['torn']
    n0, n1, n2, n3 = N(.45, 3, 40), N(1.1, 4, 41), N(7, 3, 42), N(26, 2, 43); fat = np.maximum(.85 * seam, g['marbling']); solid = np.zeros_like(fat)
    for x, z, a, b, deg in kernels:
        c, q = np.cos(np.radians(deg)), np.sin(np.radians(deg)); u, v = s.X - x, s.Z - z; d = np.hypot((u * c + v * q) / a, (v * c - u * q) / b) + .75 * n1 + .40 * N(3.2, 3, 44) + .16 * n2; solid = np.maximum(solid, smooth(1.16, .80, d)); skin = np.maximum(skin, .7 * smooth(1.4, 1.1, d))
        for k in range(3):
            t = np.radians(deg + (8, 176, 250)[k] + r.uniform(-14, 14)); far = r.uniform(1.6, 2.6) * (1 if k < 2 else .6); e = np.hypot(u, v); side = -u * np.sin(t) + v * np.cos(t) + (.34 * N(.9, 2, 57 + k) + .015 * n2) * np.minimum(e, 1.6); wide = .040 * (1 + .5 * n1) * np.clip(1 - e / far, 0, 1) ** .7; solid = np.maximum(solid, .85 * smooth(wide + .012, wide * .4, np.abs(side)) * (wide > .004) * (u * np.cos(t) + v * np.sin(t) > 0))
    shield = np.zeros_like(fat); under = np.zeros_like(fat)
    if cap is not None:
        # fat and lean reach into each other in small fingers, with a thin pink skin below
        thick = np.maximum(0, cap(s.X, s.Z)) * np.clip(1 + 1.0 * N(.55, 2, 45) + .2 * N(1.6, 2, 50), .5, 1.6); on = smooth(.02, .09, thick); thick = thick + on * (.055 * N(3.0, 3, 52) + .05 * n2 + .03 * N(15, 2, 53)); solid = np.maximum(solid, smooth(thick + .07, thick - .06, s.out) * on); shield = smooth(.02, .35, thick); d = s.out - thick - .13; under = smooth(.045, .0, np.abs(d)) * on * smooth(-.35, .2, n1 + .4 * n2)
    fat = np.maximum(np.maximum(fat, .97 * solid), .38 * under); lean = 1 - fat
    # fat is made of small lobules with skin between them, brighter and darker
    wx, wz = s.X + .05 * n2, s.Z + .05 * N(7, 3, 54); _, e, i = cells(wx / .24, wz / .17, seed + 46); _, e2, i2 = cells(wx / .085, wz / .07, seed + 47); lobes = solid * (.13 * (i - .5) + .10 * (i2 - .5) - .12 * smooth(.09, .0, e) - .05 * smooth(.12, 0, e2) + .07 * n1)
    uneven = np.clip(1 + 1.0 * N(.8, 3, 55) + .55 * N(2.6, 3, 56), .25, 1.75); edge = s.out / uneven - .05 * n2 - .02 * n3; rim = smooth(crust * 1.45, crust * .55, edge); tan = np.exp(-(np.maximum(edge - crust * .7, 0) / (brown * .5)) ** 1.3) * (1 - .55 * solid)
    # what the knife left: a few long shallow strokes, and small tears between the bundles
    v = s.X * .30 + s.Z * .95 + .018 * s.X ** 2 + .35 * n0; w = v / 1.5 + .4 * n1; stroke = .8 * np.abs((w % 1) * 2 - 1) ** 1.6 * smooth(-.4, .4, N(.35, 2, 48)); rip = np.zeros_like(fat)
    for _ in range(tears): i = r.integers(0, np.sum(s.out > .6)); x, z = s.X[s.out > .6][i], s.Z[s.out > .6][i]; a = np.radians(parts[which[s.out > .6][i]][2]); u, v = (s.X - x) * np.cos(a) + (s.Z - z) * np.sin(a), (s.Z - z) * np.cos(a) - (s.X - x) * np.sin(a) + .10 * n1 + .02 * n2; rip = np.maximum(rip, smooth(1, .2, np.hypot(u / r.uniform(.15, .3), v / .022)))
    gap = smooth(.05, .0, 1 - g['line']) * torn; tone, fibre, line, pillow, own = (g[k] for k in ('tone', 'fibre', 'line', 'pillow', 'own')); damp = smooth(-.30, .35, N(.65, 3, 49)); even = .05 * n1 + .04 * n0; torn = torn * lean
    raw = lean * clear * (.06 * pillow + .04 * fibre + .10 * (1 - line)) + stroke + .5 * fat + .3 * n1 - 2. * rip; cooked = lean * clear * (.05 * pillow + .03 * fibre + .05 * (1 - line)) + stroke + .5 * fat + .4 * n1 + .15 * n2 + torn * (.15 * fibre + .25 * tone - .45 * gap) - 4. * rip
    return dict(mask=(fat, np.zeros_like(fat), rim), shield=shield, brown=tan, drift=np.clip(.12 * n0 + .22 * n1 + .75 * own + .48 * (2 * g['turn'] - 1) + .6 * skin * lean, -1.4, 1.4),
                raw=(raw, 1 + dark * lean * (.26 * own + clear * (.12 * tone + .07 * line - .04 * (1 - pillow)) + (.035 + .05 * clear) * fibre) + even + lobes * .8 + skin * lean * .10 - .30 * rip, .52 - .30 * damp + .05 * n1),
                cooked=(cooked, 1 + dark * lean * (.17 * own + (.35 + .65 * clear) * (.150 * tone - .075 * line - .040 * (1 - pillow)) + (.090 + .08 * clear) * fibre + .035 * n3 + torn * (.07 * fibre - .14 * gap)) + even + lobes + .06 * skin * lean - .40 * rip, .58 - .30 * damp + .06 * n1))


def rough(x, y, z, seed, lump=.17, mid=.085, crack=.055, fine=.035):
    """How far the crust stands out, in cm."""
    f = lambda s, o, k: fbm([v * s for v in (x, y, z)], o, seed + k); return lump * f(.7, 3, 90) + mid * f(2.4, 4, 91) + crack * ridge([v * 3.6 for v in (x, y, z)], 3, seed + 92) + fine * f(9, 3, 93)


def tight(y, at, deep=.07):
    """What string does to the crust: it cuts in at these distances behind the cut, and the meat swells between."""
    return sum(-deep * np.exp(-((y - q) / .12) ** 2) + .5 * deep * np.exp(-((np.abs(y - q) - .55) / .40) ** 2) for q in at)


SEAR = [(.36, (.0042, .0021, .0015)), (.45, (.017, .0068, .0032)), (.55, (.050, .0205, .0088)), (.68, (.098, .0440, .0195))]
GOLD = [(.34, (.012, .0050, .0024)), (.45, (.050, .0190, .0075)), (.56, (.125, .0500, .0170)), (.70, (.240, .1150, .0430))]


def crusted(Mat, dark=SEAR, fat=GOLD, cap=9., flank=-99., oil=.45, depth=.07, size=1.9):
    """The browned outside: mahogany in the hollows, nearly black where it stands out, with blisters, and rendered fat that has run down it. Above the height `cap` and left of `flank` it is fat, which browns to gold. size: how small the patches are. The fat shines in few small spots, the rest is dry."""
    g = Mat('outside'); p = g.place(); big = g.noise(p, .55, 3, .5); mid = g.noise(p, size, 8, .66); fine = g.noise(p, 13., 5, .62); at = g.n('SeparateXYZ', i_0=p).node.outputs; on = g.math('MAXIMUM', g.step(g.add(at[2], g.mul(big, 1.6)), cap + .8, cap + 1.35), g.step(g.add(at[0], g.mul(big, 1.2)), flank + .8, flank + .4)); high = g.attr('height'); blister = g.step(g.n('TexVoronoi', feature='SMOOTH_F1', i_Vector=p, i_Scale=4.2, i_Smoothness=.6), .10, .42, 1., 0.)
    tone = g.add(g.add(g.mul(mid, .72), g.mul(fine, .26)), g.mul(high, -.045)); wet = g.mul(g.step(g.noise(p, 3.4, 5, .6, (1.4, 1.4, .6)), .55, .62), g.step(g.noise(p, .8, 2), .42, .58)); rough = g.add(g.step(fine, .32, .68, .46, .68), g.mul(wet, -.32))
    return g.set(Base_Color=g.mix(g.mul(on, .85), g.ramp(tone, dark), g.ramp(tone, fat)), Roughness=rough, Coat_Weight=g.mul(wet, oil), Coat_Roughness=.16, Specular_IOR_Level=g.add(.12, g.mul(wet, .36)), Normal=g.bump(g.add(g.add(g.mul(mid, .8), g.mul(fine, .42)), g.mul(blister, .5)), depth, 1.))


def fresh(Mat, lean=((.040, .004, .005), (.075, .008, .009), (.12, .022, .019)), fat=(.40, .27, .22), cap=9., flank=-99., marble=0.):
    """The outside before it was in the heat. Fat lies above the height `cap` and left of `flank`: small lobules, with a bluish pink skin over parts of it and a few places where the lean shows through. marble: how much of it shows in the lean, as branching veins."""
    g = Mat('outside'); p = g.place(); big = g.noise(p, .55, 3, .5); mid = g.noise(p, 2.4, 8, .62); fine = g.noise(p, 15., 5, .6); at = g.n('SeparateXYZ', i_0=p).node.outputs; q = g.noise(p, 1.2, 6, .6); on = g.math('MAXIMUM', g.step(g.add(at[2], g.mul(big, 1.6)), cap + .7, cap + 1.1), g.step(g.add(at[0], g.mul(big, 1.2)), flank + .75, flank + .45))
    bent = g.n('VectorMath', operation='ADD', i_0=p, i_1=g.n('VectorMath', operation='SCALE', i_0=g.n('TexNoise', 1, i_Vector=p, i_Scale=2.2, i_Detail=3.), i_3=.35)); lobe = g.n('TexVoronoi', feature='DISTANCE_TO_EDGE', i_Vector=bent, i_Scale=2.9); tint = g.n('SeparateColor', i_0=g.n('TexVoronoi', 1, i_Vector=bent, i_Scale=2.9)).node.outputs[0]; bare = g.step(g.add(g.noise(p, .62, 5, .62), g.mul(tint, .05)), .625, .685); on = g.mul(on, g.math('SUBTRACT', 1., g.mul(bare, .85)))
    if marble:   # veins: where two soft noises cross their middle, broken off in places
        vein = lambda scale, wide, more: g.mul(g.step(g.math('ABSOLUTE', g.add(g.noise(p, scale, 3, .55, (1.5, .8, 1.)), -.5)), 0., wide, 1., 0.), g.step(g.noise(p, 1.1, 3, .6, more), .47, .58)); veins = g.math('MAXIMUM', g.mul(vein(1.1, .016, (1., .8, 1.)), .85), g.mul(vein(2.6, .030, (1.3, 1., .7)), .6)); on = g.math('MAXIMUM', on, g.mul(g.math('MAXIMUM', veins, g.mul(g.step(g.noise(p, 4.2, 4, .55, (1.7, .55, 1.)), .66, .74), .55)), marble))
    skin = g.step(g.noise(p, .8, 5, .6), .44, .58); white = g.ramp(g.add(g.mul(q, .75), g.mul(tint, .25)), [(.36, tuple(v * f for v, f in zip(fat, (.78, .60, .60)))), (.62, fat)]); white = g.mix(g.mul(skin, .60), white, (.27, .150, .165)); white = g.mix(g.step(lobe, 0., .10, .35, 0.), white, (.30, .13, .12))
    return g.set(Base_Color=g.mix(on, g.ramp(mid, list(zip((.3, .55, .75), lean))), white), Roughness=g.step(fine, .3, .7, .45, .60), Subsurface_Weight=.7, Subsurface_Radius=(1., .35, .2), Subsurface_Scale=.14, Specular_IOR_Level=g.add(.15, g.mul(g.mul(skin, on), .2)), Normal=g.bump(g.add(g.add(mid, g.mul(fine, .3)), g.mul(g.mul(g.step(lobe, 0., .22), on), .8)), .026, .8))


def rim(g, state, fat, raw=((.075, .007, .008), (.12, .013, .014)), cap=((.34, .22, .17), (.50, .36, .28))):
    """The crust where the knife went through it. Raw there is none: lean stays lean and fat stays fat."""
    q = g.noise(g.place(), 5., 6, .7)
    if state == 'raw': return g.mix(fat, g.mix(q, *raw), g.mix(q, *cap))
    return g.mix(g.mul(fat, .8), g.ramp(q, [(.35, (.009, .0038, .0024)), (.55, (.038, .0140, .0062)), (.72, (.11, .044, .017))]), g.ramp(q, [(.35, (.020, .0085, .0035)), (.52, (.085, .036, .012)), (.70, (.24, .125, .045))]))


def juice(x, y, seed, middle=-1.7, width=3.5, much=1.):
    """How thick juice stands on the board at the foot of the cut (0 to 1): a flat pool with a round border, and a few drops beside it."""
    n = fbm([x * .50, y * .9], 3, seed); side = smooth(width * 1.25, width * .55, np.abs(x - middle)); edge = -.35 + side * (.85 * much + 1.15 * n + .35 * np.exp(-((x - middle + .9) / 1.6) ** 2)); t = smooth(-.02, .34, y + edge + .05 * fbm([x * 3, y * 3], 2, seed + 1)) * smooth(.9, .3, y) * smooth(0, .15, side); r = np.random.default_rng(seed)
    for _ in range(9): a, b, c = middle + r.normal(0, width * .7), -r.uniform(.9, 2.6), r.uniform(.04, .15); t = np.maximum(t, smooth(1, .2, np.hypot(x - a, (y - b) * 1.1) / c) * .55)
    return t


def season(b, v, out, pepper=700, corn=420, crumbs=46, area=360):
    """Cracked pepper of clearly different sizes, half sunk in the crust, crumbs of the crust, and a few on the board."""
    up = v[8:area:3, ::5][(out[8:area:3, ::5, 1] > .15)]; dark = b.plain('pepper', (.014, .009, .006), .55); pale = b.plain('husk', (.055, .036, .021), .7); low = [0, 0, 1]
    r = np.random.default_rng(9); thick = smooth(-.25, .45, fbm([up[:, 0] * .8, up[:, 1] * .8], 3, 77)); up = up[r.uniform(0, 1, len(up)) < .12 + .88 * thick]   # a hand strews in drifts
    b.scatter(up - np.multiply(low, .008), pepper, .020, dark, 1, spread=.45); b.scatter(up - np.multiply(low, .018), pepper // 5, .046, dark, 6); b.scatter(up - np.multiply(low, .028), pepper // 16, .078, dark, 7, .8); b.scatter(up - np.multiply(low, .012), corn, .025, pale, 2, .7, spread=.45)
    r = np.random.default_rng(4); on = np.stack([r.uniform(-8, 6, 400), r.uniform(-3.2, .5, 400), np.full(400, float(v[..., 2].min()) + .015)], 1); b.scatter(on, crumbs, .028, b.plain('crumb', (.03, .014, .008), .6), 5, spread=.5)


def tie(b, v, out, at, raw=False, knot=-4.4):
    """Kitchen string around the piece at these distances behind the cut, soaked with fat and browned on top. The crust must give way there, see tight()."""
    g = b.Mat('string'); q = g.noise(g.place(), 2.2, 6, .7); g.set(Base_Color=g.ramp(q, [(.35, (.42, .36, .28)), (.65, (.62, .55, .45))] if raw else [(.34, (.020, .0085, .0040)), (.48, (.085, .040, .017)), (.60, (.20, .115, .055)), (.72, (.31, .20, .11))]), Roughness=.75, Coat_Weight=.0 if raw else .3, Coat_Roughness=.35)
    for k, y in enumerate(at): b.twine(v, out, int(np.argmin(np.abs(v[:, len(v[0]) // 4, 1] - y))), g, knot=knot if k == 0 else None)
