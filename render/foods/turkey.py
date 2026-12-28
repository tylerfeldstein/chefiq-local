"""Turkey: half a breast, cut across. The large muscle with the tenderloin below it, skin all over, roasted to deep amber."""
from bird import *

SEED = 41; BAND = 1.7; DEEP = 9.5; ROUND = .35; UNEVEN = .15; RELIEF = (.010, .007); GLOW = .22; MOIST = .7
OUTLINE = [(-7.9, -.5), (-7.75, 1.2), (-6.8, 2.55), (-5.0, 3.25), (-2.7, 3.35), (-.3, 2.95), (1.9, 2.2), (3.4, 1.35), (4.15, .4), (4.05, -.7), (3.2, -1.7), (1.6, -2.3), (-.8, -2.55), (-3.6, -2.6), (-6.0, -2.5), (-7.4, -1.8)]
MUSCLES = [(-2.6, 1.6, 24, 2.2, .55), (-2.0, -2.3, -14, .75, .65)]; SEAMS = {(0, 1): .05}; LOW = -1.7
AVERAGE = {'raw': (.50, .22, .18), 'cooked': (.66, .50, .36), 'done': (.70, .56, .40)}; JUICE = (.10, .045, .014); SEEP = (.20, .11, .05)
LEAN = [[35, '#c67166'], [90, '#c9796d'], [115, '#ce8c7e'], [130, '#d4a192'], [142, '#dbb7a3'], [152, '#dfc4ad'], [160, '#e0c8af'], [172, '#dfc6aa'], [188, '#d4bb9f'], [205, '#c4a78a']]; FAT = BIRD_FAT; EXTRA = UNDER
TURNS = [122, 156]; SHINE = 3.6; LUMPS = .4; STILL = 160; LINE = 150

cut = lambda s: breast(s, MUSCLES, SEED, SEAMS, [(12, -8), (14, 3)], .13, LOW, .11, .5, .30)
crust = lambda x, y, z: bumps(x, y, z, SEED, LOW)
set_ = lambda Mat: roasted(Mat, LOW, TIGHT, coat=1., meat=((.46, .30, .20), (.62, .47, .33))); YOUNG = .45
side = lambda state, Mat: pale(Mat, LOW) if state == 'raw' else roasted(Mat, LOW, dark=-.03)
rim = cut_skin
late = wet = lambda x, y: juice(x, y, 61, much=.9)
dress = lambda state, v, out, b: herbs(b, v, out)
