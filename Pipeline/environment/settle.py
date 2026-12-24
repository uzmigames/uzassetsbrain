"""Fixes every placed piece of a level to what carries it, so that nothing hangs in the air and nobody has to look for it.

A plan says about where a piece stands; how high the ground really is there, and what the underside of the finished piece looks like, only the meshes know. So the last word is theirs:

    rest    furniture, barrels, carts: down (or up) until it touches, tilted by a few degrees at most so that it stands on three points, then pressed in by some millimetres
    root    posts, trees, boulders, heaps: stays upright, goes as deep as it needs to leave no gap on its lower side
    hang    under what is over it: up until it touches
    hook    a lantern: to the nearest wall or post, on an iron hook of its own
    wall    a rack: sideways until it touches the wall
    lay     shingles on a roof: down along their own slope until they lie on the rafters and on the row below
    fixed   carpentry and masonry: stays where the carpenter put it; what misses its neighbour by less than PULL is pulled to it

    rows, faults, moved = settle(rows, shape, ground, how, iron, beside)

rows    [(mesh, [x, y, z, qw, qx, qy, qz, sx, sy, sz])], metres, Z up; the same list comes back in the same order, the hooks after it
shape   mesh -> (points, triangles), the piece as it is shown, unscaled
ground  (x, y) arrays -> heights, nan where there is none
how     mesh -> one of the words above, or None: `rest`, and `hang` or `wall` when nothing is under it
iron    the hook of the lanterns (hook())
beside  rows that stand already and carry others, but are not moved, checked or given back

faults: [(number, mesh, place, metres to the nearest carried piece)] of all that is joined to the ground by no chain of touching pieces, and what stands with a good part of its foot over an edge.
A level with faults is not finished. The command for a level that is written down as a file: level/settled.py.
"""
import numpy as np
from scipy.optimize import linprog
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

CELL = .03          # metres of the grid in which undersides and floors are compared
STEP = .25          # a floor this much higher than the planned foot of a piece still counts as its floor
TILT = np.tan(np.radians(5.))
SLOPE = np.tan(np.radians(18.))                 # on open ground a piece follows the slope
PRESS = {'floor': .012, 'ground': .04}          # the most a piece goes into boards or stone, and into earth, so that a crooked foot shows no gap
DEEP = .35          # the most a rooted piece goes down
REACH = .7          # so far up or sideways something may be that a piece hangs from
TOUCH = .015        # pieces nearer than this touch
PULL = .15          # a gap up to this in carpentry is closed; a larger one is a fault of the plan


def turn(q, a):
    w, u = q[0], np.asarray(q[1:4], float)
    return a + 2 * np.cross(u, np.cross(u, a) + w * a)


def after(a, b):
    """Quaternion of the turn b followed by the turn a."""
    w, x, y, z = a
    W, X, Y, Z = b
    return np.array([w * W - x * X - y * Y - z * Z, w * X + x * W + y * Z - z * Y, w * Y - x * Z + y * W + z * X, w * Z + x * Y - y * X + z * W])


def sprinkle(v, f, step):
    """Points on the triangles no further apart than `step`, their triangle and its normal."""
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    long = np.sqrt(np.max([((b - a) ** 2).sum(1), ((c - b) ** 2).sum(1), ((a - c) ** 2).sum(1)], 0))
    n = np.cross(b - a, c - a)
    size = np.linalg.norm(n, axis=1)
    n = n / np.maximum(size, 1e-12)[:, None]
    parts = np.maximum(np.ceil(long / step).astype(int), 1)
    P, T = [], []
    for k in np.unique(parts):
        on = np.flatnonzero((parts == k) & (size > 1e-10))
        i, j = (q.ravel() for q in np.meshgrid(np.arange(k + 1), np.arange(k + 1)))
        i, j = (q[i + j <= k] / k for q in (i, j))
        P.append((a[on, None] + (b - a)[on, None] * i[None, :, None] + (c - a)[on, None] * j[None, :, None]).reshape(-1, 3))
        T.append(np.repeat(on, len(i)))
    return (np.concatenate(P), np.concatenate(T), n) if P else (np.zeros((0, 3)), np.zeros(0, int), n)


_sown = {}


