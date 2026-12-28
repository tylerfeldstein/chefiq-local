"""Turns the description of a food (foods/*.py) into a body on the board, and takes its pictures."""
import importlib.util, os
from studio import *
import meat

EDGE = .05   # how round the edge of the cut is
SINK = .055   # how deep the lowest places are pressed flat on the board
HERE = os.path.dirname(os.path.abspath(__file__))


def food(name):
    s = importlib.util.spec_from_file_location(name, f'{HERE}/foods/{name}.py'); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def load(name):
    """The description with its cut worked out: outline, sheet and the maps that belong to it."""
    d = food(name); o = spline(d.OUTLINE); k = d.SEED; a = np.arctan2(o[:, 1], o[:, 0]); n = np.gradient(o, axis=0); n = np.stack([n[:, 1], -n[:, 0]], 1); n /= np.hypot(*n.T)[:, None]; area = np.sum(o[:, 0] * np.roll(o[:, 1], -1) - np.roll(o[:, 0], -1) * o[:, 1]); n *= np.sign(area)
    if area < 0: o, n = o[::-1], n[::-1]
    lump = d.UNEVEN * (.75 * fbm([o[:, 0] * .55, o[:, 1] * .55], 3, k + 70) + .30 * fbm([o[:, 0] * 2.2, o[:, 1] * 2.2], 3, k + 71)); low = o[:, 1].min(); keep = smooth(low, low + .9, o[:, 1]); foot = np.clip(.07 * fbm([o[:, 0] * .8, o[:, 1]], 3, k + 72) + .035 * fbm([o[:, 0] * 3.5, o[:, 1]], 2, k + 73), -.055, .05); d.ring = o + n * (lump * (.15 + .85 * keep) + foot * (1 - keep))[:, None]; d.out = n; d.low = float(d.ring[:, 1].min())   # below it rests on a few places
    d.sheet = Sheet(d.ring[::2], d.BAND); d.maps = d.cut(d.sheet); return d


def body(d, side, face, raw=False, needle_in=False):
    """The cut (a disc of rings) and the outside, which goes back `DEEP` cm and closes there."""
    n = len(d.ring); R = d.ring; M, K = getattr(d, 'RINGS', 150), 460; s = d.sheet; c = np.array([d.MIDDLE, 0.]) if hasattr(d, 'MIDDLE') else R.mean(0); f = np.r_[1 - np.linspace(0, 1, M) ** 1.15 * .998]
    V = (c + (R - c) * f[:, None, None]).reshape(-1, 2); e = s.look(s.out, V[:, 0], V[:, 1])
    by = smooth(.34, .95, np.abs(V[:, 1] - needle_z(V[:, 0]))); bulge = getattr(d, 'BULGE', .17) * (1 - smooth(0, 1.5, e)) * smooth(.1, .9, np.abs(V[:, 1]))   # meat that was cut bulges: its border lies back. At the needle all foods are the same, because the probe is cut out once
    y = EDGE * (1 - np.clip(e / .09, 0, 1)) ** 2 + bulge + by * getattr(d, 'LUMPS', .45) * (.05 * fbm([V[:, 0] * .5, V[:, 1] * .5], 3, d.SEED + 80) + .012 * fbm([V[:, 0] * 2.4, V[:, 1] * 2.4], 2, d.SEED + 81))
    if 'dent' in d.maps: y = y + s.look(d.maps['dent'][0 if raw else 1], V[:, 0], V[:, 1]) * smooth(.02, .2, e)   # real hollows, for what throws a shadow
    if needle_in: y = y - lip(V[:, 0], V[:, 1]) * smooth(.02, .3, e)
    disc = mesh('cut', np.stack([V[:, 0], y, V[:, 1]], 1), rows(n, M), face); edge = y[:n]   # the outside begins at exactly these places: no crack between them
    t = np.linspace(0, 1, K); back = d.DEEP * t ** 1.3; q = back / d.DEEP; big = np.sqrt(np.clip(1 - np.clip((q - d.ROUND) / (1 - d.ROUND), 0, 1) ** 2, 0, 1)) * .995 + .005; tall = .90 + .10 * big if getattr(d, 'FLAT', False) else .35 + .65 * big   # FLAT: a slice, whose upper side runs level to the back
    even = lambda a: sum(np.roll(a, j, 0) for j in range(-45, 46)) / 91; k = smooth(0, .45, back)[:, None, None]; ring = R[None] * (1 - k) + even(R)[None] * k; O = d.out[None] * (1 - k) + even(d.out)[None] * k   # the unevenness of the cut's outline does not run on to the back as grooves
    Y = (back[:, None] + edge[None] * (1 - q[:, None])).astype(F); X = c[0] + (ring[..., 0] - c[0]) * big[:, None]; Z = d.low + (ring[..., 1] - d.low) * tall[:, None]
    P = [X.astype(F), Y, Z.astype(F)]; h = d.crust(*P); h = (soft(h) if raw is True else .5 * (soft(h) + h) if raw == 'half' else h) * smooth(0, .30, Y - edge) * (.3 + .7 * smooth(d.low, d.low + .5, P[2]))
    v = np.stack([P[0] + O[..., 0] * h, Y + .3 * h * smooth(.4, 1, q)[:, None], P[2] + O[..., 1] * h], -1); v[1:, :, 2] = np.maximum(v[1:, :, 2], d.low); o = mesh('outside', v.reshape(-1, 3), rows(n, K), side, height=(h / .1).ravel(), **{k: a.ravel() for k, a in (d.paint(*P) if hasattr(d, 'paint') else {}).items()}); return disc, o, v, O


