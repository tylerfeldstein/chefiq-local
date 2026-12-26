"""Brisket: the thick end, flat and point with the fat between them, cut along the grain so that its long strands show. Black bark with coarse pepper, a red smoke ring below it."""
from strands import *

SEED = 41; BAND = 1.1; DEEP = 9.5; ROUND = .72; FLAT = True; UNEVEN = .17; RELIEF = (.012, .022); GLOW = .13; MOIST = .55; BROWNS = [85, 165]; THROUGH = [180, 203]
OUTLINE = [(-7.9, -.35), (-7.6, .75), (-6.7, 1.55), (-5.0, 2.05), (-2.8, 2.22), (-.6, 2.02), (1.4, 1.62), (3.0, 1.12), (3.95, .62), (4.18, .05), (4.0, -.72), (3.2, -1.36), (1.6, -1.78), (-1, -1.92), (-4, -1.95), (-6.3, -1.88), (-7.5, -1.35)]
MUSCLES = [(-.6, -1.2, 4, 1.9, 1.), (-3.6, 1.7, -17, 1.15, 1.), (2.6, .8, -9, .2, 1.)]; SEAMS = {(0, 1): .24, (1, 2): .10, (0, 2): .16}
AVERAGE = {'raw': (.28, .024, .030), 'cooked': (.30, .12, .085), 'done': (.20, .115, .075)}
LEAN = [[35, '#6d1f25'], [90, '#7f282f'], [115, '#93373a'], [128, '#a0524b'], [140, '#9c6a5c'], [150, '#8f6f5e'], [165, '#7f6555'], [180, '#7a6150'], [205, '#735a49']]; FAT = [[35, '#cfb6ac'], [110, '#ccb2a2'], [140, '#c0a88f'], [170, '#b49676'], [205, '#a58460']]
EXTRA = [[35, '#6d1f25'], [90, '#7f282f'], [118, '#8f393b'], [138, '#8a4a44'], [165, '#844d44'], [205, '#7a473c']]   # the smoke ring: raw it is as the lean, and then it stays red
TURNS = [142, 200]; SHINE = 4.; STILL = 192; LINE = 160; QUALITY = 84; JUICE = (.075, .029, .008)


def cut(s):
    m = loosened(s, MUSCLES, SEAMS, SEED, lambda x, z: .34 * smooth(.35, 1.2, z - .10 * x) * smooth(4., 2.2, x) * smooth(-7.4, -6.2, x)); fat, _, edge = m['mask']; m['mask'] = (fat, ringed(s, SEED, .50, .16) * (1 - smooth(.3, .8, fat)), edge); return m


crust = lambda x, y, z: rough(x, y, z, SEED, .15, .11, .085, .05)
side = lambda state, Mat: fresh(Mat, cap=1.0) if state == 'raw' else crusted(Mat, BARK, BARK_FAT, cap=1.6, oil=.55, depth=.09, size=2.3)
rim = bark
wet = lambda x, y: x * 0
late = lambda x, y: juice(x, y, 63, -1.6, 3.6, 1.)
dress = lambda state, v, out, b: season(b, v, out, 520 if state == 'raw' else 900, 300 if state == 'raw' else 520, 8 if state == 'raw' else 60)
