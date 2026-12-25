"""Geodesic bone labels over a fused skeleton mesh (system python: numpy + scipy).

python Pipeline/rig/geodesic_labels.py IN.npz OUT.npz [--crease 6]
IN.npz: V (n, 3) vertices, E (m, 2) edges, C (m,) signed face angle of each edge in radians (positive convex, negative
concave, 0 on a border), S (k,) seed vertices, L (k,) bone index of each seed.
Edge cost = length x (1 + crease x concavity), concavity = max(0, -C): walking across a concave crease (where two bones
of a fused generated skeleton meet: rib heads on the scapula, the scapula on the ribs) is expensive, so a vertex takes
the bone it reaches first along its own bone. Optional M (n, bones) bool: the region each bone may take (a capsule around
its segment, its side of the body); a bone then walks only inside its region, so a leg reaching the sternum through the
elbow contact cannot take it. Multi-source Dijkstra (one per bone with M); OUT.npz: label (n,) bone index, dist (n,).
"""
import argparse

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra


def labels(V, E, C, S, L, crease=6.0, M=None):
    length = np.linalg.norm(V[E[:, 0]] - V[E[:, 1]], axis=1)
    cost = length * (1.0 + crease * np.maximum(0.0, -C)) + 1e-9
    n = len(V)
    if M is None:
        g = coo_matrix((np.r_[cost, cost], (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), shape=(n, n)).tocsr()
        dist, _, source = dijkstra(g, directed=False, indices=S, min_only=True, return_predecessors=True)
        seed_label = dict(zip(S.tolist(), L.tolist()))
        label = np.array([seed_label.get(int(s), -1) for s in source])
        return label, dist
    best = np.full(n, np.inf)
    label = np.full(n, -1)
    for b in np.unique(L):
        ok = M[:, b]
        seeds = S[(L == b) & ok[S]]
        if not len(seeds):
            continue
        keep = ok[E[:, 0]] & ok[E[:, 1]]                  # the bone's own region only
        e, c = E[keep], cost[keep]
        g = coo_matrix((np.r_[c, c], (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(n, n)).tocsr()
        d = dijkstra(g, directed=False, indices=seeds, min_only=True)
        win = d < best
        best[win] = d[win]
        label[win] = b
    return label, best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('inp')
    ap.add_argument('out')
    ap.add_argument('--crease', type=float, default=6.0)
    a = ap.parse_args()
    d = np.load(a.inp)
    label, dist = labels(d['V'], d['E'], d['C'], d['S'], d['L'], a.crease, d['M'] if 'M' in d.files else None)
    np.savez(a.out, label=label, dist=dist)
    print('LABELS', int((label < 0).sum()), 'unreached')


if __name__ == '__main__':
    main()
