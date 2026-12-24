"""How sharp the props of a map are: the size of their maps in Final/ and in the paint, and the real pixels per centimetre, the dullest first.
    Tools/mesh-venv/Scripts/python.exe Pipeline/environment/texel.py Harbour          reads Environments/Harbour/Props/*
Quality before optimisation: at least 10 pixels a centimetre for what is sold or seen from close (AGENTS.override.md, section 3)."""
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
root = Path(__file__).resolve().parents[2] / 'Environments' / sys.argv[1] / 'Props'
rows = []
for d in sorted(root.iterdir()):
    n = d.name
    size = lambda f: Image.open(f).width if f.is_file() else 0                # noqa: E731
    glb, fin, mas = d / f'Final/SM_{n}.glb', next(iter(sorted((d / 'Final').rglob(f'*{n}*BaseColor*.png'))), Path('-')), d / f'Project/paint/out/{n}_BaseColor.png'
    if not glb.is_file():
        rows.append((0, n, 'no Final', size(mas), 0, 0))
        continue
    raw = glb.read_bytes()
    k = struct.unpack_from('<I', raw, 12)[0]
    doc = json.loads(raw[20:20 + k])
    p = doc['meshes'][0]['primitives'][0]

    def read(i):
        a = doc['accessors'][i]
        v = doc['bufferViews'][a['bufferView']]
        w, t = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3}[a['type']], {5123: '<u2', 5125: '<u4', 5126: '<f4'}[a['componentType']]
        return np.frombuffer(raw, t, a['count'] * w, 28 + k + v.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, w)
    v, uv, f = read(p['attributes']['POSITION']).astype(float), read(p['attributes']['TEXCOORD_0']).astype(float), read(p['indices']).reshape(-1, 3).astype(int)
    A = np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1).sum() / 2
    e, g = uv[f[:, 1]] - uv[f[:, 0]], uv[f[:, 2]] - uv[f[:, 0]]
    U = np.abs(e[:, 0] * g[:, 1] - e[:, 1] * g[:, 0]).sum() / 2
    px = size(fin)
    rows.append(((U * px * px / (A * 1e4)) ** .5, n, px, size(mas), round(A, 1), round(U * 100)))
print('px/cm  piece                 delivered  master  m2   sheet used %')
for d, n, px, m, A, U in sorted(rows, key=lambda r: r[0]):
    print(f'{d:5.1f}  {n:20s} {px!s:>9} {m:>7} {A:>6} {U:>5}')
