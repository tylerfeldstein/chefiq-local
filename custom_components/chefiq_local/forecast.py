"""When the food will be done: the heat equation, fitted to what the probe measures.

Heat needs time to reach the middle. So the middle hardly moves at first, then rises steadily, then slower and slower, and a straight line
through the last readings is wrong for most of a cook. Instead the food is a body whose temperature T follows

    dT/dt = (T'' + shape / r * T') / tau        r from 0 in the middle to 1 at the surface
    T'(1) = biot * (air - T - wet * exp(-t / dry) * (p(T) - 1500))

The first line is how heat travels inside, the second what the surface gets from the air around the probe less what its drying costs. p is
the pressure of steam in Pa: a wet surface stays cool, which is why large pieces of meat stand still for hours. Nine numbers describe a
cook, and nobody knows them beforehand (NUMBERS). They are found by running the equation with the air that was measured and comparing it
with all four sensors (Levenberg-Marquardt, from eight beginnings). What is usual (USUAL, SPREAD) decides as long as the readings do not:
those were learned from 214 simulated cooks. Then many sets of numbers that fit are run into the future. The middle one of their answers
is the estimate, and how far they are apart is how sure it is. The nearer the end, the more the measured rate of rise has its say.

It was compared with a straight line and with Newton's law, on simulated cooks and on recordings of real ones: see
docs/how-it-works.md. All temperatures are in °F, all times in seconds. No Home Assistant in here, so it can be tested alone.
"""

import numpy as np

NODES = 13                 # points from the middle to the surface
R = np.linspace(0, 1, NODES)
D = R[1]
# What the nine numbers are, and between which values they stay:
NUMBERS = (
    ("tau", np.log(700), np.log(4e5)),       # log of the seconds that heat needs through the food: half thickness² / diffusivity
    ("biot", np.log(0.15), np.log(25)),      # log of how well the air hands its heat over, against how well the food carries it on
    ("shape", 0, 2),                         # 0 a slab, 1 a cylinder, 2 a ball
    ("wet", np.log(0.005), np.log(1.6)),     # log of how strongly the surface dries
    ("dry", np.log(1200), np.log(1e5)),      # log of the seconds until it has dried
    ("miss", 0, 0.6),                        # by how much the probe misses the middle
    ("past", -0.3, 0.6),                     # how far its point is beyond the nearest place to the middle
    ("step", np.log(0.03), np.log(0.6)),     # log of the distance between two sensors, as a part of the half thickness
    ("air", -40, 40),                        # °F that the air on the food is hotter than the sensor says
)
LOW, HIGH = (np.array([n[i] for n in NUMBERS], float) for i in (1, 2))
NUDGE = np.array([0.03, 0.03, 0.04, 0.06, 0.06, 0.01, 0.01, 0.03, 0.8])      # steps for the derivatives
# The usual cook, and how cooks differ (the lower half of the Cholesky factor of their covariance)
USUAL = np.array((9.93, 0.873, 1.17, -2.8, 8.71, 0.22, 0.0771, -1.82, 4.62))
SPREAD = np.array([[*row, *[0] * (len(USUAL) - len(row))] for row in (
    (0.879,),
    (0.223, 0.663),
    (0.26, -0.0138, 0.389),
    (0.449, -0.117, -0.0389, 1.12),
    (-0.103, 0.0278, 0.106, -0.376, 0.828),
    (-0.0801, 0.0295, -0.00121, -0.0318, -0.0106, 0.118),
    (-0.02, -0.0117, -0.013, 0.0525, 0.00769, -0.0146, 0.209),
    (-0.216, 0.0178, 0.119, -0.061, -0.00862, -0.0355, 0.0323, 0.26),
    (-1.71, 0.56, 0.38, 0.794, -0.144, 0.549, -0.951, 0.45, 12.3),
)])
UNUSUAL = np.linalg.inv(SPREAD)

NOISE = (1.0, 1.6, 2.4, 3.5)   # °F that the equation may be wrong by at the coldest sensor, the next one, and so on
READINGS = 22                  # so many independent readings a whole cook is worth: neighbours say almost the same
POINTS = 70                    # moments that are compared
WINDOW = 7200                  # seconds that are compared, or half of the cook if that is longer
TURNS = 9                      # of the fit
DRAWS = 48                     # sets of numbers that are run into the future
LONGEST = 18 * 3600
RATE = 900                     # seconds over which the present rate is measured
SAY = 0.15                     # the rate decides half when what is left is this part of the time in
REST = 3 * 3600                # the rest is looked at for so long
ROOM = 72                      # °F, the air it rests in
STILL = (0.05, 0.4)            # still air takes the heat slower than an oven brings it: this part of it. From one real roast and eight simulated ones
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


