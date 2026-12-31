"""When the food will be done: the heat equation, fitted to what the probe measures.

Heat needs time to reach the middle. So the middle hardly moves at first, then rises steadily, then slower and slower, and a straight line
through the last readings is wrong for most of a cook. Instead the food is a body whose temperature T follows

    dT/dt = (T'' + shape / r * T') / tau        r from 0 in the middle to 1 at the surface
    T'(1) = biot * (air - T - wet * exp(-t / dry) * (p(T) - 1500))

The first line is how heat travels inside, the second what the surface gets from the air around the probe less what its drying costs. p is
the pressure of steam in Pa: a wet surface stays cool, which is why large pieces of meat stand still for hours. Nine numbers describe a
cook, and nobody knows them beforehand (NUMBERS). They are found by running the equation with the air that was measured and comparing it
with all four sensors (Levenberg-Marquardt, from eight beginnings). As long as the readings do not decide, physics does: how well meat carries
heat and how well an oven hands it over is measured and published, and both depend on how thick the food is (AT_1_M, BY_SIZE). The equation
starts when the food went in, because that is the one moment when all of it had the same temperature. Then many sets of numbers that fit are
run into the future. The middle one of their answers is the estimate, and how far they are apart is how sure it is. The nearer the end, the
more the measured rate of rise has its say.

In a pan the air says nothing about the heat, so there the heat is one more number to be found. Which of the two it is, the readings tell.

It was compared with a straight line and with Newton's law on simulated cooks, and the simulation with published measurements: see
docs/how-it-works.md. All temperatures are in °F, all times in seconds. No Home Assistant in here, so it can be tested alone.
"""

import numpy as np

NODES = 13                 # points from the middle to the surface
R = np.linspace(0, 1, NODES)
D = R[1]
# What the nine numbers are, and between which values they stay:
NUMBERS = (
    ("tau", np.log(150), np.log(4e5)),       # log of the seconds that heat needs through the food: half thickness² / diffusivity
    ("biot", np.log(0.15), np.log(25)),      # log of how well the air hands its heat over, against how well the food carries it on
    ("shape", 0, 2),                         # 0 a slab, 1 a cylinder, 2 a ball
    ("wet", np.log(0.005), np.log(1.6)),     # log of how strongly the surface dries
    ("dry", np.log(300), np.log(1e5)),       # log of the seconds until it has dried
    ("miss", 0, 0.6),                        # by how much the probe misses the middle
    ("past", -0.3, 0.6),                     # how far its point is beyond the nearest place to the middle
    ("step", np.log(0.03), np.log(1.2)),     # log of the distance between two sensors, as a part of the half thickness
    ("air", -40, 40),                        # °F that the air on the food is hotter than the sensor says
)
LOW, HIGH = (np.array([n[i] for n in NUMBERS], float) for i in (1, 2))
NUDGE = np.array([0.03, 0.03, 0.04, 0.06, 0.06, 0.01, 0.01, 0.03, 0.8])      # steps for the derivatives
# What is known before anything is measured. Meat carries heat about equally well whatever it is (DIFFUSIVITY, CONDUCTS), and an oven hands its heat
# over within narrow limits, so with the half thickness R in meters most of the numbers hang together: number = AT_1_M + BY_SIZE * ln(R), give or take OWN
DIFFUSIVITY, CONDUCTS = 1.32e-7, 0.48     # m²/s, W/m·K
AT_1_M = np.array((-np.log(DIFFUSIVITY), np.log(20 / 0.75 / CONDUCTS), 3.15, -2.1, 8.0, 0.13, 0.08, np.log(0.0105), 3.0))
BY_SIZE = np.array((2.0, 1.0, 0.664, 0, 0, 0, 0, -1.0, 0))
OWN = np.array((0.1, 0.4, 0.36, 1.0, 1.0, 0.1, 0.17, 0.3, 10.0))
COLDER = 200, 350, 22, 10, 40  # the air sensor sits in the cold that comes off the food. Below the first °F that is nothing; from the second on the air is hotter
                               # than it says by so many °F, give or take so much more, and at most by so many more
