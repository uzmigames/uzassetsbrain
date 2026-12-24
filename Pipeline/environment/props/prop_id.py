"""Substances of a prop, face by face on its high:   PROPS_HOME=<biome> PYTHONPATH=Tools/uv-relax-lib python prop_id.py Name ... [-j N]      (no name = all of the table P)
high.npz (first guess from the ID picture) -> regions/labels.npy + legend.json, the ID the bake reads. Borders move to the creases and spots without one go: every substance flows over the
surface from where it was seen, easily over flat ground and hardly over a crease, and the strongest wins.

What the picture could not show is said by construction, in the function rules(name, v, f, n, lab, mats) of the biome's props_tables.py: v (N,3) in metres, f, n normals, lab the first guess,
mats the names; it returns for every point the index of its substance, or -1 where the first guess stays (weak). Made for it, to be imported there from prop_id:
  stands_out(v, f, r)            metres a point stands out of the solid that is left when everything thinner than 2 r is taken away: chains, bars, rings on a block
  around(v, z0, z1)              the axis of a round piece between two heights
  basket(v, z0, z1, wall)        an iron basket with coal in it: (inside, basket)
  hoops(v, name)                 barrels and stumps of the table ROUND: for each one (the wood of its side, the bands on it)
Table LEAST: the smallest patch that stays, as a share of the surface; .0008 where it says nothing, .004 to .012 for a piece whose picture left many specks."""
import ctypes, json, sys, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from scipy import ndimage as ndi, sparse
import scipy.sparse.csgraph
from scipy.sparse.linalg import cg
from scipy.spatial import cKDTree
from prop_home import HOME, TABLES, table
# The colours of the ID in the bake, by the place of the substance in the line of its piece: far apart, so that a colour selection finds one and no other. Everything after this reads legend.json.
COLOURS = [(0, 0, 255), (255, 0, 0), (0, 255, 0), (255, 255, 0), (0, 255, 255), (255, 0, 255), (255, 128, 0), (128, 0, 255), (0, 128, 255), (128, 255, 0), (255, 0, 128), (0, 255, 128)]
LEAST = table('LEAST', {})
ROUND = table('ROUND', {})                                                      # barrels and stumps of a piece: [(x and y of the axis, radius, from and to height, tolerance), ...] in metres


def stands_out(v, f, r):
    """Metres every vertex stands out of what is left of the solid once everything thinner than 2 r is taken away: chains, bars, rings."""
    from prop_mid import solid
    h = max(r / 5, np.ptp(v, 0).max() / 420); lo = v.min(0) - 4 * h; n = tuple(np.ceil(np.ptp(v, 0) / h).astype(int) + 8); s = solid(v, f, h, lo, n); core = ndi.distance_transform_edt(s) > r / h; d = ndi.distance_transform_edt(~core) * h - r; q = ((v - lo) / h).T; return ndi.map_coordinates(d.astype(np.float32), q, order=1)


def around(v, zlo, zhi):
    """Axis of a round piece between two heights."""
    q = v[(v[:, 2] > zlo) & (v[:, 2] < zhi)]; return (np.percentile(q[:, :2], 1, 0) + np.percentile(q[:, :2], 99, 0)) / 2


def basket(v, z0, z1, wall, front=0.):
    """Iron basket with coal in it, between the shares z0 and z1 of the height: what lies within `wall` metres of its outer cone is iron, what lies deeper is coal. `front`: metres before the wall a
    basket that hangs on one begins (its bracket is none of it)."""
    H = v[:, 2].max(); a = (v[:, 2] > z0 * H) & (v[:, 2] < z1 * H) & ((v[:, 1] < -front) | (not front)); c = around(v[a], z0 * H, z1 * H); g = np.arctan2(v[:, 1] - c[1], v[:, 0] - c[0]); r = np.hypot(*(v[:, :2] - c).T); t = (v[:, 2] / H - z0) / (z1 - z0); rim = np.zeros(len(v)); G = np.floor((g + np.pi) / (2 * np.pi) * 24).astype(int) % 24
    for s in range(24):                                                         # the hoop is not a true circle: its radius is read all round
        k = a & (np.isin(G, [(s - 1) % 24, s, (s + 1) % 24])); e = [np.percentile(r[k & (t > h) & (t <= h + .2)], 97) if (k & (t > h) & (t <= h + .2)).sum() > 9 else np.nan for h in np.arange(0, 1, .2)]; e = np.array(e); ok = np.isfinite(e); m = G == s; rim[m] = np.interp(t[m], np.arange(.1, 1, .2)[ok], e[ok]) if ok.any() else 9
    return a & (r < rim - wall), a & (r >= rim - wall)


def rules(name, v, f, n, lab, mats):
    """No rule: the first guess everywhere."""
    return np.full(len(v), -1)


