"""Chicken: a breast with its skin, cut across. Smaller and flatter than turkey, the skin crisp and golden with blisters."""
from bird import *

SEED = 57; BAND = 1.15; DEEP = 7.; ROUND = .30; UNEVEN = .12; RELIEF = (.010, .007); GLOW = .22; MOIST = .7
OUTLINE = [(-7.1, -.3), (-6.95, .85), (-6.1, 1.75), (-4.5, 2.2), (-2.5, 2.2), (-.4, 1.9), (1.6, 1.5), (3.2, 1.05), (4.1, .5), (4.15, -.3), (3.5, -1.05), (2.0, -1.55), (-.2, -1.8), (-2.8, -1.9), (-5.2, -1.85), (-6.6, -1.4)]
MUSCLES = [(-2.4, 1.2, 28, 1.6, .6), (-1.6, -1.8, -12, .45, .65)]; SEAMS = {(0, 1): .04}; LOW = -1.2
AVERAGE = {'raw': (.56, .27, .20), 'cooked': (.70, .54, .37), 'done': (.74, .60, .42)}; JUICE = (.12, .055, .016); SEEP = (.20, .11, .05)
LEAN = [[35, '#dc8378'], [90, '#de8a7e'], [115, '#e0988a'], [130, '#e3aa9a'], [142, '#e7c0ae'], [152, '#ebd0ba'], [160, '#edd5bc'], [172, '#ecd3b6'], [188, '#dfc8ae'], [205, '#cdb397']]; FAT = BIRD_FAT; EXTRA = UNDER
TURNS = [122, 156]; SHINE = 3.6; LUMPS = .4; STILL = 160; LINE = 150
CRISP = [(.28, (.045, .0110, .0025)), (.40, (.150, .0430, .0080)), (.52, (.330, .1230, .0230)), (.64, (.500, .2300, .0520)), (.78, (.640, .3700, .1200))]

cut = lambda s: breast(s, MUSCLES, SEED, SEAMS, [(12, -7), (14, 3)], .10, LOW, .08, .4, .24)
crust = lambda x, y, z: bumps(x, y, z, SEED, LOW, .08, .02, .05, .012, .28)
set_ = lambda Mat: roasted(Mat, LOW, TIGHT, coat=1., meat=((.46, .30, .20), (.62, .47, .33))); YOUNG = .45
side = lambda state, Mat: pale(Mat, LOW, ((.62, .39, .23), (.78, .58, .39))) if state == 'raw' else roasted(Mat, LOW, CRISP, .0)
rim = lambda g, state, out: cut_skin(g, state, out, CRISP)
late = wet = lambda x, y: juice(x, y, 67, -1.9, 3., .8)
