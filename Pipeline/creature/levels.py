"""The levels of detail of a piece, made right after its low: LOD1..n whose points are points of LOD0, so that UV, weights, normals and
materials are those of LOD0 to the bit and nothing is baked or painted again.

    PYTHONPATH=Tools/uv-relax-lib python Pipeline/creature/levels.py make LOW.(npz|glb) OUT_DIR [--weights W.npz] [--class creature|equipment|item]
                                         [--ratios .5 .25 .125] [--keep NAME ...] [--tall METRES] [--screens 400 200 100] [--maker 1=simplify ...]
    python Pipeline/creature/levels.py cards LOD0.npz OUT_DIR [--share .5 .3 .17] [--rows .8 .5 .35] [--wide 1.45 2 2.9] [--without REGION]
    python Pipeline/creature/levels.py wear WORN.glb SPEC.json [--levels 1 2 3] [--out DIR/STEM]     writes WORN-LOD1.glb ... beside it

make    runs the two makers of the studio on the low, UzToolbox geometry.simplify and Pipeline/engine/lod_collapse.py, because neither wins on
        every level (Docs/Lessons/low-one-lod-maker-per-level.md), counts both and keeps the better one of each level: first the one that
        loses no part and adds no defect, then the one whose surface stays nearer. OUT_DIR/lod1.npz ..., levels.json with every number.
        --keep: parts that stay as they are at every level (alpha strips). --maker: the choice of the eye, where it differs from the numbers.
cards   hair: an even share of the cards of every kind, fewer rows, wider cards.
wear    takes the finished GLB of the piece as it is worn, with bones, clips, maps and saddles to choose from, and puts the levels in: SPEC.json is
        {node: "folder with lod1.npz ..." | {"cards": folder} | {"other": folder with whole levels of their own} | {"thin": [share, wide] by level} | null}.
        null, or nothing for a level: the node is left out at the far levels. "*": what holds for a node that is not named.
"""
import argparse
import ctypes
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
TOOLBOX = ROOT / 'Toolbox/out/fbx/Release/UzAsset3D.exe'
# Measured on fourteen finished creatures: .5 / .25 / .125 in nearly all of them.
CLASSES = {'creature': (.5, .25, .125), 'equipment': (.5, .25, .125), 'item': (.5, .25)}
SCREENS = (400, 200, 100)                      # the wearer is so many pixels tall when level 1, 2, 3 takes over (5, 10, 20 m for a horse)
NEAR = 1e-4
PIXELS = 2.0                                     # a level further than this from LOD0 gets more triangles than its share
MORE = (1, 1.2, 1.45, 1.8, 2.2)                         # so many times its share, in turn, until it is near enough
TURNED = .0005                                              # share of the surface that may lie with its face to the inside
AWRY = 40                                        # degrees between a triangle and the normal LOD0 has at its corner, above which the level takes its own
DEFECTS = ('inconsistent_winding_edges', 'non_manifold_edges', 'zero_area_triangles')
UV_DEFECTS = ('degenerate_uv_triangles', 'flipped_triangles', 'folded_triangles', 'overlap_pairs')


def up(v):
    return v[..., [0, 2, 1]] * np.array([1., 1., -1.])


def light(threads=4):
    """This program and what it starts keep to a few cores, the last ones: the first half is the owner's."""
    if sys.platform == 'win32':
        k = ctypes.windll.kernel32
        k.GetCurrentProcess.restype = ctypes.c_void_p
        k.SetProcessAffinityMask(ctypes.c_void_p(k.GetCurrentProcess()), ctypes.c_size_t(((1 << threads) - 1) << max(0, os.cpu_count() - threads)))
        k.SetPriorityClass(ctypes.c_void_p(k.GetCurrentProcess()), 0x4000)


# ---------------------------------------------------------------- the low and its weights

def read_low(path, parts=None):
    """{'at': (T,3,3) corners, 'uv': (T,3,2) of glTF, 'part': (T,), 'names'} of a low in its own axes; float32 as in a GLB."""
    path = Path(path)
    if path.suffix == '.npz':
        with np.load(path, allow_pickle=False) as z:
            uv = z['uv'].copy()
            uv[..., 1] = 1 - uv[..., 1]
            return {'at': z['co'][z['tri']].astype('f4'), 'uv': uv.astype('f4'), 'part': z['part'].astype(int), 'names': [str(n) for n in z['names']], 'up': 'z'}
    sys.path.insert(0, str(ROOT / 'Pipeline/panel'))
    import hair_mesh
    doc, blob = hair_mesh.read(path)
    at, uv = [], []
    for p in (p for m in doc['meshes'] for p in m['primitives']):
        i = hair_mesh.values(doc, blob, p['indices']).ravel().astype(int)
        at.append(hair_mesh.values(doc, blob, p['attributes']['POSITION'])[i].reshape(-1, 3, 3))
        uv.append(hair_mesh.values(doc, blob, p['attributes']['TEXCOORD_0'])[i].reshape(-1, 3, 2))
    out = {'at': np.concatenate(at), 'uv': np.concatenate(uv), 'part': np.repeat(np.arange(len(at)), [len(a) for a in at]), 'names': [f'part {k}' for k in range(len(at))], 'up': 'y'}
    if parts:                                                  # the parts of a low written as one piece, from the file of its rig (same order of triangles)
        with np.load(parts, allow_pickle=False) as z:
            if 'part' in z.files and len(z['part']) == len(out['at']) and np.abs(up(z['V'][z['T']]) - out['at']).max() < NEAR:
                out.update(part=z['part'].astype(int), names=[str(n) for n in z['names']])
    return out


