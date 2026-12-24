"""Islands and low of a prop:   PYTHONPATH=Tools/uv-relax-lib python prop_charts.py Name ... [-j N]
mid.npz -> parts.npz (co, tri, part) -> low.npz (co, tri, part, names, mat) for Pipeline/creature/uz_uv.py + UV.json.
1 Faces of the closed middle mesh join along their flattest borders while the piece they make can still be unrolled (its normals lie near one circle: plate, bar, cone) and no deep crease lies between.
2 Pieces that unroll together without stretching (a hoop cut into arcs, the two sides of a slab) are joined: every union is really flattened and measured, on a light copy.
3 Borders are evened out, then the mesh collapses to TRIS with its borders kept as curves (Pipeline/creature/simplify.py), so the seams of the low are clean lines."""
import ctypes, heapq, math, sys, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from prop_home import HOME, ROOT
sys.path.insert(0, str(ROOT / 'Pipeline/creature'))
from prop_parts import faces_of, hollow
ROUND, LIMIT, DEEP = 15., 1.32, 38.                                             # degrees off one circle of normals; stretch p90 of a joined piece; hollow degrees that keep two pieces apart


def tris_of(name):
    from prop_low import TRIS, USUAL
    return TRIS.get(name, USUAL)


def spread(N, M, A):
    """Degrees between the normals of a piece and the nearest circle of directions (0 = plate, bar, cone)."""
    x, y, z = N[0] / A, N[1] / A, N[2] / A; a, b, c, d, e, f = M[0] / A - x * x, M[1] / A - y * y, M[2] / A - z * z, M[3] / A - x * y, M[4] / A - x * z, M[5] / A - y * z; q = (a + b + c) / 3; p2 = (a - q) ** 2 + (b - q) ** 2 + (c - q) ** 2 + 2 * (d * d + e * e + f * f)
    if p2 < 1e-14: return 0.
    p = math.sqrt(p2 / 6); g, h, i = (a - q) / p, (b - q) / p, (c - q) / p; j, k, l = d / p, e / p, f / p; r = max(-1., min(1., (g * (h * i - l * l) - j * (j * i - l * k) + k * (j * l - h * k)) / 2)); return math.degrees(math.asin(math.sqrt(max(0., min(1., q + 2 * p * math.cos(math.acos(r) / 3 + 2 * math.pi / 3))))))


def cluster(v, f, least, stop=1.3):
    a, b, L, n, area, c = faces_of(v, f); reach = math.sqrt(area.sum()) * .006; h = np.maximum(hollow(a, b, n, c, area, reach, 6), 0); m = n.copy()
    for _ in range(8):                                                          # the large form decides, not the chips on it
        w = np.exp(-(1 - (m[a] * m[b]).sum(1)) / .25); s = m * area[:, None]; [np.add.at(s, p, m[q] * (area[q] * w)[:, None]) for p, q in ((a, b), (b, a))]; m = s / np.maximum(np.linalg.norm(s, axis=1, keepdims=True), 1e-12)
    F = len(f); A = area.tolist(); N = (m * area[:, None]).tolist(); M = (np.stack([m[:, 0] ** 2, m[:, 1] ** 2, m[:, 2] ** 2, m[:, 0] * m[:, 1], m[:, 0] * m[:, 2], m[:, 1] * m[:, 2]], 1) * area[:, None]).tolist(); P = [0.] * F; nb = [dict() for _ in range(F)]
    for i, j, l, x in zip(a.tolist(), b.tolist(), L.tolist(), h.tolist()): nb[i][j] = nb[j][i] = (l, l * x); P[i] += l; P[j] += l
    def cost(i, j):
        l, x = nb[i][j]; s = A[i] + A[j]; t = spread([p + q for p, q in zip(N[i], N[j])], [p + q for p, q in zip(M[i], M[j])], s); return (t / ROUND + .55 * (1 - min(1., l / min(P[i], P[j]))) + x / l / DEEP) * (min(1., math.sqrt(min(A[i], A[j]) / least)) + .03)
    up = list(range(F)); live = [True] * F; Q = [(cost(i, j), i, j, 0, 0) for i in range(F) for j in nb[i] if i < j]; heapq.heapify(Q); ver = [0] * F
    while Q:
        x, i, j, p, q = heapq.heappop(Q)
        if not (live[i] and live[j]) or ver[i] != p or ver[j] != q: continue
        if x > stop: break
        if len(nb[i]) < len(nb[j]): i, j = j, i
        l = nb[i].pop(j)[0]; nb[j].pop(i); live[j] = False; up[j] = i; A[i] += A[j]; P[i] += P[j] - 2 * l; N[i] = [p + q for p, q in zip(N[i], N[j])]; M[i] = [p + q for p, q in zip(M[i], M[j])]; ver[i] += 1
        for k, w in nb[j].items(): nb[k].pop(j); u = nb[i].get(k, (0., 0.)); nb[i][k] = nb[k][i] = (u[0] + w[0], u[1] + w[1])
        nb[j] = {}
        for k in nb[i]: heapq.heappush(Q, (cost(i, k), i, k, ver[i], ver[k]))
    root = np.arange(F)
    for i in range(F):
        r = i
        while up[r] != r: r = up[r]
        root[i] = r
    p = np.unique(root, return_inverse=True)[1]; return p, (a, b, L, h, area)


