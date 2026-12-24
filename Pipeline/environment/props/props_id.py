"""Which substance is where on a prop: the picture in flat colours (NAME-ID.png) carried to the mesh. A library; prop_high.py and props.py call it.
  fit(v, mask)        camera of the photograph for one piece: yaw, pitch, distance (in piece heights), then scale and centre from the outline
  regions(v, f, n)    surface between creases
  label(...)          material index of every vertex: seen vertices read the ID, crease-bounded regions vote, what the photograph does not show copies its mirror image"""
import numpy as np
from scipy import ndimage as ndi, sparse
from scipy.optimize import minimize
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from prop_home import table
# The flat colour each substance has on NAME-ID.png. Two substances of one piece must not share one; add or change some in the table INK of the biome. The ground is grey 128.
INK = {'iron': (255, 0, 0), 'wood': (0, 255, 0), 'timber': (0, 255, 0), 'stone': (0, 0, 255), 'fieldstone': (0, 0, 255), 'rope': (255, 255, 0), 'straw': (255, 255, 0), 'cloth': (255, 0, 255), 'linen': (255, 0, 255),
       'bone': (0, 255, 255), 'moss': (0, 255, 255), 'leaf': (0, 255, 255), 'wax': (255, 128, 0), 'egg': (255, 128, 0), 'gut': (255, 128, 0), 'coal': (128, 0, 255), 'crust': (128, 0, 255), 'organ': (128, 0, 255),
       'bark': (128, 0, 255), 'clay': (128, 64, 0), 'soil': (128, 64, 0), 'hide': (128, 64, 0), 'stew': (128, 64, 0), 'paper': (255, 255, 255), 'plaster': (255, 255, 255), 'bronze': (255, 255, 255), 'horn': (255, 255, 255),
       'resin': (0, 100, 0), 'wattle': (0, 100, 0), 'meat': (255, 0, 255), 'roast': (255, 0, 255)}
INK = table('INK', INK)


def project(v, q):
    yaw, pitch, D = q[:3]; c, s = np.cos(yaw), np.sin(yaw); x, y, z = v[:, 0] * c - v[:, 1] * s, v[:, 0] * s + v[:, 1] * c, v[:, 2]; cp, sp = np.cos(pitch), np.sin(pitch); d = D + y * cp - z * sp; return np.stack([x / d, -(y * sp + z * cp) / d], 1) * D, d


def box(p, m):
    """Scale and offset that lay the outline box of the points on that of the mask."""
    lo, hi = np.percentile(p, .1, 0), np.percentile(p, 99.9, 0); yy, xx = np.nonzero(m); a, b = np.array([xx.min(), yy.min()]), np.array([xx.max(), yy.max()]) + 1; s = ((b - a) / (hi - lo)); k = np.exp(np.log(s).mean()); return k, (a + b) / 2 - k * (lo + hi) / 2, abs(np.log(s[0] / s[1]))


def splat(p, shape, r):
    m = np.zeros(shape, bool); q = np.floor(p).astype(int); ok = (q >= 0).all(1) & (q[:, 0] < shape[1]) & (q[:, 1] < shape[0]); m[q[ok, 1], q[ok, 0]] = True; return ndi.binary_closing(np.pad(m, r + 1), iterations=r)[r + 1:-r - 1, r + 1:-r - 1] if r else m