SIZE = 0.064, 0.6              # m, and the spread of its logarithm: how thick food is that nobody said anything about
SAID = 0.1                     # the same for a thickness that somebody measured
FLAT = 0.022                   # m. Food with less than that on both sides of its middle takes the needle from the side, so all sensors are about equally deep
DOUBT = 8                      # by so much a pan has to explain the readings better before it is taken for one
PAN = 330.0                    # °F: what heats food in a pan. The thermometer cannot measure that, so it is found from how the food gets warm
COOLING = (3.5, 13)            # W/m²K, how well resting food gives off its heat: under foil, and bare on a board

NOISE = (1.0, 1.6, 2.4, 3.5)   # °F that the equation may be wrong by at the coldest sensor, the next one, and so on
READINGS = 22                  # so many independent readings a whole cook is worth: neighbours say almost the same
POINTS = 70                    # moments that are compared
WINDOW = 7200                  # seconds that are compared, or half of the cook if that is longer
OLDER = 0.4                    # the weight of the oldest reading, against one of 2 - OLDER for the latest
TURNS = 9                      # of the fit
DRAWS = 48                     # sets of numbers that are run into the future
LONGEST = 18 * 3600
SETTLES = 5 * 3600             # a cook that takes longer changes on its way: it dries, it is wrapped, the fire burns down. Then only the last hours count
EVEN = 12                      # °F between the sensors: so little says that the food was only just put in
STEADY = 0.08                  # the part of a long cook over which its air is taken: a smoker swings, and lids are opened
RATE = 900                     # seconds over which the present rate is measured
LOOSE = 10, 0.4, 0.45          # for a slow cook: READINGS, SAY, and how wide its range is at least, as a logarithm. From recordings of real ones
FOLLOWS = 0.25                 # the air sensor lies close to the cold food, so its reading rises by this part of what the surface does
LATELY = 0.25, 120             # the air that goes on is that of the last part of the cook, or of so many seconds: early on it still climbs
DIAL = 10.0                    # °F that an oven is hotter or colder than it is set to, give or take
DOOR = 0.75, 900               # the air that falls to this part of what it was in so many seconds before: the door is open
BOILS = 212.0                  # °F. No part of food with water in it gets hotter
SAY = 0.15                     # the rate decides half when what is left is this part of the time in
REST = 3 * 3600                # the rest is looked at for so long
ROOM = 72                      # °F, the air it rests in
UNSURE = (0.2, 0.02)                  # the equation itself is not perfect: the range is at least this wide (part of what is left, of the time in)


def _curve(at, x, y, reach):
    """A smooth line through readings with gaps, at the moments at: each point is a straight line through its neighbours."""
    known = np.isfinite(y)
    if known.sum() < 2:
        return np.full(len(at), np.nan)
    x, y = x[known][None] - at[:, None], y[known]
    w = np.exp(-0.5 * (x / reach) ** 2) + 1e-9 * np.exp(-abs(x) / 600)
    s0, s1, s2, y0, y1 = w.sum(1), (w * x).sum(1), (w * x * x).sum(1), (w * y).sum(1), (w * x * y).sum(1)
    d = s0 * s2 - s1 * s1
    return np.where(d > 1e-6 * s0 * s2, (s2 * y0 - s1 * y1) / np.maximum(d, 1e-12), y0 / s0)