def sown(mesh, v, f, scale):
    """The points of sprinkle() on the unscaled piece, close enough for this scale; made once for all its places."""
    k = 2. ** (np.ceil(np.log2(max(np.abs(scale).max(), 1e-3)) * 2) / 2)
    if (mesh, k) not in _sown:
        p, t, _ = sprinkle(np.asarray(v, float), f, CELL * .7 / k)
        _, first = np.unique(np.floor(p / (CELL * .6 / k)).astype(np.int64) @ (1, 1 << 20, 1 << 40), return_index=True)      # a dense mesh has more corners than anybody needs
        low = p[:, 2] < p[:, 2].min() + .004                                # but none of its feet may get lost
        keep = np.union1d(first, np.flatnonzero(low))
        _sown[mesh, k] = p[keep], t[keep]
    return _sown[mesh, k]


class Piece:
    """One placed piece in the metres of the level."""
    def __init__(s, mesh, row, shape):
        s.mesh, s.row, s.shape, s.over = mesh, np.array(row, float), shape, 0.
        s.place()

    def place(s):
        v, s.f = s.shape(s.mesh)
        v = np.asarray(v, float) * s.row[7:10]
        if np.prod(s.row[7:10]) < 0:
            s.f = s.f[:, ::-1]
        s.v = turn(s.row[3:7], v) + s.row[:3]
        s.lo, s.hi, s._points = s.v.min(0), s.v.max(0), None

    @property
    def points(s):
        """Points on the piece, their triangles, the normals of all triangles."""
        if s._points is None:
            p, t = sown(s.mesh, *s.shape(s.mesh), s.row[7:10])
            n = np.cross(s.v[s.f[:, 1]] - s.v[s.f[:, 0]], s.v[s.f[:, 2]] - s.v[s.f[:, 0]])
            p = turn(s.row[3:7], p * s.row[7:10]) + s.row[:3]
            order = np.argsort(p[:, 0])                                     # in the order of x: a box is a slice of them
            s._points = p[order], t[order], n / np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
        return s._points

    def within(s, lo, hi):
        """The numbers of its points in a box."""
        p = s.points[0]
        a, b = np.searchsorted(p[:, 0], (lo[0], hi[0]))
        q = p[a:b, 1:]
        return a + np.flatnonzero((q[:, 0] >= lo[1]) & (q[:, 0] <= hi[1]) & (q[:, 1] >= lo[2]) & (q[:, 1] <= hi[2]))

    def move(s, by):
        s.row[:3] += by
        s.v += by
        s.lo, s.hi = s.lo + by, s.hi + by
        if s._points is not None:
            s._points[0][:] += by

    def tip(s, b, c, at):
        """A small turn about the point `at`: the height changes by -b along x and by -c along y."""
        n = np.array([b, c, 1.]) / np.sqrt(1 + b * b + c * c)
        q = np.array([1 + n[2], -n[1], n[0], 0.])
        q /= np.linalg.norm(q)
        s.row[3:7] = after(q, s.row[3:7])
        s.row[:3] = turn(q, s.row[:3] - at) + at
        s.place()


def cells(p, z, lowest):
    """(cell, height): the lowest or the highest height of the points in each cell."""
    key = np.floor(p[:, :2] / CELL).astype(np.int64)
    order = np.lexsort((z if lowest else -z, key[:, 1], key[:, 0]))
    key, z = key[order], z[order]
    first = np.r_[True, (np.diff(key, axis=0) != 0).any(1)] if len(key) else np.zeros(0, bool)
    return key[first], z[first]


