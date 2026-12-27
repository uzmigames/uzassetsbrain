"""python Pipeline/creature/low_from_packed.py PACKED.npz LEGEND.json OUT.blend NAME_Low MATERIAL [SHIFT_Z]

A working low for the rig, built from the working mesh (co, tri, part, names, mat, uv; uz_uv.py) in the creature's Temp/. The registered low.blend is not opened:
it belongs to the runner, and the rig stage compares the finished rig with it. Same mesh data as finalize.py writes, without its measurements and pictures:
one mesh, UVMap, id_layer, UV_region, ID colours, part_names. SHIFT_Z: the one given to finalize.py. The file is written by export.blend of UzToolbox; no Blender. OUT.uzsource: the document itself."""
import json
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scene'))
import toolbox  # noqa: E402


def srgb(v):
    """Linear light 0..1 -> the sRGB value a document holds."""
    v = np.asarray(v, float)
    return np.where(v < .0031308, v * 12.92, 1.055 * np.maximum(v, 1e-9) ** (1 / 2.4) - .055)


def scene(z, legend, name, material, shift=0.):
    """The low as a document. `z`: the arrays of PACKED.npz; `legend`: LEGEND.json, whose rgb of a layer / 255 are linear, as the bake compares them."""
    tri, part = np.asarray(z['tri'], np.int64), np.asarray(z['part'], np.int32)
    mat = np.asarray(z['mat'], np.int32)[part]
    faces = np.sort(tri, 1)
    if tri.min() < 0 or tri.max() >= len(z['co']) or (faces[:, 1:] == faces[:, :-1]).any() or len(np.unique(faces, axis=0)) != len(faces):
        raise SystemExit('the packed mesh has a triangle without three corners of its own, or the same triangle twice')
    rgb = np.array([layer['rgb'] for layer in legend['layers']]) / 255.
    colour = np.round(srgb(rgb) * 255) / 255
    low = toolbox.triangles(
        name, z['co'] + [0, 0, shift], tri, node=name, materials=[0], face_materials=np.zeros(len(tri), np.uint32), face_smooth=np.ones(len(tri), np.uint8),
        uv=[{'name': 'UVMap', 'values': np.asarray(z['uv'], np.float32).reshape(-1, 2)}],
        colors=[{'name': 'ID', 'values': np.c_[colour[np.repeat(mat, 3)], np.ones(len(tri) * 3)]}],
        attributes=[{'name': 'id_layer', 'domain': 'face', 'values': mat}, {'name': 'UV_region', 'domain': 'face', 'values': part}],
        properties={'part_names': json.dumps([str(n) for n in z['names']])})
    low['materials'] = [{'name': material}]
    return low


def write(document, out, *flags):
    """The document as the .blend `out`; as it is when `out` ends in .uzsource."""
    out = Path(out).resolve()
    if out.suffix == '.uzsource':
        toolbox.uzsource.write(out, document)
        return
    with toolbox.working(out) as work:
        made, _ = toolbox.call('export.blend', work, document['name'] + '.blend', *flags, input=document)
        os.replace(made, out)


def main():
    packed, legend, out, name, material, *shift = sys.argv[1:]
    if not name.endswith('_Low'):
        raise SystemExit('the rig builders take one mesh named <Name>_Low')
    z = np.load(packed)
    write(scene(z, json.loads(Path(legend).read_text(encoding='utf8')), name, material, float(shift[0]) if shift else 0.), out, '--uncompressed')
    print('LOW', out, len(z['co']), 'vertices', len(z['tri']), 'triangles', len(z['names']), 'parts')


if __name__ == '__main__':
    main()
