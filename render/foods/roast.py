"""Beef roast: a tied piece of the rump, cut across the grain: several muscles, a cap of fat on top, a dark crust with pepper."""
from meat import *

SEED = 5; BAND = 1.5; DEEP = 8.5; ROUND = .55; UNEVEN = .16; RELIEF = (.010, .005); GLOW = .15; MOIST = .5
OUTLINE = [(-7.85, -.2), (-7.3, 1.5), (-5.9, 2.45), (-3.7, 2.8), (-1, 2.65), (1.5, 2.2), (3.2, 1.55), (4.1, .55), (4.15, -.55), (3.6, -1.75), (2.3, -2.36), (-.5, -2.50), (-3.5, -2.5), (-6, -2.42), (-7.4, -1.6)]
MUSCLES = [(-4.0, .9, 20, 1.5, .10), (-3.2, -2.3, -35, .6, .30), (1.6, 1.2, -20, .9, .05), (2.7, -1.5, 40, .7, .25), (-7.2, -1.0, 65, .4, .15)]; SEAMS = {(0, 1): .075, (2, 3): .06}
AVERAGE = {'raw': (.30, .022, .030), 'cooked': (.36, .085, .065), 'done': (.24, .15, .11)}
LEAN, FAT, TURNS = BEEF, BEEF_FAT, [108, 152]; SHINE = 2.6; STILL = 126; LINE = 140
STRINGS = (2.1, 5.2)

cut = lambda s: flesh(s, MUSCLES, SEED, SEAMS, marble=.10, fine=.15, brown=.35, cap=lambda x, z: .42 * smooth(.6, 1.7, z - .16 * x + .35) * smooth(4.2, 1.5, x) * smooth(-7.6, -6, x))
crust = lambda x, y, z: rough(x, y, z, SEED) + tight(y, STRINGS)
side = lambda state, Mat: fresh(Mat, cap=1.55) if state == 'raw' else crusted(Mat, cap=1.55)
wet = lambda x, y: juice(x, y, 61)


def dress(state, v, out, b):
    tie(b, v, out, STRINGS, state in ('raw', 'set')); season(b, v, out, *((420, 300, 6) if state == 'raw' else ()))