def beneath(piece, others, ground):
    """Of every cell of the piece: its middle, its underside, the height of what lies under it, and whether that is the ground."""
    p = piece.points[0]
    key, low = cells(p, p[:, 2], True)
    mid = (key + .5) * CELL
    z = ground(mid[:, 0], mid[:, 1])
    z = np.where(np.isnan(z), -np.inf, z)
    earth, foot = np.ones(len(z), bool), low < piece.lo[2] + .05
    most = piece.lo[2] + STEP
    index = {tuple(k): i for i, k in enumerate(key)}
    tops, given = np.full(len(key), -np.inf), []
    for o in others:
        if (o.lo[:2] > piece.hi[:2]).any() or (o.hi[:2] < piece.lo[:2]).any() or o.lo[2] > most:
            continue
        q, tri, n = o.points
        on = o.within([*(piece.lo[:2] - CELL), -np.inf], [*(piece.hi[:2] + CELL), most])
        on = on[n[tri[on], 2] > .35]
        hit = [(i, h) for k, h in zip(*cells(q[on], q[on][:, 2], False)) if (i := index.get(tuple(k))) is not None]
        if hit:
            i, h = np.array([t[0] for t in hit]), np.array([t[1] for t in hit])
            given.append((i, h))
            tops[i] = np.maximum(tops[i], h)
    if given and np.isfinite(np.maximum(tops, z)[foot]).any():              # what only touches the edge of the piece, higher than its real floor, is a neighbour and no floor
        real = float(np.median(np.maximum(tops, z)[foot]))
        tops = np.full(len(key), -np.inf)
        for i, h in given:
            under = foot[i]
            if under.any() and under.sum() < .25 * foot.sum() and np.median(h[under]) > real + .025:
                continue
            tops[i] = np.maximum(tops[i], np.where(h > real + .08, -np.inf, h))
    earth = z >= tops
    return mid, low, np.maximum(z, tops), earth


def over(piece, others, ground):
    """How much of the foot of a piece at rest hangs over an edge, 0 to 1."""
    _, low, floor, _ = beneath(piece, others, ground)
    foot = low < piece.lo[2] + .06
    return float((low - floor > .3)[foot].mean())


def rest(piece, others, ground):
    mid, low, floor, earth = beneath(piece, others, ground)
    on = np.isfinite(floor)
    if not on.any():
        return False
    mid, gap, earth = mid[on], (low - floor)[on], earth[on]
    centre = piece.points[0][:, :2].mean(0)
    open_ = earth[gap < gap.min() + .06].mean() > .5
    most = SLOPE if open_ else TILT
    d = mid - centre
    near = gap < np.quantile(gap, .02) + most * 2 * np.abs(d).max() + .05    # no other cell can ever touch
    best = linprog([-1, 0, 0], A_ub=np.c_[np.ones(near.sum()), d[near]], b_ub=gap[near], bounds=[(None, None), (-most, most), (-most, most)], method='highs')
    if best.status != 0:
        return False
    a, b, c = best.x
    if np.hypot(b, c) > .002:
        piece.tip(b, c, np.array([*centre, piece.lo[2]]))
        mid, low, floor, earth = beneath(piece, others, ground)
        gap = (low - floor)[np.isfinite(floor)]
        if not len(gap):
            return False
        a = gap.min()
    press = PRESS['ground' if open_ else 'floor']
    left = gap - a if np.hypot(b, c) <= .002 else gap - gap.min()
    foot = left[left < press + .01]
    piece.move([0, 0, -a - min(press, float(np.quantile(foot, .7)))])
    piece.over = over(piece, others, ground)
    return True


def root(piece, others, ground):
    mid, low, floor, earth = beneath(piece, others, ground)
    foot = (low < piece.lo[2] + .08) & np.isfinite(floor)
    if not foot.any():
        return False
    soft = earth[foot].mean() > .5
    if not soft:                                                            # on boards: what hangs over their edge does not count, and nothing goes through them
        foot &= ~earth
    gap = low[foot] - floor[foot]
    if gap.min() > .02:                                                     # it does not touch at all: down to the ground first
        piece.move([0, 0, -gap.min()])
        gap -= gap.min()
    deep = float(np.quantile(gap, .97))
    if deep > 0:
        piece.move([0, 0, -min(deep + .01, DEEP if soft else .04)])
    return True


class Seen:
    """A piece in the frame of another one."""
    def __init__(s, o, back, at):
        p, t, n = o.points
        near = o.within(*at)
        p = turn(back, p[near])
        order = np.argsort(p[:, 0])
        s.points, s.lo, s.hi = (p[order], t[near][order], turn(back, n)), p.min(0) if len(p) else np.full(3, np.inf), p.max(0) if len(p) else np.full(3, -np.inf)
    within = Piece.within


