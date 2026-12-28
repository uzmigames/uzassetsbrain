"""The meshes of a prop as FBX, written by UzToolbox:   python prop_fbx.py PROP_DIR NAME [low | high OUT_DIR]          (prop_bake.py, prop_paint.py and prop_final.py call the functions)
work/low.fbx (one material, UV of packed.npz) and work/high.fbx (one material per region, in the colour of the legend, which the ID bake reads).
`high OUT_DIR` writes only OUT_DIR/<Name>_High.fbx, for the delivery."""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scene'))
import fbx  # noqa: E402


def smooth(v, f):
    """The normal of every point: that of its faces, each by the angle it has at the point."""
    q = v[f]
    face = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    face /= np.maximum(np.linalg.norm(face, axis=1, keepdims=True), 1e-30)
    out = np.zeros_like(v)
    for k in range(3):
        a, b = q[:, (k + 1) % 3] - q[:, k], q[:, (k + 2) % 3] - q[:, k]
        angle = np.arctan2(np.linalg.norm(np.cross(a, b), axis=1), np.einsum('ij,ij->i', a, b))
        for c in range(3):
            out[:, c] += np.bincount(f[:, k], angle * face[:, c], len(v))
    size = np.linalg.norm(out, axis=1, keepdims=True)
    return np.where(size > 1e-12, out / np.maximum(size, 1e-30), [0, 0, 1.])


def mesh(name, v, f, uv=None, region=None, slots=1):
    """One mesh of a scene, smooth over all its points."""
    v, f = v.astype(np.float64), f.astype(np.int32)
    assert ((f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 2] != f[:, 0])).all(), (name, 'a triangle names one point twice')
    assert len(np.unique(np.sort(f, 1), axis=0)) == len(f), (name, 'a triangle is there twice')
    out = {'name': name, 'positions': v, 'face_sizes': np.full(len(f), 3, np.int32), 'corners': f.ravel(), 'corner_normals': smooth(v, f)[f.ravel()],
           'materials': list(range(slots)), 'face_materials': np.zeros(len(f), np.int32) if region is None else region.astype(np.int32)}
    if uv is not None:
        out['uv'] = [{'name': 'UVMap', 'values': uv.reshape(-1, 2).astype(np.float32)}]
    return out


def scene(name, materials, meshes):
    return {'schema': 'uzasset.source/2', 'units': 'metres', 'frame': 'z_up', 'name': name, 'materials': materials, 'bones': [], 'meshes': meshes, 'clips': []}


def low(D, name):
    """work/low.fbx, the mesh that the bake and the project of UzPainter open."""
    out = Path(D) / 'work/low.fbx'
    out.parent.mkdir(exist_ok=True)
    with np.load(Path(D) / 'packed.npz') as p:
        fbx.write(scene('low', [{'name': name, 'base_color': [200 / 255] * 3}], [mesh('low', p['co'], p['tri'], p['uv'])]), out, '--metres')
    return out


def high(D, out, tag='high'):
    """The high with one material per region."""
    D = Path(D)
    legend = json.loads((D / 'regions/legend.json').read_text())['layers']
    with np.load(D / 'high.npz') as h:
        body = mesh(tag, h['v'], h['f'], None, np.load(D / 'regions/labels.npy'), len(legend))
    fbx.write(scene(tag, [{'name': m['material'], 'base_color': [k / 255 for k in m['rgb']]} for m in legend], [body]), out, '--metres')
    return Path(out)


if __name__ == '__main__':
    home, piece, *only = sys.argv[1:]
    if only[:1] != ['high']:
        print('PROP_FBX', low(home, piece))
    if only != ['low']:
        print('PROP_FBX', high(home, Path(only[1]) / f'{piece}_High.fbx', f'{piece}_High') if only else high(home, Path(home) / 'work/high.fbx'))
