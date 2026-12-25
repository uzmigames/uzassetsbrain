"""A generated piece of a map as UzCatalog shows it when it is looked at alone: its whole high, its low, its painted low, each a GLB of its own ("Steps of a map" in README.md).

  python Pipeline/panel/piece_look.py Environments/Village/Props/WallA High

In a scene the pieces are drawn lighter (a wall with 9,000 of its 1.5 million triangles); looked at alone, a piece shows its real result.

looks() says which of them a piece has and where they lie, for the list of portal.py: standard library only. UzCatalog asks for the file itself the first time it is looked at. It is kept by
the name and time of what it is made of; the ones before it go. A delivered piece is shown by its own GLB: nothing is made for it.
"""
import argparse
import hashlib
import json
import os
import struct
import time
from pathlib import Path

import map_steps

KEPT = Path(__file__).resolve().parent / 'cache/pieces'
DAYS = 3             # that a file nobody has looked at again is kept
CLAY = .32           # the grey of an unpainted model in the catalogue


def looks(own):
    """{High, Low, Painted: (its file, what that is made of)} of the piece in the folder `own`, and the one to begin with: the state its scene shows (map_steps.newest()),
    so the high until its relief is on the low."""
    own = Path(own)
    name, work, done, out = own.name, own / 'Project', map_steps.proofs(own.name, own.parent), {}
    low, glb = work / 'packed.npz', own / f'Final/SM_{name}.glb'
    if 'high' in done:
        out['High'] = [work / 'high.npz']
    if 'low_uv' in done:
        out['Low'] = [low, *(sorted((work / 'maps').glob('*_Normal.png')) if 'bake' in done else [])]
    if ('paint' in done or 'final' in done) and map_steps.when(glb) > done.get('paint', 0):
        out['Painted'] = [glb]
    elif 'paint' in done and 'low_uv' in done:
        out['Painted'] = [low, *map_steps.files(str(work / 'paint/out'))]
    first = next((k for k in ('Painted', 'Low' if 'bake' in done else 'High', 'Low') if k in out), '')
    return {look: (made_of[0] if made_of[0] == glb else kept(own, look, made_of), made_of) for look, made_of in out.items()}, first


def kept(own, look, made_of):
    parts = [f'{f.name}:{map_steps.when(f)}' for f in [*made_of, Path(__file__)]]
    return KEPT / f'{own.parents[1].name.replace(" ", "")}-{own.name}-{look}-{hashlib.sha1("|".join(parts).encode()).hexdigest()[:12]}.glb'


def normals(v, f):
    """The mean of the faces round each point, weighted by their angle there."""
    import numpy as np
    unit = lambda a: a / np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-20)   # noqa: E731
    sides = [unit(v[f[:, (k + 1) % 3]] - v[f[:, k]]) for k in range(3)]
    face, out = unit(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])), np.zeros((len(v), 3))
    for k in range(3):
        angle = np.arccos(np.clip(-(sides[k] * sides[k - 1]).sum(1), -1, 1))
        out += np.stack([np.bincount(f[:, k], face[:, a] * angle, len(v)) for a in range(3)], 1)
    return unit(out)


def write(out, look, made_of):
    """The mesh with every triangle it has, and its maps as they are."""
    import numpy as np
    with np.load(made_of[0]) as z:
        v, f = (z['co'], z['tri']) if 'tri' in z.files else (z['v'], z['f'])
        layout = z['uv'] if look != 'High' else None
    v = v.astype(float)
    n, uv = normals(v, f), None
    if layout is not None:
        from props_scene import corners
        of, uv, f = corners(v, f, layout)
        v, n = v[of], n[of]
    data, views, accessors = bytearray(), [], []

    def view(raw):
        data.extend(b'\0' * (-len(data) % 4))
        views.append({'buffer': 0, 'byteOffset': len(data), 'byteLength': len(raw)})
        data.extend(raw)
        return len(views) - 1

    def accessor(a, kind, component, **more):
        accessors.append({'bufferView': view(a.tobytes()), 'componentType': component, 'type': kind, 'count': len(a), **more})
        return len(accessors) - 1

    upright = lambda a: (a[:, [0, 2, 1]] * (1, 1, -1)).astype(np.float32)   # noqa: E731   +Z up to glTF's +Y up
    at = upright(v)
    attributes = {'POSITION': accessor(at, 'VEC3', 5126, min=at.min(0).tolist(), max=at.max(0).tolist()), 'NORMAL': accessor(upright(n), 'VEC3', 5126)}
    if uv is not None:
        attributes['TEXCOORD_0'] = accessor(uv.astype(np.float32), 'VEC2', 5126)
    faces = accessor(f.astype(np.uint32).ravel(), 'SCALAR', 5125)
    maps = {kind: i for i, kind in enumerate(next(k for k in map_steps.MAPS if m.stem.endswith(f'_{k}')) for m in made_of[1:])}
    images = [{'bufferView': view(m.read_bytes()), 'mimeType': 'image/png'} for m in made_of[1:]]
    pbr = {'baseColorFactor': [CLAY, CLAY, CLAY, 1], 'metallicFactor': 0, 'roughnessFactor': .75}
    if 'BaseColor' in maps:
        pbr = {'baseColorTexture': {'index': maps['BaseColor']}}
    material = {'name': look, 'pbrMetallicRoughness': pbr, **({'doubleSided': True} if look == 'High' else {})}   # a sculpture without its inside is open between its stones: no black gaps there
    if 'ORM' in maps:
        pbr['metallicRoughnessTexture'] = material['occlusionTexture'] = {'index': maps['ORM']}
    if 'Normal' in maps:
        material['normalTexture'] = {'index': maps['Normal']}
    if 'Emissive' in maps:
        material.update(emissiveTexture={'index': maps['Emissive']}, emissiveFactor=[1, 1, 1])
    data.extend(b'\0' * (-len(data) % 4))
    doc = {'asset': {'version': '2.0', 'generator': 'piece_look.py'}, 'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'name': look, 'mesh': 0}],
           'meshes': [{'primitives': [{'attributes': attributes, 'indices': faces, 'material': 0}]}], 'materials': [material],
           **({'textures': [{'source': i} for i in range(len(images))], 'images': images} if images else {}),
           'bufferViews': views, 'accessors': accessors, 'buffers': [{'byteLength': len(data)}]}
    head = json.dumps(doc).encode()
    head += b' ' * (-len(head) % 4)
    half = out.with_suffix(f'.{os.getpid()}.tmp')
    with open(half, 'wb') as file:
        file.write(struct.pack('<4sIIII', b'glTF', 2, 28 + len(head) + len(data), len(head), 0x4e4f534a) + head + struct.pack('<II', len(data), 0x4e4942))
        file.write(data)
    os.replace(half, out)


def make(own, look):
    """The file of this look as the piece is now, made if it is not there yet."""
    out, made_of = looks(own)[0][look]
    if out == made_of[0] or out.is_file():
        return out
    KEPT.mkdir(parents=True, exist_ok=True)
    write(out, look, made_of)
    series = out.name.rsplit('-', 1)[0] + '-'
    for old in KEPT.iterdir():
        if old != out and (old.name.startswith(series) and old.suffix == '.glb' or map_steps.when(old) < time.time() - DAYS * 86400):
            old.unlink(missing_ok=True)
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('piece', type=Path, help='its folder, Environments/<Map>/Props/<Name>')
    parser.add_argument('look', choices=('High', 'Low', 'Painted'))
    args = parser.parse_args()
    print(make(args.piece, args.look))