def read_weights(path, low):
    """(points in the axes of the low, dense weights) from the file of a rig (V, rows, cols, vals) or of a tied set (points, joints, weights, helpers)."""
    if not path:
        points = np.unique(low['at'].reshape(-1, 3), axis=0)
        return points.astype(float), np.ones((len(points), 1))
    with np.load(path, allow_pickle=False) as z:
        if 'vals' in z.files:
            points, dense = z['V'].astype(float), np.zeros((len(z['V']), len(z['groups'])))
            np.add.at(dense, (z['rows'], z['cols']), z['vals'])
        else:
            points, bones = z['points'].astype(float), len(z['bones'])
            more = len(z['helper_names']) if 'helper_names' in z.files else 0
            dense, row = np.zeros((len(points), bones + more)), np.arange(len(points))[:, None]
            np.add.at(dense, (row, np.where(z['weights'] > 0, z['joints'], 0).astype(int)), z['weights'])
            if more:
                np.add.at(dense, (row, np.where(z['helper_weights'] > 0, z['helper_joints'], 0).astype(int)), z['helper_weights'])
    return (up(points) if low['up'] == 'y' else points), dense / np.maximum(dense.sum(1, keepdims=True), 1e-12)


# ---------------------------------------------------------------- distance

def nearest_on(points, triangles, which):
    """Distance of each point to the triangles named in its row of `which` (Ericson, the closest point of a triangle)."""
    a, b, c = (triangles[which][:, :, k] for k in range(3))
    p = points[:, None]
    ab, ac, ap = b - a, c - a, p - a
    d1, d2 = (ab * ap).sum(-1), (ac * ap).sum(-1)
    d3, d4 = (ab * (p - b)).sum(-1), (ac * (p - b)).sum(-1)
    d5, d6 = (ab * (p - c)).sum(-1), (ac * (p - c)).sum(-1)
    va, vb, vc = d3 * d6 - d5 * d4, d5 * d2 - d1 * d6, d1 * d4 - d3 * d2
    tiny = 1e-30
    s = np.maximum(va + vb + vc, tiny)
    v, w = vb / s, vc / s
    t = np.clip((d4 - d3) / np.maximum((d4 - d3) + (d5 - d6), tiny), 0, 1)
    test = (va <= 0) & (d4 - d3 >= 0) & (d5 - d6 >= 0)
    v, w = np.where(test, 1 - t, v), np.where(test, t, w)
    for test, vv, ww in (((vb <= 0) & (d2 >= 0) & (d6 <= 0), 0., d2 / np.maximum(d2 - d6, tiny)), ((vc <= 0) & (d1 >= 0) & (d3 <= 0), d1 / np.maximum(d1 - d3, tiny), 0.),
                         ((d6 >= 0) & (d5 <= d6), 0., 1.), ((d3 >= 0) & (d4 <= d3), 1., 0.), ((d1 <= 0) & (d2 <= 0), 0., 0.)):
        v, w = np.where(test, vv, v), np.where(test, ww, w)
    return np.sqrt(((a + v[..., None] * ab + w[..., None] * ac - p) ** 2).sum(-1).min(1))


def spread(triangles, step, seed=7):
    """Points laid evenly on the triangles, one for about step x step metres, at least one each: (points, their triangle)."""
    area = np.linalg.norm(np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]), axis=1) / 2
    own = np.repeat(np.arange(len(triangles)), np.maximum(1, np.ceil(area / step ** 2)).astype(int))
    r = np.random.default_rng(seed).random((len(own), 2))
    r = np.where(r.sum(1, keepdims=True) > 1, 1 - r, r)
    t = triangles[own]
    return t[:, 0] + r[:, :1] * (t[:, 1] - t[:, 0]) + r[:, 1:] * (t[:, 2] - t[:, 0]), own


def distances(fine, fine_part, coarse, coarse_part, count, step=.004):
    """Largest distance between two meshes, both ways and part against its own part, one number for a part (metres); inf for a part that is gone."""
    from scipy.spatial import cKDTree
    away, out = 100., np.zeros(count)
    apart = lambda v, part: np.c_[v, part * away]
    for a, pa, b, pb in ((fine, fine_part, coarse, coarse_part), (coarse, coarse_part, fine, fine_part)):
        cloud, own = spread(b, step)
        corners = np.unique(np.c_[a.reshape(-1, 3), np.repeat(pa, 3)], axis=0)
        more, of = spread(a, step * 2)
        points = np.r_[corners, np.c_[more, pa[of]]]
        far, near = cKDTree(apart(cloud, pb[own])).query(apart(points[:, :3], points[:, 3]), k=12)
        lost = far[:, 0] >= away / 2
        near = np.where(np.isfinite(far), near, near[:, :1])
        d = np.concatenate([nearest_on(points[i:i + 50000, :3], b, own[near[i:i + 50000]]) for i in range(0, len(points), 50000)])
        np.maximum.at(out, points[:, 3].astype(int), np.where(lost, np.inf, d))
    return out


