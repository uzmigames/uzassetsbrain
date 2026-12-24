"""Which substance lies where, by construction, and which way its grain runs. The picture of a piece shows one side of it; what it does not show comes out as the substance next to it: the poles under a thatched
ridge as straw, half the load of a cart as wood, the hazel rods in a broken wall as plaster. Read it on grid_view.py and write it down in the biome's props_tables.py.
    PYTHONPATH=Tools/uv-relax-lib python areas.py --fit Name ...       poles clicked on the views (table CLICKS) -> Project/areas_poles.json, their centre lines in metres
    PYTHONPATH=Tools/uv-relax-lib python areas.py Name ... [--seen]    the areas of the high made again (prop_id.py) and drawn: Project/local/looks/<Name>-id.jpg. --seen: looked at and good, the bake may take it
A piece of several substances is not baked before that (finish_all.py).

Table CLICKS: {piece: [(kind, radius in m, view, what is left out, points on the picture of that view), ...]}. The views are the names of SIDE; what is left out is written as 'x>.55' or 'y<0'; the points are
read on the metre grid of grid_view.py.

For rules(name, v, f, n, lab, mats) of the biome: poled(name, v), near(v, pole), rough(v, n), inside(x, y, poly), raised(v, f, side).
For way(name, v, n, lab, mats) of the biome, which says how the grain runs where the form does not: local_way(v), settled(way), along(name, v)."""
import json
import os
import subprocess
import sys
import time

import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

from prop_home import HERE, HOME, NUMERIC, TABLES, table

_f = HOME / 'Project/areas_poles.json'
POLES = json.loads(_f.read_text()) if _f.is_file() else {}                      # {piece: [[kind, radius, [[x, y, z], ...]], ...]}
SEEN = HOME / 'Project/areas_seen.json'
SIDE = {'x': (90, 0), '-x': (270, 0), 'under': (0, -45), 'under-': (180, -45), 'over': (0, 40), 'over-': (180, 40), 'top': (0, 60)}
CLICKS = table('CLICKS', {})


def near(v, pole):
    """Metres every point lies from the centre line of a pole."""
    p = np.asarray(pole[2], float)
    out = np.full(len(v), 9.)
    for a, b in zip(p[:-1], p[1:]):
        d = b - a
        t = np.clip((v - a) @ d / max(d @ d, 1e-12), 0, 1)
        out = np.minimum(out, np.linalg.norm(v - a - t[:, None] * d, axis=1))
    return out


def poled(name, v):
    """How many radii every point lies from the centre line of the nearest pole of the piece. Under 1.35 it is the pole itself; over 1.9 it is what lies round it; between them the picture and the creases decide.
    A binding over a pole stands further out than the pole."""
    return np.min([near(v, p) / p[1] for p in POLES[name]], 0)


def along(name, v):
    """The way of the wood on the poles of a piece, and where: read off the shape of a region it is wrong, for a pole lies in one region with the straw round it."""
    way, on = np.zeros_like(v), np.zeros(len(v), bool)
    for pole in POLES.get(name, ()):
        p = np.asarray(pole[2], float)
        k = near(v, pole) < 1.45 * pole[1]
        i = np.clip(cKDTree((p[:-1] + p[1:]) / 2).query(v[k])[1], 0, len(p) - 2)
        d = p[i + 1] - p[i]
        way[k], on[k] = d / np.linalg.norm(d, axis=1, keepdims=True), True
    way[on] = settled(way[on], 8.)
    return way, on


def local_way(v, reach=.17, cell=.02):
    """The long direction of the bar, spoke or rim every point belongs to: the main axis of what lies within `reach` metres. And how much longer than wide that is (1: no direction, 3 and more: a bar)."""
    key, back = np.unique(np.floor(v / cell).astype(np.int64), axis=0, return_inverse=True)
    n = np.bincount(back.ravel())
    c = np.stack([np.bincount(back.ravel(), v[:, i]) / n for i in range(3)], 1)
    i = cKDTree(c).query(c, k=160, distance_upper_bound=reach, workers=4)[1]
    ok = (i < len(c))[..., None]
    q = np.r_[c, np.zeros((1, 3))][i]
    q = (q - (q * ok).sum(1, keepdims=True) / ok.sum(1, keepdims=True)) * ok
    w, a = np.linalg.eigh(np.einsum('ijk,ijl->ikl', q, q))
    return a[:, :, 2][back.ravel()], np.sqrt(w[:, 2] / np.maximum(w[:, 1], 1e-12))[back.ravel()]


