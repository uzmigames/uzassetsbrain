"""Quadric edge collapse that keeps the part borders: PYTHONPATH=Tools/uv-relax-lib python Pipeline/creature/simplify.py IN.npz OUT.npz TRIS [MAX_EDGE_M]

Garland and Heckbert quadrics on the high itself. A border between two parts is a curve of the mesh: its vertices only
slide along it, points where three parts meet never move, so every part keeps its topology and gets clean seam lines.
The free edges of an open sheet are borders like the others.
IN: co, tri, part, names, optional weight (per vertex, multiplies the cost: protection for thin sections; 1e6 and over
locks it). MAX_EDGE_M: longest edge of the result, 0.060 for bodies of 1 to 3.6 m, 0.180 for one of 4.2 m (dome quadruped).
"""
import heapq, sys, time
import numpy as np
from numba import njit


@njit(cache=True)
def plane(n, d, w):
    a, b, c = n
    return w * np.array([a * a, a * b, a * c, a * d, b * b, b * c, b * d, c * c, c * d, d * d])


@njit(cache=True)
def err(q, x):
    return (q[0] * x[0] * x[0] + 2 * q[1] * x[0] * x[1] + 2 * q[2] * x[0] * x[2] + 2 * q[3] * x[0] + q[4] * x[1] * x[1]
            + 2 * q[5] * x[1] * x[2] + 2 * q[6] * x[1] + q[7] * x[2] * x[2] + 2 * q[8] * x[2] + q[9])


@njit(cache=True)
def best(q, a, b):
    """Optimal point of the quadric, kept near the edge; end points and middle as the fallback."""
    m = (a + b) / 2; L = np.sqrt(((a - b) ** 2).sum()); t = q[0] + q[4] + q[7]; r = t * 1e-4 + 1e-18        # pull to the middle
    A = np.array([[q[0] + r, q[1], q[2]], [q[1], q[4] + r, q[5]], [q[2], q[5], q[7] + r]]); y = np.array([r * m[0] - q[3], r * m[1] - q[6], r * m[2] - q[8]])
    det = (A[0, 0] * (A[1, 1] * A[2, 2] - A[1, 2] * A[2, 1]) - A[0, 1] * (A[1, 0] * A[2, 2] - A[1, 2] * A[2, 0]) + A[0, 2] * (A[1, 0] * A[2, 1] - A[1, 1] * A[2, 0]))
    x = m; e = err(q, m)
    if abs(det) > 1e-40:
        s = np.linalg.solve(A, y)
        if np.sqrt(((s - m) ** 2).sum()) < 1.0 * L:
            f = err(q, s)
            if f < e: x, e = s, f
    for p in (a, b):
        f = err(q, p)
        if f < e: x, e = p.copy(), f
    return x, max(e, 0.0)