# ---------------------------------------------------------------- the two makers

def run_toolbox(source, folder, *more):
    if folder.is_dir():                                        # it writes only into a folder that is not there yet
        for old in folder.glob('*'):
            old.unlink()
        folder.rmdir()
    r = subprocess.run([str(TOOLBOX), 'op', 'geometry.simplify', '--source', f'input={source}', '--output-dir', str(folder), '--max-overlap-candidates', '100000000', *map(str, more)],
                       capture_output=True, text=True, encoding='utf-8', errors='replace', creationflags=0x4000 if sys.platform == 'win32' else 0)
    report = folder / 'report.json'
    if not report.is_file():
        raise SystemExit(f'geometry.simplify: {(r.stdout + r.stderr)[-600:]}')
    return json.loads(report.read_text(encoding='utf-8'))


def corners_of(positions, uvs, faces, low):
    """The level as corners of LOD0: (t,3) numbers 3 * triangle + corner, and the part of each triangle."""
    from scipy.spatial import cKDTree
    flat = np.c_[low['at'].reshape(-1, 3), low['uv'].reshape(-1, 2)].astype(float)
    wedge, first, back = np.unique(flat, axis=0, return_index=True, return_inverse=True)
    far, near = cKDTree(wedge).query(np.c_[positions, uvs].astype(float))
    if far.max() > NEAR:
        raise SystemExit(f'a point of the level lies {far.max():.5f} off every point of LOD0')
    on = near[faces]
    of = {}                                                    # a point on the line between two parts belongs to both
    for w, p in np.unique(np.c_[back.ravel(), np.repeat(low['part'], 3)], axis=0).tolist():
        of.setdefault(w, set()).add(p)
    part = np.array([min(of[a] & of[b] & of[c] or of[a]) for a, b, c in on.tolist()], int)
    return first[on], part


def counted(level, folder, base=None):
    """Defects of a mesh in the toolbox's own counts; with base (the counts of LOD0) also what is more than there."""
    glb = folder / 'counted.glb'
    engine().write_glb(glb, *level)
    r = run_toolbox(glb, folder / 'counts', '--ratio', 1.0)
    mesh, uv = r['source_validation'], r['uv_defects']['source']
    own = {**{k: mesh[k] for k in (*DEFECTS, 'boundary_edges', 'components')}, **{k: uv[k] for k in UV_DEFECTS}}
    return own if base is None else (own, [f'{k} {own[k]} against {base[k]}' for k in own if own[k] > base[k] or k == 'components' and own[k] != base[k]])


def engine():
    sys.path.insert(0, str(ROOT / 'Pipeline/engine'))
    import lod_collapse
    return lod_collapse


def against(fine, coarse, corner):
    """Share of the surface of a level that looks the other way than LOD0 at all three of its corners: triangles folded under."""
    point = np.unique(np.round(fine.reshape(-1, 3), 6), axis=0, return_inverse=True)[1].ravel()
    face, own = (np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]) for a in (fine, coarse))
    mean = np.zeros((point.max() + 1, 3))
    np.add.at(mean, point, np.repeat(face, 3, 0))
    size = np.linalg.norm(own, axis=1)
    bad = ((mean[point[corner]] * own[:, None]).sum(-1) < 0).all(1)
    return round(float(size[bad].sum() / size.sum()), 5)