def fit(v, mask, wide=1.5):
    """v centred and scaled to height 1. Returns q = yaw, pitch, D, k, ox, oy in pixels of the full view, and the overlap reached."""
    r = np.random.default_rng(0); P = v[r.choice(len(v), min(len(v), 60000), False)]; best = []
    yy, xx = np.nonzero(mask); y0, x0 = max(yy.min() - 12, 0), max(xx.min() - 12, 0); m = mask[y0:yy.max() + 12, x0:xx.max() + 12]; f = max(1, int(round(max(m.shape) / 110))); S = m[:m.shape[0] // f * f, :m.shape[1] // f * f].reshape(m.shape[0] // f, f, -1, f).mean((1, 3)) > .5; few = P[:9000]
    def iou(q, pts, M, rr, free=None):
        p, _ = project(pts, q)
        if free is None: k, o, _ = box(p, M)
        else: k, o = free[0], np.array(free[1:])
        a = splat(p * k + o, M.shape, rr); return (a & M).sum() / max((a | M).sum(), 1)
    for yaw in np.radians(np.arange(-wide * 57, wide * 57 + 1, 7.5)):
        for pitch in np.radians([4, 11, 18, 26]):
            for D in (2.2, 4.5): best.append((iou((yaw, pitch, D), few, S, 2), yaw, pitch, D))
    best.sort(reverse=True); out = []
    f2 = max(1, int(round(max(m.shape) / 300))); M = m[:m.shape[0] // f2 * f2, :m.shape[1] // f2 * f2].reshape(m.shape[0] // f2, f2, -1, f2).mean((1, 3)) > .5
    seeds = []
    for b in best:
        if all(abs(b[1] - s[1]) > .2 for s in seeds): seeds.append(b)
        if len(seeds) == 4: break
    for _, *q0 in seeds:
        g = minimize(lambda q: -iou((q[0], q[1], np.exp(q[2])), P, M, 2) + .2 * max(0, -q[1]) + .1 * max(0, q[2] - 2.5) + .1 * max(0, .5 - q[2]), [q0[0], q0[1], np.log(q0[2])], method='Nelder-Mead', options={'initial_simplex': [[q0[0], q0[1], np.log(q0[2])], [q0[0] + .12, q0[1], np.log(q0[2])], [q0[0], q0[1] + .08, np.log(q0[2])], [q0[0], q0[1], np.log(q0[2]) + .3]], 'maxfev': 90}); q = (g.x[0], g.x[1], np.exp(g.x[2])); p, _ = project(P, q); k, o, _ = box(p, M)
        h = minimize(lambda a: -iou((a[0], a[1], np.exp(a[2])), P, M, 2, (k * a[3], o[0] + a[4] * 20, o[1] + a[5] * 20)), [q[0], q[1], np.log(q[2]), 1, 0, 0], method='Nelder-Mead', options={'initial_simplex': np.array([[q[0], q[1], np.log(q[2]), 1, 0, 0]] * 7) + np.vstack([np.zeros(6), np.diag([.05, .04, .12, .02, .15, .15])]), 'maxfev': 160}); a = h.x
        out.append((-h.fun, (a[0], a[1], np.exp(a[2]), k * a[3] * f2, (o[0] + a[4] * 20) * f2 + x0, (o[1] + a[5] * 20) * f2 + y0)))
    return max(out)


def seen(v, n, q, shape):
    """Pixel of every vertex and whether the photograph shows it."""
    p, d = project(v, q); p = p * q[3] + [q[4], q[5]]; i = np.floor(p).astype(int); ok = (i >= 0).all(1) & (i[:, 0] < shape[1]) & (i[:, 1] < shape[0]); j = np.clip(i, 0, [shape[1] - 1, shape[0] - 1]); w = shape[1]; f = 2; key = (j[:, 1] // f) * (w // f + 1) + j[:, 0] // f; near = np.full(((shape[0] // f + 1), (w // f + 1)), np.inf)
    np.minimum.at(near.ravel(), key[ok], d[ok]); near = ndi.minimum_filter(near, 3); c, s = np.cos(q[0]), np.sin(q[0]); ny = n[:, 0] * s + n[:, 1] * c; toward = -(ny * np.cos(q[1]) - n[:, 2] * np.sin(q[1])); return j, ok & (d < near.ravel()[key] + .012) & (toward > .12)


def regions(v, f, n):
    """Pieces of surface between creases (planks, bands, links); every vertex belongs to one."""
    fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]); fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12); e = np.sort(np.r_[f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]], 1); own = np.tile(np.arange(len(f)), 3); key = e[:, 0].astype(np.int64) * len(v) + e[:, 1]; o = np.argsort(key, kind='stable'); same = key[o][1:] == key[o][:-1]; i, j = o[1:][same], o[:-1][same]
    hard = (fn[own[i]] * fn[own[j]]).sum(1) < np.cos(np.radians(24)); sharp = np.bincount(e[i[hard]].ravel(), minlength=len(v)); flat = sharp == 0; g = e[i][flat[e[i]].all(1)]
    _, R = connected_components(sparse.coo_matrix((np.ones(len(g), np.int8), (g[:, 0], g[:, 1])), shape=(len(v),) * 2), directed=False); big = np.bincount(R)[R] > 40
    if not big.any(): return np.zeros(len(v), int)
    s = np.linalg.norm(v.max(0) - v.min(0)) * .03; R[~big] = R[big][cKDTree(np.c_[v[big], n[big] * s]).query(np.c_[v[~big], n[~big] * s])[1]]; return np.unique(R, return_inverse=True)[1]


def label(v, f, n, R, ID, q, k):
    """Material index of every vertex. v centred, height 1; R = regions."""
    L = np.full(len(v), -1)
    if k == 1: return np.zeros(len(v), int)
    px, vis = seen(v, n, q, ID.shape); L[vis] = ID[px[vis, 1], px[vis, 0]]
    def vote(L):
        ok = L >= 0; V = np.bincount(R[ok] * k + L[ok], minlength=(R.max() + 1) * k).reshape(-1, k); t = V.sum(1); top = V.argmax(1); share = V.max(1) / np.maximum(t, 1); size = np.bincount(R, minlength=len(t)); sure = (t > 12) & (share > np.where(size > .02 * len(L), .93, .66)) & (t > .04 * size); out = L.copy(); s = sure[R]; out[s] = top[R[s]]; return out
    L = vote(L); c = (v.min(0) + v.max(0)) / 2; o = v - c; near = np.stack([np.abs(o[:, 0]), .55 * np.abs(o[:, 1]), o[:, 2], .10 * np.abs(n[:, 2])], 1); ok = np.nonzero(L >= 0)[0]; miss = np.nonzero(L < 0)[0]
    d1, i1 = cKDTree(np.c_[v[ok], .10 * n[ok]]).query(np.c_[v[miss], .10 * n[miss]]); d2, i2 = cKDTree(near[ok]).query(near[miss]); L[miss] = np.where(d1 < .035, L[ok[i1]], L[ok[i2]]); L = vote(L)
    for _ in range(3):                                                         # single vertices follow the majority around them
        C = np.zeros((len(v), k), np.float32)
        for a in range(3): np.add.at(C, (f[:, a], L[f[:, (a + 1) % 3]]), 1); np.add.at(C, (f[:, a], L[f[:, (a + 2) % 3]]), 1)
        C[np.arange(len(v)), L] += 2.2; L = C.argmax(1)
    return L
