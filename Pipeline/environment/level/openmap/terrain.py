"""The tools a country is drawn with: noise, crests, lines, valleys cut by water, cliffs at the edge, mountains without a sheer place, and the ranges beyond.
A country (Project/map/country.py; examples/country.py is a small one) says how large it is and takes the tools from here:

    import terrain
    terrain.size(1024., Path(__file__).resolve().parent)      half a side in metres: a multiple of 512
    from terrain import *                                     N, X, Y, HALF, CELL, UNIT, STEP and the functions, for this size

Every field is a picture of N x N points, one every 4 m: rows go north, columns go east. Metres, Z up, origin in the middle of the map."""
import hashlib
import heapq
from pathlib import Path

import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates
from scipy.spatial import cKDTree

CELL = 4.
STEP, UNIT = 4., 8.                                      # one step of a terrace; the side of a block
FAR, WIDE = 16000., 64.                                  # the ranges beyond the country reach to here, on a grid of 64 m: nobody ever stands on them


def size(half, here):
    """The size of the country and its folder. Called before `from terrain import *`."""
    global HALF, HERE, N, AXIS, X, Y
    assert half % 512 == 0, 'half a side has to be a multiple of 512 m: the largest floor is 64 m, the valleys are cut on a grid of 16 m, and a square of the plan has 512 m'
    HALF, HERE, N = float(half), Path(here), int(2 * half / CELL) + 1
    AXIS = np.linspace(-HALF, HALF, N)
    X, Y = (q.astype(np.float32) for q in np.meshgrid(AXIS, AXIS))


def lerp(a, b, t):
    return a + (b - a) * t


def ss(a, b, v):
    """0 at a, 1 at b, smooth between; a may be the larger one."""
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def noise(seed, cell, octaves=4, gain=.5, wide=1., turn=0.):
    """Smooth noise of about -1..1 with waves of `cell` metres, `wide` times as long along the direction `turn` (degrees)."""
    out, total, R = np.zeros((N, N), np.float32), 0, np.random.default_rng(seed)
    a = np.radians(turn)
    for o in range(octaves):
        size = cell / 2 ** o
        if wide == 1:
            t = AXIS / size + R.random() * 50
            n = int(np.floor(t).min()), int(np.floor(t).max()) + 4
            weights = np.zeros((N, n[1] - n[0]), np.float32)
            i, f = np.floor(t).astype(int) - n[0], t - np.floor(t)
            for k, w in enumerate(((1 - f) ** 3 / 6, (3 * f ** 3 - 6 * f ** 2 + 4) / 6, (-3 * f ** 3 + 3 * f ** 2 + 3 * f + 1) / 6, f ** 3 / 6)):
                weights[np.arange(N), i + k] = w
            layer = weights @ R.normal(size=(n[1] - n[0],) * 2).astype(np.float32) @ weights.T
        else:
            u, v = (X * np.cos(a) + Y * np.sin(a)) / (size * wide), (Y * np.cos(a) - X * np.sin(a)) / size
            m = int(2.9 * HALF / size) + 8
            layer = map_coordinates(R.normal(size=(m, int(m / wide) + 8)), [v + m / 2, u + m / wide / 2 + 4], order=3, prefilter=False, mode='wrap')
        out += (layer * gain ** o).astype(np.float32)
        total += gain ** (2 * o)
    return out / (.62 * total ** .5)


def ridged(seed, cell, octaves=5):
    """Crests and valleys, 0..1: the crests of a rock face or of a range."""
    out, weight = np.zeros((N, N), np.float32), 1.
    for o in range(octaves):
        layer = (1 - np.minimum(np.abs(noise(seed + 100 * o, cell / 2.03 ** o, 1)), 1)) ** 2
        out, weight = out + layer * weight * .5 ** o, np.clip(layer * 1.6, 0, 1)
    return out / 1.6


def warped(field, by, seed, cell=500.):
    """A field pushed about by `by` metres in waves of `cell` metres: straight lines become natural ones."""
    dx, dy = noise(seed, cell, 3) * by / CELL, noise(seed + 1, cell, 3) * by / CELL
    r, c = np.mgrid[0:N, 0:N].astype(np.float32)
    return map_coordinates(field, [r + dy, c + dx], order=1, mode='nearest').astype(np.float32)


def along(line, step=6.):
    """A line through the points, as dense points: Catmull-Rom."""
    p = np.array(line, float)
    p = np.r_[[2 * p[0] - p[1]], p, [2 * p[-1] - p[-2]]]
    out = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        t = np.linspace(0, 1, max(2, int(np.linalg.norm(c - b) / step)), endpoint=False)[:, None]
        out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    return np.r_[np.concatenate(out), p[-2:-1]]