def soft(h):
    """Raw meat has no crust: only the large forms of it."""
    for ax, k in ((0, 9), (1, 11), (0, 9), (1, 11)): h = sum(np.roll(h, j, ax) for j in range(-k, k + 1)) / (2 * k + 1)
    return h * .8


def outside(d, look):
    """The outside in its four stages. raw. set: the heat has closed it, red has turned grey brown, fat is glassy, and all of it is wet. cooked: browned, still light. done: the deep crust of a long time in the heat.
    The first and the last are the description's own; what lies between them is made from those, unless the food says `set_` or `YOUNG` (how light the young crust is, 0 to 1)."""
    if look == 'done': return d.side('cooked', Mat)
    if look == 'raw': return d.side('raw', Mat)
    if look == 'cooked':
        g = d.side('cooked', Mat); much = getattr(d, 'YOUNG', .8)
        if much: c = g.b.inputs['Base Color'].links[0].from_socket; r = g.n('SeparateColor', i_0=c).node.outputs; warm = g.n('CombineColor', **{f'i_{k}': g.mul(g.math('POWER', r[k], .74), f) for k, f in enumerate((1.02, .74, .50))}); g.set(Base_Color=g.mix(much, c, warm))
        return g
    if hasattr(d, 'set_'): return d.set_(Mat)
    g = d.side('raw', Mat); c = g.b.inputs['Base Color'].links[0].from_socket; r = g.n('SeparateColor', i_0=c).node.outputs; p = g.place(); red = g.step(g.math('DIVIDE', g.math('SUBTRACT', r[0], r[1]), g.add(r[0], .01)), .38, getattr(d, 'SET_RED', .80)); light = g.n('RGBToBW', i_0=c)
    patch = g.noise(p, 1.5, 6, .62); lean = g.mix(patch, *getattr(d, 'SET', ((.135, .072, .046), (.27, .165, .112)))); k = g.add(.62, g.mul(light, 2.2)); lean = g.n('Mix', 2, data_type='RGBA', blend_type='MULTIPLY', i_0=1., i_6=lean, i_7=g.n('CombineColor', i_0=k, i_1=k, i_2=k)); fat = g.n('CombineColor', i_0=g.mul(r[0], .98), i_1=g.mul(r[1], .92), i_2=g.mul(r[2], .66))
    wet = g.step(g.noise(p, 1.9, 5, .6), .40, .58); return g.set(Base_Color=g.mix(red, fat, lean), Roughness=g.add(.44, g.mul(wet, -.14)), Coat_Weight=g.mul(wet, .85), Coat_Roughness=.10, Subsurface_Weight=.45, Specular_IOR_Level=.4)