def _run(p, start, times, air, age, follows=0.0):
    """The equation for many sets of numbers at once (Crank-Nicolson, a little more implicit). The answer: (moments, sets, nodes).
    follows: by which part of what the surface gets warmer from here on the air sensor says more."""
    tau, biot, shape, wet, dry = np.exp(p[:, 0]), np.exp(p[:, 1]), p[:, 2:3], np.exp(p[:, 3]), np.exp(p[:, 4])
    left, middle, right = (np.zeros((len(p), NODES)) for _ in range(3))
    left[:, 1:-1], right[:, 1:-1] = (1 - shape * D / 2 / R[1:-1]) / D**2, (1 + shape * D / 2 / R[1:-1]) / D**2
    middle[:, 1:-1] = -2 / D**2
    middle[:, 0], right[:, 0] = -2 * (1 + p[:, 2]) / D**2, 2 * (1 + p[:, 2]) / D**2
    left[:, -1] = 2 / D**2
    face = (2 / D + p[:, 2]) * biot
    out = np.empty((len(times), len(p), NODES))
    out[0] = t = start
    level = follows * out[0, :, -1]
    for s in range(1, len(times)):
        h = (times[s] - times[s - 1]) / tau
        celsius = np.clip((t[:, -1] - 32) / 1.8, 0, 100)
        steam = 610.8 * np.exp(17.27 * celsius / (celsius + 237.3))
        sweat = 0.0279 * wet * np.exp(-(age + times[s] - times[0]) / dry) * (steam > 1500)
        cost, more = sweat * (steam - 1500), sweat * steam * 17.27 * 237.3 / (celsius + 237.3) ** 2 / 1.8
        middle[:, -1] = -2 / D**2 - face * (1 - follows + more)
        gain = face * ((air[..., s] + air[..., s - 1]) / 2 + p[:, 8] - level - cost + more * t[:, -1])
        change = middle * t
        change[:, 1:] += left[:, 1:] * t[:, :-1]
        change[:, :-1] += right[:, :-1] * t[:, 1:]
        rhs = t + 0.4 * h[:, None] * change
        rhs[:, -1] += h * gain
        a, b, c = -0.6 * h[:, None] * left, 1 - 0.6 * h[:, None] * middle, -0.6 * h[:, None] * right
        up, t = np.empty_like(a), np.empty_like(a)
        up[:, 0], t[:, 0] = c[:, 0] / b[:, 0], rhs[:, 0] / b[:, 0]
        for i in range(1, NODES):
            m = 1 / (b[:, i] - a[:, i] * up[:, i - 1])
            up[:, i], t[:, i] = c[:, i] * m, (rhs[:, i] - a[:, i] * t[:, i - 1]) * m
        for i in range(NODES - 2, -1, -1):
            t[:, i] -= up[:, i] * t[:, i + 1]
        out[s] = t = np.minimum(t, BOILS)
    return out


def _places(p, count):
    """Where the sensors are, from the middle (0) to the surface (1)."""
    return np.clip(np.sqrt(p[:, 5:6] ** 2 + (np.arange(count) * np.exp(p[:, 7:8]) - p[:, 6:7]) ** 2), 0, 1)


def _read(states, places):
    """What sensors at these places would say."""
    low = np.clip((places * (NODES - 1)).astype(int), 0, NODES - 2)
    part = places * (NODES - 1) - low
    sets = np.arange(places.shape[0])[:, None]
    return states[..., sets, low] * (1 - part) + states[..., sets, low + 1] * part


def _profile(places, tips):
    """The temperatures from the middle to the surface at the beginning: a parabola through the sensors."""
    known = np.isfinite(tips)
    x, y = places[:, known] ** 2, tips[known]
    mean = x.mean(1, keepdims=True)
    bend = ((x - mean) * (y - y.mean())).sum(1) / (((x - mean) ** 2).sum(1) + 0.002 * len(y))
    return y.mean() + bend[:, None] * (R[None] ** 2 - mean)


def _last(tips):
    """The last thing that each sensor said."""
    return np.array([tip[np.isfinite(tip)][-1] if np.isfinite(tip).any() else np.inf for tip in tips.T])


def _calm(r):
    """A reading that is far off pulls no harder than one that is three times the noise off."""
    return np.where(abs(r) > 3, np.sign(r) * np.sqrt(np.maximum(6 * abs(r) - 9, 0)), r)