def lay(piece, others):
    q = piece.row[3:7].copy()
    back = q * (1, -1, -1, -1)
    box = piece.lo - .3, piece.hi + .3
    me = Piece(piece.mesh, [*turn(back, piece.row[:3]), 1, 0, 0, 0, *piece.row[7:10]], piece.shape)
    mid = (me.lo + me.hi) / 2
    under = []
    for o in others:
        if (o.lo > box[1]).any() or (o.hi < box[0]).any():
            continue
        if o.mesh == piece.mesh and (turn(back, (o.lo + o.hi) / 2) - mid)[1] > -.2:       # its neighbours in the row, and the rows above
            continue
        under.append(Seen(o, back, box))
    if not under or not rest(me, under, lambda x, y: np.full(np.shape(x), np.nan)):
        return False
    at = turn(q, me.row[:3])
    if (turn(back, at - piece.row[:3]))[2] > .03:                            # something sticks through it: where the carpenter put it is better than riding on that
        return False
    piece.row[:3], piece.row[3:7] = at, after(q, me.row[3:7])
    piece.place()
    return True


def hang(piece, others):
    """Up to the underside of what is over its highest point. -> whether there was something"""
    p = piece.points[0]
    top = p[p[:, 2] > piece.hi[2] - .04]
    mid, wide = top[:, :2].mean(0), max(.05, np.ptp(top[:, :2], axis=0).max() / 2)
    best = None
    for o in others:
        if (o.lo[:2] > mid + wide).any() or (o.hi[:2] < mid - wide).any() or o.hi[2] < piece.hi[2] - .1 or o.lo[2] > piece.hi[2] + REACH:
            continue
        q, tri, n = o.points
        on = (n[tri, 2] < -.35) & (np.abs(q[:, :2] - mid) < wide).all(1) & (q[:, 2] > piece.hi[2] - .15) & (q[:, 2] < piece.hi[2] + REACH)
        if on.any():
            h = float(q[on, 2].min())
            best = h if best is None else min(best, h)
    if best is None:
        return False
    piece.move([0, 0, best - piece.hi[2] + .008])
    return True


def beside(piece, others, low, high):
    """The nearest upright face at the heights low..high: (the way from the piece to it, level; the point on it), or None."""
    p = piece.points[0]
    p = p[(p[:, 2] > low) & (p[:, 2] < high)]
    q = [o.points[0][np.abs(o.points[2][o.points[1], 2]) < .5] for o in others
         if not ((o.lo > piece.hi + REACH).any() or (o.hi < piece.lo - REACH).any())]
    q = np.concatenate(q) if q else np.zeros((0, 3))
    q = q[(q[:, 2] > low - CELL) & (q[:, 2] < high + CELL)]
    if not len(p) or not len(q):
        return None
    far, i = cKDTree(q * (1, 1, 4.)).query(p * (1, 1, 4.))                    # level before all: up and down counts four times
    k = int(far.argmin())
    way = q[i[k]] - p[k]
    return (np.array([way[0], way[1], 0.]), q[i[k]]) if np.hypot(*way[:2]) < REACH else None


def wall(piece, others):
    found = beside(piece, others, piece.lo[2] + .3 * (piece.hi[2] - piece.lo[2]), piece.hi[2])
    if found is None:
        return False
    piece.move(found[0])
    return True


def hook(piece, others, shape, iron):
    """The lantern goes to the end of an iron hook that is driven into the nearest wall or post. `iron`: (mesh, its length from the plate to the notch, the height of the notch over the middle of the plate);
    the plate looks to -Y of the piece, the notch lies at (0, length, height). -> the row of the hook or None"""
    name, long, up = iron
    top = piece.points[0][piece.points[0][:, 2] > piece.hi[2] - .03]
    ring = np.array([*top[:, :2].mean(0), piece.hi[2]])
    found = beside(piece, others, piece.lo[2], piece.hi[2] + .1)
    if found is None:
        return None
    at = found[1]
    out = ring[:2] - at[:2]                                                  # square off the face it hits: the normal of the nearest face that looks to the lantern
    near = [(o, o.points) for o in others if (o.lo < at + .05).all() and (o.hi > at - .05).all()]
    n = [q[2][q[1]][(np.linalg.norm(q[0] - at, axis=1) < .05)] for _, q in near]
    n = np.concatenate(n) if n else np.zeros((0, 3))
    n = n[(np.abs(n[:, 2]) < .5) & (n[:, :2] @ out > 0)]
    way = n[:, :2].mean(0) if len(n) else out
    way = way / max(np.hypot(*way), 1e-9)
    face = np.concatenate([q[0][np.linalg.norm(q[0] - at, axis=1) < .06][:, :2] @ way for _, q in near] or [np.zeros(0)])
    depth = float(face.max()) if len(face) else float(at[:2] @ way)
    foot = ring[:2] + way * (depth - ring[:2] @ way)
    half = np.arctan2(-way[0], way[1]) / 2
    row = np.array([*foot, ring[2] - up, np.cos(half), 0, 0, np.sin(half), 1, 1, 1.])
    piece.move(np.array([*(foot + way * long), ring[2] + .006]) - ring)
    return name, row