@njit(cache=True)
def run(co, tri, part, vw, target, max_edge, border_w):
    nv, nf = len(co), len(tri); co = co.copy(); tri = tri.copy()
    Q = np.zeros((nv, 10)); head = np.full(nv, -1, np.int64); tail = np.full(nv, -1, np.int64); nxt = np.full(nf * 3, -1, np.int64)
    alive = np.ones(nf, np.bool_); gone = np.zeros(nv, np.bool_); ver = np.zeros(nv, np.int64); nb = np.zeros(nv, np.int64)
    for f in range(nf):
        for k in range(3):
            v = tri[f, k]; c = f * 3 + k
            if head[v] < 0: head[v] = c
            else: nxt[tail[v]] = c
            tail[v] = c
    N = np.zeros((nf, 3))
    for f in range(nf):
        a, b, c = co[tri[f, 0]], co[tri[f, 1]], co[tri[f, 2]]; n = np.cross(b - a, c - a); L = np.sqrt((n ** 2).sum())
        if L < 1e-20: continue
        n = n / L; N[f] = n; q = plane(n, -(n * a).sum(), L / 6)
        for k in range(3): Q[tri[f, k]] += q

    # border edges: faces of different parts share them
    pend = [(0, 0, 0)]; pend.clear()
    for f in range(nf):
        for k in range(3):
            u, v = tri[f, k], tri[f, (k + 1) % 3]
            if True:
                g = other(u, v, f, tri, head, nxt, alive)
                if g < 0:                                          # free edge of an open sheet: a border like the others
                    nb[u] += 1; nb[v] += 1; d = co[v] - co[u]; L2 = (d ** 2).sum(); m = np.cross(d, N[f]); ml = np.sqrt((m ** 2).sum())
                    if ml > 1e-20: m = m / ml; q = plane(m, -(m * co[u]).sum(), border_w * L2); Q[u] += q; Q[v] += q
                elif u < v and part[g] != part[f]:
                    nb[u] += 1; nb[v] += 1; d = co[v] - co[u]; L2 = (d ** 2).sum()
                    for h in (f, g):
                        m = np.cross(d, N[h]); ml = np.sqrt((m ** 2).sum())
                        if ml < 1e-20: continue
                        m = m / ml; q = plane(m, -(m * co[u]).sum(), border_w * L2); Q[u] += q; Q[v] += q
    heap = [(0.0, 0, 0, 0, 0)]; heap.clear(); X = np.zeros(3)
    for f in range(nf):
        for k in range(3):
            u, v = tri[f, k], tri[f, (k + 1) % 3]
            if u < v or other(u, v, f, tri, head, nxt, alive) < 0:
                c = cost(u, v, co, Q, nb, vw, tri, head, nxt, alive, part, X)
                if c >= 0: heap.append((c, u, v, 0, 0))
    heapq.heapify(heap); left = nf; mark = np.zeros(nv, np.int64); stamp = 0
    while left > target and len(heap):
        c, u, v, a, b = heapq.heappop(heap)
        if gone[u] or gone[v] or ver[u] != a or ver[v] != b: continue
        c2 = cost(u, v, co, Q, nb, vw, tri, head, nxt, alive, part, X)
        if c2 < 0: continue
        x = X.copy(); stamp += 1; k = head[u]                      # link condition: exactly the two opposite vertices are shared
        while k >= 0:
            f = k // 3
            if alive[f]:
                for j in range(3): mark[tri[f, j]] = stamp
            k = nxt[k]
        mark[u] = 0; mark[v] = 0; shared = 0; ef = 0; k = head[v]; ok = True; stamp += 1
        while k >= 0:
            f = k // 3
            if alive[f]:
                if tri[f, 0] == u or tri[f, 1] == u or tri[f, 2] == u: ef += 1
                for j in range(3):
                    w = tri[f, j]
                    if mark[w] == stamp - 1: shared += 1; mark[w] = stamp
            k = nxt[k]
        if shared != ef: continue
        for w0 in (u, v):                                          # no flipped or needle face, no edge over the limit
            k = head[w0]
            while k >= 0 and ok:
                f = k // 3
                if alive[f]:
                    t = tri[f]
                    if not ((t[0] == u or t[1] == u or t[2] == u) and (t[0] == v or t[1] == v or t[2] == v)):
                        p = np.empty((3, 3))
                        for j in range(3): p[j] = x if (t[j] == u or t[j] == v) else co[t[j]]
                        n = np.cross(p[1] - p[0], p[2] - p[0]); L = np.sqrt((n ** 2).sum()); lm = 0.0; am = 0.0
                        for j in range(3): lm = max(lm, ((p[j] - p[(j + 1) % 3]) ** 2).sum())
                        o = np.cross(co[t[1]] - co[t[0]], co[t[2]] - co[t[0]]); ol = np.sqrt((o ** 2).sum())
                        om = 0.0
                        for j in range(3): om = max(om, ((co[t[j]] - co[t[(j + 1) % 3]]) ** 2).sum())
                        # a sliver under 0.05 mm2 has no meaningful side and may get worse on the way out
                        if L < 1e-14 or (ol > 1e-7 and (n * o).sum() < 0.35 * L * ol) or (L < 0.07 * lm and not (ol < 0.07 * om and L / lm >= ol / om)) or lm > max_edge ** 2: ok = False
                k = nxt[k]
        if not ok: continue
        border = nb[u] > 0 and nb[v] > 0; keep, die = (u, v) if nb[u] >= nb[v] else (v, u)
        co[keep] = x; Q[keep] = Q[u] + Q[v]; vw[keep] = max(vw[u], vw[v]); gone[die] = True; ver[keep] += 1; k = head[die]
        while k >= 0:
            f = k // 3
            if alive[f]:
                t = tri[f]
                if t[0] == keep or t[1] == keep or t[2] == keep: alive[f] = False; left -= 1
                else: tri[f, k % 3] = keep
            k = nxt[k]
        nxt[tail[keep]] = head[die]; tail[keep] = tail[die]
        k = head[keep]; stamp += 1; mark[keep] = stamp
        while k >= 0:
            f = k // 3
            if alive[f]:
                for j in range(3):
                    w = tri[f, j]
                    if mark[w] != stamp:
                        mark[w] = stamp; c = cost(keep, w, co, Q, nb, vw, tri, head, nxt, alive, part, X)
                        if c >= 0: heapq.heappush(heap, (c, keep, w, ver[keep], ver[w]))
            k = nxt[k]
    return co, tri[alive], part[alive], left


