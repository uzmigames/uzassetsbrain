"""Mesh helpers of the tailed biped regions and low/UV build (numpy + scipy), after the hexapod and winged biped builds."""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import breadth_first_order, connected_components, maximum_flow


class Mesh:
    def __init__(self, co, tri):
        self.co, self.tri = np.asarray(co, float), np.asarray(tri, np.int64); self.nv, self.nf = len(self.co), len(self.tri); t = self.tri
        he = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), axis=1); hf = np.tile(np.arange(self.nf), 3)
        key = he[:, 0] * self.nv + he[:, 1]; o = np.argsort(key, kind='stable'); same = key[o][1:] == key[o][:-1]
        self.fa, self.fb, self.fe = hf[o][:-1][same], hf[o][1:][same], he[o][:-1][same]      # face pairs and their edge
        u = np.unique(key); self.e = np.c_[u // self.nv, u % self.nv]
        n = np.cross(self.co[t[:, 1]] - self.co[t[:, 0]], self.co[t[:, 2]] - self.co[t[:, 0]]); ln = np.linalg.norm(n, axis=1)
        self.area = ln / 2; self.n = n / (ln[:, None] + 1e-30); self.c = self.co[t].mean(1)
        ang = np.degrees(np.arccos(np.clip((self.n[self.fa] * self.n[self.fb]).sum(1), -1, 1)))
        self.concave = np.where(((self.c[self.fb] - self.c[self.fa]) * self.n[self.fa]).sum(1) > 0, ang, 0.0)
        self.elen = np.linalg.norm(self.co[self.fe[:, 0]] - self.co[self.fe[:, 1]], axis=1)

    def edge_graph(self):
        w = np.linalg.norm(self.co[self.e[:, 0]] - self.co[self.e[:, 1]], axis=1); a, b = self.e.T
        return coo_matrix((np.r_[w, w], (np.r_[a, b], np.r_[b, a])), (self.nv,) * 2).tocsr()

    def vertex_normals(self):
        f = self.n * self.area[:, None]; v = np.stack([sum(np.bincount(self.tri[:, i], f[:, a], self.nv) for i in range(3)) for a in range(3)], 1); return v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-30)

    def patches(self, lbl):
        s = lbl[self.fa] == lbl[self.fb]; return connected_components(coo_matrix((np.ones(s.sum(), bool), (self.fa[s], self.fb[s])), (self.nf,) * 2), directed=False)

    def min_cut(self, band, inside, outside, cap):
        """Faces of band on the inside of the cheapest border between two seed sets; cap: cost of every face pair (fa, fb)."""
        idx = np.flatnonzero(band); loc = np.full(self.nf, -1); loc[idx] = np.arange(len(idx)); q = band[self.fa] & band[self.fb]; a, b = loc[self.fa[q]], loc[self.fb[q]]; m = len(idx)
        w = np.maximum(cap[q], 1).astype(np.int32); si, ti = np.flatnonzero(inside[idx]), np.flatnonzero(outside[idx]); big = np.full(len(si) + len(ti), 10 ** 8)
        A = coo_matrix((np.r_[w, w, big], (np.r_[a, b, np.full(len(si), m), ti], np.r_[b, a, si, np.full(len(ti), m + 1)])), (m + 2,) * 2).tocsr().astype(np.int32)
        r = A - maximum_flow(A, m, m + 1).flow; r.data[r.data < 0] = 0; r.eliminate_zeros(); s = breadth_first_order(r, m, return_predecessors=False); keep = np.zeros(self.nf, bool); keep[idx[s[s < m]]] = True; return keep


def topology(tri, nv):
    t = np.asarray(tri, np.int64); he = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1); u, c = np.unique(he[:, 0] * nv + he[:, 1], return_counts=True); b = u[c == 1]; chi = len(np.unique(t)) - len(u) + len(t); loops = 0
    if len(b): e = np.c_[b // nv, b % nv]; bv, r = np.unique(e, return_inverse=True); r = r.reshape(e.shape); loops = connected_components(coo_matrix((np.ones(len(r)), (r[:, 0], r[:, 1])), (len(bv),) * 2), directed=False)[0]
    return {'faces': len(t), 'chi': int(chi), 'loops': int(loops), 'genus': (2 - loops - chi) / 2, 'nonmanifold': int((c > 2).sum())}
