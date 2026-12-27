"""python to_fbx.py PROJECT_DIR OUT_DIR NAME ...     (called by make.py)
PROJECT_DIR/<Name>.npz -> OUT_DIR/SM_<Name>.fbx: its levels under one group of levels of detail, four UV sets (picture, free for baked light, sway, leaf), the shading of the crown as vertex colour, its own normals kept."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scene'))
import fbx  # noqa: E402


def eight_bits(linear):
    """The shading as an engine keeps it, 8 bits along the curve of sRGB, as linear numbers again."""
    x = np.clip(linear, 0, 1).astype(np.float64)
    curve = np.round(np.where(x <= .0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - .055) * 255) / 255
    return np.where(curve <= .04045, curve / 12.92, ((curve + .055) / 1.055) ** 2.4)


def plant(z, name):
    """The scene of a plant from its levels (the .npz of make.py)."""
    flip = lambda a: np.c_[a[:, 0], 1 - a[:, 1]]                             # noqa: E731    V from the bottom, as the scene has it
    meshes = []
    for i in range(int(z['levels'])):
        v, f = z[f'v{i}'], z[f'f{i}']
        corner, n = f.ravel(), z[f'n{i}'].astype(np.float64)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        grey = np.repeat(eight_bits(z[f'grey{i}'].reshape(-1, 1)), 4, 1)
        grey[:, 3] = 1
        sets = (('UVMap', flip(z[f'uv{i}'])), ('Light', np.zeros((len(v), 2))), ('Sway', flip(z[f'sway{i}'])), ('Leaf', flip(z[f'leaf{i}'])))
        meshes.append({'name': f'{name}_LOD{i}', 'positions': v.astype(np.float64), 'face_sizes': np.full(len(f), 3, np.int32), 'corners': corner.astype(np.int32), 'corner_normals': n[corner],
                       'uv': [{'name': t, 'values': a[corner].astype(np.float32)} for t, a in sets], 'colors': [{'name': 'Col', 'values': grey[corner]}],
                       'materials': list(range(len(z['slots']))), 'face_materials': z[f'm{i}'].astype(np.int32)})
    return {'schema': 'uzasset.source/2', 'units': 'metres', 'frame': 'z_up', 'name': f'SM_{name}', 'materials': [{'name': str(s), 'base_color': [.8, .8, .8]} for s in z['slots']], 'bones': [], 'meshes': meshes, 'clips': []}


def one(source, out, name):
    with np.load(Path(source) / f'{name}.npz') as z:
        fbx.write(plant(z, name), Path(out) / f'SM_{name}.fbx', '--metres', '--levels')


def main():
    source, out, *names = sys.argv[1:]
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda name: one(source, out, name), names))
    print('FBX', len(names), 'written')


if __name__ == '__main__':
    main()