@njit(cache=True)
def other(u, v, f, tri, head, nxt, alive):
    k = head[u]
    while k >= 0:
        g = k // 3
        if g != f and alive[g] and (tri[g, 0] == v or tri[g, 1] == v or tri[g, 2] == v): return g
        k = nxt[k]
    return -1


@njit(cache=True)
def cost(u, v, co, Q, nb, vw, tri, head, nxt, alive, part, X):
    """Cost of collapsing u-v and the point (in X); -1 when the part borders forbid it."""
    if vw[u] >= 1e6 or vw[v] >= 1e6: return -1.0          # locked vertex
    if nb[u] > 0 and nb[v] > 0:
        if nb[u] != 2 and nb[v] != 2: return -1.0
        pa = -1; edge = False; cnt = 0; k = head[u]
        while k >= 0:
            f = k // 3
            if alive[f] and (tri[f, 0] == v or tri[f, 1] == v or tri[f, 2] == v):
                cnt += 1
                if pa < 0: pa = part[f]
                elif part[f] != pa: edge = True
            k = nxt[k]
        if not edge and cnt != 1: return -1.0
    q = Q[u] + Q[v]
    if nb[u] == 0 and nb[v] == 0 or (nb[u] == 2 and nb[v] == 2): x, e = best(q, co[u], co[v])
    else:
        x = co[u].copy() if nb[u] > nb[v] or (nb[u] > 0 and nb[u] != 2) else co[v].copy()
        if nb[v] > 0 and nb[v] != 2: x = co[v].copy()
        e = max(err(q, x), 0.0)
    X[:] = x; L2 = ((co[u] - co[v]) ** 2).sum()
    return (e + 1e-7 * L2 * L2 + 1e-16 * L2) * max(vw[u], vw[v])


if __name__ == '__main__':
    from pathlib import Path
    sys.path.append(str(Path(__file__).resolve().parents[1] / 'panel')); import now; now.sign(sys.argv[2], 'low_uv', 'the low is made from the high')
    t0 = time.time(); z = np.load(sys.argv[1]); vw = z['weight'] if 'weight' in z.files else np.ones(len(z['co']))
    co, tri, part, left = run(z['co'].astype(float), z['tri'].astype(np.int64), z['part'].astype(np.int64), vw.astype(float).copy(), int(sys.argv[3]), float(sys.argv[4]) if len(sys.argv) > 4 else 0.060, 3.0)
    used, inv = np.unique(tri, return_inverse=True); np.savez(sys.argv[2], co=co[used], tri=inv.reshape(-1, 3), part=part, names=z['names'])
    from meshlib import Mesh, topology
    M = Mesh(co[used], inv.reshape(-1, 3)); print('LOW', M.nf, 'tris', M.nv, 'verts', round(time.time() - t0, 1), 's', topology(M.tri, M.nv))
    for q, n in enumerate(z['names']): f = part == q; print(f'  {n:14s}', topology(M.tri[f], M.nv), 'cm2', round(float(M.area[f].sum() * 1e4), 1))
