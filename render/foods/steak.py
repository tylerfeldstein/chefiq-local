"""Steak: a thick boneless ribeye, cut in two. The eye, the cap around its end and a kernel of fat between them, much marbling, seared hard on its two flat sides."""
from meat import *

SEED = 23; BAND = .75; STEEP = .6; END = .38; DEEP = 7.5; ROUND = .60; FLAT = True; UNEVEN = .09; RELIEF = (.010, .005); GLOW = .15; MOIST = .5
OUTLINE = [(-7.95, -.1), (-7.9, .55), (-7.5, 1.05), (-6.5, 1.36), (-4.6, 1.60), (-2.4, 1.72), (-.2, 1.68), (1.8, 1.50), (3.2, 1.24), (3.95, .92), (4.2, .42), (4.17, -.30), (3.9, -.84), (3.25, -1.28), (1.8, -1.44), (-.9, -1.48), (-3.4, -1.50), (-6.0, -1.50), (-7.2, -1.36), (-7.8, -.92)]
MUSCLES = [(-3.6, .1, 78, 2.2, .55), (1.2, .4, 100, .9, .7), (3.7, -.2, 60, .1, .5), (-7.7, -.6, 20, .0, .3)]; SEAMS = {(0, 1): .085, (0, 3): .07, (1, 2): .055}
AVERAGE = {'raw': (.30, .022, .030), 'cooked': (.36, .085, .065), 'done': (.24, .15, .11)}
LEAN, FAT, TURNS = BEEF, BEEF_FAT, [108, 152]; SHINE = 2.6; STILL = 126; LINE = 140

cut = lambda s: flesh(s, MUSCLES, SEED, SEAMS, marble=.42, fine=.5, crust=.16, brown=.5, kernels=[(-5.7, .80, .62, .16, 24)], cap=lambda x, z: .55 * smooth(-6.4, -7.5, x) * smooth(-1.7, .2, z) + .10 * smooth(-4, -7, x))
crust = lambda x, y, z: rough(x, y, z, SEED, .05, .05, .05, .03)
side = lambda state, Mat: fresh(Mat, flank=-7.2, marble=1.) if state == 'raw' else crusted(Mat, flank=-7.3, size=2.4, oil=.7)
wet = lambda x, y: juice(x, y, 64, -1.2, 3.8, 1.1)


def dress(state, v, out, b):
    season(b, v, out, *((300, 260, 5) if state == 'raw' else (420, 420, 40)))
