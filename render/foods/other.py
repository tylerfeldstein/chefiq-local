"""Something else: a plain block of a fine even mass, browned a little outside. It must not look like any food that has its own picture."""
from meat import *

SEED = 90; BAND = 1.5; DEEP = 9.; ROUND = .86; FLAT = True; UNEVEN = .05; RELIEF = (.008, .010); GLOW = .16; MOIST = .45; BULGE = .03; SPARK = .5; BROWNS = [90, 160]
OUTLINE = [(-7.85, -1.6), (-7.88, 0.), (-7.78, 1.55), (-7.45, 2.05), (-6.8, 2.28), (-4.5, 2.36), (-1.5, 2.42), (1.5, 2.36), (3.2, 2.26), (3.82, 2.02), (4.1, 1.45), (4.18, 0.), (4.15, -1.5), (3.95, -2.05), (3.4, -2.28), (1.2, -2.32), (-2, -2.32), (-5, -2.32), (-7.1, -2.28), (-7.65, -2.05)]
AVERAGE = {'raw': (.30, .19, .14), 'cooked': (.34, .21, .14), 'done': (.30, .18, .11)}
LEAN = [[35, '#957a6a'], [100, '#9c806e'], [130, '#a38772'], [155, '#a68b74'], [180, '#9f8268'], [205, '#8f7156']]; FAT = [[35, '#ae9c89'], [110, '#b8a58e'], [150, '#c2ad93'], [205, '#b39a78']]
TURNS = [105, 150]; SHINE = 3.; STILL = 145; LINE = 140; QUALITY = 84


def cut(s):
    N = lambda f, o, k: fbm([s.X * f, s.Z * f], o, SEED + k); n0, n1, n2, n3 = N(.5, 3, 40), N(1.2, 4, 41), N(7, 3, 42), N(28, 3, 43); wx, wz = s.X + .05 * n2, s.Z + .05 * N(7, 3, 44); lean = 1.
    d1, e1, i1 = cells(wx / .21, wz / .17, SEED + 1); d2, e2, i2 = cells(wx / .085, wz / .075, SEED + 4); d3, _, i3 = cells(wx / .42, wz / .36, SEED + 7); d4, _, i4 = cells(wx / .5, wz / .5, SEED + 11)
    fat = np.maximum(.62 * (i1 > .90) * smooth(.60, .28, d1 + .16 * n2), .5 * (i2 > .92) * smooth(.60, .28, d2 + .16 * n3)); dark = (i3 > .86) * smooth(.24, .12, d3 / (.6 + .6 * i3)); void = (i4 > .80) * smooth(.15, .09, d4 / (.4 + .7 * rand(np.round(i4 * 9999).astype(int), seed=3))) * smooth(.2, .4, s.out)
    edge = s.out / np.clip(1 + .8 * N(.9, 3, 55), .5, 1.7) - .03 * n2; rim_ = smooth(.095, .035, edge); tan = np.exp(-(np.maximum(edge - .05, 0) / .13) ** 1.3)
    line = smooth(.10, .0, e1); tone = 1 + .07 * (i1 - .5) + .08 * (i2 - .5) - .04 * line + .05 * n1 + .05 * n2 + .03 * n3 - .22 * dark
    return dict(mask=(fat, s.X * 0, rim_), brown=tan, drift=.35 * n0 + .4 * n1, raw=(.35 * n1 + .10 * n2 - .12 * line - 2. * void, tone - .25 * void, .30 + .12 * n1), cooked=(.35 * n1 + .22 * n2 + .08 * n3 - .30 * line - 3. * void, tone - .03 * line - .34 * void, .42 + .12 * n1), dent=(.05 * void, .09 * void))


crust = lambda x, y, z: rough(x, y, z, SEED, .05, .03, .02, .02)


def side(state, Mat):
    g = Mat('outside'); p = g.place(); mid = g.noise(p, 1.6, 7, .62); fine = g.noise(p, 11., 5, .62); raw = state == 'raw'
    return g.set(Base_Color=g.ramp(g.add(g.mul(mid, .75), g.mul(fine, .25)), [(.34, (.235, .148, .112)), (.66, (.335, .222, .172))] if raw else [(.34, (.050, .0220, .0095)), (.48, (.115, .0530, .0225)), (.66, (.23, .125, .058))]), Roughness=g.step(fine, .3, .7, .42, .62), Subsurface_Weight=.5 if raw else 0., Subsurface_Scale=.1, Specular_IOR_Level=.30, Coat_Weight=0. if raw else .15, Coat_Roughness=.25, Normal=g.bump(g.add(mid, g.mul(fine, .6)), .045, .9))


def rim(g, state, fat):
    q = g.noise(g.place(), 5., 5, .7); return g.ramp(q, [(.35, (.25, .16, .12)), (.65, (.335, .222, .172))] if state == 'raw' else [(.35, (.055, .024, .010)), (.55, (.12, .056, .024)), (.72, (.21, .115, .054))])


wet = lambda x, y: x * 0
