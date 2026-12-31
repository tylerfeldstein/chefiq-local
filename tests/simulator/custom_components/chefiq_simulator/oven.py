"""Simulated food for the tests and the simulated thermometers. On purpose it is another model than forecast.py: a cylinder or a slab on
a finer grid, an oven that cycles, a surface that sweats, a probe that is off centre, readings in tenths of °C and gaps.
"""

from functools import lru_cache

import numpy as np


@lru_cache
def cook(radius_cm, oven_f, start_f=40, geometry=1.5, hours=8, h=22, wet=0.35, off=0.0, door=(), seed=1, step=20, spread=(0, 0.18, 0.42, 0.7), out=None, boils=1000):
    """Rows of (seconds, tip 1 to 4, air) in °F. geometry: 0 is a slab, 1 a cylinder, 2 a ball. h: how well the air heats. off: how far
    the point is from the middle. door: (from, to) when the oven is open. out: the second it is taken out.
    boils: °C, above which nothing in it gets, because it has water in it. Only strong dry heat comes that far."""
    rng = np.random.default_rng(seed)
    n, k, density, capacity = 40, 0.47, 1050, 3400
    radius = radius_cm / 100
    dr = radius / (n - 1)
    r = np.linspace(0, radius, n)
    spreads = k / density / capacity
    dt = min(0.2 * dr * dr / spreads, 5)
    temp = np.full(n, (start_f - 32) / 1.8)
    hot = (oven_f - 32) / 1.8
    places = [min(abs(off - s), 1) * radius for s in spread]
    rows, t, due, air = [], 0.0, 0, 20.0
    while t < hours * 3600:
        wanted = 22 if out is not None and t >= out else hot * 0.55 if any(a <= t < b for a, b in door) else hot + 6 * np.sin(t / 420)
        air += (wanted - air) * dt / 90
        give = 9 if out is not None and t >= out else h
        lap = np.empty(n)
        lap[1:-1] = (temp[2:] - 2 * temp[1:-1] + temp[:-2]) / dr**2 + geometry / r[1:-1] * (temp[2:] - temp[:-2]) / (2 * dr)
        lap[0] = (1 + geometry) * 2 * (temp[1] - temp[0]) / dr**2
        skin = temp[-1]
        pressure = 610.8 * np.exp(17.27 * skin / (skin + 237.3))
        sweat = min(wet * 0.0155 * max(pressure - 1200, 0) * max(0, 1 - t / (hours * 5400)), 0.92 * give * max(air - skin, 0) + 50)
        flow = give * (air - skin) - sweat
        lap[-1] = (2 * temp[-2] + 2 * dr * flow / k - 2 * skin) / dr**2 + geometry / radius * flow / k
        temp = np.minimum(temp + spreads * dt * lap, boils)
        t += dt
        if t >= due:
            due += step
            if rng.random() < 0.8:
                say = lambda x: round(x + rng.normal(0, 0.05), 1) * 1.8 + 32
                rows.append((t, *(say(np.interp(p, r, temp)) for p in places), say(air * 0.55 + skin * 0.45)))
    return np.array(rows)


@lru_cache
def pan(thick_cm, pan_f=400, start_f=42, turn=60, minutes=10, waits=0, out=None, seed=1, step=15, spread=(0, 0.01, 0.03, 0.06)):
    """The same rows for a slab in a pan: the heat comes from below, and every so many seconds it is turned. The needle lies flat in the middle, its
    sensors a little higher one after the other. waits: seconds on the counter before it goes in."""
    rng = np.random.default_rng(seed)
    n, k, spreads = 31, 0.48, 1.32e-7
    dx = thick_cm / 100 / (n - 1)
    dt = min(0.2 * dx * dx / spreads, 1)
    temp, x = np.full(n, (start_f - 32) / 1.8), np.linspace(0, 1, n)
    rows, due, seconds = [], 0, waits + minutes * 60
    for t in np.arange(0, seconds, dt):
        there = t >= waits and (out is None or t < out)
        if t >= due:
            due += step
            say = lambda v: round(v + rng.normal(0, 0.05), 1) * 1.8 + 32
            rows.append((t, *(say(np.interp(0.5 + s, x, temp)) for s in spread), say(38 if there else 22)))
        # Above the boiling point the steam lifts the meat off the pan, and the open side sweats
        below = (260 if temp[0] < 99 else 90) * ((pan_f - 32) / 1.8 - temp[0]) if there else 8 * (22 - temp[0])
        above = 10 * (22 - temp[-1]) - 0.009 * max(610.8 * np.exp(17.27 * temp[-1] / (temp[-1] + 237.3)) - 1500, 0)
        lap = np.empty(n)
        lap[1:-1] = temp[2:] - 2 * temp[1:-1] + temp[:-2]
        lap[0] = 2 * (temp[1] - temp[0]) + 2 * dx * below / k
        lap[-1] = 2 * (temp[-2] - temp[-1]) + 2 * dx * above / k
        temp = temp + spreads * dt / dx**2 * lap
        if there and int((t - waits) / turn) != int((t + dt - waits) / turn):
            temp = temp[::-1].copy()
    return np.array(rows)