def _run(p, start, times, air, age):
    """The equation for many sets of numbers at once (Crank-Nicolson, a little more implicit). The answer: (moments, sets, nodes)."""
    tau, biot, shape, wet, dry = np.exp(p[:, 0]), np.exp(p[:, 1]), p[:, 2:3], np.exp(p[:, 3]), np.exp(p[:, 4])
    left, middle, right = (np.zeros((len(p), NODES)) for _ in range(3))
    left[:, 1:-1], right[:, 1:-1] = (1 - shape * D / 2 / R[1:-1]) / D**2, (1 + shape * D / 2 / R[1:-1]) / D**2
    middle[:, 1:-1] = -2 / D**2
    middle[:, 0], right[:, 0] = -2 * (1 + p[:, 2]) / D**2, 2 * (1 + p[:, 2]) / D**2
    left[:, -1] = 2 / D**2
    face = (2 / D + p[:, 2]) * biot
    out = np.empty((len(times), len(p), NODES))
    out[0] = t = start
    for s in range(1, len(times)):
        h = (times[s] - times[s - 1]) / tau
        celsius = np.clip((t[:, -1] - 32) / 1.8, 0, 100)
        steam = 610.8 * np.exp(17.27 * celsius / (celsius + 237.3))
        sweat = 0.0279 * wet * np.exp(-(age + times[s] - times[0]) / dry) * (steam > 1500)
        cost, more = sweat * (steam - 1500), sweat * steam * 17.27 * 237.3 / (celsius + 237.3) ** 2 / 1.8
        middle[:, -1] = -2 / D**2 - face * (1 + more)
        gain = face * ((air[..., s] + air[..., s - 1]) / 2 + p[:, 8] - cost + more * t[:, -1])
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
        out[s] = t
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


def _calm(r):
    """A reading that is far off pulls no harder than one that is three times the noise off."""
    return np.where(abs(r) > 3, np.sign(r) * np.sqrt(np.maximum(6 * abs(r) - 9, 0)), r)


class _Fit:
    def __init__(self, at, air, tips, age, weight):
        self.at, self.air, self.tips, self.age = at, air, tips, age
        self.weight, self.truth = np.where(np.isfinite(tips), weight, 0), np.nan_to_num(tips)

    def off(self, p):
        """How far each set of numbers is off, in units of the noise, and the food at the last moment."""
        places = _places(p, self.tips.shape[1])
        food = _run(p, _profile(places, self.tips[0]), self.at, self.air, self.age)
        wrong = ((_read(food, places) - self.truth[:, None]) * self.weight[:, None]).transpose(1, 0, 2).reshape(len(p), -1)
        return _calm(np.concatenate([wrong, (p - USUAL) @ UNUSUAL.T], 1)), food[-1]

    def slopes(self, p, r):
        n = len(USUAL)
        moved = self.off(np.repeat(p, n, 0) + np.tile(np.diag(NUDGE), (len(p), 1)))[0].reshape(len(p), n, -1)
        j = (moved - r[:, None]) / NUDGE[None, :, None]
        return j, np.einsum("bki,bli->bkl", j, j)

    def draws(self, seed=0):
        """Sets of numbers that fit, each as often as it deserves."""
        n = len(USUAL)
        p = np.clip(np.array([USUAL + SPREAD[:, 0] * a + SPREAD[:, 1] * b for a in (-1.3, -0.4, 0.5, 1.4) for b in (-0.9, 0.9)]), LOW, HIGH)
        r, _ = self.off(p)
        cost, damp = (r * r).sum(1), np.full(len(p), 0.3)
        for turn in range(TURNS):
            j, h = self.slopes(p, r)
            step = np.linalg.solve(h + np.einsum("bkk->bk", h)[:, :, None] * np.eye(n) * damp[:, None, None], -np.einsum("bki,bi->bk", j, r)[:, :, None])[:, :, 0]
            wide = 1.2 * np.sqrt((SPREAD**2).sum(1))
            new = np.clip(p + np.clip(step, -wide, wide), LOW, HIGH)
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
        return np.clip(np.concatenate(found), LOW, HIGH), rng


def _by_rate(t, core, air, target):
    """Seconds until the target if it goes on as in the last minutes: between a straight line and Newton's law of the air's pull."""
    last = t >= t[-1] - RATE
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


def forecast(rows, target):
    """rows: [second, air, tip 1, tip 2, ...], None where nothing was heard. The answer: ((early, likely, late), curve, rest), counted from
    the last reading. Eight times of ten it is done between early and late. The curve has [second, likely, low, high]. rest is what carryover()
    says if it comes out at the target. None while there is too little to go on, or if it will not get there at this heat."""
    now = _now(rows)
    if now is None or now.core[-1] >= target:
        return None
    return now.until(target)


def carryover(rows):
    """What the middle will rise to if it comes out at the last reading: (low, likely, high, seconds until then). None as above."""
    now = _now(rows)
    return now and now.rest(now.food)