def settled(way, near=6.):
    """Directions brought to a few that are shared: points within `near` degrees of a common one take exactly that one. The paint draws a stalk or a fibre by taking the way out of the place of a point; two
    metres from the origin three degrees between neighbours are ten centimetres, and streaks become dots on every rail and slope."""
    way = way / np.maximum(np.linalg.norm(way, axis=1, keepdims=True), 1e-9)
    left, out, cos = np.arange(len(way)), way.copy(), np.cos(np.radians(near))
    few, found = np.random.default_rng(0), []
    while len(left) > .01 * len(way) and len(found) < 80:
        q = way[few.choice(left, min(len(left), 1500), False)]
        d = q[(np.abs(q @ q.T) > cos).sum(1).argmax()]
        for _ in range(3):
            k = left[np.abs(way[left] @ d) > cos]
            m = way[k] * np.sign(way[k] @ d)[:, None]
            d = m.mean(0) / np.linalg.norm(m.mean(0))
        k = np.abs(way[left] @ d) > cos
        out[left[k]] = d
        found.append(d)
        left = left[~k]
    if len(left) and found:
        F = np.array(found)
        out[left] = F[np.abs(way[left] @ F.T).argmax(1)]
    return out


def rough(v, n, r=.03):
    """How much the surface turns within r metres: near 0 on a rail or a board, a quarter and more in hay. What looks the other way (the inner side of a thin skin) does not count."""
    i = cKDTree(v).query(v, k=32, distance_upper_bound=r, workers=4)[1]
    dot = np.einsum('ijk,ik->ij', np.r_[n, np.zeros((1, 3))][i], n)
    ok = (i < len(v)) & (dot > 0)
    return 1 - (dot * ok).sum(1) / np.maximum(ok.sum(1), 1)


def inside(x, y, poly):
    from matplotlib.path import Path as Ring
    return Ring(poly).contains_points(np.c_[x, y])


def raised(v, f, side, half=.017, over=.0012, line=.05, long=.08, px=.0025):
    """Rods lying on one face of a flat panel (side -1: seen from the front, 1: from behind), read on its height map: the middle stands over what lies `half` metres to both sides of it, by more than `over` on
    the mean of `line` metres along, and the whole is at least `long`."""
    from prop_look import raster
    u, w, h = v[:, 0] * -side, v[:, 2], v[:, 1] * side                          # h grows towards the viewer
    lo = np.array([u.min(), w.min()]) - .03
    S = int(max(np.ptp(u), np.ptp(w)) / px) + 24
    p = np.stack([(u - lo[0]) / px, S - 1 - (w - lo[1]) / px, -h], 1)
    fi, bc = raster(p, f, S)
    on = fi >= 0
    H = np.full((S, S), h.min())
    H[on] = (h[f[fi[on]]] * bc[on]).sum(1)
    H[~on] = np.percentile(H[on], 20)
    G, d, L, rod = ndi.gaussian_filter(H, 1.2), int(half / px), int(line / px), np.zeros((S, S), bool)
    for axis in (0, 1):
        x, y = np.roll(G, d, axis), np.roll(G, -d, axis)
        r = np.minimum(G - np.maximum(x, y) + .0025, G - (x + y) / 2)
        r = ndi.uniform_filter1d(np.clip(r, -.004, .006), L, axis=1 - axis) > over
        part, n = ndi.label(r, np.ones((3, 3)))
        size = np.array([max(c[0].stop - c[0].start, c[1].stop - c[1].start) for c in ndi.find_objects(part)] or [0])
        rod |= np.r_[False, size * px >= long][part] if n else r
    rod = ndi.binary_dilation(rod, iterations=2)
    x, y = np.clip(np.rint(p[:, 0]).astype(int), 0, S - 1), np.clip(np.rint(p[:, 1]).astype(int), 0, S - 1)
    return u, rod[y, x], h > H[y, x] - .006                                     # to the right in that view, on a rod, seen from there