def film(a, r, k): return blur(a, r) * k
# The threads are finer than what the light inside the meat leaves of them: pack.py draws them once more
def detail(a): return (a / np.maximum(blur(a, .15), .2)).astype('f2')


# A broken surface throws the light in all directions
GRIT = lambda s: fbm([s.X * 26, s.Z * 30], 2, 205)


def wetness(s, seed):
    """Moisture on the cut: it runs together in broad flat patches, and stands in a few drops near the needle and at the lower edge."""
    a = blur(smooth(-.45, .60, fbm([s.X * .7, s.Z * .9], 3, seed + 200)), .15); drops = np.zeros(s.shape, F); r = np.random.default_rng(seed); low = s.outline[:, 1].min()
    for k in range(9):
        x = r.uniform(-6.5, 3); z = needle_z(x) + r.choice([-1, 1]) * r.uniform(.28, .5) if k < 4 else low + r.uniform(.15, .7); w = r.uniform(.022, .05); drops = np.maximum(drops, np.sqrt(np.clip(1 - ((s.X - x) ** 2 + (s.Z - z) ** 2 * .8) / w ** 2, 0, 1)) * w / .05)
    # few small places that glint: along the borders of the bundles and where a drop hangs
    q = fbm([s.X * 9, s.Z * 11], 3, seed + 203); spark = smooth(.22, .48, q + .45 * a - .25) * smooth(.0, .5, fbm([s.X * 1.6, s.Z * 1.9], 2, seed + 204)); return 5 * a + 1.6 * fbm([s.X * 1.6, s.Z * 1.8], 2, seed + 202) * a + 2 * drops, np.maximum(.8 * spark, drops)


def beads(s, seed, many):
    """Juice that the heat presses out of the meat: small beads all over the cut, close together where it is moist, some run together and a few that have begun to run down."""
    r = np.random.default_rng(seed + 9); out = np.zeros(s.shape, F); P = Sheet.PX; there = blur(smooth(-.10, .50, fbm([s.X * .9, s.Z * 1.1], 3, seed + 207)), .1) * smooth(.12, .5, s.out); places = np.argwhere(there > .05)
    for j, i in places[r.integers(0, len(places), many * 3)]:
        if r.uniform() > there[j, i]: continue
        w = min(.062, .014 * r.lognormal(0, .55)); long = 1 + 5. * (r.uniform() < .06); n = int(w * long * P * 1.6) + 2; y, x = slice(max(0, j - n), j + n), slice(max(0, i - n), i + n); u, v = s.X[y, x] - s.X[j, i], (s.Z[y, x] - s.Z[j, i]) / long; q = 1 - (u * u + v * v) / (w * w); out[y, x] = np.maximum(out[y, x], np.sqrt(np.clip(q, 0, 1)) * w / .05)
    return out


def tube(paths, r, mat, m=10):
    """Threads along lines of places."""
    V, f, at = [], [], 0
    for c in paths:
        c = np.asarray(c, float); d = np.gradient(c, axis=0); d /= np.linalg.norm(d, axis=1)[:, None]; a = np.cross(d, [0, 1, .3]); a /= np.linalg.norm(a, axis=1)[:, None]; b = np.cross(d, a); t = np.arange(m) * 2 * np.pi / m; V.append((c[:, None] + r * (a[:, None] * np.cos(t)[None, :, None] + b[:, None] * np.sin(t)[None, :, None])).reshape(-1, 3)); f.append(rows(m, len(c)) + at); at += len(c) * m
    return mesh('threads', np.concatenate(V), np.concatenate(f), mat)


