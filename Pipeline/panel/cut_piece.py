"""A piece of a level cut to length, as a carpenter does it, in place of being stretched or squeezed along its grain.

Boards squeezed to 0.07 of their length and stones to 0.30 show it at once: the tiling of the material is squeezed with them.

The level names a cut piece after the whole one: SM_Prop_BeamA_c51 is BeamA at 51 % of its length (X), SM_Prop_BoardWall_h72 the board wall at 72 % of its height (Z), _c36_h51 both.
Kept are the low end of X and the foot; the other end is sawn flat and shows the end grain of the whole piece. Longer than whole (_c193) is laid end to end in turned copies that meet in one and the
same section, so no joint is seen. Maps, material and layout are those of the whole piece. The origin stays the middle of the foot.

    name, factor = fit('SM_Prop_BeamA', 0.43)      the piece to place, and what is left to scale (within 1 / 1.18 to 1.18)
    base(name) -> the whole piece, [(axis, share), ...]
    v, n, uv, f = cut(name, v, n, uv, f)
"""
import re

import numpy as np

STEPS = (7, 10, 14, 19, 26, 36, 51, 72, 100, 139, 193, 268, 373)     # per cent; each 1.39 times the one before
LEAVE = 1.2                                                         # so much stretch is not seen: the whole piece stays
NAME = re.compile(r'^(.*?)((?:_[ch]\d+)+)$')


def fit(name, share, axis='c'):
    """The cut of the piece `name` nearest to `share` of its length, and the scale that remains."""
    if 1 / LEAVE <= share <= LEAVE:
        return name, share
    step = min(STEPS, key=lambda s: abs(np.log(s / 100 / share)))
    return (name if step == 100 else f'{name}_{axis}{step}'), share / (step / 100)


def base(name):
    m = NAME.match(name)
    return (m[1], [('cxh'.index(k[0]), int(k[1:]) / 100) for k in m[2][1:].split('_')]) if m else (name, [])


def unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-20)


def below(a, f, axis, at):
    """What lies under the plane `at`: (rows, faces, the edges of the section as pairs of rows, each with the inside to its left seen from outside)."""
    d = a[:, axis] - at
    d[np.abs(d) < 1e-7] = -1e-7
    keep, rows, faces, edges, new = d < 0, [a], [], [], {}
    count = keep[f].sum(1)
    faces.append(f[count == 3])

    def between(i, j):
        key = (min(i, j), max(i, j))
        if key not in new:
            i, j = key
            t = d[i] / (d[i] - d[j])
            new[key] = len(a) + len(new)
            rows.append((a[i] + (a[j] - a[i]) * t)[None])
        return new[key]
    more = []
    for t in f[(count == 1) | (count == 2)]:
        inside = keep[t]
        k = int(np.argmax(inside)) if inside.sum() == 1 else int(np.argmin(inside))
        p, q, r = int(t[k]), int(t[(k + 1) % 3]), int(t[(k + 2) % 3])
        x, y = between(p, q), between(p, r)
        if inside.sum() == 1:
            more.append((p, x, y))
            edges.append((x, y))
        else:
            more += [(x, q, r), (x, r, y)]
            edges.append((y, x))
    if more:
        faces.append(np.array(more))
    a = np.concatenate(rows)
    a[len(d):, axis] = at
    return a, np.concatenate(faces), edges


def ears(p):
    """Triangles of a closed line of points in the plane that turns to the left."""
    i, out = list(range(len(p))), []
    turn = lambda a, b, c: (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])      # noqa: E731
    while len(i) > 3:
        best = None
        for k in range(len(i)):
            a, b, c = i[k - 1], i[k], i[(k + 1) % len(i)]
            t = turn(p[a], p[b], p[c])
            if t <= 0:
                continue
            q = p[[j for j in i if j not in (a, b, c)]]
            within = (turn(p[a], p[b], q.T) >= 0) & (turn(p[b], p[c], q.T) >= 0) & (turn(p[c], p[a], q.T) >= 0)
            if not within.any():
                best = k
                break
        if best is None:                                            # a line that crosses itself: the flattest corner goes
            best = int(np.argmin([abs(turn(p[i[k - 1]], p[i[k]], p[i[(k + 1) % len(i)]])) for k in range(len(i))]))
        out.append((i[best - 1], i[best], i[(best + 1) % len(i)]))
        i.pop(best)
    return [*out, tuple(i)]


