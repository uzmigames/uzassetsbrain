"""An open map cut into reusable blocks.     LEVEL_HOME=<Environments/Name> Tools/mesh-venv/Scripts/python.exe Pipeline/environment/level/openmap/blocks.py
Reads Project/map/country.py: what the land wants to be (examples/country.py shows a small one).
The map is a number for every corner of a grid of 8 m: how many steps of 4 m the ground there lies up. From these numbers come all the blocks, and each of them is one of a small set:
  floors    flat squares of 8, 16, 32 and 64 m
  cliffs    straight, corner outwards, corner inwards; one step or three steps high; each side of a block is crossed 2, 4 or 6 m along it, so that a wall can wind
  screes    the foot of a cliff, same shapes
  ramps     natural slopes of one, two or three steps, bent and of different widths (ramps.py), set against a cliff at its own angle
  water     flat squares, 0.6 m under the next step: 1 lakes and rivers, 2 pools one step down in a terrace, 3 melt (whoever falls in is dead)
To change the map, change a number (EDITS) or a table of country.py and run it again; in the engine every block is a piece of its own that can be moved, copied and taken out.
Writes into Project/map/   blocks.npz     every block and where it stands, the ramps, the level of the ground every 2 m, and what is reached on foot
                           country.npz    height, water and masks on the grid of 4 m;  beyond.npz    the ranges outside
                           country.json   regions, places, roads, gates
                           land.npz, cut.npz, valleys.npz    kept from the last run, made again when country.py changes
The first run of a map of 8 km takes minutes, one of 2 km well under one. Then walk.py judges the result as a level."""
import hashlib
import inspect
import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy.ndimage import binary_dilation, binary_opening, distance_transform_edt, gaussian_filter, gaussian_filter1d, maximum_filter, minimum_filter
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import breadth_first_order, connected_components
from skimage.graph import MCP_Geometric
from skimage.measure import label

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import level_home as H   # noqa: E402
import ramps as W   # noqa: E402

C, HERE = H.table('country', 'openmap/examples/country.py'), H.MAP

U, STEP = C.UNIT, C.STEP
M = int(2 * C.HALF / U)                                  # blocks along a side
FINE = 4 * M                                             # the ground looked at every 2 m
S, O, I = 0, 1, 2                                        # straight, corner outwards, corner inwards
LEAST = 1.                                               # hectares: a terrace smaller than that is given to the one beside it
APART, ROOM = 420., 90.                                  # metres between two ramps on the same edge, and between any two that are not needed to join the country
FIRST = round((C.BASE - 2) / STEP)                       # the level of the lowest storey: the great cliffs lie at whole storeys over it
EVERY = round(C.STOREY / STEP)                           # steps in a storey
FILL = 3.4                                               # water over its bed: 0.6 m under the next step, one swims to the shore and climbs out
WAYS = ((1, 0), (0, 1), (-1, 0), (0, -1))                # cosine and sine of the quarter turns
BLOCKS = .40                                             # up to here (the mask `wall` of country.py) the ground is made of blocks, behind it stand mountains
EDGE = .13                                               # where the mountains of the edge begin (the same mask)
HA = 4e-4                                                # hectares of one point of that picture
FACES = lambda shape: 'ABCD' if shape == 'S44' else 'AB'  # noqa: E731   so many different pieces of rock of one shape: along a straight wall the same shape comes again and again
PLUGS = HERE / 'plugs.json'                               # row, column and level of the corners raised by walk.py: pockets nobody gets out of
EDITS = []                                               # (x, y, radius, level): hand-made changes, laid over everything else before the blocks are cut


def floor(k):
    """Height of a level in metres."""
    return STEP * k + 2


