"""The ways up of an open map: one family of natural slopes, as heights over the lower ground. Few and organic: many straight ones look bare.
The map (blocks.py), the kit (blocks_kit.py) and the check (walk.py) all read the same table; `python ramps.py` prints the size and the slope of every kind.
Each kind is seen from the edge it climbs to: `o` metres to the side, `d` metres into the upper ground, so the way goes down towards -d. Its middle line bends, it widens towards its foot, its sides are banks of
earth and stone and not walls. No way is steeper than 1 : 2.9 where one walks."""
import zlib

import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates

STEP, TONGUE, CELL = 4., 5., .5                          # a level; how far the way lies on the upper ground; the grid of the table
#            steps, length of the way, turn over the length in degrees (first half, second half), width at the edge and at the foot, height of a stair (0: a slope), how often it is taken
KINDS = {
    'Fan1A': (1, 19, (0, 0), 9, 19, 0, 1.2), 'Fan1B': (1, 22, (10, -22), 11, 23, 0, 1.2),
    'Bend1L': (1, 23, (18, 52), 8, 13, 0, 1.), 'Bend1R': (1, 23, (-18, -52), 8, 13, 0, 1.),
    'Broad1': (1, 26, (0, 6), 22, 34, 0, 1.6), 'Steps1': (1, 14, (4, -8), 8, 13, .33, .5),
    'Path1': (1, 16, (6, -14), 6, 9, 0, .5), 'Path2': (2, 31, (10, -24), 6, 10, 0, .5),
    'Fan2A': (2, 37, (8, -16), 10, 23, 0, 1.2), 'Bend2L': (2, 40, (24, 62), 9, 15, 0, 1.), 'Bend2R': (2, 40, (-24, -62), 9, 15, 0, 1.), 'Wind2': (2, 46, (52, -78), 9, 17, 0, 1.),
    'Long3L': (3, 60, (30, 58), 10, 18, 0, 1.6), 'Long3R': (3, 60, (-30, -58), 10, 18, 0, 1.6),
    'Great4L': (4, 80, (52, 36), 11, 18, 0, 3.), 'Great4R': (4, 80, (-52, -36), 11, 18, 0, 3.), 'Great6L': (6, 118, (66, 22), 12, 20, 0, 6.), 'Great6R': (6, 118, (-66, -22), 12, 20, 0, 6.)}     # a whole storey along its cliff
NAMES = list(KINDS)