def make(low_file, out, weights=None, ratios=CLASSES['creature'], keep=(), tall=None, screens=SCREENS, chosen=None, borders=False):
    """borders: the piece is made of strips and cloth with open borders (equipment), which may get simpler along themselves."""
    low, out = read_low(low_file, weights), Path(out)
    work = out / f'work-{os.getpid()}'                         # two programs may make the same piece at once; the one that ends first clears only its own
    work.mkdir(parents=True, exist_ok=True)
    maker, total, names = engine(), len(low['at']), low['names']
    held = np.isin(low['part'], [i for i, n in enumerate(names) if any(k in n for k in keep)])
    moving = {**low, 'at': low['at'][~held], 'uv': low['uv'][~held], 'part': low['part'][~held]}
    number = np.nonzero(~held)[0]
    tall = tall or float(np.ptp(low['at'][..., 1 if low['up'] == 'y' else 2]))
    flat, back = np.unique(np.c_[moving['at'].reshape(-1, 3), moving['uv'].reshape(-1, 2)], axis=0, return_inverse=True)
    whole = flat[:, :3], flat[:, 3:], back.reshape(-1, 3)
    base, source = counted(whole, work), work / 'lod0.glb'
    maker.write_glb(source, *whole)
    skin, rows, before = read_weights(weights, low), [], total
    maker.CAP = max(maker.CAP, 4 * int(np.unique(moving['at'].reshape(-1, 3), axis=0, return_counts=True)[1].max()))
    print(f'{total} triangles, {len(set(low["part"].tolist()))} parts, {int(held.sum())} kept as they are; {base}', flush=True)
    for n, ratio in enumerate(ratios, 1):
        tried, millimetres = {}, tall / screens[n - 1] * 1000
        for more, name in ((m, k) for m in MORE for k in ('simplify', 'collapse')):
            if more > 1 and (name == 'simplify' or tried.get(name, {}).get('largest_distance_px', PIXELS + 1) <= PIXELS):
                continue
            if more > 1 and total * ratio * more >= .8 * before:            # no longer a level of its own
                continue
            target = int(total * ratio * more) - int(held.sum())
            if name == 'simplify':
                run_toolbox(source, work / name, '--ratio', target / len(moving['at']), '--uv-weight', 10, '--max-error', 1.0)
                at, uv = maker.triangles(work / name / 'simplified.glb')
                points, uvs, faces = at.reshape(-1, 3), uv.reshape(-1, 2), np.arange(at.shape[0] * 3).reshape(-1, 3)
            else:
                try:
                    points, uvs, faces, told = maker.collapse(moving['at'].astype(float), moving['uv'].astype(float), *skin, target, borders, True)
                    if faces is None:                          # the legal end of this mesh lies above the target: as far as it goes
                        points, uvs, faces, told = maker.collapse(moving['at'].astype(float), moving['uv'].astype(float), *skin, told['triangles'], borders, True)
                except ValueError as why:
                    print(f'LOD{n} {name}: {why}', flush=True)
                    continue
            corner, part = corners_of(points, uvs, faces, moving)
            coarse = moving['at'].reshape(-1, 3)[corner]
            wedges, again = np.unique(np.c_[coarse.reshape(-1, 3), moving['uv'].reshape(-1, 2)[corner].reshape(-1, 2)], axis=0, return_inverse=True)
            own, worse = counted((wedges[:, :3], wedges[:, 3:], again.reshape(-1, 3)), work, base)
            far = distances(moving['at'].astype(float), moving['part'], coarse.astype(float), part, len(names))
            lost = [names[i] for i in np.nonzero(np.isinf(far))[0]]
            worst = np.argsort(-np.where(np.isinf(far), 0, far))[:4]
            most = float(far[np.isfinite(far)].max()) * 1000
            tried[name] = {'triangles': int(len(corner) + held.sum()), 'largest_distance_mm': round(most, 2), 'largest_distance_px': round(most / millimetres, 2),
                           'where': {names[i]: round(float(far[i]) * 1000, 1) for i in worst}, 'parts_lost': lost, 'turned_share': against(moving['at'].astype(float), coarse.astype(float), corner), 'more_than_lod0': worse, 'corner': corner, 'part': part}
            print(f'LOD{n} {name} x{more}:', {k: v for k, v in tried[name].items() if k not in ('corner', 'part')}, flush=True)
        above = lambda t: t['triangles'] > 1.1 * MORE[-1] * total * ratio or t['triangles'] >= .9 * before
        best = (chosen or {}).get(n) or min(tried, key=lambda k: (len(tried[k]['parts_lost']), above(tried[k]), tried[k]['turned_share'] > TURNED, len(tried[k]['more_than_lod0']), tried[k]['largest_distance_mm']))
        corner = np.r_[3 * number[tried[best]['corner'] // 3] + tried[best]['corner'] % 3, 3 * np.nonzero(held)[0][:, None] + np.arange(3)]
        part = np.r_[tried[best]['part'], low['part'][held]]
        at, uv = low['at'].reshape(-1, 3)[corner], low['uv'].reshape(-1, 2)[corner]
        np.savez_compressed(out / f'lod{n}.npz', at=at, of=at, uv=uv, corner=corner, part=part, names=np.array(names), up=low['up'], maker=best)
        before = len(corner)
        rows.append({'level': n, 'maker': best, 'triangles': len(corner), 'share': round(len(corner) / total, 4), 'takes_over_at_px': screens[n - 1], 'mm_per_px': round(millimetres, 2), 'parts': len(set(part.tolist())),
                     'makers': {k: {a: b for a, b in v.items() if a not in ('corner', 'part')} for k, v in tried.items()}})
    np.savez_compressed(out / 'lod0.npz', at=low['at'], of=low['at'], uv=low['uv'], corner=np.arange(3 * total).reshape(-1, 3), part=low['part'], names=np.array(names), up=low['up'], maker='low')
    report = {'low': Path(low_file).as_posix(), 'lod0': {'triangles': total, 'parts': len(set(low['part'].tolist())), **base}, 'tall_m': round(tall, 3), 'levels': rows}
    (out / 'levels.json').write_text(json.dumps(report, indent=1), encoding='utf-8')
    for f in sorted(work.rglob('*'), reverse=True):
        f.rmdir() if f.is_dir() else f.unlink()
    work.rmdir()
    for r in rows:
        t = r['makers'][r['maker']]
        print(f'LOD{r["level"]} by {r["maker"]}: {r["triangles"]} triangles ({r["share"]:.3f}), {r["parts"]} of {report["lod0"]["parts"]} parts, at most {t["largest_distance_mm"]} mm away = {t["largest_distance_px"]} pixels where it takes over')
    return report


# ---------------------------------------------------------------- hair

def strips(tri, count):
    """Which strip of two points a row each point belongs to: its number, and the first point of each strip."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    e = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]]])
    own = connected_components(coo_matrix((np.ones(len(e)), e.T), (count, count)), False)[1]
    used = np.unique(tri)
    idle = np.setdiff1d(np.arange(count), used)                # the second point of a closed tip has no triangle: it goes with the point before it
    own[idle] = own[used[np.maximum(np.searchsorted(used, idle) - 1, 0)]]
    own = np.unique(own, return_inverse=True)[1].ravel()
    n = own.max() + 1
    first = np.full(n, count)
    np.minimum.at(first, own, np.arange(count))
    order = np.argsort(first)
    rank = np.empty(n, int)
    rank[order] = np.arange(n)
    return rank[own], first[order]


def thinned(co, tri, share, rows, wide, kind=None, seed=7):
    """An even share of the strips, with a share of their rows and wider: (numbers of the points that stay, their new places, triangles)."""
    own, first = strips(tri, len(co))
    size = np.diff(np.r_[first, len(co)])
    if (np.sort(own) != own).any() or (size % 2).any():
        raise SystemExit('these are not strips of two points a row, one after the other')
    kind = np.zeros(len(first), int) if kind is None else np.unique(kind, return_inverse=True)[1].ravel()
    dice, take = np.random.default_rng(seed).random(len(first)), np.zeros(len(first), bool)
    for k in range(kind.max() + 1):
        of = np.nonzero(kind == k)[0]
        take[of[np.argsort(dice[of])[:max(1, round(len(of) * share))]]] = True
    r, c = np.divmod(tri - first[own[tri[:, 0]]][:, None], 2)
    way = (r[:, 1] - r[:, 0]) * (c[:, 2] - c[:, 0]) - (c[:, 1] - c[:, 0]) * (r[:, 2] - r[:, 0])
    both = (way < 0).any() and (way > 0).any() and 2 * abs(np.sign(way).sum()) < len(way)      # every triangle there twice, once for each side
    turn = np.zeros((len(first), 3), int)                      # one triangle of each strip tells which side the strip looks to
    turn[own[tri[:, 0]]] = tri - first[own[tri[:, 0]]][:, None]
    index, faces, moved, start = [], [], [], 0
    for s in np.nonzero(take)[0]:
        n = size[s] // 2
        stay = np.unique(np.round(np.linspace(0, n - 1, max(2, min(n, round(n * rows))))).astype(int))
        pair = first[s] + stay[:, None] * 2 + np.arange(2)
        middle = co[pair].mean(1, keepdims=True)
        moved.append((middle + (co[pair] - middle) * wide).reshape(-1, 3))
        index.append(pair.ravel())
        row, side = turn[s] // 2, turn[s] % 2                  # rows go one way, the points of a row the other: the sign of the turn in that plane
        a, b = (row[1] - row[0], side[1] - side[0]), (row[2] - row[0], side[2] - side[0])
        two = np.array([[0, 1, 3], [0, 3, 2]]) if a[0] * b[1] - a[1] * b[0] < 0 else np.array([[0, 3, 1], [0, 2, 3]])
        if both:
            two = np.concatenate([two, two[:, ::-1]])
        faces.append((start + 2 * np.arange(len(stay) - 1)[:, None, None] + two).reshape(-1, 3))
        start += 2 * len(stay)
    return np.concatenate(index), np.concatenate(moved), np.concatenate(faces)


def rooted(co, own, first, where, index, moved):
    """From which point each point takes its joints and weights: its own, but at the root of a strip that of the root point of the same region (WHERE, per strip) that lies nearest to
    its new place. A root made wider stands on another place of the skin, and with the weights of its old place it leaves the skin in a pose (mane of the horse in graze, 8 -> 44 mm)."""
    from scipy.spatial import cKDTree
    like, root = index.copy(), index - first[own[index]] < 2
    for k in range(where.max() + 1):
        mine, here = np.nonzero(root & (where[own[index]] == k))[0], first[where == k]
        if len(mine):
            here = np.r_[here, here + 1]
            like[mine] = here[cKDTree(co[here]).query(moved[mine])[1]]
    return like


def cards(file, out, share, rows, wide, without=None):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    with np.load(file, allow_pickle=False) as z:
        co, tri, uv, card, kind, region = z['co'], z['tri'], z['uv'], z['card'], z['kind'], z['region']
    if without:
        stay = region[card] != without
        new = np.cumsum(stay) - 1
        tri = new[tri[stay[tri[:, 0]]]]
        co, uv, card = co[stay], uv[stay], card[stay]
    own, first = strips(tri, len(co))
    where, kind = np.unique(region[card[first]], return_inverse=True)[1].ravel(), kind[card[first]]
    report = {'low': Path(file).as_posix(), 'lod0': {'triangles': len(tri), 'cards': len(kind)}, 'levels': []}
    for n, (s, r, w) in enumerate(zip(share, rows, wide), 1):
        index, moved, faces = thinned(co, tri, s, r, w, kind)
        like = rooted(co, own, first, where, index, moved)
        np.savez_compressed(out / f'lod{n}.npz', at=moved[faces].astype('f4'), of=co[index][faces].astype('f4'), like=co[like][faces].astype('f4'), uv=uv[index][faces].astype('f4'), up='z', maker='cards')
        report['levels'].append({'level': n, 'triangles': len(faces), 'share': round(len(faces) / len(tri), 4), 'cards': len(strips(faces, len(moved))[1]), 'wide': w})
        print(report['levels'][-1])
    (out / 'levels.json').write_text(json.dumps(report, indent=1), encoding='utf-8')
    return report


# ---------------------------------------------------------------- worn

def straightened(at, face, corner, normal, own=60):
    """Normals per corner: LOD0's, but the level's own where LOD0's lies more than AWRY off the triangle. A rim whose normal
    was smoothed over two centimetres would else shade a triangle of ten."""
    size = np.linalg.norm(face, axis=1)
    flat = face / np.maximum(size, 1e-20)[:, None]
    out = normal[corner].astype(float)
    awry = ((out * flat[:, None]).sum(-1) < np.cos(np.radians(AWRY))) & (size > 1e-14)[:, None]
    point = np.unique(np.round(at.reshape(-1, 3), 6), axis=0, return_inverse=True)[1].reshape(-1, 3)
    order = np.argsort(point.ravel(), kind='stable')
    first = np.searchsorted(point.ravel()[order], np.arange(point.max() + 2))
    for f, k in np.argwhere(awry):
        around = order[first[point[f, k]]:first[point[f, k] + 1]] // 3
        alike = around[flat[around] @ flat[f] > np.cos(np.radians(own))]
        out[f, k] = face[alike].sum(0)
    return out / np.maximum(np.linalg.norm(out, axis=-1, keepdims=True), 1e-20), awry


def replaced(doc, blob, put, p, index, moved, faces, normal=None, like=None):
    """The primitive with only these of its points, at these places, with these normals (the tangent turned square to them) and the joints and weights of the points LIKE."""
    import hair_mesh
    at = {}
    for name, a in p['attributes'].items():
        v = moved if name == 'POSITION' else hair_mesh.values(doc, blob, a)[like if like is not None and name.startswith(('JOINTS', 'WEIGHTS')) else index]
        if normal is not None and name == 'NORMAL':
            v = normal
        if normal is not None and name == 'TANGENT':
            t = v[:, :3] - normal * (v[:, :3] * normal).sum(1, keepdims=True)
            v = np.c_[t / np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-20), v[:, 3]]
        whole = name.startswith('JOINTS')
        v = v.astype('<u2' if whole else '<f4')
        at[name] = put.accessor(v, doc['accessors'][a]['type'], 5123 if whole else 5126, **({'min': v.min(0).tolist(), 'max': v.max(0).tolist()} if name == 'POSITION' else {}))
    return {**p, 'attributes': at, 'indices': put.accessor(faces.astype('<u4').ravel(), 'SCALAR', 5125, index=True)}


def side(doc, blob, p):
    """1, or -1 where the normals of a primitive look against its winding (two-sided hair cards may): its levels must keep that, or they are lit from behind."""
    import hair_mesh
    at, normal = (hair_mesh.values(doc, blob, p['attributes'][k]).astype(float) for k in ('POSITION', 'NORMAL'))
    f = hair_mesh.values(doc, blob, p['indices']).reshape(-1, 3)
    return -1. if (np.cross(at[f[:, 1]] - at[f[:, 0]], at[f[:, 2]] - at[f[:, 0]]) * normal[f].sum(1)).sum() < 0 else 1.


def levelled(doc, blob, put, mesh, file):
    """The primitives of a mesh with the triangles of a level file, matched by place. The worn piece may have other UVs than its low (hair moved to its
    half of the atlas, a fringe with a strand map of its own), so the UV only chooses between points on one place; between two normals the one that looks as the triangle does."""
    import hair_mesh
    from scipy.spatial import cKDTree
    with np.load(file, allow_pickle=False) as z:
        at, of, uv, y = z['at'].astype(float), z['of'].astype(float), z['uv'].astype(float), str(z['up']) == 'y'
        like = z['like'].astype(float) if 'like' in z else of   # the place of the point whose weights the corner takes
    if not y:
        at, of, like = up(at), up(of), up(like)
    found, out = [], []
    for p in mesh['primitives']:
        own, look = (hair_mesh.values(doc, blob, p['attributes'][k]).astype(float) for k in ('POSITION', 'TEXCOORD_0'))
        far, near = cKDTree(own).query(of.reshape(-1, 3), k=16, distance_upper_bound=.01)
        other = np.abs(np.r_[look, [[np.inf, np.inf]]][near] - uv.reshape(-1, 1, 2)).max(-1)
        other[~(far <= far[:, :1] + 1e-6)] = np.inf             # only what lies on the same place
        found.append((far[:, 0].reshape(-1, 3).max(1), other.min(1).reshape(-1, 3).max(1), other.reshape(-1, 3, 16), near.reshape(-1, 3, 16)))
    best = np.min([f[0] for f in found], 0)
    if best.max() > NEAR:
        raise SystemExit(f'{file}: {int((best > NEAR).sum())} triangles of the level are not on this mesh (off by {best.max():.5f}): the level belongs to another low')
    face = np.cross(of[:, 1] - of[:, 0], of[:, 2] - of[:, 0])
    whose = np.argmin([np.where(far <= best + 1e-6, other, np.inf) for far, other, *_ in found], 0)
    for k, (p, (_, _, other, near)) in enumerate(zip(mesh['primitives'], found)):
        mine = whose == k
        if not mine.any():
            continue
        other, near = other[mine], near[mine]
        normal = hair_mesh.values(doc, blob, p['attributes']['NORMAL'])
        way = side(doc, blob, p)
        facing = way * (normal[np.minimum(near, len(normal) - 1)] * face[mine][:, None, None]).sum(-1)
        pick = np.where(other <= other.min(-1, keepdims=True) + 1e-6, facing, -np.inf).argmax(-1)
        corner = np.take_along_axis(near, pick[..., None], -1)[..., 0]
        stands = at[mine]
        turned, awry = straightened(stands, way * np.cross(stands[:, 1] - stands[:, 0], stands[:, 2] - stands[:, 0]), corner, normal)
        held, other = corner.ravel().copy(), (like[mine] != of[mine]).any(-1).ravel()
        if other.any():
            far, near = cKDTree(hair_mesh.values(doc, blob, p['attributes']['POSITION']).astype(float)).query(like[mine].reshape(-1, 3)[other])
            held[other] = np.where(far <= NEAR, near, held[other])
        key = np.c_[corner.ravel(), held, np.where(awry.ravel()[:, None], np.round(turned.reshape(-1, 3) * 1000), 0)]
        first, faces = np.unique(key, axis=0, return_index=True, return_inverse=True)[1:]
        index, faces = corner.ravel()[first], faces.ravel()
        moved = hair_mesh.values(doc, blob, p['attributes']['POSITION'])[index].astype(float)
        moved[faces.ravel()] += (at[mine] - of[mine]).reshape(-1, 3)
        out.append(replaced(doc, blob, put, p, index, moved, faces.reshape(-1, 3), turned.reshape(-1, 3)[first], held[first]))
    return {**mesh, 'primitives': out}


def own_level(doc, put, mesh, node, file):
    """A level that was grown for itself (cards of the hair tool with their own bones), in the material of LOD0."""
    with np.load(file, allow_pickle=False) as z:
        c = {k: z[k] for k in ('co', 'nor', 'tan', 'uv', 'tri', 'joints', 'weights', 'bones')}
    order = [doc['nodes'][j]['name'] for j in doc['skins'][node['skin']]['joints']]
    number = np.array([order.index(b) if b in order else -1 for b in map(str, c['bones'])])
    if (number[c['joints'][c['weights'] > 0]] < 0).any():
        raise SystemExit(f'{file}: bones that the model does not have')
    co = up(c['co']).astype('<f4')
    at = {'POSITION': put.accessor(co, 'VEC3', 5126, min=co.min(0).tolist(), max=co.max(0).tolist()), 'NORMAL': put.accessor(up(c['nor']).astype('<f4'), 'VEC3', 5126),
          'TANGENT': put.accessor(np.c_[up(c['tan'][:, :3]), c['tan'][:, 3:]].astype('<f4'), 'VEC4', 5126), 'TEXCOORD_0': put.accessor(c['uv'].astype('<f4'), 'VEC2', 5126),
          'JOINTS_0': put.accessor(np.where(c['weights'] > 0, number[c['joints']], 0).astype('<u2'), 'VEC4', 5123), 'WEIGHTS_0': put.accessor(c['weights'].astype('<f4'), 'VEC4', 5126)}
    p = mesh['primitives'][0]
    return {**mesh, 'primitives': [{**p, 'attributes': at, 'indices': put.accessor(c['tri'].astype('<u4').ravel(), 'SCALAR', 5125, index=True)}]}


def packed(doc, blob):
    """Only what something still uses: meshes, materials, pictures, accessors, views (the numbers of the nodes stay, so skins and clips do)."""
    def keep(kind, used):
        doc[kind] = [doc[kind][o] for o in sorted(used)]
        return {o: i for i, o in enumerate(sorted(used))}

    def textures(m):
        for k, v in m.items():
            if isinstance(v, dict):
                if k.endswith('Texture') and 'index' in v:
                    yield v
                else:
                    yield from textures(v)
    new = keep('meshes', {n['mesh'] for n in doc['nodes'] if 'mesh' in n})
    for n in doc['nodes']:
        if 'mesh' in n:
            n['mesh'] = new[n['mesh']]
    parts = [p for m in doc['meshes'] for p in m['primitives']]
    if doc.get('materials'):
        new = keep('materials', {p['material'] for p in parts if 'material' in p})
        for p in parts:
            if 'material' in p:
                p['material'] = new[p['material']]
    if doc.get('textures'):
        uses = [u for m in doc['materials'] for u in textures(m)]
        new = keep('textures', {u['index'] for u in uses})
        for u in uses:
            u['index'] = new[u['index']]
        new = keep('images', {t['source'] for t in doc['textures']})
        for t in doc['textures']:
            t['source'] = new[t['source']]
    holders = [(p['attributes'], k) for p in parts for k in p['attributes']] + [(p, 'indices') for p in parts] + [(s, 'inverseBindMatrices') for s in doc.get('skins', []) if 'inverseBindMatrices' in s]
    holders += [(s, k) for a in doc.get('animations', []) for s in a['samplers'] for k in ('input', 'output')]
    new = keep('accessors', {h[k] for h, k in holders})
    for h, k in holders:
        h[k] = new[h[k]]
    holders = [h for h in (*doc['accessors'], *doc.get('images', [])) if 'bufferView' in h]
    new, out = keep('bufferViews', {h['bufferView'] for h in holders}), bytearray()
    for h in holders:
        h['bufferView'] = new[h['bufferView']]
    for v in doc['bufferViews']:
        out += b'\0' * (-len(out) % 4)
        at, v['byteOffset'] = v.get('byteOffset', 0), len(out)
        out += memoryview(blob)[at:at + v['byteLength']]
    return doc, out


def wear(worn, spec, levels=(1, 2, 3), out=None, loose=False):
    """WORN-LOD1.glb ... beside WORN.glb, or OUT-LOD1.glb ...; level 0 is LOD0 with only the nodes that the spec names; the report counts the triangles of every node at every level.
    loose: a node whose levels are not there or are of another low stays whole at every level, and that is said; else it is an error."""
    sys.path.insert(0, str(ROOT / 'Pipeline/panel'))
    import hair_mesh
    worn, report = Path(worn), {}
    if not isinstance(spec, dict):
        spec = json.loads(Path(spec).read_text(encoding='utf-8'))
    text, blob = hair_mesh.read(worn)
    text = json.dumps(text)
    triangles = lambda doc, n: sum(doc['accessors'][p['indices']]['count'] for p in doc['meshes'][n['mesh']]['primitives']) // 3
    for n in levels:
        doc = json.loads(text)
        put, gone = hair_mesh.Adder(doc, bytearray(blob)), []
        for node in doc['nodes']:
            if 'mesh' not in node:
                continue
            name = node['name']
            key = name if name in spec else f'{name} {node.get("extras", {}).get("label")}'       # the piece worn from the start carries only its choice
            if key not in spec and '*' not in spec:
                raise SystemExit(f'{worn.name}: no levels named for the node {key}')
            how, mesh, before = spec.get(key, spec.get('*')), json.loads(json.dumps(doc['meshes'][node['mesh']])), triangles(doc, node)
            if not n:
                pass
            elif isinstance(how, dict) and 'thin' in how:
                how = how['thin'][n - 1] if n <= len(how['thin']) else None
                if how:
                    p = mesh['primitives'][0]
                    co = hair_mesh.values(doc, put.blob, p['attributes']['POSITION']).astype(float)
                    index, moved, faces = thinned(co, hair_mesh.values(doc, put.blob, p['indices']).reshape(-1, 3).astype(int), how[0], how[2] if len(how) > 2 else 1., how[1])
                    mesh['primitives'] = [replaced(doc, put.blob, put, p, index, moved, faces)]
            elif how:
                try:
                    if isinstance(how, dict) and 'other' in how:
                        mesh = own_level(doc, put, mesh, node, ROOT / how['other'] / f'lod{n}.npz')
                    else:
                        mesh = levelled(doc, put.blob, put, mesh, ROOT / (how['cards'] if isinstance(how, dict) else how) / f'lod{n}.npz')
                except (OSError, SystemExit) as why:
                    if not loose:
                        raise
                    print(f'WHOLE AT LOD{n}: {key}: {why}', flush=True)
            if how:
                doc['meshes'].append(mesh)
                node['mesh'] = len(doc['meshes']) - 1
            else:
                gone.append(node)
            report.setdefault(key, [before]).append(triangles(doc, node) if how else 0)
        for node in gone:
            for k in ('mesh', 'skin'):
                node.pop(k, None)
        to = Path(out or worn.with_suffix(''))
        to = to.with_name(f'{to.name}-LOD{n}.glb')
        doc, data = packed(doc, put.blob)
        hair_mesh.write(to, doc, data)
        print(to.name, f'{to.stat().st_size / 1e6:.0f} MB', flush=True)
    for k, v in report.items():
        print(f'{k}:', ' / '.join(map(str, v)))
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest='do', required=True)
    a = s.add_parser('make')
    a.add_argument('low'), a.add_argument('out'), a.add_argument('--weights'), a.add_argument('--class', dest='kind', choices=CLASSES, default='creature')
    a.add_argument('--ratios', type=float, nargs='+'), a.add_argument('--keep', nargs='*', default=()), a.add_argument('--tall', type=float)
    a.add_argument('--screens', type=int, nargs='+', default=SCREENS), a.add_argument('--maker', nargs='*', default=())
    a = s.add_parser('cards')
    a.add_argument('low'), a.add_argument('out'), a.add_argument('--share', type=float, nargs='+', default=(.5, .3, .17)), a.add_argument('--rows', type=float, nargs='+', default=(.8, .5, .35))
    a.add_argument('--wide', type=float, nargs='+', default=(1.45, 2., 2.9)), a.add_argument('--without')
    a = s.add_parser('wear')
    a.add_argument('worn'), a.add_argument('spec'), a.add_argument('--levels', type=int, nargs='+', default=(1, 2, 3)), a.add_argument('--out')
    a = p.parse_args()
    light()
    if a.do == 'make':
        make(a.low, a.out, a.weights, a.ratios or CLASSES[a.kind], a.keep, a.tall, a.screens, {int(m.split('=')[0]): m.split('=')[1] for m in a.maker}, a.kind != 'creature')
    elif a.do == 'cards':
        cards(a.low, a.out, a.share, a.rows, a.wide, a.without)
    else:
        wear(a.worn, a.spec, a.levels, a.out)


if __name__ == '__main__':
    main()