def scatter(places, count, size, mat, seed=0, flat_=1., long=1., spread=.35):
    """Many small broken pieces: pepper, salt, leaves. places: points on which they lie."""
    r = np.random.default_rng(seed); g = np.array([(math.cos(a) * math.sin(b), math.sin(a) * math.sin(b), math.cos(b)) for b in np.linspace(0, math.pi, 6) for a in np.linspace(0, 2 * math.pi, 8, endpoint=False)]); q = rows(8, 6); V = []; f = []
    for k, i in enumerate(r.integers(0, len(places), count)):
        u = g * (1 + .35 * r.uniform(-1, 1, (len(g), 1))) * size * r.lognormal(0, spread) * np.array([long, 1, flat_]); a, b = r.uniform(0, 6.3), r.uniform(-.5, .5); u = u @ np.array([[math.cos(a), math.sin(a), 0], [-math.sin(a), math.cos(a), 0], [0, 0, 1]]) @ np.array([[1, 0, 0], [0, math.cos(b), math.sin(b)], [0, -math.sin(b), math.cos(b)]]); V.append(u + places[i]); f.append(q + k * len(g))
    return mesh('bits', np.concatenate(V), np.concatenate(f), mat, False)


def plain(name, color, rough=.6, **k): g = Mat(name); g.set(Base_Color=color, Roughness=rough, **k); return g


def twine(v, out, at, mat, r=.055, knot=None):
    """A string of two twisted threads around the piece. v: the places of the outside, at: which of its rows. knot: at which x on top."""
    c = v[at]; n = np.concatenate([out[at][:, :1], np.zeros((len(c), 1)), out[at][:, 1:]], 1); k = 9; c = sum(np.roll(c, j, 0) for j in range(-k, k + 1)) / (2 * k + 1); c = c + n * r * 1.3; c[:, 1] += .06 * np.sin(np.linspace(0, 6.28, len(c))) + .03 * np.sin(np.linspace(0, 31, len(c))); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))] * 11
    turn = lambda f: c + r * .62 * (n * np.cos(s + f)[:, None] + np.array([0, 1, 0]) * np.sin(s + f)[:, None]); lines = [turn(0), turn(np.pi)]
    if knot is not None:
        i = int(np.argmin(np.abs(c[:, 0] - knot) - (c[:, 2] > c[:, 2].mean()) * 9)); p = c[i] + n[i] * .05; t = np.linspace(0, 2 * np.pi, 60); u = np.linspace(0, 1, 40)[:, None]
        lines += [p + np.stack([.12 * np.sin(t) + .05 * np.sin(2 * t), .10 * np.cos(t), .05 + .04 * np.sin(3 * t)], 1), p + np.stack([.07 * np.cos(2 * t), .13 * np.sin(t), .06 + .03 * np.cos(t)], 1)]
        lines += [p + u * np.array([a, b, .10]) + np.sin(u * 3.1) * np.array([.1, w, .07]) - u ** 2 * np.array([0, 0, .14]) for a, b, w in ((.75, -.55, .12), (-.55, -.80, -.10))]
    return tube(lines, r, mat)