# ------------------------------------------------ levels
def cut_levels(z):
    """Height -> level of every corner. Two edges never run closer than 48 m: where the ground is steeper they come together to one higher cliff. The great ones are set first (every
    four storeys, every two, every one), so that they stay where the land wants them, and the small ones between them give way."""
    want = (z[::2, ::2] - 2) / STEP
    want = gaussian_filter(want, 1.2)
    lo, hi = int(np.floor(want.min())), int(np.ceil(want.max()))
    disc = np.hypot(*np.mgrid[-3:4, -3:4]) < 3.3
    done = {lo: np.ones(want.shape, bool), hi + 1: np.zeros(want.shape, bool)}
    left = list(range(lo + 1, hi + 1))
    for every in (4 * EVERY, 2 * EVERY, EVERY, max(EVERY // 2, 1), 1):
        for k in [k for k in left if (k - FIRST) % every == 0]:
            left.remove(k)
            low, high = max(j for j in done if j < k), min(j for j in done if j > k)
            a, b = done[high], done[low]
            m = ((want >= k - .5) | a) & b
            for _ in range(2):
                m = a | binary_opening(np.pad(m & ~a, 4, mode='edge'), disc)[4:-4, 4:-4]
                m = b & ~binary_opening(np.pad(b & ~m, 4, mode='edge'), disc)[4:-4, 4:-4]
            done[k] = m
    level = np.full(want.shape, lo, np.int16)
    for k in range(lo + 1, hi + 1):
        level += done[k]
    return level


def merge(L, least, keep):
    """Terraces smaller than `least` hectares go to the neighbour they share most of their edge with: what is too small to be a place needs no ramp. `keep`: corners left alone."""
    L = L.copy()
    for _ in range(6):
        piece = label(L.astype(np.int32) + 200, connectivity=1, background=-1) - 1
        n, flat = piece.max() + 1, piece.ravel()
        size, level = np.bincount(flat, minlength=n), np.zeros(n, np.int16)
        level[flat] = L.ravel()
        small = (size * U * U * 1e-4 < least) & (np.bincount(flat, keep.ravel(), n) == 0)
        a = np.r_[piece[:, :-1].ravel(), piece[:-1].ravel()]
        b = np.r_[piece[:, 1:].ravel(), piece[1:].ravel()]
        a, b = np.r_[a, b], np.r_[b, a]
        q = (a != b) & small[a] & (size[a] <= size[b])
        if not q.any():
            break
        pair, count = np.unique(a[q].astype(np.int64) * n + b[q], return_counts=True)
        a, b = pair // n, pair % n
        order = np.lexsort((count - 2 * np.abs(level[a].astype(int) - level[b]), a))      # the last of each: the longest edge, the smallest step
        a, b = a[order], b[order]
        last = np.r_[a[1:] != a[:-1], True]
        a, b = a[last], b[last]
        ok = ~small[b] | (size[b] > size[a])
        to = level.copy()
        to[a[ok]] = level[b[ok]]
        L = to[piece]
    return L


def ponds(L, flag):
    """The pools (water 2) lie one step down in their terrace, with a rim of 16 m left round them."""
    pool = binary_opening(flag[::2, ::2] == 2, np.ones((3, 3)))
    rim = (maximum_filter(L, 5) != minimum_filter(L, 5))
    return np.where(binary_opening(pool & ~rim, np.ones((3, 3))), L - 1, L).astype(np.int16)


def shut(L, wall):
    """The foot of the mountains, a closed ring round the country, stands three steps or more over any ground beside it, so that nobody walks out of the map over a low place."""
    beside = maximum_filter(np.where(wall < .16, L, -999), 13)
    return np.where((wall > .16) & (wall < .26), np.maximum(L, beside + 3), L).astype(np.int16)


def walls(L):
    """One row per step of cliff: level it leads up to, row and column of the block, kind, quarter turns, and the two crossings (2, 4, 6)."""
    rows = []
    for k in range(int(L.min()) + 1, int(L.max()) + 1):
        m = L >= k
        row, col = np.flatnonzero(m.any(1) & ~m.all(1)), np.flatnonzero(m.any(0) & ~m.all(0))
        if not len(row) or not len(col):
            continue
        q = slice(max(row[0] - 6, 0), row[-1] + 7), slice(max(col[0] - 6, 0), col[-1] + 7)
        m, g = m[q], gaussian_filter(m[q].astype(np.float32), 1.3, mode='nearest')
        around = lambda f: np.stack([f[:-1, :-1], f[:-1, 1:], f[1:, 1:], f[1:, :-1]])   # noqa: E731   the corners against the clock: south-west, south-east, north-east, north-west
        c, v = around(m), around(g)
        n = c.sum(0)
        j, i = np.nonzero((n > 0) & (n < 4))
        c, v, n = c[:, j, i], v[:, j, i], n[j, i]
        w, d = np.roll(v, -1, 0), np.roll(c, -1, 0)
        gap = np.where(np.abs(w - v) > 1e-4, w - v, 1)
        cross = 2 * np.clip(np.round(4 * (.5 - v) / gap), 1, 3).astype(int)  # along the side from corner e to corner e + 1
        cross[((v < .5) == c) | ((w < .5) == d)] = 4
        opposite = (n == 2) & (c[0] == c[2])

        def put(kind, z, first, second):
            turn = (first - 2) % 4
            rows.append(np.c_[np.full(len(z), k), j[z] + q[0].start, i[z] + q[1].start, np.full(len(z), kind), turn, cross[(1 + turn) % 4, z], cross[(second + turn) % 4, z]])
        z = np.flatnonzero(n == 1)
        put(O, z, c[:, z].argmax(0), 2)
        z = np.flatnonzero(n == 3)
        put(I, z, c[:, z].argmin(0), 2)
        z = np.flatnonzero((n == 2) & ~opposite)
        put(S, z, (c[:, z] & d[:, z]).argmax(0), 3)
        z = np.flatnonzero(opposite)
        put(O, z, c[:, z].argmax(0), 2)
        put(O, z, c[:, z].argmax(0) + 2, 2)
    return np.concatenate(rows).astype(np.int32)


def line_of(kind, p, q, n=33):
    """The edge inside a block, metres from its south-west corner. Straight: high ground in the north, from the east side to the west side. Corners: round the north-east one, from the
    east side to the north side; it is the high one (outwards) or the low one (inwards). `p`, `q`: where it crosses, against the clock."""
    t = np.linspace(0, 1, n)[:, None]
    if kind == S:
        a, b = np.array([8., p]), np.array([0., 8 - q])
        c, d = a - (3.1, 0), b + (3.1, 0)
    else:
        a, b = np.array([8., p]), np.array([8. - q, 8.])
        c, d = a - (.5523 * q, 0), b - (0, .5523 * (8 - p))
    return (1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * c + 3 * (1 - t) * t ** 2 * d + t ** 3 * b


def high_part(kind, p, q, turn):
    """Which of the 4 x 4 points of a block lie on the high ground."""
    x, y = np.meshgrid(np.arange(4) * 2 + 1., np.arange(4) * 2 + 1.)
    e = line_of(kind, p, q, 65)
    if kind == S:
        up = y > np.interp(x, e[::-1, 0], e[::-1, 1])
    else:
        ring = np.r_[e, [[8., 8.]]]
        up = np.zeros((4, 4), bool)
        for a, b in zip(ring, np.roll(ring, -1, 0)):
            if a[1] != b[1]:
                up ^= ((a[1] > y) != (b[1] > y)) & (x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0])
        up = up if kind == O else ~up
    return np.rot90(up, -turn)


def ground(L, w):
    """The level of the ground every 2 m, from the blocks themselves, and the lowest level of every block."""
    low = np.minimum.reduce([L[:-1, :-1], L[1:, :-1], L[:-1, 1:], L[1:, 1:]])
    g = np.repeat(np.repeat(low, 4, 0), 4, 1).astype(np.int16)
    code = w[:, 4] * 1000 + w[:, 3] * 100 + w[:, 5] * 10 + w[:, 6]
    for c in np.unique(code):
        j, i = w[code == c, 1] * 4, w[code == c, 2] * 4
        for a, b in np.argwhere(high_part(c // 100 % 10, c // 10 % 10, c % 10, c // 1000)):
            np.add.at(g, (j + a, i + b), 1)
    return g, low


# ------------------------------------------------ who can go where
def open_ground(g):
    """Points with flat ground right round them."""
    return maximum_filter(g, 3) == minimum_filter(g, 3)


def fields(g, flag):
    """Every field: flat ground at one level that hangs together by passages of 6 m or more. Its size in points of 2 m, its level, and what kind of water covers it (0: none).
    What lies at the foot and at the edge of a cliff belongs to the field beside it."""
    core = open_ground(g)
    piece = label(np.where(core, g.astype(np.int32) + 200, -1), connectivity=1, background=-1) - 1
    for same in (True, True, False, False, False, False):
        for a, b in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            to, of = tuple(slice(max(v, 0), FINE + min(v, 0)) for v in (a, b)), tuple(slice(max(-v, 0), FINE + min(-v, 0)) for v in (a, b))
            take = (piece[to] < 0) & (piece[of] >= 0) & (~np.bool_(same) | (g[to] == g[of]))
            piece[to] = np.where(take, piece[of], piece[to])
    piece = np.maximum(piece, 0)
    flat = piece.ravel()
    n = flat.max() + 1
    size = np.bincount(flat, minlength=n)
    flag = np.repeat(np.repeat(flag[:-1, :-1], 2, 0), 2, 1).ravel()
    kind, level = np.zeros(n, np.int8), np.zeros(n, np.int16)
    for k in (1, 2, 3):
        kind[np.bincount(flat, flag == k, n) > .5 * size] = k
    level[flat[core.ravel()]] = g[core]
    return piece, size, level, kind


def meets(piece):
    """Pairs of pieces that touch."""
    n, out = int(piece.max()) + 1, []
    for a, b in ((piece[:, :-1], piece[:, 1:]), (piece[:-1], piece[1:])):
        c = a != b
        out.append(np.unique(a[c].astype(np.int64) * n + b[c]))
    k = np.unique(np.concatenate(out))
    return np.c_[k // n, k % n]


def reach(touch, level, kind, dead, joined, start):
    """Pieces one gets to from `start` on foot, swimming and falling, and the pieces from which one gets back to it. A step up of 4 m is climbed by nobody, except out of water."""
    a, b = np.r_[touch, touch[:, ::-1]].T
    ok = ~dead[a] & ~dead[b] & ((level[a] >= level[b]) | (kind[a] > 0) & (kind[b] == 0) & (level[b] == level[a] + 1))
    a, b = np.r_[a[ok], joined[:, 0], joined[:, 1]], np.r_[b[ok], joined[:, 1], joined[:, 0]]
    m = csr_matrix((np.ones(len(a), np.int8), (a, b)), shape=(len(level),) * 2)
    out, back = np.zeros(len(level), bool), np.zeros(len(level), bool)
    out[breadth_first_order(m, start, return_predecessors=False)] = True
    back[breadth_first_order(m.T.tocsr(), start, return_predecessors=False)] = True
    return out, back


def spot(x, y):
    """Row and column of a point in the picture of 2 m."""
    return tuple(np.clip(((np.asarray(v) + C.HALF) / 2).astype(int), 0, FINE - 1) for v in (y, x))


def find_ramps(L, w, g, piece, dead, kind):
    """Every place where a way up fits, at the angle the cliff has there. Rows: x, y of its upper edge, angle in degrees (0: it goes down to the south), piece below, piece above, which way of ramps.py, steps it climbs,
    level below."""
    w = w[(w[:, 3] == S) & (np.minimum(w[:, 1], w[:, 2]) > 12) & (np.maximum(w[:, 1], w[:, 2]) < M - 13)]
    edge = (w[:, 5] + 8 - w[:, 6]) / 2. - 4
    c, s = np.array(WAYS)[w[:, 4]].T
    x, y = w[:, 2] * U - C.HALF + 4 - s * edge, w[:, 1] * U - C.HALF + 4 + c * edge
    # the direction of this one step of cliff over 60 m; what stands beside it, higher or lower, does not turn it
    d = np.arange(-3, 5)
    bell, lean = np.exp(-((d - .5) / 1.6) ** 2 / 2), (d - .5) * np.exp(-((d - .5) / 1.6) ** 2 / 2)
    gx = gy = 0.
    for a, r in enumerate(d):
        for b, q in enumerate(d):
            up = L[w[:, 1] + r, w[:, 2] + q] >= w[:, 0]
            gx, gy = gx + up * (bell[a] * lean[b]), gy + up * (lean[a] * bell[b])
    angle = np.degrees(np.arctan2(-gx, gy))
    off = (angle - np.degrees(np.arctan2(s, c)) + 180) % 360 - 180          # never more than 32 degrees off what the block itself says
    ok = np.abs(off) < 32
    w, x, y, angle = w[ok], x[ok], y[ok], angle[ok]
    x, y = W.turned(x, y, angle, 0, -1.2)
    out = []
    for number, name in enumerate(W.NAMES):
        rise = W.KINDS[name][0]
        low, high, rest = W.needs(name)
        live, below = np.arange(len(w)), w[:, 0] - rise
        for points, want in ((low[::7], 0), (high, rise), (low, 0), (rest, None)):
            for o, d in points:
                here = g[spot(*W.turned(x[live], y[live], angle[live], o, d))]
                live = live[here == below[live] + want] if want is not None else live[here >= below[live]]
        foot = W.line(name)
        lower, upper = piece[spot(*W.turned(x[live], y[live], angle[live], foot[0][-1], foot[1][-1]))], piece[spot(*W.turned(x[live], y[live], angle[live], 0, 7.))]
        ok = ~dead[lower] & (kind[lower] == 0) & (kind[upper] == 0) & (lower != upper)
        live, lower, upper = live[ok], lower[ok], upper[ok]
        out.append(np.c_[x[live], y[live], angle[live], lower, upper, np.full(len(live), number), np.full(len(live), rise), below[live]])
    return np.concatenate(out)


def choose_ramps(found, size):
    """Few, and each of them where it is needed. First what joins the fields, the large ones before the small, by any of the ways that fit there; then, on long edges between large fields, another one far from the first."""
    busy, out = {}, []
    dice = lambda *v: np.sin(sum(a * b for a, b in zip(v, (.129898, .78233, 3.7719)))) * 43758.5453 % 1   # noqa: E731   by the place, so that a change in one corner of the map leaves the ramps of the others where they are
    pair = found[:, 3].astype(np.int64) * 2 ** 32 + found[:, 4].astype(np.int64)
    weight = np.minimum(size[found[:, 3].astype(int)], size[found[:, 4].astype(int)])
    often = np.array([W.KINDS[n][-1] for n in W.NAMES])[found[:, 5].astype(int)]
    # which kind comes first is drawn once for every pair of fields: what fits in few places gets its turn too
    order = np.lexsort((dice(found[:, 0], found[:, 1]), -dice(np.sin(found[:, 3]) * 900, np.sin(found[:, 4]) * 900, found[:, 5] * 7) ** (1 / often), pair, -weight))
    found, pair = found[order], pair[order]
    cuts = np.r_[0, np.flatnonzero(np.diff(pair)) + 1, len(pair)]
    root = list(range(len(size)))

    def top(a):
        while root[a] != a:
            root[a] = a = root[root[a]]
        return a

    def free(q, apart):
        cell = int(q[0] // 100), int(q[1] // 100)
        if any(np.hypot(p[0] - q[0], p[1] - q[1]) < apart for i in (-1, 0, 1) for j in (-1, 0, 1) for p in busy.get((cell[0] + i, cell[1] + j), ())):
            return False
        busy.setdefault(cell, []).append(q)
        out.append(q)
        return True
    for a, b in zip(cuts, cuts[1:]):
        u, v = top(int(found[a, 3])), top(int(found[a, 4]))
        if u != v and size[int(found[a, 4])] * HA > .08 and any(free(q, 27) for q in found[a:b][:400]):
            root[u] = v
    for a, b in zip(cuts, cuts[1:]):
        if min(size[int(found[a, 3])], size[int(found[a, 4])]) * HA < 3:
            continue
        rest = found[a:b]
        for q in [q for q in out if q[3] == found[a, 3] and q[4] == found[a, 4]]:
            rest = rest[np.hypot(rest[:, 0] - q[0], rest[:, 1] - q[1]) > APART]
        while len(rest):
            q = rest[0]
            rest = rest[np.hypot(rest[:, 0] - q[0], rest[:, 1] - q[1]) > APART] if free(q, ROOM) else rest[1:]
    return np.array(out)


class Ground:
    """The country as it lies now: its blocks, its fields, its ramps, and who gets where."""
    spans = [(C.PLACES[a][1:3] if isinstance(a, str) else a, C.PLACES[b[1]][1:3]) for _w, stops in C.ROADS.values() for a, b in zip(stops, stops[1:]) if b[0] == 'span']

    def __init__(s, L, flag, wall):
        s.L, s.w = L, walls(L)
        s.g, s.low = ground(L, s.w)
        s.piece, s.size, s.level, s.kind = fields(s.g, flag)
        n, flat, at = len(s.size), s.piece.ravel(), lambda p: s.piece[spot(*p)]
        s.dead = s.kind == 3
        found = find_ramps(L, s.w, s.g, s.piece, s.dead, s.kind)
        s.ramps = choose_ramps(found[wall[tuple(((found[:, k] + C.HALF) / U).astype(int) for k in (1, 0))] < EDGE], s.size)      # none up the cliff that shuts the country in
        s.touch = meets(s.piece)
        joined = np.r_[s.ramps[:, 3:5].astype(int), np.array([[at(a), at(b)] for a, b in s.spans], int).reshape(-1, 2)]
        rim = np.bincount(flat, np.repeat(np.repeat(wall[:-1, :-1] > EDGE, 4, 0), 4, 1).ravel(), n) > .5 * s.size
        a, b = np.r_[s.touch, s.touch[:, ::-1]].T
        swim = (s.kind[a] > 0) & (s.kind[b] == 0) & (s.level[b] == s.level[a] + 1) | (s.kind[a] > 0) & (s.kind[b] > 0) & (s.level[a] == s.level[b])
        both = np.r_[s.ramps[:, 3:5].astype(int), np.c_[a, b][swim]]       # a bridge is not counted: it may not be the only way
        s.group = connected_components(csr_matrix((np.ones(len(both), np.int8), both.T), shape=(n, n)), directed=False)[1]      # what is joined both ways, without a fall
        s.area = np.bincount(s.group, np.where(s.dead | rim, 0, s.size)) * HA
        main = s.group == s.area.argmax()
        s.start = np.where(main, s.size, 0).argmax()                      # the largest field of the largest group
        out, back = reach(s.touch, s.level, s.kind, s.dead, joined, s.start)
        s.home, s.trap = out & back & ~s.dead, out & ~back & ~s.dead
        s.far = ~s.home & ~s.dead & ~rim & (s.size * HA > 1.)
        s.corner = np.pad(s.piece[::4, ::4], ((0, 1), (0, 1)), mode='edge')          # the field at every corner of the grid
        s.missing = [k for k, p in {**{k: p[1:3] for k, p in C.PLACES.items()}, **C.ENTRY}.items() if s.group[at(p)] != s.group[s.start]]
        s.worth = np.sqrt((s.area ** 2).sum()) - 40 * len(s.missing) - 3 * s.size[s.trap].sum() * HA

    def fill(s, L, most, one=None):
        """Holes nobody gets out of, up to `most` hectares, are raised to the lowest ground round them that one can leave; a pit in a lake to the water round it. `one`: only the hole of that number, in order of size."""
        a, b = s.touch[s.trap[s.touch].all(1)].T
        hole = connected_components(csr_matrix((np.ones(len(a), np.int8), (a, b)), shape=(len(s.size),) * 2), directed=False)[1]
        a, b = np.r_[s.touch, s.touch[:, ::-1]].T
        way = s.trap[a] & s.home[b] & ((s.kind[b] == 0) | (s.kind[b] == s.kind[a]))
        up, area = np.full(len(s.size), 999), np.bincount(hole[s.trap], s.size[s.trap] * HA, len(s.size))
        np.minimum.at(up, hole[a[way]], s.level[b[way]])
        level = np.where(s.trap & (area[hole] <= most) & (True if one is None else hole == np.argsort(-area, kind='stable')[one]), up[hole], 999)[s.corner]
        here = (level < 999) & (level > L)
        L[here] = level[here]
        return int(here.sum())


def stairs(L, group, area, main, busy, least, seed, only=None):
    """Fields that ramps join are a group. Every group larger than `least` hectares gets one way to a group larger than itself (or to the main one): a straight stair of terraces, each 32 m long
    and 40 m wide, where it changes least of the ground. `only`: that group alone, straight to the main one, as far as 600 m and on wider terraces. Changes L and marks the ground as busy; says how many were made."""
    made, R = 0, np.random.default_rng(3 + seed)
    rank = np.where(np.arange(len(area)) == main, np.inf, area + np.arange(len(area)) * 1e-9)
    here = np.argsort(group.ravel(), kind='stable')
    start = np.searchsorted(group.ravel()[here], np.arange(len(area) + 1))
    tread, half = (4, 2) if only is None else (5, 3)                      # corners of 8 m
    side = np.arange(-half, half + 1)
    for a in np.argsort(-area):
        if area[a] < least or a == main or only is not None and a != only:
            continue
        r, c = np.unravel_index(R.permutation(here[start[a]:start[a + 1]])[:2500], L.shape)
        ways = []
        for k, (dy, dx) in enumerate(((0, 1), (0, -1), (1, 0), (-1, 0))):
            for d in (3, 5, 8, 12, 17, 24, 33, 45) + (() if only is None else (54, 64, 75)):
                y, x = r + dy * d, c + dx * d
                ok = (np.minimum(np.minimum(r, c), np.minimum(y, x)) > 8) & (np.maximum(np.maximum(r, c), np.maximum(y, x)) < M - 8)
                y, x = np.where(ok, y, 0), np.where(ok, x, 0)
                up = np.abs(L[y, x].astype(int) - L[r, c])
                ok &= (area[group[y, x]] >= least) & (rank[group[y, x]] > rank[a] if only is None else group[y, x] == main) & (up * tread <= d + 1) & ~busy[r, c] & ~busy[y, x]
                q = np.flatnonzero(ok)[:40]
                ways.append(np.c_[r[q], c[q], np.full(len(q), d), np.full(len(q), dy), np.full(len(q), dx)])
        best = None
        for y0, x0, d, dy, dx in np.concatenate(ways):
            t = np.arange(-1, d + 2)[:, None]
            y, x = y0 + dy * t + dx * side, x0 + dx * t + dy * side
            if busy[y, x].any():
                continue
            la, lb = int(L[y0, x0]), int(L[y0 + dy * d, x0 + dx * d])
            if (L[y[0, 1:-1], x[0, 1:-1]] != la).any() or (L[y[-1, 1:-1], x[-1, 1:-1]] != lb).any():
                continue
            slack = (d + 1 - tread * abs(lb - la)) // 2                       # room left over: half before the first step, half behind the last one
            new = np.broadcast_to(la + np.sign(lb - la) * np.clip((t - slack + tread - 1) // tread, 0, abs(lb - la)), y.shape)
            price = np.abs(L[y, x] - new).sum() + d
            if price == d:                                                # the ground lies like that already, and no ramp found room there
                continue
            if best is None or price < best[0]:
                best = price, y, x, new
        if best:
            L[best[1], best[2]] = best[3]
            busy[best[1], best[2]] = True
            made += 1
    return made


# ------------------------------------------------ roads
def find_roads(g, piece, kind, dead, ramps):
    """Every road of the table over open ground and ramps, on the picture of 2 m. Over water it runs on a deck, level with the shore."""
    n, wet = FINE, kind[piece] > 0
    hold = open_ground(g + wet) & ~dead[piece] & (kind[piece] != 3)
    room = np.minimum(distance_transform_edt(hold), 12) * 2
    cost = 1 + 5 * C.ss(16, 4, room) + 1.2 * np.repeat(np.repeat(np.abs(C.noise(77, 260, 2))[:-1, :-1], 2, 0), 2, 1) + 14 * wet
    cost[~hold] = np.inf
    sites = {}
    for k, row in enumerate(ramps):
        lo, ld, _ = W.line(W.NAMES[int(row[5])])
        lo, ld = np.r_[np.zeros(14), lo], np.r_[np.arange(7, 0, -.5), ld]
        for a in (-1.6, 0, 1.6):
            for r in zip(*spot(*W.turned(*row[:3], lo + a, ld))):
                cost[r] = 2.2
                sites.setdefault(r, k)
    point = lambda p: C.PLACES[p[1]][1:3] if p[0] == 'span' else C.PLACES[p][1:3] if isinstance(p, str) else p   # noqa: E731

    def free(p):                                                         # the nearest cell one can stand on
        r, c = (int(np.clip((v + C.HALF) / 2, 1, n - 2)) for v in (p[1], p[0]))
        box = slice(max(r - 60, 0), r + 61), slice(max(c - 60, 0), c + 61)
        ok = np.argwhere(np.isfinite(cost[box]) & (room[box] > 6))
        k = ok[np.hypot(ok[:, 0] + box[0].start - r, ok[:, 1] + box[1].start - c).argmin()]
        return int(k[0] + box[0].start), int(k[1] + box[1].start)
    out, used, lost = {}, set(), []
    for name, (width, stops) in C.ROADS.items():
        line, decks = [], []
        for a, b in zip(stops, stops[1:]):
            if b[0] == 'span':
                decks.append((point(a), point(b)))
                line.append(np.linspace(point(a), point(b), 60)[1:])
                continue
            p, q = free(point(a)), free(point(b))
            for wide in (90, 260, 800, n):
                y0, x0, y1, x1 = max(min(p[0], q[0]) - wide, 0), max(min(p[1], q[1]) - wide, 0), min(max(p[0], q[0]) + wide, n), min(max(p[1], q[1]) + wide, n)
                walk = MCP_Geometric(cost[y0:y1, x0:x1])
                far, _ = walk.find_costs([(p[0] - y0, p[1] - x0)], [(q[0] - y0, q[1] - x0)])
                if np.isfinite(far[q[0] - y0, q[1] - x0]):
                    break
            else:
                lost.append((name, str(a), str(b)))
                line.append(np.array([point(a), point(b)], float)[1 if line else 0:])
                decks.append((point(a), point(b)))
                continue
            leg = np.array(walk.traceback((q[0] - y0, q[1] - x0))) + (y0, x0)
            if len(leg) < 2:
                continue
            for r in map(tuple, leg):                                     # a road that exists is cheap: later ones join it
                cost[r] = .8 if r in sites else min(cost[r], .45)
                if r in sites:
                    used.add(sites[r])
            line.append((leg[:, ::-1] * 2. + 1 - C.HALF)[1 if line else 0:])
        line = np.concatenate(line)
        ends = line[0].copy(), line[-1].copy()
        line = gaussian_filter1d(line, 4.4, axis=0, mode='nearest')
        line[0], line[-1] = ends
        t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
        t, keep = np.unique(t, return_index=True)
        s = np.arange(0, t[-1], 3.)
        points = np.c_[np.interp(s, t, line[keep, 0]), np.interp(s, t, line[keep, 1])]
        deck = binary_dilation(wet[spot(*points.T)], iterations=2)
        for a, b in decks:
            i, j = sorted(int(np.linalg.norm(points - e, axis=1).argmin()) for e in (a, b))
            deck[i + 5:j - 4] = True
        out[name] = width, points, deck
    return out, used, lost


# ------------------------------------------------ the list of blocks
def squares(level, sizes=(64, 32, 16, 8)):
    """Flat fields as few squares: rows of size, x, y of the middle and level. A square may run on under higher ground, where nobody sees it: only what lies lower must stay free.
    Squares lie on the grid of their own size."""
    out = []
    for k in np.unique(level[level > -999]):
        row, col = np.flatnonzero((level == k).any(1)), np.flatnonzero((level == k).any(0))
        y0, x0 = row[0] // 8 * 8, col[0] // 8 * 8
        part = level[y0:(row[-1] // 8 + 1) * 8, x0:(col[-1] // 8 + 1) * 8]
        need, free = part == k, part >= k
        for size in sizes:
            n = size // 8
            a, b = need.shape[0] // n, need.shape[1] // n
            tiles = lambda f: f[:a * n, :b * n].reshape(a, n, b, n)   # noqa: E731
            pick = tiles(free).all((1, 3)) & (tiles(need).sum((1, 3)) > (n * n // 5 if n > 1 else 0))
            j, i = np.nonzero(pick)
            out.append(np.c_[np.full(len(j), size), (x0 + i * n) * U + size / 2 - C.HALF, (y0 + j * n) * U + size / 2 - C.HALF, np.full(len(j), k)])
            need = need.copy()
            need[:a * n, :b * n] &= ~np.repeat(np.repeat(pick, n, 0), n, 1)
    return np.concatenate(out)


def list_blocks(w, low, wet, keep):
    """Name, x, y, z and quarter turns of every block. Three equal steps one above the other become one high piece."""
    names, rows, R = [], [], np.random.default_rng(4)

    def put(name, x, y, z, turn):
        names.append(name)
        rows.append(np.c_[np.full(len(x), len(names) - 1), x, y, z, turn])
    w = w[keep[w[:, 1], w[:, 2]]]
    shape, turn = w[:, 3] * 100 + w[:, 5] * 10 + w[:, 6], w[:, 4]
    o = np.lexsort((w[:, 0], turn, shape, w[:, 2], w[:, 1]))
    w, shape, turn = w[o], shape[o], turn[o]
    new = np.r_[True, (np.diff(w[:, 1]) != 0) | (np.diff(w[:, 2]) != 0) | (np.diff(shape) != 0) | (np.diff(turn) != 0) | (np.diff(w[:, 0]) != 1)]
    first, run = np.flatnonzero(new), np.cumsum(new) - 1
    pos, three = np.arange(len(w)) - first[run], (np.bincount(run) // 3 * 3)[run]
    x, y, z = w[:, 2] * U + 4 - C.HALF, w[:, 1] * U + 4 - C.HALF, floor(w[:, 0] - 1)
    for what, pick in (('Cliff12', (pos < three) & (pos % 3 == 0)), ('Cliff4', pos >= three), ('Scree', new)):
        for c in np.unique(shape[pick]):
            q, name = np.flatnonzero(pick & (shape == c)), f'{"SOI"[c // 100]}{c % 100}'
            if what == 'Scree':
                put(f'SM_Scree_{name}', x[q], y[q], z[q], turn[q])
                continue
            face = R.integers(0, len(FACES(name)), len(q))
            for i, letter in enumerate(FACES(name)):
                k = q[face == i]
                put(f'SM_{what}_{name}{letter}', x[k], y[k], z[k], turn[k])
    f = squares(np.where(keep, low, -999))
    for size in np.unique(f[:, 0]):
        q = f[f[:, 0] == size]
        kind = R.integers(0, 2, len(q))
        for v in (0, 1):
            p = q[kind == v]
            put(f'SM_Floor{int(size)}_{"AB"[v]}', p[:, 1], p[:, 2], floor(p[:, 3]), R.integers(0, 4, len(p)))
    for k, name in ((1, 'Water'), (2, 'Pool'), (3, 'Melt')):
        f = squares(np.where(keep & (wet == k), low, -999))
        for size in np.unique(f[:, 0]):
            p = f[f[:, 0] == size]
            put(f'SM_{name}{int(size)}', p[:, 1], p[:, 2], floor(p[:, 3]) + FILL, np.zeros(len(p)))
    return names, np.concatenate(rows)


def heights(g, piece, kind, ramps):
    """Height every 2 m, water at its surface, ramps as slopes."""
    h = floor(g).astype(np.float32) + np.where(kind[piece] > 0, FILL, 0).astype(np.float32)
    for x, y, angle, _lower, _upper, kind_, _rise, low in ramps:
        z, o0, d0, _ = W.heights(W.NAMES[int(kind_)])
        d, o = np.nonzero(z > -.2)
        r = spot(*W.turned(x, y, angle, o * W.CELL + o0, d * W.CELL + d0))
        np.maximum.at(h, r, (floor(low) + z[d, o]).astype(np.float32))
    return h


def land():
    """The wanted shape of the land, from the last run if country.py has not changed since."""
    key, file = hashlib.sha1((HERE / 'country.py').read_bytes()).hexdigest(), HERE / 'land.npz'
    if file.is_file() and str(np.load(file)['key']) == key:
        d = np.load(file)
        return d['z'], d['flag'], {k[2:]: d[k] for k in d.files if k.startswith('m_')}, d['mount']
    z, flag, masks, mount = C.design()
    np.savez(file, key=key, z=z, flag=flag, mount=mount, **{'m_' + k: v.astype(np.float32) for k, v in masks.items()})
    return z, flag, masks, mount


def mend(L, flag, wall, say):
    """Round after round: a stair for every part of the country that hangs together with nothing, and the holes filled. A change stays only if more can be walked after it than before."""
    x8, y8 = C.X[::2, ::2], C.Y[::2, ::2]
    forbid = wall > EDGE
    for p in C.PLACES.values():
        forbid |= np.hypot(x8 - p[1], y8 - p[2]) < p[3] * .9
    best, tries, busy = None, 0, forbid
    for turn in range(24):
        now = Ground(L, flag, wall)
        if best is None or now.worth > best.worth:
            best, tries, forbid = now, 0, busy
        else:
            tries += 1
        say('round', turn, '' if now is best else '(taken back)', '|', len(now.w), 'steps of cliff,', len(now.ramps), 'ramps | hectares: on foot', round(now.size[now.home].sum() * HA), 'not reached', round(now.size[now.far].sum() * HA),
            'traps', round(now.size[now.trap].sum() * HA, 2), '| places not reached', now.missing[:4], len(now.missing))
        if tries > 4:
            break
        L, busy = best.L.copy(), forbid.copy()
        n = stairs(L, best.group[best.corner], best.area, best.group[best.start], busy, .4, tries) if tries < 2 else 0
        if not n and not best.fill(L, 3.) + (best.fill(L, 60.) if tries > 2 else 0):
            tries += 1
    for turn in range(12):                                                   # the places still cut off, one by one
        if not best.missing:
            break
        p = {**C.PLACES, **{k: (0, *v) for k, v in C.ENTRY.items()}}[best.missing[turn % len(best.missing)]]
        L, busy = best.L.copy(), forbid.copy()
        if not stairs(L, best.group[best.corner], best.area, best.group[best.start], busy, .05, turn, best.group[best.piece[spot(p[1], p[2])]]):
            continue
        now = Ground(L, flag, wall)
        if len(now.missing) < len(best.missing) or len(now.missing) == len(best.missing) and now.worth > best.worth:
            best, forbid = now, busy
        say('place', turn, '| ramps', len(best.ramps), '| traps', round(best.size[best.trap].sum() * HA, 2), '| not reached', best.missing)
    k = 0
    while k < 12 and best.size[best.trap].sum() * HA > .05:                   # what is left, hole by hole, the largest first
        L = best.L.copy()
        now = Ground(L, flag, wall) if best.fill(L, 60., k) else best
        if now.worth > best.worth:
            best = now
        else:
            k += 1
        say('hole', k, '| traps', round(best.size[best.trap].sum() * HA, 2))
    return best


def cut(z, flag, wall, say):
    """The levels, with the holes and the lost corners of the country put right; from the last run if neither the land nor the rules for it have changed since."""
    rules = ''.join(map(inspect.getsource, (cut_levels, merge, ponds, shut, walls, line_of, high_part, ground, fields, find_ramps, choose_ramps, Ground, stairs, mend)))
    key, file = hashlib.sha1((HERE / 'country.py').read_bytes() + (rules + repr((EDITS, LEAST, APART, ROOM, EDGE))).encode() + (HERE / 'ramps.py').read_bytes()).hexdigest(), HERE / 'cut.npz'
    if not file.is_file() or str(np.load(file)['key']) != key:
        np.savez_compressed(file, key=key, level=mend(shut(ponds(merge(cut_levels(z), LEAST, wall > EDGE), flag), wall), flag, wall, say).L)
    L = np.load(file)['level']
    for a, b, k in json.loads(PLUGS.read_text()) if PLUGS.is_file() else []:             # what walk.py found on the real meshes: pockets nobody gets out of
        L[a, b] = max(L[a, b], k)
    return Ground(L, flag, wall)


def main():
    t0 = time.time()

    def say(*a):
        print(f'{time.time() - t0:5.0f} s', *a, flush=True)
    z, flag, masks, mount = land()
    say('the land')
    for x, y, r, k in EDITS:
        z[np.hypot(C.X - x, C.Y - y) < r] = floor(k)
    best = cut(z, flag, masks['wall'][::2, ::2], say)
    wall = masks['wall'][::2, ::2]
    say('levels', best.L.min(), 'to', best.L.max(), '|', len(best.ramps), 'ramps | places not reached', best.missing)
    L, w, g, low, piece, level, kind, dead, ramps = (getattr(best, k) for k in 'L w g low piece level kind dead ramps'.split())
    roads, used, gone = find_roads(g, piece, kind, dead, ramps)
    say('roads', round(sum(len(p) * 3 for _w, p, _d in roads.values()) / 1000, 1), 'km over', len(used), 'ramps; without a way:', gone)
    h = heights(g, piece, kind, ramps)
    # everything on the grid of 4 m too, for the map, the views and the colours of the ground
    coarse = lambda f: np.pad(f, ((0, 2), (0, 2)), mode='edge')[::2, ::2]   # noqa: E731
    z4, water = coarse(h), coarse(kind[piece]).astype(np.uint8)
    top = np.where(water > 0, z4, -1e3).astype(np.float32)
    z4 = np.where(water > 0, z4 - FILL, z4).astype(np.float32)
    # the mountains begin where the blocks end: high enough there to cover their last row, and from there a slope of rubble runs down until it dives under the floor. No sheer edge anywhere
    m4 = masks['wall']
    solid = np.where(m4 > BLOCKS, np.where(m4 < BLOCKS + .05, np.maximum(mount, z4 + 1.5), mount), -1e3).astype(np.float32)
    slope = C.cone(solid, (.80 + .25 * C.ss(-.5, .7, C.noise(762, 90, 3))).astype(np.float32), True, 90)
    slope = np.where(m4 > BLOCKS + .02, gaussian_filter(np.maximum(slope, -50), .8), slope)
    walked = coarse(best.home[piece])
    # where one walks, and in the open country, it stays under the floor; from there it may rise as a slope again, never as a step
    under = np.where(walked | (m4 < EDGE), z4 - 2, 1e4).astype(np.float32)
    slope = np.minimum(slope, C.cone(under, np.full_like(under, 1.), False, 60))
    sheet = (slope > z4 - 4) & (m4 > EDGE - .02) | (m4 > BLOCKS)
    sheet = binary_dilation(sheet, np.ones((3, 3)), iterations=2)              # its border lies in the rock or under the floor
    say('mountains: steepest', round(float(np.hypot(*np.gradient(slope, C.CELL))[sheet].max()), 2), '| over ground one walks on', int(((slope > z4 - 1) & walked & sheet).sum() * 16), 'm2')
    z4 = np.where(sheet, np.maximum(slope, np.where(m4 > BLOCKS, -1e3, z4)), z4).astype(np.float32)
    masks['road'], lines = np.zeros((C.N, C.N), np.float32), {}
    for name, (width, points, deck) in roads.items():
        d, _ = C.beside(points[~deck], 30)
        masks['road'] = np.maximum(masks['road'], C.ss(width * .5 + 2.5, width * .5 - .5, d + C.noise(72, 40, 2) * .8))
        up = h[spot(*points.T)].astype(float)
        up[deck] = np.interp(np.flatnonzero(deck), np.flatnonzero(~deck), up[~deck])
        lines[name] = {'width': width, 'points': np.c_[points, up].round(2)[::2].tolist(), 'bridge': deck[::2].astype(int).tolist(), 'length': round(len(points) * 3 / 1000, 2)}
    wet = np.zeros(low.shape, np.int8)                                    # a block whose lowest ground is under water gets water
    for a in range(4):
        for b in range(4):
            p = piece[a::4, b::4]
            wet = np.where((level[p] == low) & (kind[p] > 0), kind[p], wet)
    names, rows = list_blocks(w, low, wet, wall[:-1, :-1] < BLOCKS + .02)
    count = np.bincount(rows[:, 0].astype(int), minlength=len(names))
    say(len(rows), 'blocks of', len(names), 'kinds:', {k: int(sum(c for c, n in zip(count, names) if n[3:].startswith(k))) for k in ('Cliff12', 'Cliff4', 'Scree', 'Floor', 'Water', 'Pool', 'Melt')})
    np.savez_compressed(HERE / 'blocks.npz', level=L, names=np.array(names), rows=rows.astype(np.float32), ramps=ramps.astype(np.float32), used=np.array(sorted(used)), ground=g, home=best.home[piece])
    np.savez_compressed(HERE / 'country.npz', z=z4, water=water, top=top, slope=np.where(sheet, slope, -1e3).astype(np.float32), **{k.replace(' ', '_'): (v * 255).clip(0, 255).astype(np.uint8) for k, v in masks.items()})
    np.savez_compressed(HERE / 'beyond.npz', h=C.beyond(z4))
    share, inside = np.stack([masks[k] for k in C.REGIONS]).argmax(0), masks['wall'] < .5
    km2 = lambda q: round(float(q.sum() * C.CELL ** 2 / 1e6), 2)   # noqa: E731
    J = {'format': 'uz.country/2', 'units': 'm, X east, Y north, Z up, origin in the middle', 'size': 2 * C.HALF, 'cell': C.CELL, 'step': STEP, 'block': U, 'height': [round(float(z4.min()), 1), round(float(z4.max()), 1)],
         'regions': {k: {'km2': km2(share[inside] == i)} for i, k in enumerate(C.REGIONS)}, 'mountains_km2': km2(~inside),
         'places': {k: {'region': p[0], 'at': [p[1], p[2], round(float(h[spot(p[1], p[2])]), 1)], 'radius': p[3], 'what': p[5]} for k, p in C.PLACES.items()},
         'roads': lines, 'ramps': len(ramps), 'entries': C.ENTRY}
    (HERE / 'country.json').write_text(json.dumps(J, separators=(',', ':')), encoding='utf8')
    say('height', J['height'], '| km2', {k: v['km2'] for k, v in J['regions'].items()}, 'mountains', J['mountains_km2'])


if __name__ == '__main__':
    main()