def lid(a, edges, axis, whole, faces):
    """The sawn end: the section closed with flat faces, dressed with the end of the whole piece that was cut off."""
    place, first, back = np.unique(np.round(a[:, :3], 5), axis=0, return_index=True, return_inverse=True)
    follow = {}
    for x, y in edges:
        x, y = int(back.reshape(-1)[x]), int(back.reshape(-1)[y])
        if x != y:
            follow.setdefault(y, []).append(x)                      # the section turns the other way round than the edge of the skin
    lines = []
    while follow:
        start = next(iter(follow))
        line, at = [], start
        while at in follow:
            to = follow[at].pop()
            if not follow[at]:
                del follow[at]
            line.append(at)
            at = to
            if at == start:
                break
        if at == start and len(line) > 2:
            lines.append(line)
    if not lines:
        return np.zeros((0, a.shape[1])), np.zeros((0, 3), int)
    side = [(axis + 1) % 3, (axis + 2) % 3]
    n = unit(np.cross(whole[faces[:, 1], :3] - whole[faces[:, 0], :3], whole[faces[:, 2], :3] - whole[faces[:, 0], :3]))
    area = np.linalg.norm(np.cross(whole[faces[:, 1], :3] - whole[faces[:, 0], :3], whole[faces[:, 2], :3] - whole[faces[:, 0], :3]), axis=1)
    top = whole[:, axis].max()
    end = (n[:, axis] > .6) & (whole[faces][:, :, axis].mean(1) > top - .06 * np.ptp(whole[:, axis]))
    to = None
    if end.any():
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        g = faces[end]
        part = connected_components(coo_matrix((np.ones(2 * len(g)), (g[:, [0, 1]].ravel(), g[:, [1, 2]].ravel())), (len(whole),) * 2), False)[1][g[:, 0]]
        big = np.bincount(part, area[end]).argmax()
        i = np.unique(g[part == big])
        if len(i) > 3:
            lo, hi = whole[i][:, side].min(0), whole[i][:, side].max(0)
            to = np.linalg.lstsq(np.c_[whole[i][:, side], np.ones(len(i))], whole[i, 6:8], rcond=None)[0], (lo + hi) / 2, (hi - lo) * .9
    rows, out, at = [], [], 0
    for line in lines:
        p = a[first[line]].copy()
        q = p[:, side]
        if ((q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]).sum()) <= 0:
            continue                                                # a hollow inside the section
        p[:, 3:6] = 0
        p[:, 3 + axis] = 1
        if to:
            mid, wide = (q.min(0) + q.max(0)) / 2, np.maximum(np.ptp(q, axis=0), 1e-6)
            p[:, 6:8] = np.c_[(q - mid) * np.minimum(to[2] / wide, 1) + to[1], np.ones(len(q))] @ to[0]
        else:
            p[:, 6:8] = p[:, 6:8].mean(0)
        rows.append(p)
        out += [tuple(at + k for k in t) for t in ears(q)]
        at += len(p)
    return (np.concatenate(rows), np.array(out)) if rows else (np.zeros((0, a.shape[1])), np.zeros((0, 3), int))


def mirror(a, f, axis, at):
    a = a.copy()
    a[:, axis] = 2 * at - a[:, axis]
    a[:, 3 + axis] *= -1
    return a, f[:, ::-1]


def one(a, f, axis, share):
    lo, hi = a[:, axis].min(), a[:, axis].max()
    long = hi - lo
    if share <= 1:
        at = lo + long * share
        b, g, edges = below(a.copy(), f, axis, at)
        cap, tri = lid(b, edges, axis, a, f)
        b, g = np.concatenate([b, cap]), np.concatenate([g, tri + len(b)]).astype(int)
    else:                                                           # n lengths, every second one turned round; each loses a little at its joints
        n = int(np.ceil(share - 1e-9))
        less = (n - share) * long / (2 * n - 2)
        rows, faces, at, count = [], [], lo, 0
        for k in range(n):
            p, g = a.copy(), f
            high, low = (k > 0, k < n - 1) if k % 2 else (k < n - 1, k > 0)            # a turned copy begins with its high end
            if high:
                p, g, _ = below(p, g, axis, hi - less)
            if low:
                p, g = mirror(p, g, axis, 0.)
                p, g, _ = below(p, g, axis, -(lo + less))
                p, g = mirror(p, g, axis, 0.)
            joint = np.zeros(len(p), bool)
            joint |= (np.abs(p[:, axis] - (hi - less)) < 1e-6) & high | (np.abs(p[:, axis] - (lo + less)) < 1e-6) & low
            p[joint, 3 + axis] = 0                                  # the light runs on over the joint
            p[:, 3:6] = unit(p[:, 3:6])
            if k % 2:
                p, g = mirror(p, g, axis, 0.)
            p[:, axis] += at - p[np.unique(g), axis].min()
            at = p[np.unique(g), axis].max()
            rows.append(p)
            faces.append(g + count)
            count += len(p)
        b, g = np.concatenate(rows), np.concatenate(faces)
    used, back = np.unique(g, return_inverse=True)
    b, g = b[used], back.reshape(-1, 3)
    if axis != 2:
        b[:, axis] += (lo + hi) / 2 - (b[:, axis].min() + b[:, axis].max()) / 2
    return b, g


def cut(name, v, n, uv, f):
    a, f = np.c_[np.asarray(v, float), np.asarray(n, float), np.asarray(uv, float)], np.asarray(f, int)
    for axis, share in base(name)[1]:
        a, f = one(a, f, axis, share)
    return a[:, :3], unit(a[:, 3:6]), a[:, 6:8], f
