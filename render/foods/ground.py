"""Ground meat: a thick hand-formed patty, broken in two. No fibres, only crumbs and short strands pressed together, with gaps between them and specks of fat; a rough dark sear on its two flat sides."""
from meat import *

SEED = 64; BAND = .85; STEEP = .7; END = .30; DEEP = 6.4; ROUND = .0; FLAT = True; UNEVEN = .20; RELIEF = (.018, .014); GLOW = .12; MOIST = .5; QUALITY = 84; RINGS = 280
OUTLINE = [(-7.7, .0), (-7.55, .75), (-6.9, 1.35), (-5.4, 1.70), (-3.0, 1.86), (-.6, 1.84), (1.6, 1.66), (3.1, 1.34), (3.95, .80), (4.2, .05), (4.0, -.72), (3.2, -1.22), (1.6, -1.44), (-.9, -1.50), (-3.6, -1.50), (-6.0, -1.46), (-7.2, -1.10), (-7.62, -.55)]
AVERAGE = {'raw': (.34, .040, .042), 'cooked': (.34, .12, .080), 'done': (.24, .15, .10)}
LEAN = [[35, '#772b2f'], [90, '#823539'], [115, '#8f4643'], [130, '#9c5a4f'], [140, '#986459'], [150, '#8a6859'], [160, '#776151'], [176, '#6a5848'], [205, '#5e4c3f']]
FAT, TURNS = [[35, '#d6bcaf'], [110, '#ccb0a1'], [140, '#a8907d'], [160, '#887466'], [205, '#6e5f52']], [112, 152]; SHINE = 3.; STILL = 140; LINE = 140


def crumbs(s, count, long, wide, seed, base, bend):
    """Crumbs thrown on a heap: of overlapping ones the highest counts. Gives the height in cm, and for each place three random numbers of its crumb."""
    r = np.random.default_rng(seed); inside = np.argwhere(s.out[::4, ::4] > -.2) * 4; P = Sheet.PX; high = np.full(s.shape, -9., 'f'); own = np.zeros((3, *s.shape), 'f')
    for j, i in inside[r.integers(0, len(inside), count)]:
        a, b, t = r.uniform(*long), r.uniform(*wide), r.uniform(0, np.pi); w = int(a * 1.5 * P) + 2; y, x = slice(max(0, j - w), j + w), slice(max(0, i - w), i + w); X, Z = s.X[y, x] - s.X[j, i], s.Z[y, x] - s.Z[j, i]
        u, v = X * np.cos(t) + Z * np.sin(t), Z * np.cos(t) - X * np.sin(t); q = ((np.abs(u) / a) ** 2.3 + (np.abs(v + r.uniform(-.3, .3) * u * u / a) / b) ** 2.3) * (1 + bend[y, x]) ** 2; h = np.where(q < 1, base[j, i] + r.uniform(-.05, .05) + b * .9 * np.sqrt(np.clip(1 - q, 0, 1)), -9.); on = h > high[y, x]; high[y, x][on] = h[on]
        for k, c in enumerate(r.uniform(0, 1, 3)): own[k][y, x][on] = c
    return high, own