def fit(name):
    """Clicked points -> centre lines: the surface under every click, then the middle of the round surface about it."""
    import re
    import grid_view as g
    from prop_look import raster
    v, f, n, _, _ = g.load(name)
    tree, hit, out = cKDTree(v), {}, []
    S, E = 1500, 1.1 * np.ptp(v, 0).max() + 2 * np.abs((v.min(0) + v.max(0)) / 2).max()
    for kind, rad, view, tests, pts in CLICKS[name]:
        fwd, right, up = g.camera(*SIDE[view])
        if (view, tests) not in hit:
            k = f[g.kept(v[f].mean(1), re.findall(r'([xyz])([<>])(-?[\d.]+)', tests))]
            hit[view, tests] = (*raster(np.stack([(v @ right / E + .5) * S, (.5 - v @ up / E) * S, v @ fwd], 1), k, S), k)
        fi, bc, k = hit[view, tests]
        c = []
        for a, b in pts:
            i, j = int(round((.5 - b / E) * S)), int(round((a / E + .5) * S))
            if fi[i, j] >= 0:
                c.append(bc[i, j] @ v[k[fi[i, j]]] + fwd * rad)
        line = []
        for a, b in zip(c[:-1], c[1:]):
            q = max(int(np.linalg.norm(b - a) / .04), 1)
            line += [a + (b - a) * i / q for i in range(q)]
        line, size = np.array(line + [c[-1]]), []
        for _ in range(4):
            d = np.gradient(line, axis=0)
            d /= np.linalg.norm(d, axis=1, keepdims=True)
            new, size = [], []
            for p, a in zip(line, d):
                i = np.array(tree.query_ball_point(p, rad * 2.2), int)
                q = v[i] - p
                t = q @ a
                q, o = q - t[:, None] * a, n[i] - (n[i] @ a)[:, None] * a
                l = np.linalg.norm(q, axis=1)
                ok = (np.abs(t) < rad) & (np.linalg.norm(o, axis=1) > .8) & ((q * o).sum(1) > .5 * l) & (l < 1.7 * rad)
                if ok.sum() < 12:
                    new.append(p)
                    continue
                o, q = o[ok] / np.linalg.norm(o[ok], axis=1, keepdims=True), q[ok]            # q = middle + radius * o
                A = np.zeros((3 * len(q) + 1, 4))
                A[:-1, :3], A[:-1, 3], A[-1, :3] = np.tile(np.eye(3), (len(q), 1)), o.ravel(), a * 100
                s = np.linalg.lstsq(A, np.r_[q.ravel(), 0], rcond=None)[0]
                new.append(p + s[:3] * min(1, .5 * rad / max(np.linalg.norm(s[:3]), 1e-9)))
                size.append(s[3])
            line = np.array(new)
            if len(line) > 4:
                line[1:-1] = (line[:-2] + 2 * line[1:-1] + line[2:]) / 4
        keep = np.unique(np.r_[np.arange(0, len(line), 2 if len(line) > 6 else 1), len(line) - 1])
        r = float(np.clip(np.median(size) if size else rad, .85 * rad, 1.3 * rad))
        print(f'{name} {kind:7} {view:7} radius {r * 100:.1f} cm, {len(size)} of {len(line)} places read')
        out.append([kind, round(r, 4), np.round(line[keep], 3).tolist()])
    POLES[name] = out
    _f.write_text('{\n' + ',\n'.join(f'"{k}": [\n ' + ',\n '.join(json.dumps(p) for p in q) + ']' for k, q in POLES.items()) + '\n}\n')


def admit(name):
    """A substance of the table the high does not know yet is added at the end of its list: the numbers of the others stay."""
    want = TABLES.P[name][5].split()
    for path in (HOME / f'Props/{name}/Project/high.npz', HOME / f'Project/kit/raw/{name}.npz'):
        q = dict(np.load(path))
        have = [str(m) for m in q['mats']]
        if new := [m for m in want if m not in have]:
            q['mats'] = np.array(have + new)
            np.savez(path, **q)
            print(name, path.name, 'now also of', *new)


def settle(name):
    """The areas as they were decided go back into kit/raw, which the tones and the paint read."""
    d = HOME / f'Props/{name}/Project'
    with np.load(d / 'high.npz') as h:
        c = h['v'][h['f']].mean(1)
    q = dict(np.load(HOME / f'Project/kit/raw/{name}.npz'))
    mats = [str(m) for m in q['mats']]
    face = np.array([mats.index(l['material']) for l in json.loads((d / 'regions/legend.json').read_text())['layers']])[np.load(d / 'regions/labels.npy')]
    q['lab'] = face[cKDTree(c).query(q['v'], workers=4)[1]].astype(q['lab'].dtype)
    np.savez(HOME / f'Project/kit/raw/{name}.npz', **q)


if __name__ == '__main__':
    names = [a for a in sys.argv[1:] if not a.startswith('--')]
    if not names:
        sys.exit(__doc__)
    if '--fit' in sys.argv:
        for name in names:
            fit(name)
        sys.exit()
    if '--seen' in sys.argv:
        s = json.loads(SEEN.read_text()) if SEEN.is_file() else {}
        s.update({n: round(time.time()) for n in names})
        SEEN.write_text(json.dumps(dict(sorted(s.items())), indent=0) + '\n')
        sys.exit()
    LOOKS = HOME / 'Project/local/looks'
    LOOKS.mkdir(parents=True, exist_ok=True)
    for name in names:
        admit(name)
    env = {**os.environ, 'PYTHONPATH': NUMERIC.as_posix(), 'PYTHONUTF8': '1'}
    subprocess.run([sys.executable, '-W', 'ignore', HERE / 'prop_id.py', *names, '-j', '3'], cwd=HERE, env=env, check=True)
    for name in names:
        settle(name)
    jobs = [subprocess.Popen([sys.executable, '-W', 'ignore', HERE / 'prop_look.py', 'id', LOOKS / f'{n}-id.jpg', n, '-c', '1', '-s', '620', '-v', '0,16;90,10;180,16;270,10;30,-35'], cwd=HERE, env=env) for n in names]
    for j in jobs:
        j.wait()
