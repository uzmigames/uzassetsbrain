"""python Pipeline/creature/glb_arrays.py IN.glb OUT.npz HEIGHT_M: the largest mesh of a GLB as `co` (metres, Z up, centred, HEIGHT_M high) and `tri`; vertices at one place welded. Numpy, no Blender; takes the place of glb2npz.py."""
import sys

import numpy as np

from eyes import TO_GLB, load, turned, values


def placed(doc):
    """(the mesh, its matrix) of every object with a mesh."""
    def walk(i, above):
        n = doc['nodes'][i]
        here = np.eye(4)
        if 'matrix' in n:
            here = np.array(n['matrix'], float).reshape(4, 4).T
        else:
            here[:3, :3] = turned(n.get('rotation', [0, 0, 0, 1])) * n.get('scale', [1, 1, 1])
            here[:3, 3] = n.get('translation', [0, 0, 0])
        here = above @ here
        if 'mesh' in n:
            yield doc['meshes'][n['mesh']], here
        for c in n.get('children', []):
            yield from walk(c, here)

    for i in doc['scenes'][doc.get('scene', 0)]['nodes']:
        yield from walk(i, np.eye(4))


def meshes(doc, blob):
    """(points in place, Z up; triangles) of every object with a mesh."""
    for mesh, here in placed(doc):
        points, corners, count = [], [], 0
        for part in mesh['primitives']:
            if part.get('mode', 4) != 4:
                raise SystemExit('only triangles are read here')
            p = values(doc, blob, part['attributes']['POSITION']).astype(float)
            t = values(doc, blob, part['indices']).reshape(-1, 3).astype(np.int64) if 'indices' in part else np.arange(len(p)).reshape(-1, 3)
            points.append(p)
            corners.append(t + count)
            count += len(p)
        yield (np.concatenate(points) @ here[:3, :3].T + here[:3, 3]) @ TO_GLB, np.concatenate(corners)


def arrays(v, t, height):
    """Centred, scaled to the height, welded to a tenth of a micrometre, without triangles that the welding closed."""
    v = (v - (v.max(0) + v.min(0)) / 2) * (height / np.ptp(v[:, 2]))
    _, first, place = np.unique(np.round(v, 7), axis=0, return_index=True, return_inverse=True)
    t = place.reshape(-1)[t]
    return v[first], t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]


def main():
    source, out, height = sys.argv[1:]
    found = max(meshes(*load(source)), key=lambda m: len(m[1]), default=None)
    if found is None:
        raise SystemExit(f'{source}: no mesh in it')
    v, t = arrays(*found, float(height))
    np.savez(out, co=v, tri=t)
    print('NPZ', len(v), len(t), np.ptp(v, 0).round(3))


if __name__ == '__main__':
    main()
