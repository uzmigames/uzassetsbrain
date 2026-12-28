"""The triangles of the material `Body` cut into further material sections by a picture on their UV.

  told = cut(scene, mesh, FILE.npz)      changes both; {name: triangles}

FILE.npz: `where`, a square picture (0 nothing, 1 the body, 2 the first section, 3 the second ...), `names`; and for a section k that has a UV of its own `from_k`, `to_k` (n, 3, 2; v upward): the triangles in the UV of the body and in
their own, and `nor_k` (n, 3, 3), their normals in the axes of the rig. A triangle belongs to the section that most of its inner points have, so one picture serves every level."""
import numpy as np

INNER = np.array([(i, j, 7 - i - j) for i in range(1, 6) for j in range(1, 7 - i)], float) / 7      # points inside a triangle
CELLS = 256


def section_of(uv, where):
    """Of every triangle (n, 3, 2; v upward) its row, 0 for the body."""
    size, points = len(where), np.einsum('kj,njd->nkd', INNER, uv)
    x, y = (np.clip((q * size).astype(int), 0, size - 1) for q in (points[..., 0], 1 - points[..., 1]))
    seen, votes = where[y, x], np.zeros((len(uv), int(where.max()) + 1), int)
    for k in range(1, votes.shape[1]):
        votes[:, k] = (seen == k).sum(1)
    return np.maximum(votes.argmax(1) - 1, 0)


def under(uv, old):
    """For every corner of the triangles (n, 3, 2) the triangle of `old` that holds it; of several the one in which it lies deepest."""
    a, e, f = old[:, 0], old[:, 1] - old[:, 0], old[:, 2] - old[:, 0]
    det = e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]
    lo, hi, good = old.min(1) - 1e-6, old.max(1) + 1e-6, np.flatnonzero(np.abs(det) > 1e-14)
    p = (uv * .98 + uv.mean(1, keepdims=True) * .02).reshape(-1, 2)              # a little toward the middle, so that it stays on its own island

    def deepest(point, k):
        """Pairs of a point and a triangle, ordered by the point: (points, their triangle)."""
        d = p[point] - a[k]
        s, t = (d[:, 0] * f[k, 1] - d[:, 1] * f[k, 0]) / det[k], (e[k, 0] * d[:, 1] - e[k, 1] * d[:, 0]) / det[k]
        order = np.lexsort((k, -np.minimum(np.minimum(s, t), 1 - s - t), point))
        points, first = np.unique(point[order], return_index=True)
        return points, k[order][first]

    cell = lambda q: np.clip(np.floor(q * CELLS).astype(np.int64), 0, CELLS - 1)
    c0, c1 = cell(lo[good]), cell(hi[good])                                       # each triangle is listed in every cell that its box touches
    wide = c1 - c0 + 1
    many = wide.prod(1)
    each = np.repeat(np.arange(len(good)), many)
    step = np.arange(many.sum()) - np.repeat(np.cumsum(many) - many, many)
    key = (c0[each, 1] + step // wide[each, 0]) * CELLS + c0[each, 0] + step % wide[each, 0]
    order = np.argsort(key, kind='stable')
    key, listed = key[order], good[each[order]]
    own = cell(p) @ (1, CELLS)
    start, many = np.searchsorted(key, own), np.searchsorted(key, own, 'right') - np.searchsorted(key, own)
    point = np.repeat(np.arange(len(p)), many)
    k = listed[np.repeat(start - np.r_[0, np.cumsum(many)[:-1]], many) + np.arange(many.sum())]
    near = ((lo[k] <= p[point]) & (p[point] <= hi[k])).all(1)
    out = np.full(len(p), -1)
    points, held = deepest(point[near], k[near])
    out[points] = held
    for n in np.flatnonzero(out < 0):                                             # beside every triangle
        out[n] = deepest(np.full(len(good), n), good)[1][0]
    return out.reshape(uv.shape[:2])


def moved(uv, old, *new):
    """What `new` holds on the corners of `old` (a UV, normals), at the corners of the triangles `uv` that lie in it."""
    k = under(uv, old)
    a, e, f = old[k][:, :, 0], old[k][:, :, 1] - old[k][:, :, 0], old[k][:, :, 2] - old[k][:, :, 0]
    d, det = uv - a, e[..., 0] * f[..., 1] - e[..., 1] * f[..., 0]
    s, t = (d[..., 0] * f[..., 1] - d[..., 1] * f[..., 0]) / det, (e[..., 0] * d[..., 1] - e[..., 1] * d[..., 0]) / det
    w = np.stack([1 - s - t, s, t], -1)
    return [np.einsum('nck,nckd->ncd', w, x[k]) for x in new]


def cut(scene, mesh, file):
    with np.load(file) as z:
        z = {k: z[k] for k in z.files}
    slots, looks = np.array(mesh['face_materials']), [scene['materials'][k] for k in mesh['materials']]
    body = [m['name'] for m in looks].index('Body')
    mine = np.flatnonzero(slots == body)
    corners, uv, normals = mine[:, None] * 3 + np.arange(3), np.array(mesh['uv'][0]['values']), np.array(mesh['corner_normals'])
    row, told = section_of(uv[corners].astype(float), z['where']), {}
    for k, name in enumerate(map(str, z['names']), 1):
        if name in (m['name'] for m in scene['materials']):
            raise ValueError(f'there is a material {name} already')
        scene['materials'].append({**looks[body], 'name': name})
        mesh['materials'] = [*mesh['materials'], len(scene['materials']) - 1]
        slots[mine[row == k]], told[name] = len(mesh['materials']) - 1, int((row == k).sum())
        if f'from_{k + 1}' in z and (row == k).any():
            at, more = corners[row == k], [z[f'nor_{k + 1}']] if f'nor_{k + 1}' in z else []
            new = moved(uv[at].astype(float), z[f'from_{k + 1}'], z[f'to_{k + 1}'], *more)
            uv[at] = new[0]
            if more:
                normals[at] = new[1] / np.linalg.norm(new[1], axis=2, keepdims=True)
    mesh['uv'][0]['values'], mesh['face_materials'], mesh['corner_normals'] = uv, slots, normals
    return {'Body': int((row == 0).sum()), **told}