class _Usual:
    """What is likely before anything was measured, for food of a thickness in meters. spread: of its logarithm."""
    def __init__(self, thick, spread, pan, air, known=False):
        """air: what the air sensor said lately, in °F. known: that is what the oven is set to."""
        size, own, base = np.log(thick / 2), OWN.copy(), AT_1_M.copy()
        by = BY_SIZE.copy()
        self.low, self.high = LOW.copy(), HIGH.copy()
        if thick / 2 < FLAT:
            base[7], by[7], own[7] = np.log(0.12), 0, 0.6
        none, all_of_it, by_much, or_so, at_most = COLDER
        part = min(max((air - none) / (all_of_it - none), 0), 1)
        base[8], own[8], self.high[8] = base[8] + by_much * part, own[8] + or_so * part, 40 + at_most * part
        if known:
            base[8], own[8], self.low[8], self.high[8] = 0, DIAL, -80, 80
        if pan:
            base[1], own[1] = np.log(250 / CONDUCTS), 0.5
            base[3], own[3], base[8], own[8] = -4.0, 0.6, 0, 45
            base[4], own[4] = 9.0, 0.8       # only its sides and its top dry
            self.low[8], self.high[8] = -140, 140
        self.mean = np.clip(base + by * size, self.low, self.high)
        spreads = np.diag(own**2) + spread**2 * np.outer(by, by)
        self.spread = np.linalg.cholesky(spreads)
        self.wide, self.inverse = np.sqrt(np.diag(spreads)), np.linalg.inv(self.spread)