def hoops(v, name):
    """Barrels and stumps: (the wood of their side, the bands on it). A band is what stands out of the profile of the side and is 4 to 10 cm high, so the belly is none. Read in 16 sectors, for a barrel stands a little askew; 2 cm at its borders stay open for the crease."""
    out = []
    for x, y, R, z0, z1, tol in ROUND[name]:
        q = v[:, :2] - [x, y]; r = np.hypot(*q.T); k = (np.abs(r - R) < tol) & (v[:, 2] > z0) & (v[:, 2] < z1); at = np.flatnonzero(k); b = ((v[k, 2] - z0) / .006).astype(int); g = np.floor((np.arctan2(q[k, 1], q[k, 0]) / (2 * np.pi) + .5) * 16).astype(int) % 16; n = b.max() + 1; up = np.zeros((16, n))
        for i in range(16):
            m = np.isin(g, [(i - 1) % 16, i, (i + 1) % 16]); c = ndi.median(r[k][m], b[m], np.arange(n)); ok = np.isfinite(c) & (c > 0); c = ndi.median_filter(np.interp(np.arange(n), np.flatnonzero(ok), c[ok]), 5); e = np.linspace(-1, 1, n); w = np.ones(n)
            for _ in range(8): fit = np.polyval(np.polyfit(e, c, 6, w=w), e); w = np.where(c > fit + .001, .15, 1.)          # the staves; what stands over them counts little
            up[i] = (c - fit > .004) & (c - fit < .03)
        up = ndi.binary_opening(ndi.median_filter(np.r_[up[-2:], up, up[:2]], (5, 3))[2:-2] > .5, np.ones((1, 5))); part = ndi.label(np.r_[up, up], np.ones((3, 3)))[0]; whole = [c for c in range(1, part.max() + 1) if (part == c).any(1).sum() > 9]; up = np.isin(part[:16], whole) | np.isin(part[16:], whole)          # a hoop goes round, a sprung stave does not
        out.append((at[~ndi.binary_dilation(up, np.ones((1, 7)))[g, b]], at[up[g, b]]))
    return out


def specks(e, L, area, least):
    """Patches smaller than `least` of the surface go to the material round them."""
    for _ in range(3):
        k = L[e[:, 0]] == L[e[:, 1]]; N = len(L); c = sparse.csgraph.connected_components(sparse.coo_matrix((np.ones(k.sum()), e[k].T), (N, N)), False)[1]; small = np.bincount(c, area) < least * area.sum(); f = e[~k]; f = np.r_[f, f[:, ::-1]]; f = f[small[c[f[:, 0]]]]
        if not len(f): break
        T = sparse.coo_matrix((np.ones(len(f)), (c[f[:, 0]], L[f[:, 1]])), (c.max() + 1, L.max() + 1)).tocsr(); to = np.asarray(T.argmax(1)).ravel(); q = small[c] & (np.asarray(T.sum(1)).ravel()[c] > 0); L = np.where(q, to[c], L)
    return L


def one(name):
    t0 = time.time(); D = HOME / f'Props/{name}/Project'; z = np.load(D / 'high.npz'); hv, hf = z['v'].astype(float), z['f'].astype(np.int64); mats = [str(m) for m in z['mats']]; (D / 'regions').mkdir(exist_ok=True); k = len(mats)
    if k == 1: L = np.zeros(len(hf), np.int32)
    else:
        q = np.load(HOME / f'Project/kit/raw/{name}.npz'); v, f, n, lab = q['v'], q['f'].astype(np.int64), q['n'], q['lab']; S = getattr(TABLES, 'rules', rules)(name, v, f, n, lab, mats); e = np.unique(np.sort(np.r_[f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]], 1), axis=0); a, b = e.T; ang = np.degrees(np.arccos(np.clip((n[a] * n[b]).sum(1), -1, 1))); w = np.exp(-(ang / 8.) ** 2) + .002; N = len(v)
        c = np.where(S >= 0, .5, .02); l = np.where(S >= 0, S, lab); W = sparse.coo_matrix((np.r_[w, w], (np.r_[a, b], np.r_[b, a])), (N, N)).tocsr(); A = sparse.diags(np.asarray(W.sum(1)).ravel() + c) - W; P = sparse.diags(1 / A.diagonal()); U = np.stack([cg(A, c * (l == i), x0=(l == i).astype(float), rtol=1e-4, maxiter=400, M=P)[0] for i in range(k)], 1); new = specks(e, U.argmax(1), np.bincount(f.ravel(), np.repeat(np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1), 3), N), LEAST.get(name, .0008))
        L = np.sort(new[cKDTree(v).query(hv, workers=3)[1]][hf], 1)[:, 1].astype(np.int32)
    used = np.unique(L); L = np.searchsorted(used, L).astype(np.int32); np.save(D / 'regions/labels.npy', L); (D / 'regions/legend.json').write_text(json.dumps({'layers': [{'material': mats[i], 'colour': mats[i], 'rgb': COLOURS[i]} for i in used]}, indent=1)); s = np.bincount(L) / len(L); return f"ID {name} { {mats[i]: round(float(x), 3) for i, x in zip(used, s)} } {time.time() - t0:.0f} s"


if __name__ == '__main__':
    ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x4000); a = sys.argv[1:]; j = int(a.pop(a.index('-j') + 1)) if '-j' in a else 4; a = [x for x in a if x != '-j']
    a = a or list(TABLES.P)
    with ProcessPoolExecutor(j) as ex:
        for r in ex.map(one, a): print(r, flush=True)
