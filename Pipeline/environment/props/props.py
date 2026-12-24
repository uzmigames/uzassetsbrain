"""A generated high -> the piece in metres, foot on the ground, front towards -Y, every point with its substance; and the quick paint it wears until its own maps exist.
    python props.py paint NAME ... [-j N]        (system Python, PYTHONPATH=Tools/uv-relax-lib; PROPS_HOME names the biome)
        Project/kit/raw/NAME.npz -> Project/kit/SM_Prop_NAME.npz, the STAND-IN of the level: c = colour (sRGB), uv1 = roughness, metal, uv2 = openness, heat; uv = metres along the grain; m, slots.
        Project/kit/props-report.json gets the size of every piece and the places where it burns: [x, y, z, width of the flame], for the lamps of the level.
shape() is called by Pipeline/generation/local3d/prop_high.py and writes Project/kit/raw/NAME.npz (at most 420,000 triangles) and Props/NAME/Project/high.npz (the whole generation).

Tables of the biome (examples/props_tables.py): P, one line per piece; WALL, pieces that hang on a wall: their origin lies on their flat back; NOSNAP, pieces that are round or lie askew by nature
and are not turned until their sides stand square."""
import copy
import inspect
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy import sparse
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from prop_home import HOME, table
import props_id as I

P, WALL, NOSNAP = table('P', {}), table('WALL', ()), table('NOSNAP', ())
READ = table('TONES', {})                                                       # tones read by hand on the picture: they win over those of tones.py


def book(file):
    f = HOME / 'Project' / file
    return json.loads(f.read_text(encoding='utf8')) if f.is_file() else {}


def how(name):
    """The paint options of a piece: the last place of its line in P, with the tones measured on its picture (tones.py), the correction of match_tones.py and the size of its photographs."""
    import paint
    _, _, kind, metres, _, mats, options = P[name]
    o = copy.deepcopy(options)
    tones, match = {**book('tones.json').get(name, {}), **READ.get(name, {})}, book('match.json').get(name, {})
    for m in mats.split():
        mine = o.setdefault(m, {})
        if m in tones and 'tones' in inspect.signature(paint.RECIPE[m]).parameters:
            mine.setdefault('tones', tones[m])
        if m in match:
            mine['tone'] = match[m]
    o.setdefault('tile', round(max(1., metres / 3.5), 2) if kind == 'h' or metres > 4 else 1.)         # on a tall piece the photograph is laid larger, or it repeats before the eye
    return o


def masks(v, f):
    """Smoothed normals, and for every point how hollow (.5 flat, 1 deep) and how much of a worn edge (0-1) it is, from curvature at two sizes. Where two sheets are folded onto each other the normals
    cancel out, and a normal of nothing spoils the whole piece: such a corner looks up."""
    e = np.r_[f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]
    e = np.r_[e, e[:, ::-1]]
    A = sparse.coo_matrix((np.ones(len(e), np.float32), (e[:, 0], e[:, 1])), shape=(len(v),) * 2).tocsr()
    A.data[:] = 1
    A = sparse.diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1).astype(np.float32)) @ A
    fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    n = np.zeros_like(v)
    for k in range(3):
        np.add.at(n, f[:, k], fn)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    s, out = v.copy(), []
    for it in range(1, 61):
        s = A @ s
        if it in (8, 60):
            out.append(((s - v) * n).sum(1))
    ns = n.copy()
    for _ in range(2):
        ns = A @ ns
    ns /= np.maximum(np.linalg.norm(ns, axis=1, keepdims=True), 1e-12)
    ns[np.linalg.norm(ns, axis=1) < .5] = 0, 0, 1
    a, b = out
    sa, sb = np.std(a) + 1e-9, np.std(b) + 1e-9
    return ns.astype(np.float32), np.clip(.5 + .22 * b / sb + .10 * a / sa, 0, 1).astype(np.float32), np.clip((-a / sa - .5) / 2.2, 0, 1).astype(np.float32)


