"""Opening one island of a prop for prop_charts.py, which has to know whether two pieces unroll together without stretching.
Seams: the cheapest cut graph that opens a part to a disk (tree-cotree, the border of the part as root); an edge is cheap in a hollow and where nobody looks (`vis`, 0 to 1 per face).
Start: Tutte; then symmetric Dirichlet with a scaffold: no flips, no overlaps."""
import numpy as np
from scipy.sparse import coo_matrix, diags
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.sparse.linalg import splu
pairs = lambda n, a, b, w: coo_matrix((np.r_[w, w], (np.r_[a, b], np.r_[b, a])), (n, n)).tocsr()


class Mesh:
    def __init__(s, co, tri):
        s.co, s.tri = co, tri; s.nv, s.nf = len(co), len(tri); he = np.sort(np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]), 1); hf = np.tile(np.arange(s.nf), 3); key = he[:, 0] * s.nv + he[:, 1]; o = np.argsort(key, kind='stable'); same = key[o][1:] == key[o][:-1]
        s.fa, s.fb, s.fe = hf[o][:-1][same], hf[o][1:][same], he[o][:-1][same]; u = np.unique(key); s.e = np.c_[u // s.nv, u % s.nv]; s.key = u; s.fkey = s.fe[:, 0] * s.nv + s.fe[:, 1]; n = np.cross(co[tri[:, 1]] - co[tri[:, 0]], co[tri[:, 2]] - co[tri[:, 0]]); l = np.linalg.norm(n, axis=1)
        s.area, s.n, s.c = l / 2, n / (l[:, None] + 1e-30), co[tri].mean(1); ang = np.degrees(np.arccos(np.clip((s.n[s.fa] * s.n[s.fb]).sum(1), -1, 1))); s.hollow = np.where(((s.c[s.fb] - s.c[s.fa]) * s.n[s.fa]).sum(1) > 0, ang, 0.); s.ln = np.linalg.norm(co[s.e[:, 0]] - co[s.e[:, 1]], axis=1); s.inner = np.isin(s.key, s.fkey); s.pair = np.argsort(s.fkey)[np.searchsorted(np.sort(s.fkey), s.key[s.inner])]


def seams(M, vis, extra=None):
    w = M.ln.copy(); v = np.maximum(vis[M.fa], vis[M.fb])[M.pair]; w[M.inner] *= (.04 + 3 * v) * (.15 + .85 * np.exp(-M.hollow[M.pair] / 18)); rim = np.unique(M.e[~M.inner]); a, b = M.e.T
    if not len(rim): rim = np.array([int(np.argmin(M.co[:, 2]))])
    dist, pred, _ = dijkstra(pairs(M.nv, a, b, w), indices=rim, min_only=True, return_predecessors=True); lut = {q: i for i, q in enumerate(M.key.tolist())}; tree = np.zeros(len(M.e), bool); c = np.flatnonzero(pred >= 0); x = np.sort(np.c_[c, pred[c]], 1); tree[[lut[q] for q in (x[:, 0] * M.nv + x[:, 1]).tolist()]] = True
    free = np.flatnonzero(M.inner & ~tree); pr = np.full(len(M.e), -1); pr[M.inner] = M.pair; order = free[np.argsort(-(dist[a[free]] + dist[b[free]] + w[free]), kind='stable')]; up = np.arange(M.nf); left = []; cut = np.zeros(len(M.e), bool)
    def find(i):
        while up[i] != i: up[i] = up[up[i]]; i = up[i]
        return i
    def trace(u):
        while pred[u] >= 0: p = pred[u]; cut[lut[min(u, p) * M.nv + max(u, p)]] = True; u = p
    for i in order:
        f, g = find(M.fa[pr[i]]), find(M.fb[pr[i]])
        if f != g: up[f] = g
        else: left.append(i)
    for i in left: cut[i] = True; trace(a[i]); trace(b[i])
    for u in extra or []: trace(u)
    if not cut.any() and M.inner.all(): cut[np.flatnonzero((a == rim[0]) | (b == rim[0]))[:1]] = True      # closed ball: open it at the bottom
    return cut, dist


def open_mesh(M, cut):
    keep = ~np.isin(M.fkey, M.key[cut]); A, B = [], []
    for v in (0, 1):
        for f, L in ((M.fa[keep], A), (M.fb[keep], B)): L.append(f * 3 + (M.tri[f] == M.fe[keep, v][:, None]).argmax(1))
    A, B = np.concatenate(A), np.concatenate(B); n, l = connected_components(coo_matrix((np.ones(len(A)), (A, B)), (M.nf * 3,) * 2), directed=False); co = np.zeros((n, 3)); co[l] = M.co[M.tri.ravel()]; return co, l.reshape(-1, 3)


def loop_of(tri, n):
    h = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]); k = h[:, 0] * n + h[:, 1]; b = h[~np.isin(k, h[:, 1] * n + h[:, 0])]; nx = dict(b.tolist()); s = b[0, 0]; out = [s]; u = nx[s]
    while u != s: out.append(u); u = nx[u]
    assert len(out) == len(b) == len(nx), 'the border is not one loop'; return np.array(out)


