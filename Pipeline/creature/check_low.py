"""Sections per height, high against low (recipe rule: over -2..+2 mm the low has at least the smallest and at least the largest count of the high) and distance: python check_low.py HIGH.npz LOW.npz; exit 1 when a height fails"""
import re, sys, pathlib, numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
src = next(q for q in pathlib.Path(__file__).resolve().parents if (q / 'Pipeline').is_dir()) / 'Pipeline/qa/construction_counts_blender.py'; FR = eval(re.search(r'COUNT_FRACTIONS\s*=\s*(\([^)]*\)|\[[^\]]*\])', src.read_text(encoding='utf-8')).group(1))
def sections(co, tri, z):
    s = co[:, 2] > z; k = s[tri].sum(1); f = tri[(k == 1) | (k == 2)]; nv = len(co); ids, pts = [], []
    if not len(f): return []
    for a, b in ((0, 1), (1, 2), (2, 0)):
        x, y = f[:, a], f[:, b]; cr = s[x] != s[y]; lo, hi = np.minimum(x, y), np.maximum(x, y); t = np.where(cr, (z - co[x, 2]) / np.where(co[y, 2] == co[x, 2], 1, co[y, 2] - co[x, 2]), 0)[:, None]; ids.append(np.where(cr, lo * nv + hi, -1)); pts.append(co[x] + t * (co[y] - co[x]))
    ids, pts = np.stack(ids, 1), np.stack(pts, 1); o = np.argsort(ids < 0, axis=1, kind='stable')[:, :2]; r = np.arange(len(f)); a, b = ids[r, o[:, 0]], ids[r, o[:, 1]]; L = np.linalg.norm(pts[r, o[:, 0]] - pts[r, o[:, 1]], axis=1)
    u, q = np.unique(np.r_[a, b], return_inverse=True); q = q.reshape(2, -1); n, lab = connected_components(coo_matrix((np.ones(len(a)), (q[0], q[1])), (len(u),) * 2), directed=False); l0 = lab[q[0]]; per = np.bincount(l0, L, n) * 1000
    cen = np.stack([np.bincount(l0, pts[r, o[:, 0], i], n) / np.bincount(l0, minlength=n) for i in range(3)], 1); return [(p, c) for p, c in zip(per, cen) if p > 3]
h, l = np.load(sys.argv[1]), np.load(sys.argv[2]); H, W = (h['V'].astype(float), h['T'].astype(np.int64)), (l['co'], l['tri'].astype(np.int64)); bad = 0; lost = []
for fr in FR:
    res = [[sections(co, tri, co[:, 2].min() + fr * np.ptp(co[:, 2]) + d / 1000) for d in (0, -2, -1, 1, 2)] for co, tri in (H, W)]; nh, nl = [[len(x) for x in r] for r in res]; gate = nl[0] >= nh[0] and min(nl) >= min(nh) and max(nl) >= max(nh); bad += not gate; print(f'{fr:.2f} high {nh} low {nl}', 'ok' if gate else 'FAIL')
    if not gate:
        for A, B in zip(*res):
            cb = np.array([c for _, c in B]); used = set()
            for p, c in sorted(A, key=lambda t: t[0]):
                d = np.linalg.norm(cb - c, axis=1); d[list(used)] = 9; j = int(d.argmin())
                if d[j] > .006 or not .4 < p / B[j][0] < 2.5: lost.append((*c, p))
                else: used.add(j)
lost = np.array(lost).reshape(-1, 4); print('lost sections', len(lost)); print(lost[lost[:, 3] < 400].round(3)); np.save(sys.argv[2].replace('.npz', '-lost.npy'), lost[lost[:, 3] < 400])
rng = np.random.default_rng(0); i = rng.choice(len(H[0]), 60000, replace=False); f = rng.dirichlet([1, 1, 1], len(W[1])); q = (W[0][W[1]] * f[:, :, None]).sum(1); d = cKDTree(H[0]).query(np.r_[W[0], q], workers=-1)[0] * 1000; print('low to high (nearest high vertex) mm p50 %.2f p95 %.2f max %.2f' % tuple(np.percentile(d, [50, 95, 100])))
sys.exit(bool(bad))
