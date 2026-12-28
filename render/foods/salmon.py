"""Salmon: a thick piece from the middle of the fillet, skin below. Orange leaves with white lines between them, brown flesh along the skin; paler and in flakes when it is done."""
from fillet import *

SEED = 71; BAND = .85; DEEP = 7.5; ROUND = .72; FLAT = True; UNEVEN = .08; END = .3; RELIEF = (.010, .017); GLOW = .20; MOIST = .5; LUMPS = .4
OUTLINE = [(-7.75, -.7), (-7.6, .35), (-6.9, 1.2), (-5.4, 1.75), (-3.2, 1.98), (-1.0, 1.90), (1.2, 1.62), (2.9, 1.22), (3.9, .78), (4.2, .25), (4.1, -.45), (3.6, -1.05), (2.2, -1.35), (-.4, -1.48), (-3.0, -1.52), (-5.6, -1.50), (-7.1, -1.35)]
LOW = -1.5; LEAVES = Leaves(SEED, [(-5.9, -2.6), (2.0, -2.9)], .60, .46)
AVERAGE = {'raw': (.62, .17, .055), 'cooked': (.66, .31, .17), 'done': (.66, .36, .22)}; JUICE = (.14, .055, .018); SEEP = (.30, .10, .04)
LEAN = [[35, '#d5552a'], [90, '#d9602f'], [105, '#dc6b3b'], [115, '#e06f42'], [122, '#e37a52'], [130, '#e5845f'], [140, '#e48b69'], [150, '#e19072'], [170, '#d58a6e'], [205, '#bc795c']]; FAT = [[35, '#eebd9c'], [115, '#efc6a9'], [135, '#f3dccb'], [165, '#efd9c8'], [205, '#dcc0a8']]; EXTRA = [[35, '#8a4a34'], [115, '#8d5a44'], [140, '#927563'], [205, '#7e6654']]
TURNS = [104, 136]; SHINE = 2.6; STILL = 122; LINE = 130; THROUGH = [130, 145]
SILVER = ((.035, .037, .042), (.16, .165, .17)); SEARED = [(.42, (.60, .23, .095)), (.55, (.50, .190, .062)), (.68, (.32, .110, .030)), (.82, (.15, .046, .013))]

cut = lambda s: slice_(s, LEAVES, SEED, LOW, .062, 1., .08, .10, (.4, 1.7, .55), 1.15)
crust = lambda x, y, z: scales(x, y, z, SEED, LEAVES, .05, .03)
paint = lambda x, y, z: marks(x, y, z, LEAVES)
side = lambda state, Mat: upper(Mat, state, ((.52, .115, .030), (.66, .185, .058)), ((.70, .42, .28), (.80, .56, .40)), SILVER, LOW) if state == 'raw' else upper(Mat, state, ((.60, .190, .095), (.72, .29, .165)), ((.70, .46, .32), (.78, .58, .43)), SILVER, LOW, browned=SEARED, coat=.6)
set_ = lambda Mat: upper(Mat, 'cooked', ((.60, .190, .095), (.72, .29, .165)), ((.70, .46, .32), (.78, .58, .43)), SILVER, LOW, coat=.9); YOUNG = 0.
rim = lambda g, state, which: edges(g, state, which, SILVER, ((.60, .16, .05), (.70, .26, .11)), [(.30, (.10, .032, .010)), (.45, (.26, .095, .030)), (.62, (.46, .20, .085))])
late = wet = lambda x, y: juice(x, y, 64, -1.6, 3., .7)
