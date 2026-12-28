"""Pork shoulder: a thick block of several muscles with much fat between them and the blade bone in it, rubbed and smoked. Hot enough, it falls into coarse strands."""
from strands import *

SEED = 67; BAND = 1.5; DEEP = 8.; ROUND = .5; UNEVEN = .30; RELIEF = (.012, .030); GLOW = .17; MOIST = .55; BROWNS = [85, 165]; THROUGH = [180, 203]
OUTLINE = [(-7.8, -.5), (-7.75, 1.0), (-6.9, 2.25), (-5.1, 2.85), (-2.9, 2.95), (-.7, 2.75), (1.5, 2.5), (3.2, 1.9), (4.05, .9), (4.2, -.2), (3.85, -1.35), (2.9, -2.15), (.8, -2.42), (-2, -2.45), (-5, -2.45), (-6.9, -2.1), (-7.6, -1.4)]
MUSCLES = [(-4.0, .4, 24, 1.5, .85), (-.2, 1.9, -14, .8, .9), (1.9, .2, 38, 1.0, .75), (-1.6, -2.0, 6, .7, .9), (-6.9, -1.6, 62, .4, .6), (3.6, 1.6, -40, .3, .7)]; SEAMS = {(0, 1): .20, (0, 3): .17, (1, 2): .13, (2, 3): .12, (0, 4): .15, (0, 2): .10, (1, 5): .10}
BONE = (.75, -1.38, 1.75, .40, 9)   # the blade: place, half length and height, degrees
AVERAGE = {'raw': (.34, .085, .085), 'cooked': (.40, .20, .14), 'done': (.30, .17, .10)}
LEAN = [[35, '#9c5253'], [100, '#a55d5b'], [122, '#ad6a62'], [138, '#ab7f72'], [148, '#a98b7a'], [162, '#9e8370'], [180, '#91745f'], [205, '#80634c']]; FAT = [[35, '#d3bdb2'], [110, '#d0b9aa'], [140, '#c9b49c'], [170, '#bba286'], [205, '#a88d6d']]
EXTRA = [[35, '#c9b3a6'], [120, '#c8b39f'], [160, '#b5a48a'], [205, '#9c8a70']]
TURNS = [142, 198]; SHINE = 4.6; STILL = 192; LINE = 160; QUALITY = 74; JUICE = (.080, .032, .009)


def blade(s):
    """The bone: a hard pale wall, and inside it a sponge with dark small holes. When it is hot the meat draws back from it."""
    x, z, a, b, deg = BONE; c, q = np.cos(np.radians(deg)), np.sin(np.radians(deg)); u, v = (s.X - x) * c + (s.Z - z) * q, (s.Z - z) * c - (s.X - x) * q; n = fbm([s.X * 1.6, s.Z * 1.6], 3, SEED + 80); v = v + .10 * np.sin(u * 1.1 + .6); b = b * np.clip(1 + .30 * u / a, .6, 1.4)
    d = (1 - (np.abs(u / a) ** 2.6 + np.abs(v / b) ** 2.6) ** (1 / 2.6)) * b + .035 * n + .012 * fbm([s.X * 7, s.Z * 7], 2, SEED + 81); on = smooth(-.012, .012, d); inner = smooth(.075, .13, d + .03 * n); _, e, i = cells(u / .13 + .4 * n, v / .085, SEED + 82, 1.); hole = inner * smooth(.10, .32, e) * (.45 + .55 * i)
    return on * (1 - .45 * hole - .12 * inner), on * (.10 - .16 * inner + .10 * inner * (i - .5) - .42 * hole) - .30 * smooth(.07, .0, np.abs(d + .035)), on * (.5 - 1.2 * hole)


cut = lambda s: loosened(s, MUSCLES, SEAMS, SEED, lambda x, z: .30 * smooth(1.2, 2.2, z + .10 * x) * smooth(3.4, 1.2, x), width=.27, long=2.9, marble=.8, extra=blade, thin=.06)
crust = lambda x, y, z: rough(x, y, z, SEED, .30, .15, .10, .05)
side = lambda state, Mat: fresh(Mat, ((.10, .020, .018), (.18, .042, .038), (.26, .085, .072)), cap=1.5) if state == 'raw' else crusted(Mat, [(a, tuple(c * f for c, f in zip(v, (1.7, 1.35, 1.1)))) for a, v in BARK], BARK_FAT, cap=2., oil=.6, depth=.10, size=1.8)
rim = lambda g, state, fat: bark(g, state, fat, raw=((.17, .040, .038), (.25, .075, .066)))
wet = lambda x, y: x * 0
late = lambda x, y: juice(x, y, 66, -1.4, 3.8, 1.1)
YOUNG = .45
dress = lambda state, v, out, b: season(b, v, out, *((260, 420, 8) if state in ('raw', 'set') else (420, 420, 60)))