def tutte(co, tri, rim):
    n = len(co); L = np.linalg.norm(co[np.roll(rim, -1)] - co[rim], axis=1); t = np.r_[0, np.cumsum(L)[:-1]] / L.sum() * 2 * np.pi; uv = np.zeros((n, 2)); uv[rim] = np.c_[np.cos(t), np.sin(t)]; e = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]); A = pairs(n, e[:, 0], e[:, 1], np.ones(len(e))); A.data[:] = 1; D = diags(np.asarray(A.sum(1)).ravel()) - A; i = np.setdiff1d(np.arange(n), rim)
    if len(i): uv[i] = splu(D[i][:, i].tocsc()).solve(-(D[i][:, rim] @ uv[rim]))
    return uv


def stats(co, tri, uv):
    x, y = co[tri[:, 1]] - co[tri[:, 0]], co[tri[:, 2]] - co[tri[:, 0]]; L = np.linalg.norm(x, axis=1); cx = (x * y).sum(1) / L; ar = np.linalg.norm(np.cross(x, y), axis=1); cy = np.maximum(ar / L, 1e-12); p, q = uv[tri[:, 1]] - uv[tri[:, 0]], uv[tri[:, 2]] - uv[tri[:, 0]]; J = np.stack([p / L[:, None], (q - p * (cx / L)[:, None]) / cy[:, None]], 2); s = np.linalg.svd(J, compute_uv=False); r = s[:, 0] / np.maximum(s[:, 1], 1e-12); o = np.argsort(r); return r[o][np.searchsorted(np.cumsum(ar[o]) / ar.sum(), .9)], int((np.linalg.det(J) <= 0).sum()), np.log(r) + .5 * np.abs(np.log(np.maximum(s[:, 0] * s[:, 1], 1e-12)))


def flatten(M, cut, most=25):
    import igl, igl.triangle as T
    c, t = open_mesh(M, cut); s = np.sqrt(M.area.sum() / np.pi); V = np.asfortranarray((c - c.mean(0)) / s); d = T.SCAFData(); last = np.inf; T.scaf_precompute(V, np.asfortranarray(t.astype(np.int32)), np.asfortranarray(tutte(c, t, loop_of(t, len(c)))), igl.MappingEnergyType.SYMMETRIC_DIRICHLET, np.zeros(0, np.int32), np.zeros((0, 2), order='F'), 0., d)
    for i in range(most):
        q = np.array(T.scaf_solve(10, d))[:len(V), :2]; e = stats(V, t, q)[0]
        if i > 2 and last - e < .003 * e: break
        last = e
    return c, t, q * s, *stats(V, t, q)
