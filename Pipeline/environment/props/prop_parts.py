"""Two measures of a mesh for prop_charts.py: the pairs of faces with their shared edges, and how much each edge is bent, a hollow crease being positive."""
import numpy as np
from scipy.sparse import coo_matrix


def faces_of(v, f):
    he = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1); hf = np.tile(np.arange(len(f)), 3); k = he[:, 0].astype(np.int64) * len(v) + he[:, 1]; o = np.argsort(k, kind='stable'); s = k[o][1:] == k[o][:-1]; a, b, e = hf[o][:-1][s], hf[o][1:][s], he[o][:-1][s]
    n = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]); l = np.linalg.norm(n, axis=1); return a, b, np.linalg.norm(v[e[:, 0]] - v[e[:, 1]], axis=1), n / np.maximum(l, 1e-30)[:, None], l / 2, v[f].mean(1)


def hollow(a, b, n, c, area, reach=.006, rounds=3):
    """Signed bend across every edge in degrees, hollow positive, on normals evened out over about `reach` metres: the crease, not the facets."""
    m = n.copy(); G = coo_matrix((np.ones(2 * len(a)), (np.r_[a, b], np.r_[b, a])), (len(n),) * 2).tocsr()
    for _ in range(rounds):
        keep = np.exp(-(1 - (m[a] * m[b]).sum(1)) / .35) * np.exp(-(np.linalg.norm(c[a] - c[b], axis=1) / (reach * 2)) ** 2); W = coo_matrix((np.r_[keep, keep] * area[np.r_[b, a]], (np.r_[a, b], np.r_[b, a])), G.shape).tocsr(); m = W @ m + m * area[:, None]; m /= np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-12)
    ang = np.degrees(np.arccos(np.clip((m[a] * m[b]).sum(1), -1, 1))); d = c[b] - c[a]; return np.where((d * m[a]).sum(1) - (d * m[b]).sum(1) > 0, ang, -ang)
