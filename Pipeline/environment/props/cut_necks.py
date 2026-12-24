"""Cuts the necks of a low: two bodies of a piece that touch through a tube a finger thick (a border loop of at most six edges).
No unwrap can lay such a tube flat: its faces turn round a hole of a few millimetres and fall on each other.

    PROPS_HOME=<biome> python cut_necks.py Name ... [--write]          run after prop_charts.py (which makes low.npz) and before prop_uv.py

Each side of the loop is closed to a tip of its own, 1.5 mm back from the middle of the loop. Without --write it only says what it finds. Rarely needed: trunks and
wrecks whose parts lie on each other."""
import sys
from collections import defaultdict

import numpy as np

from prop_home import HOME

EDGES, AROUND, BACK = 6, .045, .0015          # edges of the loop, its length in m, how far a tip stands back


def edges(f):
    return {(int(q[j]), int(q[(j + 1) % 3])): t for t, q in enumerate(f) for j in range(3)}


def loops(v, f, p):
    """Closed border loops short enough to be a neck: (part, vertices in order)."""
    E, out, seen = edges(f), [], set()
    nxt = defaultdict(list)
    for (a, b), t in E.items():
        if p[E[b, a]] != p[t]:
            nxt[int(p[t]), a].append(b)
    for (i, a), to in nxt.items():
        ring, b = [a], to[0]
        while len(to) == 1 and b != a and len(ring) <= EDGES and len(nxt[i, b]) == 1:
            ring.append(b)
            b = nxt[i, b][0]
        if b == a and 2 < len(ring) <= EDGES and frozenset(ring) not in seen:
            q = v[ring]
            if np.linalg.norm(q - np.roll(q, 1, 0), axis=1).sum() < AROUND:
                seen.add(frozenset(ring))
                out.append((i, ring))
    return out


def fans(f, faces, k):
    """The faces round vertex k as groups that hang together by an edge."""
    left, n = set(faces), 0
    while left:
        n, todo = n + 1, [left.pop()]
        while todo:
            t = todo.pop()
            for u in [u for u in left if len(set(f[t]) & set(f[u])) > 1]:
                left.discard(u)
                todo.append(u)
    return n


def cut(v, f, p, i, ring):
    """One neck closed; None when a face would turn over or a side is not one fan."""
    at = np.isin(f, ring)
    touch = np.flatnonzero(at.any(1))
    g, w = f.copy(), [v]
    for k, side in enumerate((touch[p[touch] == i], touch[p[touch] != i])):
        if any(fans(f, [t for t in side if r in f[t]], r) != 1 for r in ring):
            return None
        far = np.setdiff1d(f[side], ring)
        mid = v[ring].mean(0)
        d = v[far].mean(0) - mid
        w.append((mid + BACK * d / np.linalg.norm(d))[None])
        g[side] = np.where(at[side], len(v) + k, f[side])
    v2 = np.concatenate(w)
    live = (g[:, 0] != g[:, 1]) & (g[:, 1] != g[:, 2]) & (g[:, 2] != g[:, 0])
    normal = lambda x, t: np.cross(x[t[:, 1]] - x[t[:, 0]], x[t[:, 2]] - x[t[:, 0]])
    m = np.intersect1d(touch, np.flatnonzero(live))
    a, b = normal(v, f[m]), normal(v2, g[m])
    turn = (a * b).sum(1) / np.maximum(np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1), 1e-18)
    if turn.min() < .2:
        return None
    use, inv = np.unique(g[live], return_inverse=True)
    return v2[use], inv.reshape(-1, 3), p[live], int((~live).sum()), float(turn.min())


def one(name, write):
    path = HOME / f'Props/{name}/Project/low.npz'
    z = dict(np.load(path))
    v, f, p, done = z['co'], z['tri'], z['part'], 0
    names, skip = [str(n) for n in z['names']], set()
    while todo := [(i, r) for i, r in loops(v, f, p) if tuple(v[r].mean(0).round(5)) not in skip]:
        i, ring = todo[0]
        mid, size = v[ring].mean(0), sum(np.linalg.norm(v[a] - v[b]) for a, b in zip(ring, ring[1:] + ring[:1]))
        got = cut(v, f, p, i, ring)
        print(f'  {name}: {names[i]}, {len(ring)} edges, {size * 1000:.0f} mm round, at {mid.round(3).tolist()}:', 'left, a face would turn' if got is None else f'closed, {got[3]} faces less, least turn {got[4]:.2f}')
        skip.add(tuple(mid.round(5)))
        if got:
            v, f, p, done = *got[:3], done + 1
    n = np.array(list(np.unique(np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1), axis=0, return_counts=True)[1]))
    print(f'{name}: {done} necks, {len(f)} triangles, edges without exactly two faces: {int((n != 2).sum())}')
    if write and done:
        np.savez(path, **{**z, 'co': v, 'tri': f, 'part': p})


if __name__ == '__main__':
    for name in [a for a in sys.argv[1:] if not a.startswith('-')]:
        one(name, '--write' in sys.argv)