class _Fit:
    def __init__(self, at, air, tips, age, weight, usual):
        self.usual = usual
        self.at, self.air, self.tips, self.age = at, air, tips, age
        self.weight, self.truth = np.where(np.isfinite(tips), weight, 0), np.nan_to_num(tips)

    def off(self, p):
        """How far each set of numbers is off, in units of the noise, and the food at the last moment."""
        places = _places(p, self.tips.shape[1])
        food = _run(p, _profile(places, self.tips[0]), self.at, self.air, self.age)
        wrong = ((_read(food, places) - self.truth[:, None]) * self.weight[:, None]).transpose(1, 0, 2).reshape(len(p), -1)
        return _calm(np.concatenate([wrong, (p - self.usual.mean) @ self.usual.inverse.T], 1)), food[-1]

    def slopes(self, p, r):
        n = len(NUMBERS)
        moved = self.off(np.repeat(p, n, 0) + np.tile(np.diag(NUDGE), (len(p), 1)))[0].reshape(len(p), n, -1)
        j = (moved - r[:, None]) / NUDGE[None, :, None]
        return j, np.einsum("bki,bli->bkl", j, j)

    def draws(self, seed=0):
        """Sets of numbers that fit, each as often as it deserves."""
        n = len(NUMBERS)
        u = self.usual
        p = np.clip(np.array([u.mean + u.spread[:, 0] * a + u.spread[:, 1] * b for a in (-1.3, -0.4, 0.5, 1.4) for b in (-0.9, 0.9)]), u.low, u.high)
        r, _ = self.off(p)
        cost, damp = (r * r).sum(1), np.full(len(p), 0.3)
        for turn in range(TURNS):
            j, h = self.slopes(p, r)
            step = np.linalg.solve(h + np.einsum("bkk->bk", h)[:, :, None] * np.eye(n) * damp[:, None, None], -np.einsum("bki,bi->bk", j, r)[:, :, None])[:, :, 0]
            wide = 1.2 * u.wide
            new = np.clip(p + np.clip(step, -wide, wide), u.low, u.high)
            r_new, _ = self.off(new)
            better = (r_new * r_new).sum(1) < cost
            p[better], r[better] = new[better], r_new[better]
            cost, damp = (r * r).sum(1), np.clip(np.where(better, damp * 0.3, damp * 5), 1e-3, 1e4)
            if turn == 2:
                best = np.argsort(cost)[:4]
                p, r, cost, damp = p[best], r[best], cost[best], damp[best]
        share = np.exp(-0.5 * (cost - cost.min()))
        share, h, rng, found = share / share.sum(), self.slopes(p, r)[1], np.random.default_rng(seed), []
        for one, part, hessian in zip(p, share, h):
            if count := round(DRAWS * part):
                z = rng.normal(size=((count + 1) // 2, n))
                z = np.concatenate([z, -z])[:count]
                z[0] = 0
                found.append(one + z @ np.linalg.cholesky(np.linalg.inv(hessian + 1e-6 * np.eye(n))).T)
        return np.clip(np.concatenate(found), u.low, u.high), rng, float(cost.min())


def _by_rate(t, core, air, target, over):
    """Seconds until the target if it goes on as in the last minutes: between a straight line and Newton's law of the air's pull."""
    last = t >= t[-1] - over
    if last.sum() < 4:
        return None
    x, y = t[last] - t[last].mean(), core[last]
    rate = (x * (y - y.mean())).sum() / max((x * x).sum(), 1e-9)
    if rate < 1e-5:
        return None
    line, around = (target - core[-1]) / rate, np.nanmedian(air[last])
    if around <= target + 1:
        return line
    return np.sqrt(line * (around - core[-1]) / rate * np.log((around - core[-1]) / (around - target)))


def forecast(rows, target, thick=None, pan=None, slow=False, heat=()):
    """rows: [second, air, tip 1, tip 2, ...], None where nothing was heard. The answer: ((early, likely, late), curve, rest), counted from
    the last reading. Eight times of ten it is done between early and late. The curve has [second, likely, low, high]. rest is what carryover()
    says if it comes out at the target. thick: in cm, a number that somebody measured, or (usual, spread of its logarithm). slow: it cooks for many hours on low heat. pan: whether it is in one, None if the readings shall tell.
    heat: [[second, °F], ...], what the oven was set to and from when on, if somebody said so. The answer is None while there is too little to go on, or if it will not get there at this heat."""
    now = _now(rows, thick, pan, slow, heat)
    if now is None or now.core[-1] >= target:
        return None
    return now.until(target)


def carryover(rows, out=None, thick=None, pan=None, slow=False, heat=()):
    """How far the middle will rise if it comes out at the last reading: (low, likely, high, seconds until then). None as above. With out, the
    second when it did, the readings since then decide: how the food is losing its heat is measured and no longer assumed."""
    out = rows[-1][0] if out is None else out
    now = _now([r for r in rows if r[0] <= out], thick, pan, slow, heat)
    return now and now.rest(now.food, [r for r in rows if r[0] > out])


def _now(rows, thick=None, pan=None, slow=False, heat=()):
    """The food at the last reading, or None while there is too little to go on. pan None: whatever explains the readings better, the air or a pan."""
    def in_air():
        around = [[row[0], air, *row[2:]] for row, air in zip(rows, _set_to(rows, heat))] if heat else rows
        return _fitted(around, thick, False, slow, bool(heat))
    if pan is not None:
        return _fitted(rows, thick, True, slow) if pan else in_air()
    both = [one for one in (in_air(), _fitted(rows, thick, True, slow)) if one]
    return min(both, key=lambda one: one.cost + one.pan * DOUBT) if both else None


def _set_to(rows, heat):
    """The air around the food: what the oven is set to, because the sensor lies in the cold that comes off the food. Only where it says more, that
    counts, and where it falls far below what it said in the minutes before, the door is open and the air falls by the same part."""
    air, before = [], []
    for second, said, *_ in rows:
        hot = next((f for since, f in reversed(heat) if since <= second), heat[0][1])
        if said is not None:
            before = [b for b in before if second - b[0] <= DOOR[1]] + [(second, said)]
            most = max(b[1] for b in before)
            hot = max(hot, said) if said >= ROOM + DOOR[0] * (most - ROOM) else ROOM + (hot - ROOM) * max(0, said - ROOM) / (most - ROOM)
        air.append(hot)
    return air


def _usually(rows):
    """The median of every column. nan for a sensor that says nothing, without a word in the log."""
    return np.array([np.median(some) if len(some := column[np.isfinite(column)]) else np.nan for column in rows.T])


def _fitted(rows, thick, pan, slow, known=False):
    rows = np.array(rows, dtype=float)
    rows = rows[np.isfinite(rows[:, 2:]).any(1)]
    size, spread = (2 * SIZE[0], SIZE[1]) if not thick else (thick[0] / 100, thick[1]) if isinstance(thick, tuple) else (thick / 100, SAID)
    lately = rows[len(rows) * 3 // 4:, 1] if len(rows) else np.empty(0)
    lately = lately[np.isfinite(lately)]
    usual = _Usual(size, spread, pan, float(np.median(lately)) if len(lately) else 0.0, known)
    # A probe is warm from the hand or its dock, and falls to what the food has. The food begins there
    heart = np.nanmin(rows[:, 2:], 1) if len(rows) else np.empty(0)
    if len(rows) > 6 and (low := heart[: int((heart > heart.min() + 25).argmax()) or len(heart)]).size and low[0] > low.min() + 2:
        rows = rows[int(np.flatnonzero(low <= low.min() + 0.5)[0]):]
    if pan and len(rows) > 6:            # nothing says when it went in but the first thing that got warmer
        warm = (rows[:, 1:] > _usually(rows[:4, 1:]) + 4).any(1)
        rows = rows[max(0, int(warm.argmax()) - 2):] if warm.any() else rows
    pace = np.exp(usual.mean[0])         # seconds: thin food changes sooner, so everything is looked at more closely
    least = min(240, max(90, pace / 12))
    if len(rows) < 6 or rows[-1, 0] - rows[0, 0] < least:
        return None
    age, now = rows[-1, 0] - rows[0, 0], rows[-1, 0]
    # From the beginning if the food was the same all through then: that is the one moment when the heat in all its depths is known
    first = _usually(rows[:6, 2:])
    even = np.nanmax(first) - np.nanmin(first) < EVEN and age < SETTLES and not slow
    window = max(WINDOW, age / 2)
    used = rows if even else rows[rows[:, 0] >= now - window]
    t, span = used[:, 0], now - used[0, 0]
    if len(used) < 6 or span < least or np.isfinite(used[:, 1]).sum() < 4:
        return None
    at = np.linspace(max(t[0], now - window), now, min(POINTS, max(16, int(min(span, window) / min(40, max(10, pace / 60))))))
    if at[0] > t[0] + 60:
        at = np.concatenate([np.linspace(t[0], at[0], max(8, int((at[0] - t[0]) / 240)), endpoint=False), at])
    reach = np.maximum(min(45, max(15, pace / 60)), np.gradient(at) * 0.8)[:, None]
    air = np.full(len(at), PAN) if pan else _curve(at, t, used[:, 1], reach)
    tips = np.stack([_curve(at, t, tip, reach) for tip in used[:, 2:].T], 1)
    tips = tips[:, np.isfinite(tips).all(0)]
    if not tips.shape[1]:
        return None
    core = tips.min(1)
    # A sensor that sticks out of a thin piece measures the air and says nothing about the food. Tip 1 is always in it
    if air[-1] > core[-1] + 25:
        tips[:, 1:][:, tips[-1, 1:] > air[-1] - 6] = np.nan
    inside = np.isfinite(tips[-1])
    noise = np.array([*NOISE, *[NOISE[-1]] * len(inside)])[np.argsort(np.argsort(np.nan_to_num(tips[-1], nan=1e9)))]
    recent = np.linspace(OLDER, 2 - OLDER, len(at)) * np.gradient(at)
    weight = np.sqrt(recent / recent.sum() * (LOOSE[0] if slow else READINGS) * min(1, span / min(3000, pace / 4) + 0.15))[:, None] / noise
    fit = _Fit(at, air, tips, t[0] - rows[0, 0], weight, usual)
    p, rng, cost = fit.draws()

    # The food now, moved to what the sensors say now
    food, places = fit.off(p)[1], _places(p, len(inside))
    x = places[:, inside] ** 2
    mean = x.mean(1, keepdims=True)
    wrong = tips[-1, inside] - _read(food, places)[:, inside]
    bend = (wrong * (x - mean)).sum(1) / (((x - mean) ** 2).sum(1) + 0.05)
    food = food + wrong.mean(1, keepdims=True) + bend[:, None] * (R[None] ** 2 - mean)
    return _Now(rows, used, core, air, inside, p, rng, food, places, pan, cost, slow, known)


class _Now:
    def __init__(self, *known):
        self.rows, self.used, self.core, self.air, self.inside, self.p, self.rng, self.food, self.places, self.pan, self.cost, self.slow, self.known = known

    def rest(self, food, since=()):
        """On in the air of a room. Nothing with water in it is hotter than 212° at the start. It counts for the sensor that is the coldest when it comes out."""
        many = 8 if len(since) >= 4 else 1
        p, food, places = np.repeat(self.p, many, 0), np.repeat(np.minimum(food, BOILS), many, 0), np.repeat(self.places, many, 0)
        if self.pan:                     # only one side lies on the pan, and nobody knows for how long the other one has been cooling
            food = food[:, :1] + (food - food[:, :1]) * self.rng.uniform(0.35, 1, (len(p), 1))
        still = p.copy()
        still[:, 1] = np.log(self.rng.uniform(*COOLING, len(p)) * np.sqrt(DIFFUSIVITY * np.exp(p[:, 0])) / CONDUCTS)
        still[:, 8] = 0
        ahead = np.concatenate([[0], np.cumsum(np.minimum(15 * 1.05 ** np.arange(200), 180))])
        ahead = ahead[ahead <= REST]
        after = _read(_run(still, food, ahead, np.full((len(p), len(ahead)), float(ROOM)), self.rows[-1, 0] - self.rows[0, 0]), places)
        first = np.where(self.inside, after[0], np.inf).argmin(1)
        middle = after[:, np.arange(len(p)), first]
        begin, share, so_far, past = middle[0], np.full(len(p), 1 / len(p)), 0.0, 0.0
        if many > 1:
            since = np.array(since, dtype=float)
            since = since[np.isfinite(since[:, 2:2 + len(self.inside)]).any(1)]
            t, tips = since[:, 0] - self.rows[-1, 0], since[:, 2:2 + len(self.inside)]
            spot = int(np.where(self.inside, _last(self.used[:, 2:]), np.inf).argmin())
            at = np.linspace(0, t[-1], min(24, len(t)))[1:]
            said = np.stack([_curve(at, t, tip, max(45, at[0] * 0.8)) for tip in tips.T], 1)
            model = np.stack([[np.interp(at, ahead, after[:, i, s]) for s in range(tips.shape[1])] for i in range(len(p))])      # sets, sensors, moments
            off = (model - said.T[None])[:, self.inside]
            wrong = np.where(np.isfinite(off), off, 0) / np.array(NOISE)[np.argsort(np.argsort(np.nan_to_num(said[-1], nan=1e9)))][self.inside][None, :, None]
            cost = (wrong**2).mean((1, 2)) * self.inside.sum() * min(READINGS, 3 + t[-1] / 120)
            share = np.exp(-0.5 * (cost - cost.min()))
            share /= share.sum()
            past, begin = t[-1], np.full(len(p), self.core[-1])
            heart = said[:, spot]
            so_far = max(0.0, float(np.nanmax(heart)) - self.core[-1])
            here = np.stack([np.interp(past, ahead, m) for m in middle.T])
            middle = np.where(ahead[:, None] >= past, middle + (heart[-1] - here) * np.exp(-np.maximum(ahead - past, 0) / 2400)[:, None], -np.inf)
        rise = np.maximum(middle.max(0) - begin, so_far)
        order = np.argsort(rise)
        low, likely, high = np.interp((0.1, 0.5, 0.9), np.cumsum(share[order]) - share[order] / 2, rise[order])
        wide = np.exp(-past / 1500)          # few rests were measured so far, so the range is wide at first
        low, high = max(so_far, low * (1 - 0.15 * wide)), high * (1 + 0.1 * wide) + 0.5
        return float(min(low, likely)), float(likely), float(high), float(max(0, np.median(ahead[middle.argmax(0)])))

    def until(self, target):
        rows, used, core, air, inside, p, rng, food, places = (self.rows, self.used, self.core, self.air, self.inside, self.p, self.rng, self.food, self.places)
        return _until(rows, used, core, air, inside, p, rng, food, places, target, self.rest, self.pan, self.slow, self.known)


def _until(rows, used, core, air, inside, p, rng, food, places, target, rest, pan, slow, known):
    now, age, t = rows[-1, 0], rows[-1, 0] - rows[0, 0], used[:, 0]
    # On from here, with the air as it was over the last part of the cook, a quarter of an hour at most, give or take
    pace = float(np.exp(np.median(p[:, 0])))
    over = min(RATE, max(90, 0.15 * pace))
    ahead = np.concatenate([[0], np.cumsum(np.minimum(min(45, 0.02 * pace) * 1.03 ** np.arange(230), 420))])
    ahead = ahead[ahead <= LONGEST]
    usual = PAN if pan else np.nanmedian(used[t >= now - max(min(RATE, max(LATELY[1], age * LATELY[0])), age * STEADY), 1])
    drift = 1 + 0.05 * rng.normal(size=(len(p), 1)) * (1 - np.exp(-ahead / 1200))
    coming = (usual + (air[-1] - usual) * np.exp(-ahead / 300)) * drift
    states = _run(p, food, ahead, coming, now - rows[0, 0], 0.0 if pan or known else FOLLOWS)
    after = _read(states, places)[:, :, inside].min(2)
    after += (core[-1] - after[0]) * np.exp(-ahead / 2400)[:, None]
    there = after >= target
    first = there.argmax(0)
    arrivals = np.full(len(p), np.inf)
    for i in np.nonzero(there.any(0) & (first > 0))[0]:
        a, b = after[first[i] - 1, i], after[first[i], i]
        arrivals[i] = ahead[first[i] - 1] + (ahead[first[i]] - ahead[first[i] - 1]) * (target - a) / max(b - a, 1e-9)
    order = np.argsort(arrivals)
    early, likely, late = (arrivals[order[int(part * len(p))]] for part in (0.1, 0.5, 0.9))
    if not np.isfinite(likely):
        return None
    path, scale = after[:, order[len(p) // 2]], likely
    carry = rest(states[np.where(there.any(0), first, len(ahead) - 1), np.arange(len(p))])
    band = np.quantile(after, (0.1, 0.9), axis=1)

    if rate := _by_rate(rows[:, 0], np.nanmin(rows[:, 2:], 1), np.full(len(rows), PAN) if pan else rows[:, 1], target, over):
        say = 1 / (1 + (likely / age / (LOOSE[1] if slow else SAY)) ** 1.5)
        pull = (rate / likely) ** say
        early, likely, late = early * pull, likely * pull, late * pull
    late = min(late, LONGEST)
    most = UNSURE[0] * likely + UNSURE[1] * age
    early = max(0.0, likely - np.hypot(likely - early, most))
    late = likely + np.hypot(late - likely, most * 1.15)
    if slow:                         # nobody can say when a stall ends
        early, late = min(early, likely * np.exp(-LOOSE[2])), max(late, likely * np.exp(LOOSE[2]))
    steps = ahead < scale
    curve = [*zip((ahead[steps] * likely / scale).tolist(), path[steps].tolist(), band[0][steps].tolist(), band[1][steps].tolist())]
    last = np.interp(scale, ahead, band[0]), np.interp(scale, ahead, band[1])
    return (float(early), float(likely), float(late)), [*curve, (float(likely), float(target), *(float(v) for v in last))], carry
