"""Bone-in ham: cured meat that stays pink at every temperature, several muscles around the round thigh bone, white fat and a scored rind with cloves, which the glaze turns dark and shiny."""
from bones import *

SEED = 52; BAND = 1.6; DEEP = 8.5; ROUND = .50; UNEVEN = .13; RELIEF = (.007, .006); GLOW = .18; MOIST = .7; BULGE = .12; JUICE = (.070, .026, .011)
OUTLINE = [(-7.75, -.3), (-7.35, 1.3), (-6.1, 2.55), (-4.0, 3.1), (-1.4, 3.05), (1.0, 2.6), (2.9, 1.8), (3.95, .75), (4.15, -.4), (3.6, -1.6), (2.2, -2.3), (-.4, -2.55), (-3.4, -2.6), (-5.9, -2.4), (-7.3, -1.6)]
MUSCLES = [(-4.6, .5, 25, 1.4, .15), (-3.4, -2.2, -20, .7, .30), (.2, -1.6, 15, .8, .20), (1.9, .9, -40, 1.0, .15), (-1.4, 2.0, 70, .6, .25)]; SEAMS = {(0, 1): .07, (0, 4): .09, (1, 2): .06, (3, 4): .08}
AVERAGE = {'raw': (.42, .17, .16), 'cooked': (.44, .17, .15), 'done': (.36, .15, .12)}
LEAN = [[35, '#ae666d'], [90, '#b86d71'], [120, '#c37577'], [145, '#c77b79'], [165, '#bd7974'], [185, '#ae716c'], [205, '#9e6963']]
FAT, EXTRA, TURNS = [[35, '#e2d0c2'], [110, '#dcc7b2'], [140, '#d2b995'], [205, '#c3a479']], BONE, [120, 165]; SHINE = 3.; STILL = 135; LINE = 140
GAP = 1.45   # between the cuts in the rind


def lattice(x, y, z):
    """The two directions of the cuts in the rind, as numbers that count diamonds. Measured around the piece, so that they run on down its sides."""
    around = 3.4 * np.arctan2(x + 1.6, z + 2.2); return (around + .9 * y) / GAP, (around - .9 * y) / GAP


def crust(x, y, z):
    a, b = lattice(x, y, z); bend = .06 * fbm([x * .9, y * .9, z * .9], 2, SEED + 95); near = lambda v: np.abs((v + bend) % 1 - .5) * GAP * .75; d = np.minimum(near(a), near(b)); top = smooth(-1.2, .2, z)
    return rough(x, y, z, SEED, .08, .03, .010, .015) + top * (.13 * smooth(.04, .40, d) - .19 * smooth(.15, .04, d))


def cut(s):
    m = flesh(s, MUSCLES, SEED, SEAMS, marble=.05, fine=.12, crust=.10, brown=.30, dark=.8, tears=1, cap=lambda x, z: .10 + .42 * smooth(-.6, 1.6, z - .10 * x) * smooth(4.2, 1.5, x))
    return sawn(s, m, round_(s, -1.75, 1.32, .84, .66, SEED + 5), SEED + 6, .17, .40)


def glazed(Mat, state):
    """The rind: before the oven amber from the smoke, with white fat in the cuts; later sugar that has run into the cuts and turned to dark amber, nearly black on the edges."""
    g = Mat('outside'); p = g.place(); n = g.noise(p, 1.5, 7, .6); big = g.noise(p, .5, 3, .5); fine = g.noise(p, 12., 4, .6); h = g.attr('height'); at = g.n('SeparateXYZ', i_0=p).node.outputs[2]; deep = g.step(h, -1.0, .25, 1., 0.); low = g.step(g.add(at, big), -.6, .6, 1., 0.)
    if state == 'raw':
        c = g.ramp(g.add(g.mul(n, .7), g.mul(big, .3)), [(.36, (.40, .155, .070)), (.50, (.50, .235, .115)), (.64, (.60, .34, .20))]); c = g.mix(g.mul(low, .7), c, (.46, .17, .12)); c = g.mix(g.mul(deep, .85), c, (.68, .50, .40)); return g.set(Base_Color=c, Roughness=g.step(fine, .3, .7, .34, .52), Specular_IOR_Level=.4, Subsurface_Weight=.5, Subsurface_Radius=(1., .5, .3), Subsurface_Scale=.12, Normal=g.bump(g.add(n, g.mul(fine, .3)), .03, .7))
    t = g.add(g.add(g.mul(n, .42), g.mul(fine, .10)), g.add(g.mul(h, -.045), g.mul(big, .46))); c = g.ramp(t, [(.34, (.028, .0075, .0030)), (.44, (.092, .0210, .0056)), (.54, (.205, .0540, .0105)), (.66, (.36, .130, .027))]); c = g.mix(g.mul(deep, .90), c, (.66, .38, .15)); wet = g.step(g.noise(p, 1.9, 4, .55), .36, .54)
    return g.set(Base_Color=c, Roughness=g.add(.42, g.mul(wet, -.12)), Coat_Weight=g.mul(wet, .9), Coat_Roughness=.09, Specular_IOR_Level=.45, Subsurface_Weight=.25, Subsurface_Radius=(1., .35, .12), Subsurface_Scale=.10, Normal=g.bump(g.add(n, g.mul(fine, .3)), .035, .6))


side = lambda state, Mat: glazed(Mat, state); YOUNG = .5


def set_(Mat):
    """The sugar has melted and runs, the rind takes its colour."""
    g = glazed(Mat, 'raw'); c = g.b.inputs['Base Color'].links[0].from_socket; r = g.n('SeparateColor', i_0=c).node.outputs; return g.set(Base_Color=g.n('CombineColor', i_0=g.mul(r[0], .86), i_1=g.mul(r[1], .66), i_2=g.mul(r[2], .46)), Coat_Weight=.9, Coat_Roughness=.10, Subsurface_Weight=.35)
rim = lambda g, state, fat, crust=rim: crust(g, state, fat, raw=((.32, .11, .11), (.42, .16, .15)))
wet = lambda x, y: juice(x, y, 65, -1.6, 3.6, .7)


def dress(state, v, out, b):
    """A clove where two cuts cross."""
    u = v[6:300, :]; o = out[6:300, :]; a, c = lattice(u[..., 0], u[..., 1], u[..., 2]); i, j = np.round(a - .5), np.round(c - .5); miss = np.hypot(a - .5 - i, c - .5 - j); g = b.plain('clove', (.030, .014, .008), .6); r = np.random.default_rng(8); heads, stars = [], []
    for k in {(int(p), int(q)) for p, q in zip(i[miss < .1], j[miss < .1])}:
        w = np.where((i == k[0]) & (j == k[1]), miss, 9.); at = np.unravel_index(np.argmin(w), w.shape); p, n = u[at], np.array([o[at][0], 0, o[at][1]])
        if w[at] > .1 or n[2] < .1 or p[1] < .35: continue
        heads.append(p + n * .13); e = np.array([0, 1., 0]); f = np.cross(n, e); t = r.uniform(0, 1.6)
        for q in range(4): stars.append(np.array([p + n * .02, p + n * .09 + .05 * (np.cos(t + q * 1.571) * e + np.sin(t + q * 1.571) * f), p + n * .12 + .125 * (np.cos(t + q * 1.571) * e + np.sin(t + q * 1.571) * f)]))
    b.scatter(np.array(heads), len(heads) * 3, .070, b.plain('bud', (.075, .036, .018), .7), 3, spread=.08); b.tube(stars, .034, g, 7)