def ss(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def lumps(R, shape, size):
    """Smooth noise of about -1..1, waves of `size` points."""
    q = R.normal(size=tuple(int(np.ceil(n / size)) + 4 for n in shape))
    r, c = np.mgrid[0:shape[0], 0:shape[1]] / size + 1.
    return map_coordinates(q, [r + R.random(), c + R.random()], order=3, mode='nearest') / 1.1


def line(name):
    """The middle of the way every half metre, from the edge down: o, d, and the distance walked."""
    _rise, run, (a, b), *_ = KINDS[name]
    s = np.arange(0, run + .01, .5)
    turn = np.radians(np.interp(s, [0, run * .12, run * .5, run], [0, 0, a, a + b]))
    return np.r_[0, np.cumsum(np.sin(turn[:-1]) * .5)], -np.r_[0, np.cumsum(np.cos(turn[:-1]) * .5)], s


def width(name, s):
    _rise, run, _turn, top, foot, *_ = KINDS[name]
    return np.interp(s, [0, run * .35, run], [top, top + .3 * (foot - top), foot])


def table(name):
    """Heights on a grid of half a metre: Z[d, o], the o and the d of its first point, how far each point lies outside the way itself (0: one walks there)."""
    rise, run, _turn, top, _foot, stair, _often = KINDS[name]
    R, high, steep = np.random.default_rng(zlib.crc32(name.encode())), rise * STEP, .55 + .08 * rise       # the higher, the steeper its bank
    lo, ld, ls = line(name)
    side = width(name, ls) / 2 + high / steep + 8
    o = np.arange(np.floor((lo - side).min()), np.ceil((lo + side).max()) + .1, CELL)
    d = np.arange(np.floor((ld - 12).min()), TONGUE + .1, CELL)
    O, D = np.meshgrid(o, d)
    way, far = np.zeros(O.shape), np.full(O.shape, 1e9)
    for a, b, s in zip(lo, ld, ls):
        q = np.hypot(O - a, D - b)
        near = q < far
        way[near], far[near] = s, q[near]
    # past the edge the way lies on the upper ground, past its foot it runs out
    past = np.hypot(O - lo[-1], D - ld[-1]) * np.sign((lo[-1] - lo[-3]) * (O - lo[-1]) + (ld[-1] - ld[-3]) * (D - ld[-1]))
    way = np.where(way >= run - .01, run + np.maximum(past, 0) * .8, way)
    far = np.where(D > 0, np.abs(O), np.where(way > run, np.minimum(far, np.abs((ld[-1] - ld[-3]) * (O - lo[-1]) - (lo[-1] - lo[-3]) * (D - ld[-1])) / np.hypot(lo[-1] - lo[-3], ld[-1] - ld[-3])), far))
    way, far = gaussian_filter(way, 1.6), np.maximum(gaussian_filter(far, 1.6), 0)
    way = way + min(.11 * run, 2.4) * ss(.45, 1., way / run) * lumps(R, O.shape, 13) + 2.2 * ss(.6, 1.1, way / run) * (far / width(name, run)) ** 2 * 4      # its foot is a tongue, not a line
    u = way / run
    fall = gaussian_filter(np.r_[np.zeros(20), np.linspace(0, 1, 41), np.ones(20)], 2.2)[20:61]
    z = high * (1 - np.interp(u, np.linspace(0, 1, 41), (fall - fall[0]) / (fall[-1] - fall[0])))
    z = np.where(way > run, -.05 - .16 * (way - run), z)
    sway = lumps(R, O.shape, 11)
    if stair:                                                             # beds of rock that stand out one after the other: every tread is walked, no rise is higher than a step
        k = (z + .10 * sway + .05 * lumps(R, O.shape, 4)) / stair
        z = np.where((way < run) & (D < 0), stair * (np.floor(k) + ss(.80, .98, k % 1)), z)
    z = gaussian_filter(z, .8) if not stair else z
    out = np.maximum(far - width(name, np.minimum(way, run)) / 2 * (1 + .10 * sway) - .5 * lumps(R, O.shape, 5), 0)
    bank = out * (steep + .14 * lumps(R, O.shape, 16)) + .35 * np.minimum(out, 1.2) ** 2 * .5
    rough = ss(0, 1.6, out) * np.clip(z, 0, 1.4) * (.24 * np.abs(lumps(R, O.shape, 4)) + .10 * lumps(R, O.shape, 2.2))
    walk = .05 * lumps(R, O.shape, 9) + .025 * lumps(R, O.shape, 3) - .07 * ss(.8, .2, far / np.maximum(width(name, np.minimum(way, run)) / 2, 1))      # trodden a little deeper in the middle
    z = z + .04 + walk * ss(high, high - .6, z) * ss(-.05, .5, z) + rough - bank
    z = np.where(D > 0, np.minimum(z, high + .04 - .17 * ss(TONGUE - 1.2, TONGUE, D) - bank), z)
    return z, float(o[0]), float(d[0]), out


_TABLES = {}


def heights(name):
    if name not in _TABLES:
        _TABLES[name] = table(name)
    return _TABLES[name]


def at(name, o, d):
    """Height of the way over the lower ground at some points; far under it where there is none."""
    z, o0, d0, _ = heights(name)
    return map_coordinates(z, [(np.asarray(d) - d0) / CELL, (np.asarray(o) - o0) / CELL], order=1, mode='constant', cval=-99.)


def turned(x, y, angle, o, d):
    """From the way to the country: `angle` in degrees, 0 goes down to the south, against the clock."""
    a = np.radians(angle)
    return x + np.cos(a) * o - np.sin(a) * d, y + np.sin(a) * o + np.cos(a) * d


def needs(name):
    """What the ground has to be for this way to fit: points (o, d) that lie on the lower level, points on the upper one, and points that only must not fall away."""
    lo, ld, ls = line(name)
    across = np.stack([-np.gradient(ld), np.gradient(lo)], -1)
    across /= np.hypot(*across.T)[:, None]
    low = [(lo[i] + across[i, 0] * f * w, ld[i] + across[i, 1] * f * w) for i in range(0, len(ls), 6) for w in [width(name, ls[i]) / 2 + .5] for f in (-1, -.5, 0, .5, 1) if ld[i] + across[i, 1] * f * w < -2.6]
    top = KINDS[name][3] / 2 + 1
    high = [(f * top, d) for d in (3.4, 6., 9.) for f in (-1, -.5, 0, .5, 1)]
    z, o0, d0, out = heights(name)
    r, c = np.nonzero((z > .3) & (out > 1.) & (np.arange(z.shape[0])[:, None] * CELL + d0 < -2.6))
    rest = np.c_[c * CELL + o0, r * CELL + d0][::23]
    return np.array(low), np.array(high), rest


if __name__ == '__main__':
    for n in NAMES:
        z, o0, d0, out = heights(n)
        on = (out == 0) & (z > .02) & (np.arange(z.shape[0])[:, None] * CELL + d0 < 0)
        gy, gx = np.gradient(gaussian_filter(z, 1.), CELL)
        print(f'{n:8s} {z.shape[1] * CELL:.0f} x {z.shape[0] * CELL:.0f} m, up {z.max():.2f} m, slope where one walks: middle {np.median(np.hypot(gx, gy)[on]):.2f}, steepest percent {np.percentile(np.hypot(gx, gy)[on], 99):.2f}', [len(q) for q in needs(n)])