def cut(s):
    """Crumbs of 2 to 4 mm on each other, in looser and denser places, and gaps where a lump broke away."""
    N = lambda f, o, k: fbm([s.X * f, s.Z * f], o, SEED + k); n0, n1, n2, n3 = N(.65, 3, 49), N(1.1, 3, 9), N(5, 3, 13), N(28, 2, 10) + .8 * N(13, 3, 15)
    x, z = s.X + .16 * N(1.3, 3, 1), s.Z + .16 * N(1.3, 3, 2); d, e, i = cells(x / .95, z / .72, SEED + 6); loose = smooth(-.15, .45, N(.9, 3, 11) + .5 * (i - .5)); gap = smooth(.02 + .12 * loose, .0, e + .05 * n2) * loose
    base = .10 * smooth(0, .4, e) + .07 * n1 - .16 * gap; high, (tint, kind, more) = crumbs(s, 9000, (.05, .24), (.035, .110), SEED, base, .35 * n2 + .12 * N(12, 2, 14)); high = np.maximum(high, base - .02); small = blur(high, .012); hollow = np.clip((blur(high, .07) - small) / .035, -1, 1.5); deep = np.clip((blur(high, .25) - small) / .10, -1, 1.5)
    fat = smooth(.93, .94, kind) * smooth(1.1, .3, hollow) * (1 - .5 * smooth(.3, 1, hollow)); fat = np.maximum(fat, .55 * smooth(.80, .82, more) * smooth(.0, .5, n2)); fat = blur(fat, .008); lean = 1 - fat
    uneven = np.clip(1 + n1 + .55 * N(2.6, 3, 56), .3, 1.75); edge = s.out / uneven - .03 * n3; rim = smooth(.19, .07, edge); tan = np.exp(-(np.maximum(edge - .09, 0) / .20) ** 1.3); damp = smooth(-.3, .35, n0)
    tone = lambda own, dark: 1 + lean * own * (2 * tint - 1) + .055 * n3 + .05 * n1 - dark * (np.clip(hollow, -.35, 1.5) * .55 + np.clip(deep, -.2, 1.5) * .45)
    # the crumbs are real hills and valleys, except along the needle, which is the same for every food
    line = np.maximum(smooth(.22, .50, np.abs(s.Z - .0524 * (s.X + .4))), smooth(-4.6, -5.0, s.X)); hill = blur(high, .02); hill = (.05 - np.clip(hill - .5 * blur(high, .5), -.2, .25)) * line * (.4 + .6 * loose)
    return dict(dent=(.35 * hill, .40 * hill), mask=(fat, fat * 0, rim), brown=tan, drift=np.clip(.35 * n1 + .8 * (2 * tint - 1), -1.4, 1.4), raw=(.6 * small / .1 + .10 * n3, tone(.10, .22), .50 - .26 * damp + .05 * n1), cooked=(small / .1 + .28 * n3, tone(.13, .30), .60 - .22 * damp + .06 * n1))


crust = lambda x, y, z: rough(x, y, z, SEED, .09, .13, .12, .07)
side = lambda state, Mat: minced(Mat) if state == 'raw' else crusted(Mat, size=2.8, oil=.9, depth=.09)
rim = lambda g, state, fat, crust=rim: crust(g, state, fat, raw=((.14, .018, .018), (.24, .045, .040)))
wet = lambda x, y: juice(x, y, 67, -1.4, 3.6, .9)


def minced(Mat):
    """The raw outside: the same crumbs, red and white."""
    g = Mat('outside'); p = g.place(); bent = g.n('VectorMath', operation='ADD', i_0=p, i_1=g.n('VectorMath', operation='SCALE', i_0=g.n('TexNoise', 1, i_Vector=p, i_Scale=2.4, i_Detail=3.), i_3=.5)); lump = g.n('TexVoronoi', 0, feature='SMOOTH_F1', i_Vector=bent, i_Scale=2.7, i_Smoothness=.25); tint = g.n('SeparateColor', i_0=g.n('TexVoronoi', 1, i_Vector=bent, i_Scale=4.4)).node.outputs; grain = g.n('TexVoronoi', 0, i_Vector=bent, i_Scale=4.4)
    lean = g.mix(g.step(tint[0], .1, .9), (.085, .011, .012), (.18, .030, .028)); return g.set(Base_Color=g.mix(g.mul(g.step(tint[1], .80, .84), g.step(grain, .55, .40)), lean, (.50, .33, .27)), Roughness=.42, Subsurface_Weight=.6, Subsurface_Radius=(1., .35, .2), Subsurface_Scale=.12, Specular_IOR_Level=.32, Normal=g.bump(g.add(g.mul(lump, -1.2), g.mul(grain, -.7)), .10, 1.))


def dress(state, v, out, b):
    season(b, v, out, *((260, 200, 5) if state == 'raw' else (380, 320, 60)))