def shape(name, v, f, ID, seen):
    """v, f: the cleaned generation in any size. ID: its picture as numbers of substances (-1 = ground), seen: the outline of the piece in it (prop_high.view)."""
    import pymeshlab
    t0 = time.time()
    _, _, kind, size, turn, mats, _ = P[name]
    mats = mats.split()
    lo, hi = v.min(0), v.max(0)
    H = hi[2] - lo[2]
    q = (v - (lo + hi) / 2) / H
    ns, hollow, worn = masks(q, f)
    tall = size if kind == 'h' else size * H / max(hi[0] - lo[0], hi[1] - lo[1])
    area = np.linalg.norm(np.cross(q[f[:, 1]] - q[f[:, 0]], q[f[:, 2]] - q[f[:, 0]]), axis=1).sum() / 2 * tall ** 2
    want = int(np.clip(area / .0075 ** 2 * 2, 90000, 420000))                   # a vertex every 7.5 mm
    ms = pymeshlab.MeshSet(verbose=False)
    ms.add_mesh(pymeshlab.Mesh(q, f))
    if len(f) > want:
        ms.meshing_decimation_quadric_edge_collapse(targetfacenum=want, qualitythr=.4, preservenormal=True, preservetopology=False, planarquadric=True)
    ms.meshing_remove_unreferenced_vertices()
    a = ms.current_mesh()
    w, g = a.vertex_matrix(), a.face_matrix()
    w0 = w.copy()
    nn = masks(w, g)[0]
    e = .012                                                                    # normals, hollows and edges come from the whole mesh, by the nearest point that looks the same way
    i = cKDTree(np.c_[w, nn * e]).query(np.c_[q, ns * e], workers=2)[1]
    k = np.bincount(i, minlength=len(w))
    avg = lambda x: np.where(k > 0, np.bincount(i, x, len(w)) / np.maximum(k, 1), np.nan)          # noqa: E731
    n = np.stack([avg(ns[:, j]) for j in range(3)], 1)
    bad = np.isnan(n[:, 0]) | (np.linalg.norm(n, axis=1) < .2)
    n[bad] = nn[bad]
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    cav, edge = np.nan_to_num(avg(hollow), nan=.5), np.nan_to_num(avg(worn))
    R, L, score = I.regions(w, g, n), np.zeros(len(w), int), 1.
    if len(mats) > 1:                                                           # the generator turns a piece as it likes: the camera of the picture is looked for all round
        score, cam = max(I.fit(q, seen), I.fit(q, seen, np.pi))
        L = I.label(w, g, n, R, np.where(seen, ID, -1), cam, len(mats))
    c, s = [(1, 0), (0, 1), (-1, 0), (0, -1)][turn % 4]
    T = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    w, n = w @ T.T, n @ T.T
    flat = np.abs(n[:, 2]) < .3                                                 # turned until its upright faces stand square, a wall piece until its back does
    if name in WALL:
        flat &= w[:, 1] > np.percentile(w[:, 1], 99) - .12
    z = np.exp(1j * np.arctan2(n[flat, 1], n[flat, 0]) * 4).mean() if flat.any() else 0
    snap = np.angle(z) / 4 if abs(z) > .22 and name not in NOSNAP else 0.
    c, s = np.cos(-snap), np.sin(-snap)
    T = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    w, n = w @ T.T, n @ T.T
    lo, hi = w.min(0), w.max(0)
    k = size / (hi[2] - lo[2]) if kind == 'h' else size / max(hi[0] - lo[0], hi[1] - lo[1])
    base = w[w[:, 2] < lo[2] + .12 * (hi[2] - lo[2])]
    o = (base.min(0) + base.max(0)) / 2
    if name in WALL:
        o[1] = np.percentile(w[:, 1], 99.5)
    w = (w - [o[0], o[1], lo[2]]) * k
    A = np.linalg.lstsq(np.c_[w0, np.ones(len(w0))], w, rcond=None)[0]          # every step above is affine: the whole generation goes to the same place, as the high of the bake
    full = np.c_[q, np.ones(len(q))] @ A
    near = cKDTree(w).query(full, workers=2)[1]
    own = HOME / f'Props/{name}/Project'
    own.mkdir(parents=True, exist_ok=True)
    (HOME / 'Project/kit/raw').mkdir(parents=True, exist_ok=True)
    np.savez(own / 'high.npz', v=full.astype(np.float32), f=f.astype(np.int32), lab=L[near].astype(np.int32), region=R[near].astype(np.int32), mats=np.array(mats))
    np.savez(HOME / f'Project/kit/raw/{name}.npz', v=w, f=g, n=n, cav=cav, edge=edge, lab=L, region=R, mats=np.array(mats))
    return (name, len(g), 'fit', round(float(score), 3), 'snap', round(float(np.degrees(snap)), 1), 'regions', int(R.max()) + 1, {m: round(float((L == i).mean()), 3) for i, m in enumerate(mats)},
            round(time.time() - t0))