def beside(points, reach):
    """Distance of every cell to the points and which of them is nearest, up to `reach` metres."""
    near = np.zeros((N, N), bool)
    ij = np.clip(np.round((points[:, ::-1] + HALF) / CELL).astype(int), 0, N - 1)
    near[ij[:, 0], ij[:, 1]] = True
    near = distance_transform_edt(~near) * CELL < reach + 2 * CELL
    d, which = np.full((N, N), 1e6, np.float32), np.zeros((N, N), int)
    d[near], which[near] = cKDTree(points).query(np.c_[X[near], Y[near]])
    return d, which


def at(field, x, y):
    """The value of a field at some points."""
    return map_coordinates(field, [(np.atleast_1d(y) + HALF) / CELL, (np.atleast_1d(x) + HALF) / CELL], order=1, mode='nearest')


def rivers(z, strength, rounds, mouth):
    """Water runs off every slope down to its mouth and cuts its valleys (stream power, solved from the mouth upwards). On a grid of 16 m. `mouth`: where it leaves the land (a lake, a sea, a gate of the map)."""
    n = z.shape[0]
    R = np.random.default_rng(5)
    size, jitter = 4 * CELL, R.uniform(.75, 1.25, n * n).tolist()
    keep = strength.ravel().tolist()
    h = z.ravel().astype(float).tolist()
    mouths = np.flatnonzero(mouth).tolist()
    ways = [(-1, 1.), (1, 1.), (-n, 1.), (n, 1.), (-n - 1, 1.41), (-n + 1, 1.41), (n - 1, 1.41), (n + 1, 1.41)]
    for _ in range(rounds):
        done, down, far, order, heap = [False] * (n * n), list(range(n * n)), [1.] * (n * n), [], []
        for i in mouths:
            done[i] = True
            heap.append((h[i], i))
        heapq.heapify(heap)
        while heap:                                      # from the mouth upwards, always the lowest shore first: every cell finds its way down
            level, i = heapq.heappop(heap)
            order.append(i)
            c = i % n
            for w, length in ways:
                j = i + w
                if 0 <= j < n * n and abs(j % n - c) < 2 and not done[j]:
                    done[j], down[j], far[j] = True, i, length
                    heapq.heappush(heap, (max(h[j], level + .002), j))
        area = [1.] * (n * n)
        for i in reversed(order):
            if down[i] != i:
                area[down[i]] += area[i]
        for i in order:
            j = down[i]
            if j != i and h[i] > h[j]:
                f = keep[i] * jitter[i] * (area[i] * size * size) ** .42 / (far[i] * size)
                h[i] = (h[i] + f * h[j]) / (1 + f)
    return np.array(h, np.float32).reshape(n, n), np.array(area, np.float32).reshape(n, n)


def kept(z, strength, rounds, mouth):
    """The valleys of this very ground, from the last run if nothing under them has changed."""
    key, file = hashlib.sha1(z.round(3).tobytes() + strength.round(5).tobytes() + mouth.tobytes() + bytes([rounds])).hexdigest(), HERE / 'valleys.npz'
    if file.is_file() and str(np.load(file)['key']) == key:
        d = np.load(file)
        return d['h'], d['area']
    h, area = rivers(z, strength, rounds, mouth)
    np.savez_compressed(file, key=key, h=h, area=area)
    return h, area


def wall_cliff(wall, k, high):
    """A cliff `high` metres high where the mask `wall` (0 in the country, 1 at its edge) passes `k`, with a foot of its own. It belongs where the land is still made of blocks (below .40)."""
    g = np.maximum(gaussian_filter(np.hypot(*np.gradient(wall + .035 * noise(823, 130, 2), CELL)), 1.5), 4e-4)
    s = (wall + .035 * noise(823, 130, 2) - k) / g
    return high * (.16 * ss(-34, -9, s) + .84 * ss(-10, 4, s))


def cone(z, s, up, rounds=40):
    """The lowest ground over `z` (or the highest under it) that is nowhere steeper than `s`."""
    out, sign = z.copy(), 1 if up else -1
    ways = [(a, b) for a in range(-2, 3) for b in range(-2, 3) if (abs(a) + abs(b) in (1, 3) or abs(a) == abs(b) == 1)]
    for _ in range(rounds):
        before = out.copy()
        for a, b in ways:
            to, of = tuple(slice(max(v, 0), out.shape[0] + min(v, 0)) for v in (a, b)), tuple(slice(max(-v, 0), out.shape[0] + min(-v, 0)) for v in (a, b))
            out[to] = sign * np.maximum(sign * out[to], sign * out[of] - s[to] * CELL * np.hypot(a, b))
        if np.abs(out - before).max() < .05:
            break
    return out


