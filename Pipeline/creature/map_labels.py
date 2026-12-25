"""python map_labels.py HIGH.npz BUILD.npz(co,tri) BUILD_LABELS.npy LEGEND.json "dx,dy,dz" OUT: the construction labels, made on the build mesh, on the
faces of the registered high; one connected region id per face; the report of the stage. HIGH.npz: V, T of the registered mesh in metres."""
import json, sys, numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
high, build, lab, leg, off, out = sys.argv[1:]
d = np.load(high); V, F = d['V'].astype(float), d['T'].astype(np.int64); b = np.load(build); C = b['co'].astype(float) + np.array([float(x) for x in off.split(',')]); L0 = np.load(lab)
fc = V[F].mean(1); bc = C[b['tri']].mean(1); n = len(F)
if len(fc) == len(bc) and np.abs(fc - bc).max() < 2e-5: L = L0; how = 'same face order'; far = float(np.abs(fc - bc).max())
else:
    from scipy.spatial import cKDTree
    q, i = cKDTree(bc).query(fc, workers=-1); L = L0[i]; how = 'nearest face centre'; far = float(q.max())
print(how, 'largest distance mm', round(far * 1000, 4)); assert far < 2e-4, far
e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1); f = np.tile(np.arange(n), 3); k = e[:, 0] * len(V) + e[:, 1]; o = np.argsort(k, kind='stable'); k, f = k[o], f[o]; s = k[1:] == k[:-1]
a, c = f[:-1][s], f[1:][s]; same = L[a] == L[c]; cnt, r = connected_components(coo_matrix((np.ones(same.sum()), (a[same], c[same])), (n, n)), False)
names = [l['material'] for l in json.load(open(leg, encoding='utf-8'))['layers']]; assert L.min() >= 0 and L.max() < len(names)
np.save(f'{out}/labels.npy', L.astype(np.int32)); np.save(f'{out}/regions.npy', r.astype(np.int32))
rep = {'schema': 'part-id-labels-v1', 'method': 'construction labels: creases, relief and the pieces of the high own the borders, no colour vote (AGENTS.override.md section 3, paint from an ID)', 'faces': n, 'materials': names,
       'counts': {m: int((L == i).sum()) for i, m in enumerate(names)}, 'regions': {'count': int(cnt), 'per_material': {m: int(len(np.unique(r[L == i]))) for i, m in enumerate(names)}, 'under_50_faces': int((np.bincount(r) < 50).sum())},
       'unlabelled': 0, 'carried_by': how, 'largest_distance_mm': round(far * 1000, 4), 'id_views': 'rendered from the construction labels with the cameras of views/cameras.json, not painted over the clay views'}
json.dump(rep, open(f'{out}/labels-report.json', 'w'), indent=1); print(json.dumps(rep['regions']), rep['counts'])
