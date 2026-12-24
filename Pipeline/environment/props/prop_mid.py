"""High of a prop -> clean closed mesh the UV is cut on:   PYTHONPATH=Tools/uv-relax-lib Tools/mesh-venv python prop_mid.py Name ... [-j N]
Props/Name/Project/high.npz -> mid.npz (co, tri). A high with few holes is only collapsed (quadrics, topology kept). One full of pinholes (webs, torn cloth, open ironwork) is
rebuilt on a grid first: holes and slits narrower than CLOSE cells are shut, bubbles go, and the surface is laid back on the high; the normal map shows what was shut."""
import ctypes, sys, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from scipy import ndimage as ndi
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from prop_home import HOME, ROOT, table
MID = 60000
# Radius, in cells, of the holes that are shut in a rebuilt piece; 2 where the table CLOSE of the biome says nothing. Open ironwork and thin bars 1.2-1.5, or the gaps between the bars fill up; torn cloth 3;
# webs, eggs and bones in a heap 3-4.
CLOSE = table('CLOSE', {})


def genus(v, f):
    e = np.sort(np.r_[f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]], 1); u = np.unique(e[:, 0].astype(np.int64) * len(v) + e[:, 1]); n = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (len(v),) * 2), directed=False)[0]; return int(n - (len(v) - len(u) + len(f)) / 2)


def solid(v, f, h, lo, n):
    """Inside of a closed mesh on a grid: every column of cells crosses the surface an even number of times."""
    p = (v[f] - lo) / h + 1.23e-4; a, b = np.ceil(p[..., :2].min(1)).astype(int), np.floor(p[..., :2].max(1)).astype(int); w = np.maximum(b - a + 1, 0); k = w.prod(1); i = np.repeat(np.arange(len(f)), k); q = np.arange(len(i)) - np.repeat(np.cumsum(k) - k, k); x, y = a[i, 0] + q // w[i, 1], a[i, 1] + q % w[i, 1]
    A, B, C = p[i, 0], p[i, 1], p[i, 2]; d = (B[:, 0] - A[:, 0]) * (C[:, 1] - A[:, 1]) - (C[:, 0] - A[:, 0]) * (B[:, 1] - A[:, 1]); s = ((B[:, 0] - x) * (C[:, 1] - y) - (C[:, 0] - x) * (B[:, 1] - y)) / d; t = ((C[:, 0] - x) * (A[:, 1] - y) - (A[:, 0] - x) * (C[:, 1] - y)) / d; ok = (s >= 0) & (t >= 0) & (s + t <= 1); z = (s * A[:, 2] + t * B[:, 2] + (1 - s - t) * C[:, 2])[ok]
    c = np.zeros(n, np.int8); z = np.clip(np.ceil(z).astype(int), 0, n[2] - 1); np.add.at(c, (x[ok], y[ok], z), 1); return np.cumsum(c, 2, dtype=np.int16) % 2 == 1


def rebuild(v, f, close, inside=solid):
    from skimage.measure import marching_cubes
    big = np.ptp(v, 0).max(); h = max(.003, big / 520); pad = int(np.ceil(close)) + 3; lo = v.min(0) - pad * h; n = tuple(np.ceil(np.ptp(v, 0) / h).astype(int) + 2 * pad); s = inside(v.astype(float), f, h, lo, n)
    g = ndi.distance_transform_edt(~s) <= close; s |= ndi.distance_transform_edt(g) > close; s = ndi.binary_fill_holes(s); q = ndi.gaussian_filter(s.astype(np.float32), .8); w, g, _, _ = marching_cubes(q, .5, allow_degenerate=False); g = g[:, ::-1]; w = w * h + lo
    vol = np.einsum('ij,ij->i', w[g[:, 0]], np.cross(w[g[:, 1]], w[g[:, 2]])); c, l = connected_components(coo_matrix((np.ones(len(g) * 2), (np.r_[g[:, 0], g[:, 1]], np.r_[g[:, 1], g[:, 2]])), (len(w),) * 2), directed=False); V = np.bincount(l[g[:, 0]], vol, c) / 6; g = g[:, ::-1] if V.sum() < 0 else g; V = V * np.sign(V.sum()); keep = V > max(V.max() * 2e-4, (4 * h) ** 3); g = g[keep[l[g[:, 0]]]]; u, i = np.unique(g, return_inverse=True); return w[u], i.reshape(-1, 3), h


def collapse(v, f, want):
    sys.path.insert(0, str(ROOT / 'Pipeline/creature')); from simplify import run; co, tri, _, _ = run(v.astype(float), f.astype(np.int64), np.zeros(len(f), np.int64), np.ones(len(v)), want, float(np.ptp(v, 0).max()) * .25, 3.); u, i = np.unique(tri, return_inverse=True); return co[u], i.reshape(-1, 3)


def one(name, inside=solid):
    t = time.time(); D = HOME / f'Props/{name}/Project'; z = np.load(D / 'high.npz'); v, f = z['v'].astype(float), z['f'].astype(np.int64); g0 = genus(v, f); h = 0
    if g0 > 6:
        w, g, h = rebuild(v, f, CLOSE.get(name, 2), inside); w, g = collapse(w, g, MID * 3); d, i = cKDTree(v).query(w, workers=2); once = np.zeros(len(w), bool); o = np.argsort(d); once[o[np.unique(i[o], return_index=True)[1]]] = True; near = (d < 2.5 * h) & once; w[near] = v[i[near]]; w, g = collapse(w, g, MID)     # one point of the high serves one vertex
    else: w, g = collapse(v, f, MID)
    np.savez(D / 'mid.npz', co=w, tri=g); d = cKDTree(w).query(v[::97])[0]; return f'MID {name} high {len(f)} genus {g0} -> {len(g)} genus {genus(w, g)} cell {h * 1000:.1f} mm {time.time() - t:.0f} s'


if __name__ == '__main__':
    ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x4000); a = sys.argv[1:]; j = int(a.pop(a.index('-j') + 1)) if '-j' in a else 4; a = [x for x in a if x != '-j']
    with ProcessPoolExecutor(j) as ex:
        for r in ex.map(one, a): print(r, flush=True)
