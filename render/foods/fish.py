"""White fish: a thick piece of cod, skin below. Glassy and grey when raw, white in large flakes when it is done, golden on top."""
from fillet import *

SEED = 83; BAND = .85; DEEP = 7.; ROUND = .68; FLAT = True; UNEVEN = .10; END = .3; RELIEF = (.010, .022); GLOW = .36; MOIST = .9; LUMPS = .4
OUTLINE = [(-7.6, -.5), (-7.45, .65), (-6.7, 1.5), (-5.2, 2.0), (-3.3, 2.12), (-1.2, 1.88), (.9, 1.62), (2.7, 1.30), (3.85, .85), (4.2, .25), (4.05, -.5), (3.4, -1.1), (2.0, -1.4), (-.4, -1.50), (-3.0, -1.55), (-5.6, -1.52), (-7.0, -1.3)]
LOW = -1.52; LEAVES = Leaves(SEED, [(-5.2, -3.0), (2.6, -3.3)], .84, .50, 1.15)
AVERAGE = {'raw': (.38, .35, .30), 'cooked': (.72, .66, .55), 'done': (.74, .68, .57)}; JUICE = (.10, .085, .060); SEEP = (.34, .30, .24)
LEAN = [[35, '#ad9b8f'], [90, '#b2a196'], [105, '#bcada1'], [115, '#c5b8ab'], [125, '#d2c8bb'], [135, '#e4dcce'], [145, '#ebe2d1'], [160, '#e8ddc8'], [180, '#dccfb8'], [205, '#c7b698']]; FAT = [[35, '#ddd4c9'], [115, '#e0d8cd'], [138, '#efe9dd'], [205, '#d2c5ac']]; EXTRA = [[35, '#8b5f55'], [115, '#8f6b5f'], [140, '#a08a79'], [205, '#8f7a66']]
TURNS = [110, 142]; SHINE = 5.5; STILL = 140; LINE = 130; THROUGH = [130, 145]
SILVER = ((.10, .095, .080), (.32, .30, .26)); SEARED = [(.36, (.66, .50, .28)), (.48, (.56, .33, .115)), (.60, (.40, .180, .045)), (.76, (.19, .068, .016))]

cut = lambda s: slice_(s, LEAVES, SEED, LOW, .050, .75, .20, .08, (.8, 1.2, .26), 1.6, .06, .5)
crust = lambda x, y, z: scales(x, y, z, SEED, LEAVES, .06, .045)
paint = lambda x, y, z: marks(x, y, z, LEAVES, .05)
side = lambda state, Mat: upper(Mat, state, ((.36, .30, .25), (.54, .47, .41)), ((.56, .53, .47), (.64, .61, .55)), SILVER, LOW) if state == 'raw' else upper(Mat, state, ((.64, .52, .36), (.76, .67, .52)), ((.70, .62, .48), (.78, .72, .60)), SILVER, LOW, browned=SEARED, coat=.5)
set_ = lambda Mat: upper(Mat, 'cooked', ((.64, .52, .36), (.76, .67, .52)), ((.70, .62, .48), (.78, .72, .60)), SILVER, LOW, coat=.9); YOUNG = 0.
rim = lambda g, state, which: edges(g, state, which, SILVER, ((.42, .39, .33), (.54, .51, .45)), [(.30, (.22, .085, .022)), (.45, (.46, .25, .080)), (.62, (.64, .46, .24))])
late = wet = lambda x, y: juice(x, y, 65, -1.6, 3., .6)