def tidy(p, E, F, least, rounds=60):
    """Short borders, on creases where there are some; no crumbs, every piece in one."""
    a, b, L, h, area = E; w = L * np.exp(-h / 25)
    for _ in range(rounds):
        k = int(p.max()) + 1; on = p[a] != p[b]; t = np.unique(np.r_[a[on], b[on]]); loc = np.full(F, -1); loc[t] = np.arange(len(t)); S = coo_matrix((np.r_[w, w], (np.r_[a, b], np.r_[p[b], p[a]])), (F, k)).tocsr()[t]; best = np.asarray(S.argmax(1)).ravel(); own = np.asarray(S[np.arange(len(t)), p[t]]).ravel(); top = np.asarray(S.max(1).todense()).ravel(); go = top > own * 1.02
        if not go.any(): break
        go &= np.random.default_rng(_).random(len(t)) < .6; p = p.copy(); p[t[go]] = best[go]
    for _ in range(4):
        s = p[a] == p[b]; n, l = connected_components(coo_matrix((np.ones(s.sum()), (a[s], b[s])), (F, F)), directed=False); size = np.bincount(l, area, n); d = l[a] != l[b]; W = coo_matrix((np.r_[w[d], w[d]], (np.r_[l[a[d]], l[b[d]]], np.r_[l[b[d]], l[a[d]]])), (n, n)).tocsr(); up = np.arange(n); small = np.flatnonzero(size < least)
        for i in small[np.argsort(size[small])]:
            r = slice(W.indptr[i], W.indptr[i + 1])
            if r.stop > r.start: up[i] = W.indices[r][np.argmax(W.data[r])]
        for _ in range(12): up = up[up]                                       # a ring of crumbs keeps one of them
        p = np.unique(up[l], return_inverse=True)[1]
        if not len(small): break
    return p


def light(v, f, p, want):
    from simplify import run
    co, tri, q, _ = run(v, f, p.astype(np.int64), np.ones(len(v)), want, float(np.ptp(v, 0).max()) * .2, 3.); u, i = np.unique(tri, return_inverse=True); return co[u], i.reshape(-1, 3), q


def unrolls(co, tri):
    """Stretch p90 of a piece opened by its cheapest cut."""
    from prop_unwrap import Mesh, flatten, seams
    u, i = np.unique(tri, return_inverse=True); M = Mesh(co[u], i.reshape(-1, 3))
    try: r = flatten(M, seams(M, np.zeros(M.nf))[0], 5); return float(r[3]), r[4]
    except Exception: return 99., 1                                            # touches itself in one point: not a piece


def join(co, tri, p, area_least):
    a, b, L, n, area, c = faces_of(co, tri); h = np.maximum(hollow(a, b, n, c, area, math.sqrt(area.sum()) * .006, 3), 0); k = int(p.max()) + 1; p = p.copy(); tried = {}; count = 0; total = area.sum()
    while True:
        d = p[a] != p[b]; i, j = np.minimum(p[a[d]], p[b[d]]), np.maximum(p[a[d]], p[b[d]]); key = i.astype(np.int64) * k + j; u, r = np.unique(key, return_inverse=True); l = np.bincount(r, L[d]); x = np.bincount(r, L[d] * h[d]) / l; per = np.bincount(p[a[d]], L[d], k) + np.bincount(p[b[d]], L[d], k); size = np.bincount(p, area, k); best = None
        s = l / np.minimum(per[u // k], per[u % k]); small = np.minimum(size[u // k], size[u % k]) < area_least; rank = s - x / 60 + .25 * small; both = size[u // k] + size[u % k]; ok = (x < DEEP) & (s > np.where(small, .12, .22)) & ((both < .14 * total) | small | ((s > .42) & (both < .30 * total)))       # a large island only from pieces that share a long side
        for q in np.argsort(-rank):
            if not ok[q]: continue
            m, o = int(u[q] // k), int(u[q] % k); t = (m, o, round(size[m], 7), round(size[o], 7))
            if t in tried: continue
            tried[t] = unrolls(co, tri[(p == m) | (p == o)]); count += 1
            if tried[t][0] < LIMIT and not tried[t][1]: best = (m, o); break
        if best is None: return np.unique(p, return_inverse=True)[1], count
        p[p == best[1]] = best[0]


def one(name):
    t0 = time.time(); D = HOME / f'Props/{name}/Project'; z = np.load(D / 'mid.npz'); v, f = z['co'], z['tri'].astype(np.int64); want = tris_of(name); from prop_low import CUT; opt = CUT.get(name, {})
    tot = np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1).sum() / 2; least = tot * opt.get('least', .0035); p, E = cluster(v, f, least, opt.get('stop', 1.3)); n0 = p.max() + 1; p = tidy(p, E, len(f), least * .35); n1 = p.max() + 1; t1 = time.time()
    co, tri, q = light(v, f, p, min(want, 9000)); r, tests = join(co, tri, q, least * 1.5); names = np.array([r[q == i][0] if (q == i).any() else 0 for i in range(n1)]); p = names[p]; p = np.unique(p, return_inverse=True)[1]; p = tidy(p, E, len(f), least * .35); t2 = time.time()
    np.savez(D / 'parts.npz', co=v, tri=f, part=p); co, tri, q = light(v, f, p, want); k = int(q.max()) + 1; np.savez(D / 'low.npz', co=co, tri=tri, part=q, names=np.array([f'p{i:02d}' for i in range(k)]), mat=np.zeros(k, int))
    return f'CHARTS {name}: {n0} clusters, {n1} tidy, {k} islands after {tests} trials; low {len(tri)}; {t1 - t0:.0f} + {t2 - t1:.0f} + {time.time() - t2:.0f} s'


if __name__ == '__main__':
    ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x4000); a = sys.argv[1:]; j = int(a.pop(a.index('-j') + 1)) if '-j' in a else 4; a = [x for x in a if x != '-j']
    with ProcessPoolExecutor(j) as ex:
        for r in ex.map(one, a): print(r, flush=True)
