"""Bread: a loaf with an open crumb and a dark golden crust, slashed on top. Cold it is dough: smooth, pale and a little damp, with few small bubbles."""
from meat import *

SEED = 12; BAND = 1.2; DEEP = 9.; ROUND = .5; UNEVEN = .10; RELIEF = (.012, .012); GLOW = .38; MOIST = .12; BULGE = .03; SPARK = 0.; RINGS = 380; BROWNS = [95, 165]; THROUGH = [150, 185]; QUALITY = 71
OUTLINE = [(-7.9, -.95), (-7.75, .35), (-6.9, 1.55), (-5.4, 2.4), (-3.6, 2.85), (-1.9, 3.02), (-.3, 2.86), (1.4, 2.42), (2.9, 1.65), (3.9, .7), (4.2, -.35), (4.0, -1.4), (3.3, -2.15), (1.8, -2.42), (-1.5, -2.46), (-5, -2.45), (-6.9, -2.2), (-7.65, -1.7)]
AVERAGE = {'raw': (.52, .42, .26), 'cooked': (.62, .48, .27), 'done': (.62, .48, .27)}
LEAN = [[35, '#cbb798'], [100, '#cfba99'], [135, '#d2bb95'], [160, '#ddc59d'], [190, '#e4cda7'], [210, '#e2c9a0']]; FAT = [[35, '#c2ad8c'], [120, '#c3ac88'], [160, '#c9a775'], [205, '#c99f68']]   # FAT: the walls inside the bubbles, thin and glassy
TURNS = [128, 188]; SHINE = 2.; STILL = 205; LINE = 180
SLASH = 3.1


def bubbles(s, sizes, most, seed, wild=.13):
    """Round and stretched bubbles of several sizes: how deep they go in (cm) and how far a place lies inside one (0 to 1)."""
    deep = np.zeros(s.shape, F); inside = np.zeros(s.shape, F); w = [fbm([s.X * .8, s.Z * .8], 3, seed + k) for k in (1, 2)]; q = [fbm([s.X * 2.6, s.Z * 2.6], 2, seed + k) for k in (3, 4)]; open_ = .74 + .55 * fbm([s.X * .45 + 3, s.Z * .6], 2, seed + 5) + .20 * smooth(-1.6, 1.4, s.Z)
    clear = smooth(.12, .5, np.abs(s.Z - .05 * (s.X + .4))) + (s.X < -4.6)   # no large ones where the needle lies
    for k, (size, share) in enumerate(sizes):
        x, z = s.X + .30 * w[0] + size * wild * q[0], (s.Z + .30 * w[1] + size * wild * q[1]) * 1.3; near, _, i = cells(x / size, z / size, seed + 10 * k); r = size * (.10 + .37 * i) * np.clip(open_, .4, 1.15) * smooth(.08, .12 + size, s.out) * (np.minimum(clear, 1) if size > .3 else 1) * (i > 1 - share); d = near * size / np.maximum(r, 1e-4); b = np.sqrt(np.clip(1 - d * d, 0, 1)); deep = np.maximum(deep, b * np.minimum(r, .33) * most); inside = np.maximum(inside, smooth(1., .55, d) * (r > .012))
    return deep, inside


def cut(s):
    N = lambda f, o, k: fbm([s.X * f, s.Z * f], o, SEED + k); n1, n2, n3 = N(1.1, 3, 41), N(5, 4, 42), N(24, 3, 43); edge = s.out / np.clip(1 + .5 * N(.9, 3, 55), .6, 1.6) - .03 * n2; crust_ = .135 + .05 * smooth(-1.6, -2.4, s.Z); rim_ = smooth(crust_ * 1.25, crust_ * .7, edge); tan = np.exp(-(np.maximum(edge - crust_ * .7, 0) / .16) ** 1.2) * .8
    big, in_ = bubbles(s, ((1.5, .55), (.85, .60), (.46, .65), (.25, .75), (.15, .8)), 1., SEED + 100); tiny, dots = bubbles(s, ((.095, .9),), .8, SEED + 200); few, spots = bubbles(s, ((.62, .15), (.33, .20), (.17, .22)), .34, SEED + 300, .03); zero = np.zeros(s.shape, F); web = (1 - in_) * n3
    return dict(mask=(np.maximum(in_ * .9, .5 * dots), zero, rim_), brown=tan, drift=.6 * n1,
                raw=(.5 * n1 + .15 * n2 + .02 * n3 - 1.5 * few, 1 + .035 * n1 + .015 * n2 + .01 * n3 - .08 * spots, .20 + .12 * n1), cooked=(-4 * tiny + .35 * web - 1.2 * big + .25 * n2, 1 + .04 * n1 + .05 * n2 + .06 * web - .13 * in_ - .13 * dots * (1 - in_), .84 - .28 * in_ + .05 * n1), dent=(few, big + tiny * .6))


