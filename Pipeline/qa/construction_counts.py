"""python Pipeline/qa/construction_counts.py FILE OUT.json
The construction of a high or a low by numbers, read only (Docs/Rules/References-and-High.md: count it on the high AND on the low): connected parts, and the separate sections that a level cuts at 14 fractions
of the height (fingers, toes, legs, horns), each with its perimeter in mm and the x of its centre in m. A section under 3 mm of perimeter is a crumb and left out.
FILE: arrays (.npz with V and T, or co and tri; metres, Z up), a .uzsource, or a .blend, which UzToolbox reads as it is stored, without modifiers. All objects in it are counted together.
`run.py count` starts it; finalize.py takes `counts` from here. Numpy, no Blender; takes the place of construction_counts_blender.py, which stays for the scripts that run inside Blender."""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

FRACTIONS = (.03, .06, .1, .14, .18, .22, .26, .3, .35, .4, .5, .6, .75, .9)       # the same as COUNT_FRACTIONS of the old script, which check_low.py reads


def sections(co, tri, low, high, z):
    """(perimeter in mm, centre x in m) of every separate outline that the level `z` cuts, from left to right. `low`, `high`: the ends of every triangle in height."""
    cut = tri[(low <= z) & (high > z)]
    if not len(cut):
        return []
    a, b = cut, np.roll(cut, -1, 1)                     # its three edges; two of them cross the level
    over = co[:, 2] > z
    first, second = np.argsort(over[a] == over[b], axis=1, kind='stable')[:, :2].T
    row, ends, points = np.arange(len(cut)), [], []
    for k in (first, second):
        p, q = np.minimum(a[row, k], b[row, k]), np.maximum(a[row, k], b[row, k])
        ends.append(p * len(co) + q)                    # the edge is the name of the point on it
        points.append(co[p] + ((z - co[p, 2]) / (co[q, 2] - co[p, 2]))[:, None] * (co[q] - co[p]))
    names, at = np.unique(np.concatenate(ends), return_inverse=True)
    at = at.reshape(2, -1)
    n, label = connected_components(coo_matrix((np.ones(len(cut)), at), (len(names),) * 2), directed=False)
    label = label[at[0]]
    around = np.bincount(label, np.linalg.norm(points[0] - points[1], axis=1), n) * 1000
    middle = np.bincount(label, points[0][:, 0], n) / np.bincount(label, minlength=n)
    return sorted(((p, x) for p, x in zip(around.tolist(), middle.tolist()) if p > 3), key=lambda s: s[1])      # under 3 mm it is a crumb


def counts(co, tri):
    """Connected parts, and the separate sections at fractions of the height."""
    parts = connected_components(coo_matrix((np.ones(2 * len(tri), np.int8), (tri[:, :2].T.ravel(), tri[:, 1:].T.ravel())), (len(co),) * 2), directed=False)[0]
    height = co[:, 2][tri]
    low, high, bottom, size = height.min(1), height.max(1), co[:, 2].min(), np.ptp(co[:, 2])
    slices = []
    for f in FRACTIONS:
        z = float(bottom + f * size)
        found = sections(co, tri, low, high, float(np.float32(z)))      # as exact as the points: many can lie on the level itself
        slices.append({'fraction': f, 'z_m': round(z, 4), 'sections': len(found), 'perimeters_mm': [round(p, 1) for p, _ in found], 'centres_x_m': [round(x, 4) for _, x in found]})
    return {'method': 'triangles cut per horizontal slice + connected parts; read only', 'connected_parts': int(parts), 'slices': slices}


def triangles(corners, sizes):
    """Faces with any number of corners as triangles, each from its first corner."""
    corners, sizes = np.asarray(corners, np.int64), np.asarray(sizes, np.int64)
    many = sizes - 2
    start = np.repeat(np.cumsum(sizes) - sizes, many)
    step = np.arange(many.sum()) - np.repeat(np.cumsum(many) - many, many)
    return corners[np.stack([start, start + step + 1, start + step + 2], 1)]


def read(path, work):
    """Points (metres, in the world, as exact as they are stored) and triangles of everything in the file, and the number of faces of each object."""
    path = Path(path)
    if path.suffix == '.npz':
        z = np.load(path)
        co, tri = (z['V'], z['T']) if 'V' in z.files else (z['co'], z['tri'])
        found = [(path.stem, co, tri, len(tri))]
    else:
        import fbx
        found = []
        for m in fbx.load(path, work)['meshes']:
            sizes = m.get('face_sizes')
            tri = np.reshape(m['corners'], (-1, 3)) if sizes is None else triangles(m['corners'], sizes)
            found.append((m.get('node', m['name']), m['positions'], tri, len(tri) if sizes is None else len(sizes)))
    before = np.cumsum([0] + [len(co) for _, co, _, _ in found])
    return (np.concatenate([np.asarray(co, np.float32) for _, co, _, _ in found]).astype(float),
            np.concatenate([np.asarray(tri, np.int64) + n for (_, _, tri, _), n in zip(found, before)]), {name: faces for name, _, _, faces in found})


VIEWS = {'front': (0, -1, 0), 'back': (0, 1, 0), 'three_quarter': (1, -1, 0)}      # toward the viewer: the turnaround of a low


def count_drops(high, low):
    """Heights (as fractions) where the low has fewer separate sections than the high (a count that drops between high and low fails the gate)."""
    by_fraction = {s['fraction']: s['sections'] for s in low['slices']}
    return [s['fraction'] for s in high['slices'] if by_fraction.get(s['fraction'], 0) < s['sections']]


def main():
    source, out = sys.argv[1:]
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scene'))
    import toolbox
    with toolbox.working(out) as work:
        co, tri, objects = read(source, work)
    found = {**counts(co, tri), 'blend': source, 'objects': objects}
    Path(out).write_text(json.dumps(found, indent=1), encoding='utf-8')
    print('CONSTRUCTION_COUNTS', json.dumps({'parts': found['connected_parts'], 'sections': [(s['fraction'], s['sections']) for s in found['slices']]}))


if __name__ == '__main__':
    main()