def _now(rows):
    """The food at the last reading, or None while there is too little to go on."""
    rows = np.array(rows, dtype=float)
    rows = rows[np.isfinite(rows[:, 2:]).any(1)]
    if len(rows) < 6 or rows[-1, 0] - rows[0, 0] < 240:
        return None
    age, now = rows[-1, 0] - rows[0, 0], rows[-1, 0]
    used = rows[rows[:, 0] >= now - max(WINDOW, age / 2)]
    t, span = used[:, 0], now - used[0, 0]
    if len(used) < 6 or span < 240 or np.isfinite(used[:, 1]).sum() < 4:
        return None
    at = np.linspace(t[0], now, min(POINTS, max(16, int(span / 40))))
    reach = max(45, (at[1] - at[0]) * 0.8)
    air = _curve(at, t, used[:, 1], reach)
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
    recent = np.linspace(0.4, 1.6, len(at))
    weight = np.sqrt(recent / recent.sum() * READINGS * min(1, span / 3000 + 0.15))[:, None] / noise
    fit = _Fit(at, air, tips, t[0] - rows[0, 0], weight)
    p, rng = fit.draws()

    # The food now, moved to what the sensors say now
    food, places = fit.off(p)[1], _places(p, len(inside))
    x = places[:, inside] ** 2
    mean = x.mean(1, keepdims=True)
    wrong = tips[-1, inside] - _read(food, places)[:, inside]
    bend = (wrong * (x - mean)).sum(1) / (((x - mean) ** 2).sum(1) + 0.05)
    food = food + wrong.mean(1, keepdims=True) + bend[:, None] * (R[None] ** 2 - mean)
    return _Now(rows, used, core, air, inside, p, rng, food, places)


class _Now:
    def __init__(self, *known):
        self.rows, self.used, self.core, self.air, self.inside, self.p, self.rng, self.food, self.places = known

    def rest(self, food):
        """On in the air of a room. Nothing with water in it is hotter than 212° at the start. It counts for the sensor that is the coldest when it comes out."""
        still, p = self.p.copy(), self.p
        still[:, 1] += np.log(self.rng.uniform(*STILL, len(p)))
        still[:, 8] = 0
        ahead = np.arange(0, REST, 90.0)
        after = _read(_run(still, np.minimum(food, 212), ahead, np.full((len(p), len(ahead)), float(ROOM)), self.rows[-1, 0] - self.rows[0, 0]), self.places)
        first = np.where(self.inside, after[0], np.inf).argmin(1)
        after = after[:, np.arange(len(p)), first]
        rise = np.quantile(after.max(0) - after[0], (0.1, 0.5, 0.9))
        low, likely, high = (float(v) for v in (rise[0] * 0.85, rise[1], rise[2] * 1.1 + 0.5))   # few rests were measured so far, so the range is wide
        return low, likely, high, float(np.median(ahead[after.argmax(0)]))

    def until(self, target):
        rows, used, core, air, inside, p, rng, food, places = (self.rows, self.used, self.core, self.air, self.inside, self.p, self.rng, self.food, self.places)
        return _until(rows, used, core, air, inside, p, rng, food, places, target, self.rest)


def _until(rows, used, core, air, inside, p, rng, food, places, target, rest):
    now, age, t = rows[-1, 0], rows[-1, 0] - rows[0, 0], used[:, 0]
    # On from here, with the air as it was over the last quarter of an hour, give or take
    ahead = np.concatenate([[0], np.cumsum(np.minimum(45 * 1.03 ** np.arange(230), 420))])
    ahead = ahead[ahead <= LONGEST]
    usual = np.nanmedian(used[t >= now - RATE, 1])
    drift = 1 + 0.05 * rng.normal(size=(len(p), 1)) * (1 - np.exp(-ahead / 1200))
    coming = (usual + (air[-1] - usual) * np.exp(-ahead / 300)) * drift
    states = _run(p, food, ahead, coming, now - rows[0, 0])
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

    if rate := _by_rate(rows[:, 0], np.nanmin(rows[:, 2:], 1), rows[:, 1], target):
        say = 1 / (1 + (likely / age / SAY) ** 1.5)
        pull = (rate / likely) ** say
        early, likely, late = early * pull, likely * pull, late * pull
    late = min(late, LONGEST)
    most = UNSURE[0] * likely + UNSURE[1] * age
    early = max(0.0, likely - np.hypot(likely - early, most))
    late = likely + np.hypot(late - likely, most * 1.15)
    steps = ahead < scale
    curve = [*zip((ahead[steps] * likely / scale).tolist(), path[steps].tolist(), band[0][steps].tolist(), band[1][steps].tolist())]
    last = np.interp(scale, ahead, band[0]), np.interp(scale, ahead, band[1])
    return (float(early), float(likely), float(late)), [*curve, (float(likely), float(target), *(float(v) for v in last))], carry