def crust(x, y, z):
    """Blisters, and slashes that have opened in the oven: a hollow with one side torn up."""
    d = (y + .42 * x + .25 * fbm([x * .6, y * .6], 2, 7)) % SLASH - SLASH / 2; top = smooth(.7, 1.5, z); ear = -.34 * smooth(.50, .18, np.abs(d)) + .17 * np.exp(-((d + .62) / .15) ** 2) + .05 * np.exp(-((d - .60) / .2) ** 2); return rough(x, y, z, SEED, .08, .035, .012, .014) + top * smooth(.5, 1.1, y) * ear


def side(state, Mat):
    g = Mat('outside'); p = g.place(); mid = g.noise(p, 1.3, 6, .6); fine = g.noise(p, 12., 6, .65); grit = g.noise(p, 40., 3, .6); high = g.attr('height'); at = g.n('SeparateXYZ', i_0=p).node.outputs
    flour = g.mul(g.step(g.add(g.noise(p, .75, 4, .6), g.mul(grit, .35)), .62, .80), g.step(at[2], -.5, 1.6))
    if state == 'raw': return g.set(Base_Color=g.mix(g.mul(flour, .8), g.ramp(mid, [(.3, (.50, .39, .25)), (.7, (.60, .48, .33))]), (.74, .70, .62)), Roughness=.62, Subsurface_Weight=.6, Subsurface_Radius=(1., .7, .4), Subsurface_Scale=.12, Specular_IOR_Level=.25, Normal=g.bump(g.add(mid, g.mul(fine, .35)), .03, .8))
    low = g.step(high, -2.6, -1.0, 1., 0.); tone = g.add(g.add(g.mul(mid, .75), g.mul(fine, .25)), g.mul(g.step(high, -1., 1.8), -.16)); golden = g.ramp(tone, [(.26, (.030, .0095, .0035)), (.38, (.095, .0310, .0095)), (.50, (.210, .0830, .0245)), (.64, (.38, .185, .064))]); torn = g.ramp(fine, [(.35, (.36, .185, .066)), (.65, (.56, .36, .165))])
    return g.set(Base_Color=g.mix(g.mul(flour, .38), g.mix(low, golden, torn), (.62, .54, .42)), Roughness=g.add(g.step(fine, .3, .7, .42, .60), g.mul(flour, .25)), Specular_IOR_Level=.38, Normal=g.bump(g.add(g.add(mid, g.mul(fine, .6)), g.mul(g.mul(low, fine), 1.2)), .05, 1.))


def set_(Mat):
    """The skin has dried and is just taking its first colour."""
    g = side('raw', Mat); q = g.noise(g.place(), 1.6, 5, .6); c = g.b.inputs['Base Color'].links[0].from_socket; return g.set(Base_Color=g.mix(g.step(q, .40, .66, .25, .85), c, (.58, .36, .15)), Roughness=.6, Subsurface_Weight=.3)


YOUNG = .45


def rim(g, state, fat):
    q = g.noise(g.place(), 6., 5, .7); return g.ramp(q, [(.3, (.50, .41, .26)), (.7, (.58, .48, .31))] if state == 'raw' else [(.34, (.085, .028, .008)), (.52, (.21, .083, .024)), (.70, (.38, .185, .062))])


wet = lambda x, y: x * 0


def dress(state, v, out, b):
    r = np.random.default_rng(3); on = np.stack([r.uniform(-8.5, 6, 900), r.uniform(-2.8, .8, 900) ** 1, np.full(900, float(v[..., 2].min()) + .012)], 1); b.scatter(on, 1500, .010, b.plain('flour', (.66, .62, .54), .9), 1, .6, spread=.5)
    if state != 'raw': b.scatter(on, 110, .034, b.plain('crumb', (.60, .43, .21), .9), 5, .8, spread=.55); b.scatter(on, 60, .042, b.plain('flake', (.21, .085, .026), .5), 6, .35, spread=.5)
