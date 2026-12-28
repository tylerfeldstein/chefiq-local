"""Rack of lamb, cut between two chops: the round eye, white fat on top, a rib along its lower side, and the scraped ribs that stand out on the left."""
from bones import *

SEED = 41; BAND = 1.5; DEEP = 9.; ROUND = .72; UNEVEN = .12; RELIEF = (.010, .005); GLOW = .15; MOIST = .55
OUTLINE = [(-6.85, .25), (-6.5, 1.5), (-5.5, 2.35), (-3.7, 2.70), (-1.4, 2.52), (.9, 2.08), (2.7, 1.52), (3.85, .78), (4.15, -.15), (3.8, -1.15), (2.6, -1.85), (.6, -2.25), (-1.8, -2.45), (-4.4, -2.42), (-5.95, -1.85), (-6.75, -.85)]
MUSCLES = [(-2.6, .4, 65, 2.0, .15), (2.4, .7, -25, .9, .45), (1.6, -1.6, 10, .4, .5), (-6.3, 1.0, 60, .2, .5)]; SEAMS = {(0, 1): .10, (0, 2): .08, (0, 3): .09}
AVERAGE = {'raw': (.33, .035, .040), 'cooked': (.38, .12, .085), 'done': (.26, .17, .12)}
LEAN = [[35, '#792a31'], [90, '#8b353b'], [115, '#a53f47'], [125, '#b34f4e'], [135, '#ba625b'], [143, '#b3705f'], [150, '#a67564'], [160, '#906e5b'], [176, '#7f624f'], [205, '#6d5545']]
FAT, EXTRA, TURNS = [[35, '#dccbc0'], [110, '#d8c4b2'], [140, '#cfb799'], [205, '#c0a47c']], BONE, [108, 152]; SHINE = 2.6; STILL = 130; LINE = 140
RIB = [(3.5, -1.12), (2.2, -1.62), (.2, -1.93), (-2.1, -2.08), (-4.4, -1.90), (-5.9, -1.25), (-7.2, -.2)]


def cut(s):
    m = flesh(s, MUSCLES, SEED, SEAMS, marble=.12, fine=.3, brown=.35, cap=lambda x, z: .55 * smooth(.2, 1.7, z + .10 * x + .2) * smooth(4.0, 1.5, x))
    m['shield'] = np.maximum(m['shield'], smooth(-3.6, -5.2, s.X))   # the ribs keep the heat off
    return sawn(s, m, strip(s, RIB, (.02, .15, .21, .24, .26, .27, .27), SEED + 5), SEED + 6, .10, .5)


crust = lambda x, y, z: rough(x, y, z, SEED)
side = lambda state, Mat: fresh(Mat, lean=((.055, .008, .009), (.10, .015, .015), (.16, .04, .034)), fat=(.50, .37, .30), cap=.2) if state == 'raw' else crusted(Mat, cap=.4)
wet = lambda x, y: juice(x, y, 63, -1.4, 3.4)


def dress(state, v, out, b):
    raw = state in ('raw', 'set'); g = scraped(b.Mat, 'raw' if raw else 'cooked'); r = np.random.default_rng(3)
    for k, y in enumerate((.42, 2.1, 3.8, 5.5, 7.2)):
        x, z, l = r.uniform(-.12, .12), r.uniform(-.1, .1), r.uniform(-.25, .2); back = .06 * k
        rib(b, 'rib', [(-5.5 + back, y + .15, -1.45), (-6.65 + back + x * .3, y + .05, -.68), (-7.55 + back + x, y + .05, .50 + z), (-8.0 + back + x * 1.4, y + .1, 1.95 + z + l)], (.29, .29, .23, .22, .27, .31), g, seed=k)
    if not raw: season(b, v, out, 420, 300, 30)
    herbs(b, v, out, raw)


def herbs(b, v, out, raw):
    """Needles of rosemary on the fat."""
    up = v[10:330:3, ::5][(out[10:330:3, ::5, 1] > .35)]; b.scatter(up + np.array([0, 0, .01]), 260, .026, b.plain('rosemary', (.030, .050, .016) if raw else (.020, .022, .008), .5), 12, .55, 9., .25)
