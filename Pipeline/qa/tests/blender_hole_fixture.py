"""Actual Cycles bake fixture; uses the production bake helper without modification."""
import importlib.util
import json
import sys
from pathlib import Path

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
out = Path(sys.argv[sys.argv.index('--') + 1])
spec = importlib.util.spec_from_file_location('baker', ROOT / 'Pipeline/painting/bake_normal_pair.py')
baker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(baker)


def plane(name, rectangles, z):
    verts, faces = [], []
    for x0, y0, x1, y1 in rectangles:
        start = len(verts)
        verts.extend([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)])
        faces.append(tuple(range(start, start + 4)))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


results = {}
for mode in ['full', 'hole']:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    low = plane('low', [(-.01, -.01, .01, .01)], 0)
    uv = low.data.uv_layers.new()
    for loop in low.data.loops:
        p = low.data.vertices[loop.vertex_index].co
        uv.data[loop.index].uv = ((p.x + .01) * 30 + .2, (p.y + .01) * 30 + .2)
    frame = [(-.01, -.01, .01, -.003), (-.01, .003, .01, .01),
             (-.01, -.003, -.003, .003), (.003, -.003, .01, .003)]
    high = plane('high', frame if mode == 'hole' else [(-.01, -.01, .01, .01)], .0002)
    folder = out / mode
    folder.mkdir(parents=True, exist_ok=True)
    sys.argv = ['bake_normal_pair.py', '--', '--low', 'low', '--high', 'high', '--output', str(folder / 'normal.png'),
                '--resolution', '64', '--ray-distance', '.004', '--cage-extrusion', '.002',
                '--margin', '1', '--report', str(folder / 'report.json')]
    baker.main()
    img = bpy.data.images.load(str(folder / 'normal_coverage.png'), check_existing=False)
    img.colorspace_settings.name = 'Non-Color'
    data = np.array(img.pixels[:]).reshape(64, 64, 4)
    hit, center, covered = (data[..., k] > .5 for k in range(3))
    results[mode] = dict(misses=int((center & ~hit).sum()), hits=int((center & hit).sum()),
                         ring_counted_as_miss=int(((covered & ~center) & (center & ~hit)).sum()))
(out / 'evidence.json').write_text(json.dumps(results, indent=2))
print('SYNTHETIC_BAKE', results)
