"""Helpers of the feature masks, taken unchanged from the tailed biped feature_masks.py: raster (texel -> face and barycentric), noise (value noise in 3D), ss (smooth step), net (cell borders), finer (mesh subdivision), tree (vein tree by shortest paths)."""
import numpy as np
from numba import njit, prange
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree
W = 12

@njit(cache=False)
def raster(uv, S, out):
    for f in range(len(uv)):
        a, b, c = uv[f] * S; d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-12: continue
        for y in range(max(int(min(a[1], b[1], c[1]) - 1), 0), min(int(max(a[1], b[1], c[1]) + 2), S)):
            for x in range(max(int(min(a[0], b[0], c[0]) - 1), 0), min(int(max(a[0], b[0], c[0]) + 2), S)):
                px, py = x + .5, y + .5; u = ((b[1] - c[1]) * (px - c[0]) + (c[0] - b[0]) * (py - c[1])) / d; v = ((c[1] - a[1]) * (px - c[0]) + (a[0] - c[0]) * (py - c[1])) / d
                w = 1 - u - v; r = S - 1 - y  # the margin fills empty texels only: on a large triangle it is many texels wide and would lie over its neighbour
                if u >= -.02 and v >= -.02 and w >= -.02 and (min(u, v, w) >= 0 or out[r, x, 0] < 0): out[r, x, 0] = f; out[r, x, 1] = u; out[r, x, 2] = v

@njit(parallel=True, cache=False)
def _noise(q, g, out):
    for i in prange(len(q)):
        k0, k1, k2 = np.floor(q[i, 0]), np.floor(q[i, 1]), np.floor(q[i, 2]); w0, w1, w2 = q[i, 0] - k0, q[i, 1] - k1, q[i, 2] - k2; w0, w1, w2 = w0 * w0 * (3 - 2 * w0), w1 * w1 * (3 - 2 * w1), w2 * w2 * (3 - 2 * w2); a, b, c = int(k0), int(k1), int(k2); s = 0.
        for dx in range(2):
            for dy in range(2):
                for dz in range(2): s += g[(a + dx) & 31, (b + dy) & 31, (c + dz) & 31] * abs(1 - dx - w0) * abs(1 - dy - w1) * abs(1 - dz - w2)
        out[i] = s

def noise(p, cell, seed, octaves=3):
    r = np.random.default_rng(seed); out, tmp = np.zeros(len(p)), np.empty(len(p)); amp, tot = 1., 0.
    for o in range(octaves): _noise(np.ascontiguousarray(p / np.asarray(cell) * 2 ** o + r.random(3) * 32), r.random((32, 32, 32)), tmp); out += amp * tmp; tot += amp; amp *= .5
    return out / tot

def ss(x, a, b): t = np.clip((x - a) / (b - a + 1e-12), 0, 1); return t * t * (3 - 2 * t)
def net(p, cell, seed, width, open_):
    r = np.random.default_rng(seed); c = p[r.permutation(len(p))[:600000]]; _, i = np.unique(np.floor(c / cell).astype(np.int64), axis=0, return_index=True); sd = c[i]; d, k = cKDTree(sd).query(p, k=2, workers=W); g = (d[:, 1] ** 2 - d[:, 0] ** 2) / (2 * np.linalg.norm(sd[k[:, 0]] - sd[k[:, 1]], axis=1) + 1e-9); h = (np.minimum(k[:, 0], k[:, 1]) * 73856093 ^ np.maximum(k[:, 0], k[:, 1]) * 19349663) % 1009 / 1009; w = width * (.45 + 1.1 * h) * (h > open_); return (1 - ss(g, w * .55, w * 1.5 + 1e-6)) * (h > open_), g

def finer(V, T, times):
    for _ in range(times):
        e = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1); q, inv = np.unique(e, axis=0, return_inverse=True); inv, n = inv.ravel() + len(V), len(T); V = np.concatenate([V, (V[q[:, 0]] + V[q[:, 1]]) / 2]); ab, bc, ca = inv[:n], inv[n:2 * n], inv[2 * n:]; T = np.concatenate([np.c_[T[:, 0], ab, ca], np.c_[ab, T[:, 1], bc], np.c_[ca, bc, T[:, 2]], np.c_[ab, bc, ca]])
    return V, T
def tree(V, T, roots, late, space, seed, thick, smallest=.020, rough=5., most=.0055):
    rng = np.random.default_rng(seed); n = len(V); e = np.unique(np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0); ln = np.linalg.norm(V[e[:, 1]] - V[e[:, 0]], axis=1); nz = noise(V, .030, seed + 1, 3) * .7 + noise(V, .010, seed + 2, 2) * .3; w = ln * (.25 + rough * ss((nz[e[:, 0]] + nz[e[:, 1]]) / 2, .32, .68))
    i, j, w = np.r_[e[:, 0], np.full(len(roots), n)], np.r_[e[:, 1], roots], np.r_[w, np.asarray(late, float) + 1e-6]; _, pred = dijkstra(coo_matrix((np.r_[w, w], (np.r_[i, j], np.r_[j, i])), (n + 1, n + 1)).tocsr(), indices=n, return_predecessors=True); pred = np.where((pred < 0) | (pred == n), -1, pred)[:n]; ends = []; taken = np.zeros(n, bool); grid = cKDTree(V)
    for k in rng.permutation(n):
        if not taken[k]: ends.append(k); taken[grid.query_ball_point(V[k], space)] = True
    for _ in range(3):
        on = np.zeros(n, bool)
        for k in ends:
            while k >= 0 and not on[k]: on[k] = True; k = pred[k]
        kids = np.bincount(pred[on & (pred >= 0)], minlength=n); keep = []
        for k in ends:
            j, reach = k, 0.
            while pred[j] >= 0 and kids[pred[j]] < 2: reach += np.linalg.norm(V[j] - V[pred[j]]); j = pred[j]
            if kids[k] > 0 or reach > smallest: keep.append(k)
        if len(keep) == len(ends): break
        ends = keep
    flow = np.zeros(n)
    for k in ends:
        s = rng.uniform(.5, 1.6)
        while k >= 0: flow[k] += s; k = pred[k]
    on = np.flatnonzero(flow > 0); pa = pred[on]; ok = pa >= 0; c, p = on[ok], pa[ok]; Q, fl = V.copy(), flow[c][:, None]
    for _ in range(8):
        num, den = np.zeros((n, 3)), np.zeros(n); np.add.at(num, c, Q[p] * fl); np.add.at(den, c, flow[c]); np.add.at(num, p, Q[c] * fl); np.add.at(den, p, flow[c]); m = den > 0; Q[m] = .4 * Q[m] + .6 * num[m] / den[m][:, None]
    d, k = grid.query(Q[on], workers=W); Q[on[d > .003]] = V[k[d > .003]]; rad = np.clip(thick * flow ** .44, .0004, most); tt = np.linspace(0, 1, 9)[:-1]; return np.concatenate([Q[c] * (1 - t) + Q[p] * t for t in tt]), np.concatenate([rad[c] * (1 - t) + rad[p] * t for t in tt])