def flames(name, v, lab, mats):
    """Where the piece burns, read from the piece: [x, y, z, width of the flame] on the coals of a basket ('fire': 'basket' in its options) and on the tip of every candle
    ('fire': ('candles', least distance between two, least height), in metres)."""
    fire = P[name][6].get('fire')
    if fire == 'basket' and 'coal' in mats:
        rim = v[(v[:, 2] > .84 * v[:, 2].max()) & ((v[:, 1] < -.16) | (name not in WALL))]
        a, b = np.percentile(rim[:, :2], 1, 0), np.percentile(rim[:, :2], 99, 0)
        return [[*(a + b) / 2, np.percentile(v[lab == mats.index('coal'), 2], 70), 1.15 * (b - a).min()]]
    if not fire or fire[0] != 'candles' or 'wax' not in mats:
        return []
    q = v[lab == mats.index('wax')]
    T, A, out = cKDTree(q[:, :2]), cKDTree(v[:, :2]), []
    for i in np.argsort(-q[:, 2]):
        p = q[i]
        if any(np.hypot(*(p[:2] - o[:2])) < fire[1] for o in out) or p[2] < fire[2]:
            continue
        near, over = q[T.query_ball_point(p[:2], .035), 2], v[A.query_ball_point(p[:2], .03), 2]
        if p[2] >= near.max() - 1e-6 and p[2] - near.min() > .05 and over.max() < p[2] + .015:
            out.append(p)
    return [[*p, .055] for p in out]


def coat(name):
    import paint
    t0 = time.time()
    z = np.load(HOME / f'Project/kit/raw/{name}.npz')
    Q = paint.Piece(z['v'], z['f'], z['n'], z['cav'], z['edge'], z['lab'], [str(m) for m in z['mats']], z['region'], name)
    C, r, m, h = paint.paint(Q, how(name))
    F = np.sort(Q.lab[Q.f], 1)[:, 1]
    used = [i for i in range(len(Q.mats)) if (F == i).sum() > 40]
    F = np.searchsorted(used, np.where(np.isin(F, used), F, used[0]))
    np.savez(HOME / f'Project/kit/SM_Prop_{name}.npz', v=Q.v.astype(np.float32), f=Q.f.astype(np.int32), n=Q.n.astype(np.float32), c=C.astype(np.float32), uv1=np.c_[r, m].astype(np.float32),
             uv2=np.c_[Q.ao * (1 - .6 * np.clip(Q.cav - .5, 0, 1)), h].astype(np.float32), uv=paint.unfold(Q), m=F.astype(np.int32), slots=np.array([Q.mats[i] for i in used]))
    return name, np.ptp(Q.v, 0).round(2).tolist(), round(time.time() - t0), [[round(float(x), 3) for x in f] for f in flames(name, Q.v, Q.lab, Q.mats)]


if __name__ == '__main__':
    a = sys.argv[1:]
    j = int(a.pop(a.index('-j') + 1)) if '-j' in a else 4
    a = [x for x in a if x != '-j']
    if a[:1] != ['paint']:
        sys.exit(__doc__)
    rep = {}
    with ProcessPoolExecutor(j) as ex:
        for r in ex.map(coat, a[1:] or P):
            print(*r, flush=True)
            rep[r[0]] = {'size': r[1], 'flames': r[3]}
    f = HOME / 'Project/kit/props-report.json'
    f.write_text(json.dumps({**book('kit/props-report.json'), **rep}, indent=1), encoding='utf8')
