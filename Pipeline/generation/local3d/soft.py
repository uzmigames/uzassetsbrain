"""Takes the contour lines of the generator out of one substance of a high, before the bake.

  PROPS_HOME=<biome> python Pipeline/generation/local3d/soft.py NAME SUBSTANCE [--over=0.02] [--most=0.005] [--keep=x0,x1,z0,z1 ...]

A wide surface that is almost flat (the canvas of a sail) climbs the cells of the generator in steps of a few millimetres. The bake turns
every step into a line, and the lines read like the rings of wood. Here the vertices of that substance are averaged over --over metres and moved
by at most --most metres, so that a step goes and a fold or a torn edge stays; beside another substance the move runs out to nothing.
Runs after areas.py; the first high is kept as high-first.npz and every run starts from it. The low is not touched.
"""
import json
import shutil
import sys
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix, diags

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'environment/props'))
from prop_home import HOME  # noqa: E402


def soft(name, substance, over=.02, most=.005, keep=()):
    d = HOME / f'Props/{name}/Project'
    high, first = d / 'high.npz', d / 'high-first.npz'
    now = dict(np.load(high))
    if not first.is_file() or np.load(first)['f'].shape != now['f'].shape:     # a high that was made again has its own first state
        shutil.copy2(high, first)
    v, f = np.load(first)['v'].astype(float), now['f'].astype(np.int64)
    layers = [l['material'] for l in json.loads((d / 'regions/legend.json').read_text())['layers']]
    other = np.load(d / 'regions/labels.npy') != layers.index(substance)
    mine = np.ones(len(v), bool)
    mine[f[other]] = False
    for x0, x1, z0, z1 in keep:                                                 # a patch sewn on is no higher than a step
        mine &= ~((v[:, 0] > x0) & (v[:, 0] < x1) & (v[:, 2] > z0) & (v[:, 2] < z1))
    a, b = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]).T
    n = len(v)
    A = coo_matrix((np.ones(2 * len(a)), (np.r_[a, b], np.r_[b, a])), (n, n)).tocsr()
    A.data[:] = 1.
    A = diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A
    edge = float(np.median(np.linalg.norm(v[a] - v[b], axis=1)))
    turns = int(np.clip(2 * (over / edge) ** 2 / 1.0, 4, 400))                  # each average walks about one edge: over = edge * sqrt(turns / 2)
    w = mine.astype(float)
    for _ in range(int(np.ceil(over / edge))):                                 # full strength only a little way inside the substance
        w = np.minimum(w, A @ w)
    w = w[:, None]
    s = v.copy()
    for _ in range(turns):
        s += w * .5 * (A @ s - s) * 2
    move = s - v
    far = np.linalg.norm(move, axis=1, keepdims=True)
    move *= np.where(far > most, np.maximum(2 - far / most, 0), 1) * np.minimum(1, most / np.maximum(far, 1e-12))   # what would go much farther is a form, not a step
    now['v'] = (v + move).astype(np.float32)
    np.savez(high, **now)
    far = np.linalg.norm(move, axis=1)[mine]
    print(f'SOFT {name} {substance}: {mine.sum()} vertices, edge {edge * 1000:.1f} mm, {turns} turns, moved median {np.median(far) * 1000:.2f} mm, 99% {np.percentile(far, 99) * 1000:.2f} mm')


if __name__ == '__main__':
    words = [w for w in sys.argv[1:] if not w.startswith('--')]
    given = [w[2:].split('=') for w in sys.argv[1:] if w.startswith('--')]
    soft(words[0], words[1], keep=[tuple(map(float, x.split(','))) for k, x in given if k == 'keep'], **{k: float(x) for k, x in given if k != 'keep'})
