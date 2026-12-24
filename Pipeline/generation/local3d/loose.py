"""Parts of a low that hang in the air: the generator leaves twigs and pins beside the piece (a tree came with three branches 26 to 39 cm from it).

  PROPS_HOME=<biome> python Pipeline/generation/local3d/loose.py [NAME ...] [--gap=0.02] [--drop]

Without --drop it only says what is loose: triangles, size, distance to the rest. A part counts as held when a chain of parts, each nearer than --gap metres, leads to the body.
With --drop those faces leave packed.npz. The islands of the rest stay where they are, so the maps still fit: the file keeps its time and only prop_final.py and the picture are due again.
Without names: every piece that has a low.
"""
import os
import shutil
import sys
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'environment/props'))
from prop_home import HOME  # noqa: E402


def parts(v, t):
    """Which part every triangle belongs to; corners in one place are one corner, for a seam of the UV cuts nothing."""
    i = np.unique((v / 1e-5).round().astype(np.int64), axis=0, return_inverse=True)[1].ravel()
    q, n = i[t], i.max() + 1
    return np.unique(connected_components(coo_matrix((np.ones(len(q) * 2), (np.r_[q[:, 0], q[:, 1]], np.r_[q[:, 1], q[:, 2]])), (n, n)), directed=False)[1][q[:, 0]], return_inverse=True)[1].ravel()


def points(v, t, step):
    """Points on every triangle, about `step` apart."""
    a, b, c = (v[t[:, i]] for i in range(3))
    n = np.ceil(np.maximum.reduce([np.linalg.norm(x - y, axis=1) for x, y in ((a, b), (b, c), (c, a))]) / step).astype(int).clip(1, 60)
    out = []
    for k in np.unique(n):
        m = n == k
        for i in range(k + 1):
            for j in range(k + 1 - i):
                out.append(a[m] + (b[m] - a[m]) * (i / k) + (c[m] - a[m]) * (j / k))
    return np.concatenate(out)


def look(name, gap, drop):
    file = HOME / f'Props/{name}/Project/packed.npz'
    p = dict(np.load(file, allow_pickle=True))
    v, t = p['co'].astype(float), p['tri'].astype(np.int64)
    part = parts(v, t)
    count = np.bincount(part)
    if len(count) == 1:
        return 0
    cloud = [points(v, t[part == k], gap / 2) for k in range(len(count))]
    held, left = {int(count.argmax())}, set(range(len(count))) - {int(count.argmax())}
    while left:
        body = cKDTree(np.concatenate([cloud[k] for k in held]))
        far = {k: float(body.query(cloud[k], workers=4)[0].min()) for k in left}
        new = {k for k in left if far[k] <= gap}
        if not new:
            break
        held |= new
        left -= new
    for k in sorted(left, key=lambda k: -count[k]):
        print(f'LOOSE {name}: {count[k]} triangles, {np.ptp(cloud[k], 0).round(2).tolist()} m, {far[k] * 100:.0f} cm from the rest, middle {cloud[k].mean(0).round(2).tolist()}')
    if left and drop:
        time = file.stat()
        keep = ~np.isin(part, list(left))
        shutil.copy2(file, file.with_name('packed-loose.npz'))
        for key in ('tri', 'part', 'uv'):
            p[key] = p[key][keep]
        np.savez(file, **p)
        os.utime(file, ns=(time.st_atime_ns, time.st_mtime_ns))
        print(f'DROPPED {name}: {(~keep).sum()} of {len(keep)} triangles')
    return len(left)


if __name__ == '__main__':
    names = [a for a in sys.argv[1:] if not a.startswith('--')] or sorted(d.parents[1].name for d in HOME.glob('Props/*/Project/packed.npz'))
    gap = float(next((a.split('=')[1] for a in sys.argv if a.startswith('--gap=')), .02))
    n = sum(look(name, gap, '--drop' in sys.argv) > 0 for name in names)
    print(f'{n} of {len(names)} pieces with loose parts')
