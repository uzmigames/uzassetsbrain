"""The low (and the high) of a scene as the arrays that gate_prepaint.py reads. No Blender.

    python prepaint_mesh.py --low low.blend[:Object] [--high high.blend[:Object]] --output DIR [--uv LAYER]

A scene is a .blend, a .uzsource or an .fbx; it is only read. The object may be left out when the scene has one mesh.
DIR/mesh.npz: points in metres, triangles, UV, normals, MikkTSpace tangents and their side per corner, the faces the triangles came
from, slots, weights (vg_*) and numbers (attr_*). DIR/high-mesh.npz is the same without UV, normals and tangents.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scene'))
import fbx  # noqa: E402
import toolbox  # noqa: E402
import uzsource  # noqa: E402


def unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-30)


def read(source, work):
    """The one mesh of `source`: a scene, or a scene and an object with a colon between."""
    path, name = Path(source), None
    if not path.is_file():
        path, name = Path(source.rpartition(':')[0]), source.rpartition(':')[2]
    if not path.is_file():
        raise FileNotFoundError(source)
    work.mkdir()
    if path.suffix.lower() == '.fbx':
        fbx.run([toolbox.program('import.fbx'), 'op', 'import.fbx', path.resolve(), '--output-dir', work / 'read'], f'import.fbx {path.name}')
        scene = uzsource.read(next((work / 'read').glob('*.uzsource')))
    else:
        scene = fbx.load(path, work)
    found = [m for m in scene['meshes'] if name in (None, m.get('node'), m['name'])]
    if len(found) != 1:
        raise ValueError(f'{source}: {len(found)} meshes, one is needed; there are {[m.get("node", m["name"]) for m in scene["meshes"]]}')
    named = {found[0]['name'], found[0].get('node')}
    left = [x for x in scene.get('not_carried', []) if any(n and n in json.dumps(x, ensure_ascii=False) for n in named)]
    if left:
        raise ValueError(f'{source}: the mesh is not what the scene shows, apply it first: {left}')
    return found[0], [b['name'] for b in scene.get('bones', [])]


def corners_of(mesh):
    """T x 3 places in `corners`, and the face of each triangle. Quads are cut from the first corner to the third, or the other way where that would fold them."""
    size = np.asarray(mesh.get('face_sizes', np.full(len(mesh['corners']) // 3, 3)), np.int64)
    if ((size < 3) | (size > 4)).any():
        raise ValueError(f'{mesh["name"]}: {int((size > 4).sum())} faces with more than four corners; cut them into triangles in the scene')
    first = np.cumsum(size) - size
    face = np.repeat(np.arange(len(size)), size - 2)
    second = np.r_[False, face[1:] == face[:-1]]
    k = first[face]
    out = np.stack([k, k + 1 + second, k + 2 + second], 1)
    quad = np.flatnonzero(size == 4)
    if len(quad):
        p = np.asarray(mesh['positions'])[np.asarray(mesh['corners'])[first[quad][:, None] + np.arange(4)]]
        d = p - p[:, :1]
        folds = (np.cross(d[:, 1], d[:, 2]) * np.cross(d[:, 3], d[:, 2])).sum(1) > 0
        at, f = np.searchsorted(face, quad[folds]), first[quad[folds]]
        out[at], out[at + 1] = np.stack([f, f + 1, f + 3], 1), np.stack([f + 1, f + 2, f + 3], 1)
    return out, face


def tangents(mesh, uv, normals, work):
    """MikkTSpace as every map of ours is baked with: written into an FBX by the toolbox and read back, one row (direction, side) per corner."""
    scene = {'schema': 'uzasset.source/2', 'name': 'low', 'units': 'metres', 'frame': 'z_up', 'materials': [], 'bones': [], 'clips': [],
             'meshes': [{'name': 'low', 'node': 'low', 'positions': mesh['positions'], 'corners': mesh['corners'], 'face_sizes': mesh['face_sizes'],
                         'corner_normals': normals, 'uv': [{'name': 'UV', 'values': uv}]}]}
    fbx.write(scene, work / 'low.fbx', '--metres', '--tangents')
    fbx.run([toolbox.program('import.fbx'), 'op', 'import.fbx', work / 'low.fbx', '--output-dir', work / 'back'], 'import.fbx low.fbx')
    back = uzsource.read(next((work / 'back').glob('*.uzsource')))['meshes'][0]
    if not np.array_equal(back['corners'], mesh['corners']):
        raise RuntimeError(f'{mesh["name"]}: the corners came back in another order')
    return np.asarray(back['corner_tangents'])


def arrays(mesh, bones, work, layer=None, geometry_only=False):
    triangle, face = corners_of(mesh)
    corners = np.asarray(mesh['corners'], np.int64)
    vertices = np.asarray(mesh['positions'], np.float64)
    indices = corners[triangle].astype(np.int32)
    slots = np.asarray(mesh.get('face_materials', np.zeros(face[-1] + 1)), np.int32)
    out = dict(vertices=vertices, indices=indices, object=np.array(mesh.get('node', mesh['name'])), polygon_indices=face.astype(np.int32), material_slots=slots[face])
    state = dict(object=str(out['object']), vertices=len(vertices), triangles=len(indices),
                 geometry_sha256=hashlib.sha256(vertices.astype('<f8').tobytes() + indices.astype('<i4').tobytes()).hexdigest(),
                 hash_contract='world vertices in metres float64-le + triangle vertices int32-le')
    if not geometry_only:
        layers = {x['name']: np.asarray(x['values'], np.float64) for x in mesh.get('uv', [])}
        if layer is None and len(layers) == 1:
            layer = next(iter(layers))
        if layer not in layers:
            raise ValueError(f'{mesh["name"]}: name the UV layer with --uv; there are {list(layers)}')
        uv = layers[layer]
        normals = unit(np.asarray(mesh['corner_normals'] if mesh.get('corner_normals') is not None else np.asarray(mesh['vertex_normals'])[corners], np.float64))
        t = tangents(mesh, uv, normals, work)[triangle]
        n = normals[triangle]
        flat = t[..., :3] - n * (n * t[..., :3]).sum(-1, keepdims=True)
        out.update(uv=uv[triangle], normals=n, tangents=unit(flat), bitangent_sign=t[..., 3], basis=np.array('MikkTSpace'))
        state.update(uv_map=layer, uv_sha256=hashlib.sha256(uv.astype('<f4').tobytes()).hexdigest(), uv_hash_contract='corner UV float32-le')
    if skin := mesh.get('skin'):
        point = np.repeat(np.arange(len(vertices)), np.diff(np.asarray(skin['offsets'], np.int64)))
        for bone in np.unique(skin['bones']):
            values, mine = np.zeros(len(vertices)), skin['bones'] == bone
            values[point[mine]] = skin['weights'][mine]
            out['vg_' + bones[bone]] = values
    for a in mesh.get('attributes', []):
        values = np.asarray(a['values'])
        if values.ndim == 1:
            out['attr_' + a['name']] = values[face] if a['domain'] == 'face' else values[indices].mean(axis=1)
    return out, state


def make(low, output, high=None, layer=None):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    for source, name in [(low, 'mesh')] + ([(high, 'high-mesh')] if high else []):
        with toolbox.working(output / name) as work:
            mesh, bones = read(str(source), work / 'scene')
            mesh.setdefault('face_sizes', np.full(len(mesh['corners']) // 3, 3, np.uint32))
            made, state = arrays(mesh, bones, work, layer, geometry_only=name == 'high-mesh')
        np.savez_compressed(output / f'{name}.npz', **made)
        (output / f'{name}-state.json').write_text(json.dumps(state, indent=2), encoding='utf-8')
        print(f'{name}.npz: {state["object"]}, {state["triangles"]} triangles')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--low', required=True)
    p.add_argument('--high')
    p.add_argument('--output', required=True)
    p.add_argument('--uv', help='the UV layer, when the low has more than one')
    a = p.parse_args()
    make(a.low, a.output, a.high, a.uv)