def nearest(p, a, b, c):
    """Distance of each point to the triangle in the same row."""
    ab, ac, n = b - a, c - a, np.cross(b - a, c - a)
    dot = lambda u, v: (u * v).sum(-1)                                       # noqa: E731
    flat = p - n * (dot(p - a, n) / np.maximum(dot(n, n), 1e-20))[:, None]
    inside = np.ones(len(p), bool)
    for u, v in ((a, b), (b, c), (c, a)):
        inside &= dot(np.cross(v - u, flat - u), n) >= 0
    best = np.where(inside & (dot(n, n) > 1e-18), np.linalg.norm(p - flat, axis=1), np.inf)
    for u, v in ((a, b), (b, c), (c, a)):
        t = np.clip(dot(p - u, v - u) / np.maximum(dot(v - u, v - u), 1e-20), 0, 1)
        best = np.minimum(best, np.linalg.norm(p - u - (v - u) * t[:, None], axis=1))
    return best


def apart(a, b, enough=TOUCH):
    """How far two pieces are from each other, no closer looked at than `enough` needs; only good up to a few centimetres."""
    P, Q = a.points, b.points
    box = np.maximum(a.lo, b.lo) - PULL, np.minimum(a.hi, b.hi) + PULL
    i, j = a.within(*box), b.within(*box)
    if not len(i) or not len(j):
        return np.inf
    far, k = cKDTree(Q[0][j]).query(P[0][i], distance_upper_bound=PULL + CELL)
    if not np.isfinite(far).any():
        return np.inf
    i, far, k = i[on := np.isfinite(far)], far[on], k[on]
    if far.min() <= enough:
        return float(far.min())
    pick = np.argsort(far)[:120]
    p, t = P[0][i[pick]], Q[1][j[k[pick]]]
    q, s = Q[0][j[k[pick]]], P[1][i[pick]]
    return float(min(far.min(), nearest(p, *(b.v[b.f[t, m]] for m in range(3))).min(), nearest(q, *(a.v[a.f[s, m]] for m in range(3))).min()))


def joined(pieces, ground, many=None):
    """Which pieces are carried: a chain of touching pieces leads to the ground. What comes after the first `many` stands for sure. -> [bool], [the nearest distance to a carried piece, for those that are not]"""
    n = len(pieces)
    lo, hi = (np.array([getattr(p, k) for p in pieces]) for k in ('lo', 'hi'))
    held, far, front = np.zeros(n, bool), np.full(n, np.inf), []
    for i, p in enumerate(pieces):
        q = p.points[0][p.points[0][:, 2] < p.lo[2] + .4]
        z = ground(q[:, 0], q[:, 1])
        if many is not None and i >= many or (q[:, 2] - z <= TOUCH)[~np.isnan(z)].any():
            held[i] = True
            front.append(i)
    while front:
        i = front.pop()
        near = np.flatnonzero(~held & ((lo <= hi[i] + PULL) & (hi >= lo[i] - PULL)).all(1))
        for j in near:
            d = apart(pieces[i], pieces[j])
            if d <= TOUCH:
                held[j] = True
                front.append(j)
            else:
                far[j] = min(far[j], d)
    return held, far


