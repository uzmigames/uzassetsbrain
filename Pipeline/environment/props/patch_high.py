"""Shuts a hole that a generated high has in a face one sees.     PROPS_HOME=<biome> python patch_high.py Name [--try]
The low is made on a closed surface (mid.npz) and has no hole, but the bake looks through the hole of the high and lays a black spot there. The closed surface over the hole is added to the high and to
kit/raw, a little lower than the surface round it; substance and colour come from the nearest point. Only patches that look up, are wider than 2 cm and have nothing for 6 cm under them are taken: a thatch,
a heap, a floor. --try only says what it finds."""
import sys

import numpy as np
from scipy import sparse
from scipy.spatial import cKDTree

from prop_home import HOME

name, only = sys.argv[1], '--try' in sys.argv
D = HOME / f'Props/{name}/Project'
high, raw, mid = dict(np.load(D / 'high.npz')), dict(np.load(HOME / f'Project/kit/raw/{name}.npz')), np.load(D / 'mid.npz')
co, tri = mid['co'].astype(float), mid['tri'].astype(np.int64)
far = cKDTree(high['v']).query(co, workers=4)[0]
n = np.cross(co[tri[:, 1]] - co[tri[:, 0]], co[tri[:, 2]] - co[tri[:, 0]])
n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
below = cKDTree(high['v'][:, :2])                                                # a valley has straw a little under it, a hole has none for more than 6 cm
near = below.query_ball_point(co[:, :2], .010, workers=4)
zh = high['v'][:, 2]
deep = np.array([co[i, 2] - max((z for z in zh[k] if z < co[i, 2] + .02), default=-9.) for i, k in enumerate(near)])
gap = (deep[tri].max(1) > .06) & (n[:, 2] > .3)
t = tri[gap]
e = np.r_[t[:, [0, 1]], t[:, [1, 2]]]
group = sparse.csgraph.connected_components(sparse.coo_matrix((np.ones(len(e)), e.T), (len(co),) * 2), directed=False)[1][t[:, 0]]
take = np.zeros(len(t), bool)
for k in np.unique(group):
    q = co[np.unique(t[group == k])]
    wide = np.sort(np.linalg.svd(q - q.mean(0), full_matrices=False)[1])[::-1] / np.sqrt(len(q)) * 3.46 if len(q) > 5 else np.zeros(3)
    if wide[1] > .02:
        take |= group == k
        print(name, 'patch at', q.mean(0).round(2), 'metres', wide[:2].round(3), int((group == k).sum()), 'faces, depth under it', round(float(np.max(deep[np.unique(t[group == k])])), 2))
if take.any() and not only:
    used, f = np.unique(t[take], return_inverse=True)
    f = f.reshape(-1, 3)
    p = co[used]
    pn = np.zeros_like(p)
    for i in range(3):
        np.add.at(pn, f[:, i], n[gap][take])
    pn /= np.linalg.norm(pn, axis=1, keepdims=True) + 1e-12
    p = p - pn * .004
    for q, file in ((high, D / 'high.npz'), (raw, HOME / f'Project/kit/raw/{name}.npz')):
        up = q['n'][:, 2] > .3 if 'n' in q else np.ones(len(q['v']), bool)
        i = np.nonzero(up)[0][cKDTree(q['v'][up]).query(p)[1]]
        q['f'] = np.r_[q['f'], (f + len(q['v'])).astype(q['f'].dtype)]
        new = {'v': p, 'n': pn, 'cav': np.full(len(p), .5), 'edge': np.zeros(len(p))}
        for k in q:
            if k not in ('f', 'mats'):
                q[k] = np.r_[q[k], (new[k] if k in new else q[k][i]).astype(q[k].dtype)]
        np.savez(file, **q)
    print(name, len(f), 'faces added; next: prop_id.py, then the bake')