def cut_material(d, look, kind, img, needle_in=False):
    """The cut for one of the pictures: `light` grey with the tone of the fibres, `gloss` only what shines, `color` as it is on average (what the board sees of it)."""
    g = Mat(f'cut-{kind}-{look}'); state = 'raw' if look in ('raw', 'set') else 'cooked'; m = g.n('SeparateColor', i_0=g.sheet(img['mask'])).node.outputs; t = g.n('SeparateColor', i_0=g.sheet(img[state])).node.outputs; n = g.bump(g.n('SeparateColor', i_0=g.sheet(img[state + '-film'])).node.outputs[0] if kind == 'gloss' else t[0], d.RELIEF[0 if state == 'raw' else 1] * (2.2 if kind == 'gloss' else 1.), 1.)   # the moist film fills the gaps between the fibres
    fat, extra, rim = m[0], m[1], m[2]; near = g.n('SeparateColor', i_0=g.sheet(img['near'])).node.outputs; foot = near[2]; near = near[0]; tone = g.mul(t[1], g.step(foot, 0., 1., 1., .72)) if state == 'cooked' else t[1]
    if kind == 'light': g.set(Base_Color=g.n('CombineColor', i_0=g.mul(tone, .5), i_1=g.mul(tone, .5), i_2=g.mul(tone, .5)), Subsurface_Radius=(1., 1., 1.), Specular_IOR_Level=0.)
    elif kind == 'gloss': spark = g.math('MAXIMUM', g.n('SeparateColor', i_0=g.sheet(img[state + '-film'])).node.outputs[1], g.mul(foot, .7)); g.set(Base_Color=(0, 0, 0), Roughness=g.add(g.mul(t[2], .55), g.add(.15, g.mul(spark, -.24))), Specular_IOR_Level=g.math('MAXIMUM', g.step(t[2], .52, .24, .14, .34), g.mul(spark, .5)), Normal=n); return g   # a broad weak sheen, and few sharp glints
    else: g.set(Base_Color=g.mix(rim, g.mix(fat, g.mix(near, (.17, .085, .055), d.AVERAGE[look]) if state == 'cooked' else d.AVERAGE[state], (.55, .40, .30)), getattr(d, 'rim', meat.rim)(g, state, fat)), Roughness=g.math('MAXIMUM', t[2], g.mul(rim, .7)), Specular_IOR_Level=g.mul(g.math('SUBTRACT', 1., rim), .5), Subsurface_Radius=(1., .35, .2))
    if needle_in: b = g.b.inputs['Base Color']; q = g.n('SeparateColor', i_0=g.sheet(img['near'])).node.outputs[1]; g.set(Base_Color=g.mix(q, b.links[0].from_socket, getattr(d, 'SEEP', (.035, .008, .006))))   # juice stands in a thin line along the steel
    g.b.subsurface_method = 'RANDOM_WALK'; g.set(Subsurface_Weight=g.mul(g.math('SUBTRACT', 1., g.mul(rim, .9)), 1.), Subsurface_Scale=g.add(d.GLOW, g.mul(fat, .20)), Normal=n); return g