def pull(pieces, held, far, way, ground):
    """Carpentry that misses its neighbour by a little goes to it. -> whether something was moved"""
    some = False
    for i in np.flatnonzero(~held & (far < PULL)):
        p, best = pieces[i], None
        if way[i] not in ('fixed', 'lay'):
            continue
        for j in np.flatnonzero(held):
            o = pieces[j]
            if (o.lo > p.hi + PULL).any() or (o.hi < p.lo - PULL).any():
                continue
            a, b = p.within(o.lo - PULL, o.hi + PULL), o.within(p.lo - PULL, p.hi + PULL)
            if len(a) and len(b):
                d, k = cKDTree(o.points[0][b]).query(p.points[0][a], distance_upper_bound=best[0] if best else PULL + CELL)
                m = int(d.argmin())
                if np.isfinite(d[m]):
                    best = float(d[m]), o.points[0][b[k[m]]] - p.points[0][a[m]]
        if best and best[0] < PULL + CELL:
            p.move(best[1] * (1 + .008 / max(best[0], 1e-6)))
            some = True
    return some


def settle(rows, shape, ground, how=lambda mesh: None, iron=None, beside=(), check=True):
    pieces = [Piece(m, r, shape) for m, r in rows]
    ways, old = [how(p.mesh) for p in pieces], [p.row.copy() for p in pieces]
    standing, hooks = [Piece(m, r, shape) for m, r in beside] + [p for p, w in zip(pieces, ways) if w == 'fixed'], []
    many = len(beside)
    for i in sorted((i for i, w in enumerate(ways) if w != 'fixed'), key=lambda i: pieces[i].lo[2]):       # what carries others comes first
        p, way, done = pieces[i], ways[i], False
        if way == 'lay':
            done = lay(p, standing)
        elif way not in ('hang', 'wall'):
            mid, low, floor, _ = beneath(p, standing, ground)
            foot = low < p.lo[2] + .05
            if way in ('rest', 'root') or np.median((low - floor)[foot]) < STEP:       # nearly on the floor: it stands, a lantern too
                done = (root if way == 'root' else rest)(p, standing, ground)
        if not done and way == 'hook':
            made = hook(p, standing, shape, iron)
            if made:
                hooks.append(made)
                standing.append(Piece(*made, shape))
                done = True
        if not done and way != 'lay':
            wall(p, standing) if way == 'wall' else hang(p, standing) or wall(p, standing)
        standing.append(p)
    faults = []
    if check:
        all_ = pieces + [Piece(m, r, shape) for m, r in hooks] + standing[:many]
        way = ways + ['hook'] * len(hooks) + ['beside'] * many
        for _ in range(4):
            held, far = joined(all_, ground, len(pieces) + len(hooks))
            if held.all() or not pull(all_, held, far, way, ground):
                break
        faults = [(int(i), all_[i].mesh, [round(float(v), 2) for v in (all_[i].lo + all_[i].hi) / 2], round(float(min(far[i], 9.)), 3)) for i in np.flatnonzero(~held)]
        faults += [(i, p.mesh, [round(float(v), 2) for v in (p.lo + p.hi) / 2], f'{p.over:.0%} of its foot over an edge') for i, p in enumerate(pieces) if p.over > .2 and ways[i] != 'lay' and held[i]]
    out = [(p.mesh, [round(float(v), 4) for v in p.row]) for p in pieces] + [(m, [round(float(v), 4) for v in r]) for m, r in hooks]
    moved = [(i, p.mesh, float(np.linalg.norm(p.row[:3] - o[:3])), float(p.row[2] - o[2])) for i, (p, o, w) in enumerate(zip(pieces, old, ways)) if w != 'fixed' or (p.row != o).any()]
    return out, faults, moved


def islands(rows, shape, reach=TOUCH):
    """The groups of pieces that touch each other: for looking into a fault. -> [[number, ...], ...], the largest first"""
    pieces = [Piece(m, r, shape) for m, r in rows]
    lo, hi = (np.array([getattr(p, k) for p in pieces]) for k in ('lo', 'hi'))
    I, J = [], []
    for i in range(len(pieces)):
        for j in np.flatnonzero(((lo <= hi[i] + .1) & (hi >= lo[i] - .1)).all(1)):
            if j > i and apart(pieces[i], pieces[j], reach) <= reach:
                I.append(i), J.append(j)
    part = connected_components(coo_matrix((np.ones(len(I)), (I, J)), (len(pieces),) * 2), False)[1]
    return sorted((np.flatnonzero(part == k).tolist() for k in range(part.max() + 1)), key=len, reverse=True)
