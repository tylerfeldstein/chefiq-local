"""Pork loin: one large pale eye with a small muscle beside it, and a thick white cap whose rind was scored in strips and turned to golden crackling."""
from meat import *

SEED = 33; BAND = 1.5; DEEP = 9.; ROUND = .60; UNEVEN = .12; RELIEF = (.003, .004); GLOW = .18; MOIST = .55; BULGE = .12; JUICE = (.060, .034, .012)
OUTLINE = [(-7.7, -.35), (-7.35, 1.1), (-6.2, 2.15), (-4.2, 2.7), (-1.6, 2.78), (.9, 2.4), (2.8, 1.65), (3.9, .7), (4.15, -.4), (3.6, -1.45), (2.2, -2.05), (-.3, -2.3), (-3.3, -2.38), (-5.9, -2.2), (-7.25, -1.45)]
MUSCLES = [(-2.6, -.1, 58, 2.6, .32), (3.0, .5, -30, .55, .60), (-6.9, .5, 75, .15, .40)]; SEAMS = {(0, 1): .085, (0, 2): .08}
AVERAGE = {'raw': (.46, .20, .17), 'cooked': (.52, .34, .25), 'done': (.46, .33, .23)}
LEAN = [[35, '#bc8481'], [90, '#c88f89'], [115, '#d09890'], [130, '#d8a196'], [142, '#dda899'], [150, '#d3a995'], [160, '#c4a790'], [178, '#ad957f'], [205, '#95806d']]
FAT, TURNS = [[35, '#e4d4c9'], [110, '#e4d3c4'], [140, '#e2cfb4'], [205, '#d3b88f']], [115, 150]; SHINE = 2.6; STILL = 142; LINE = 140
GAP = .62   # between the cuts in the rind


def strips(x, y, z):
    """How far a place on the rind is from the next cut, in cm. The cuts run to the back."""
    around = 3.2 * np.arctan2(x + 1.8, z + 1.6) + .10 * y + .10 * fbm([x * .8, y * .5, z * .8], 2, SEED + 95); return np.abs((around / GAP) % 1 - .5) * GAP


def crust(x, y, z):
    top = smooth(-.3, .9, z - .1 * x); d = strips(x, y, z); blister = smooth(-.1, .5, fbm([x * 3.4, y * 3.4, z * 3.4], 3, SEED + 96)); return rough(x, y, z, SEED, .10, .05, .02, .02) + top * (.10 * smooth(.02, .20, d) - .16 * smooth(.09, .02, d) + .07 * blister)


cut = lambda s: flesh(s, MUSCLES, SEED, SEAMS, marble=.20, fine=.32, crust=.10, brown=.32, dark=1.0, bundle=.15, cap=lambda x, z: .58 * smooth(.0, 1.5, z - .08 * x) * smooth(4.0, 1.6, x))
CRACKLING = [(.34, (.060, .0170, .0050)), (.45, (.185, .066, .0165)), (.56, (.37, .175, .050)), (.70, (.56, .335, .135))]
SET, SET_RED, YOUNG = ((.38, .26, .18), (.54, .41, .30)), .55, .45
side = lambda state, Mat: fresh(Mat, lean=((.38, .20, .17), (.46, .25, .215), (.54, .32, .27)), fat=(.62, .47, .39), cap=.1) if state == 'raw' else crusted(Mat, dark=GOLDEN, fat=CRACKLING, cap=.1, oil=.8, depth=.05)
GOLDEN = [(.36, (.020, .0085, .0040)), (.45, (.070, .0270, .0100)), (.55, (.150, .0640, .0230)), (.68, (.26, .130, .052))]
rim = lambda g, state, fat, crust=rim: crust(g, state, fat, raw=((.36, .18, .16), (.46, .25, .22)))
wet = lambda x, y: juice(x, y, 66, -1.6, 3.4, .8)


def dress(state, v, out, b):
    """Coarse salt on the crackling."""
    up = v[8:330:3, ::5][(out[8:330:3, ::5, 1] > .25)]; b.scatter(up - np.array([0, 0, .01]), 300 if state != 'raw' else 150, .021, b.plain('salt', (.72, .68, .62), .45), 5, .8, spread=.5)
    if state != 'raw': b.scatter(up - np.array([0, 0, .008]), 260, .022, b.plain('pepper', (.018, .011, .007), .6), 6, spread=.45)
