"""Find UV islands closer than a gap to another island (system python: numpy + scipy).

python Pipeline/uv/uv_tight_islands.py IN.npz OUT.json --res 4096 --gap 17
IN.npz: tris (n, 3, 2) UV per face (0-1 page), vid (n, 3) mesh vertex per corner.
Islands are edge-connected (two faces share an edge with the same vertices and UVs), as uv.audit of UzToolbox reads them.
Their boundary edges are sampled every half pixel and every pair of islands closer than --gap pixels (sample to sample,
so at most half a pixel over the exact segment distance) is listed; the output names, per tight pair, the faces of the
smaller island (fewer faces, then less UV area), to be moved apart, and the measured distance.
Writes {"pairs": [...], "move": [[faces], ...]}.
"""
import argparse
import json

import numpy as np
from scipy.spatial import cKDTree


def islands(tris, vid):
    n = len(tris)
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    owner, boundary = {}, []
    key = lambda i, k: (int(vid[i, k]), round(float(tris[i, k, 0]), 7), round(float(tris[i, k, 1]), 7))
    for i in range(n):
        for k in range(3):
            e = tuple(sorted((key(i, k), key(i, (k + 1) % 3))))
            if e in owner:
                a, b = find(owner[e][0]), find(i)
                if a != b:
                    parent[a] = b
                owner[e].append(i)
            else:
                owner[e] = [i, k]
    for e, rec in owner.items():
        if len(rec) == 2:                                   # owned by one face only: a boundary edge
            i, k = rec
            boundary.append((i, tris[i, k], tris[i, (k + 1) % 3]))
    return np.array([find(i) for i in range(n)]), boundary


def tight(tris, vid, res, gap):
    isl, boundary = islands(tris, vid)
    pts, own = [], []
    for i, a, b in boundary:
        steps = max(2, int(np.ceil(np.linalg.norm((b - a) * res) * 2)) + 1)
        t = np.linspace(0, 1, steps)[:, None]
        pts.append((a + (b - a) * t) * res)
        own.append(np.full(steps, isl[i]))
    if not pts:
        return [], []
    pts, own = np.concatenate(pts), np.concatenate(own)
    pairs = cKDTree(pts).query_pairs(gap, output_type='ndarray')
    pairs = pairs[own[pairs[:, 0]] != own[pairs[:, 1]]]
    t = tris
    area = np.abs((t[:, 1, 0] - t[:, 0, 0]) * (t[:, 2, 1] - t[:, 0, 1]) - (t[:, 2, 0] - t[:, 0, 0]) * (t[:, 1, 1] - t[:, 0, 1])) / 2
    size = {r: int(c) for r, c in zip(*np.unique(isl, return_counts=True))}
    rank = {r: (size[r], float(area[isl == r].sum())) for r in size}      # fewer faces, then less UV area: the smaller
    best = {}
    for p, q in pairs:
        a, b = int(own[p]), int(own[q])
        k = (min(a, b), max(a, b))
        d = float(np.linalg.norm(pts[p] - pts[q]))
        best[k] = min(best.get(k, 1e9), d)
    move, chosen, report = [], set(), []
    for (a, b), d in sorted(best.items(), key=lambda x: x[1]):
        small = a if rank[a] <= rank[b] else b
        report.append({'islands': [a, b], 'sizes': [size[a], size[b]], 'px': round(d, 2)})
        if small not in chosen and a not in chosen and b not in chosen:
            chosen.add(small)
            move.append(np.flatnonzero(isl == small).tolist())
    return report, move


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('inp')
    ap.add_argument('out')
    ap.add_argument('--res', type=int, default=4096)
    ap.add_argument('--gap', type=float, default=17.0)
    a = ap.parse_args()
    d = np.load(a.inp)
    report, move = tight(d['tris'], d['vid'], a.res, a.gap)
    json.dump({'pairs': report, 'move': move}, open(a.out, 'w'))
    print('TIGHT', len(report), 'pairs,', len(move), 'islands to move')


if __name__ == '__main__':
    main()