def photograph(name, out, full, only=None):
    """All pictures of one food, as linear EXR files. What the light does on the cut is taken larger than the rest."""
    s = start(full); lights(); d = load(name); m = d.maps; S = d.sheet; img = {k: image(k, np.stack(m[k], -1)) for k in ('raw', 'cooked', 'mask')}; water, spark = wetness(S, d.SEED); spark = spark * getattr(d, 'SPARK', 1.); pearls = {'raw': S.X * 0, 'cooked': beads(S, d.SEED, getattr(d, 'BEADS', 900))}; img |= {k + '-film': image(k + '-film', np.stack([film(m[k][0], .06, 1.) + .22 * m[k][0] + d.MOIST * water + .75 * spark * GRIT(S) + 2.2 * pearls[k], np.clip(pearls[k] + spark * (1 - .6 * m['mask'][2]) * (.75 + .5 * smooth(.6, .0, np.abs(m[k][1] - 1) * 10)), 0, 1), water * 0], -1)) for k in ('raw', 'cooked')}; fine = {k + 'Fine': detail(m[k][1]) for k in ('raw', 'cooked')}; os.makedirs(out, exist_ok=True); shadow = needle(camera=False)
    a = np.abs(S.Z - needle_z(S.X)); line = smooth(.055, .0, np.abs(a - .20) - .035 * fbm([S.X * 1.3 + np.sign(S.Z - needle_z(S.X)) * 9, S.X * 0], 3, 71)) * smooth(POINT - .1, POINT + .7, S.X) * smooth(4.1, 3.6, S.X) * smooth(-.15, .35, fbm([S.X * 1.6, np.sign(S.Z - needle_z(S.X)) * 3], 2, 72))
    under = needle_z(S.X) - S.Z - .17   # juice gathers in three places below the steel, and stands at the foot of the cut
    for x, w, h in ((-3.1, .30, .10), (-.3, .42, .13), (2.1, .26, .08)): line = np.maximum(line, smooth(1., .3, np.hypot((S.X - x) / w, under / h)) * .8)
    foot = smooth(.17, .02, S.Z - d.low - SINK - .06 * fbm([S.X * 2.5, S.Z], 3, d.SEED + 62)) * smooth(-.6, .1, fbm([S.X * .9, S.Z * 0], 2, d.SEED + 63)); img['near'] = image('near', np.stack([smooth(.1, .8, S.out), .75 * line, foot], -1))
    drift = m.get('drift', fbm([S.X * .8, S.Z * .8], 4, d.SEED + 60)); deep = S.depth ** getattr(d, 'STEEP', 1.) * (1 - .32 * smooth(1.5, .1, S.Z - d.low + .3 * fbm([S.X * .5, S.Z], 2, d.SEED + 61)))   # more heat where it lay in the pan
    if 'shield' in m: deep = np.maximum(deep, 1 - (1 - deep) * (1 - .30 * m['shield'] * smooth(0, .4, S.out)))
    deep = deep * (1 - getattr(d, 'END', 0) * smooth(.8, 4.2, S.X))   # the end where the needle comes out
    np.savez_compressed(f'{out}/sheet.npz', depth=blur(deep, .12)[::3, ::3], drift=blur(drift, .02)[::2, ::2], brown=blur(m.get('brown', S.out * 0), .02)[::2, ::2], ring=d.ring, **fine, sheet=np.array([Sheet.LEFT, Sheet.RIGHT, Sheet.LOW, Sheet.HIGH]))
    want = lambda k: not only or k in only
    keep = set(s.objects)

    def scene(look, kind, needle_in=False, wide=W):
        """look: raw, cooked or done (cooked through: brown meat, no juice)"""
        if full: s.render.resolution_percentage = round(100 * wide / W)
        for o in list(s.objects):
            if o not in keep: bpy.data.objects.remove(o)
        for o in shadow: o.hide_render = not needle_in
        disc, o, v, outward = body(d, outside(d, look), cut_material(d, look, kind, img, needle_in), {'raw': True, 'set': 'half'}.get(look, False), needle_in); board(d.low + SINK, {'set': lambda x, y: smooth(.45, 1.1, d.wet(x, y)), 'cooked': d.wet, 'done': getattr(d, 'late', None)}.get(look), **({'juice': d.JUICE} if hasattr(d, 'JUICE') else {}))
        if hasattr(d, 'dress'): d.dress(look, v, outward, sys.modules[__name__])

    for state in ('cooked', 'raw'):
        if want('base'): scene(state, 'color', wide=1600 if state == 'cooked' else W); shot(f'{out}/base-{state}.exr')
        if want('light'): scene(state, 'light', wide=2000); shot(f'{out}/light-{state}.exr')
        if want('gloss'): scene(state, 'gloss', wide=2000); shot(f'{out}/gloss-{state}.exr')
    if want('set'): scene('set', 'color'); shot(f'{out}/set.exr')
    if want('done'): scene('done', 'color'); shot(f'{out}/done.exr')
    if want('shadow'): scene('cooked', 'color', True); shot(f'{out}/shadow.exr')
    if want('mask'):
        scene('raw', 'color', wide=2000); flat(True); black = Mat('black'); black.glow((0, 0, 0, 1)); g = Mat('mask'); q = g.n('SeparateColor', i_0=g.sheet(img['mask'])).node.outputs; g.glow(g.n('CombineColor', i_0=g.math('SUBTRACT', 1., q[2]), i_1=q[0], i_2=q[1])); s.render.film_transparent = True
        for o in s.objects:
            if o.type == 'MESH': o.material_slots[0].material = g.m if o.name.startswith('cut') else black.m
            if o.name.startswith('board'): o.is_holdout = True   # alpha: the food itself
        shot(f'{out}/mask.exr')