def gentle(z, wall):
    """Mountains without a sheer place: 40 to 52 degrees at most. What is steeper than that is made of blocks and of rocks set into the slope: a sheer sheet has a saw-toothed edge."""
    s = (.84 + .44 * ss(-.5, .7, noise(761, 420, 3))).astype(np.float32)
    even = gaussian_filter((cone(z.astype(np.float32), s, True) + cone(z.astype(np.float32), s, False)) / 2, .8)
    return lerp(z, even, ss(.33, .40, wall))


def chutes(z, where, rounds=3, drops=260_000, steps=150):
    """What water did to the mountains: drops run down the steep ground, and where many pass the rock is carved. The ribs between keep their edge, so the crest stays calm and the flank does not."""
    R = np.random.default_rng(5)
    rows = np.flatnonzero(where > .15)
    for turn in range(rounds):
        gy, gx = np.gradient(gaussian_filter(z, 1.2), CELL)
        q = R.choice(rows, drops)
        y, x = (q // z.shape[1] + R.random(drops)).astype(np.float32), (q % z.shape[1] + R.random(drops)).astype(np.float32)
        u, v, flow = np.zeros(drops, np.float32), np.zeros(drops, np.float32), np.zeros(z.size, np.float32)
        for _ in range(steps):
            i = np.clip(y, 0, z.shape[0] - 1).astype(int) * z.shape[1] + np.clip(x, 0, z.shape[1] - 1).astype(int)
            np.add.at(flow, i, 1.)
            u, v = .45 * u - gx.ravel()[i], .45 * v - gy.ravel()[i]
            long = np.maximum(np.hypot(u, v), 1e-4)
            u, v = u / long, v / long
            x, y = x + u, y + v
        many = np.log1p(gaussian_filter(flow.reshape(z.shape), .7))
        z = z - where * gaussian_filter(np.clip(many - 1.6, 0, 3.2), .6) * (7., 5., 3.5)[turn]
    return z.astype(np.float32)


def free_noise(x, y, seed, cell, octaves=4):
    """The same noise at any points."""
    out = 0
    for o in range(octaves):
        grid = np.random.default_rng(seed + o).normal(size=(64, 64))
        out = out + map_coordinates(grid, [y * 2 ** o / cell + 32, x * 2 ** o / cell + 32], order=3, prefilter=False, mode='grid-wrap') * .5 ** o
    return out / .72


def beyond(z):
    """What lies outside: ranges behind ranges, each higher than the one before it, so that there is always another line behind the mountains of the edge."""
    a = np.arange(-FAR, FAR + 1, WIDE)
    x, y = np.meshgrid(a, a)
    out = np.maximum(np.maximum(np.abs(x), np.abs(y)) - HALF, 0)
    r = np.hypot(x, y) + free_noise(x, y, 51, 5200, 3) * 900
    crest = np.clip(1 - np.abs(free_noise(x, y, 61, 3000, 5)), 0, 1) ** 2
    h = 90 + 60 * free_noise(x, y, 71, 1700, 3)
    for at_r, broad, high in ((HALF + 2236, 900, 520), (HALF + 4836, 1300, 980), (HALF + 8536, 1900, 1650)):
        h += high * np.exp(-((r - at_r) / broad) ** 2) * (.30 + .85 * crest) * (.70 + .30 * free_noise(x, y, 81 + int(at_r), 2600, 2))
    edge = map_coordinates(gaussian_filter(z, 6), [(np.clip(y, -HALF, HALF) + HALF) / CELL, (np.clip(x, -HALF, HALF) + HALF) / CELL], order=1, mode='nearest')
    return lerp(edge, h, ss(0, 1500, out)).astype(np.float32)


_OUT = {}


def beyond_at(x, y):
    """Height of the ranges beyond at some points; far below outside them."""
    if 'h' not in _OUT:
        _OUT['h'] = np.load(HERE / 'beyond.npz')['h']
    return map_coordinates(_OUT['h'], [(np.atleast_1d(y) + FAR) / WIDE, (np.atleast_1d(x) + FAR) / WIDE], order=1, mode='constant', cval=-1e4)
