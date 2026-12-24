"""Before the bake: corners of a low whose tangent (MikkTSpace) is zero or not a number. UzPainter refuses the whole piece for one of them ("Normal tangents need finite nonzero xyz").
    "<Blender 5.2>/blender.exe" -b --factory-startup --python-exit-code 2 --python check_tangents.py -- <biome folder> Name ...        about a second a piece, on the processor
It comes from a triangle that the normal of its corner sees edge-on, not from a thin one: pieces with hundreds of thin triangles bake well. Cure: move that point 0.5 mm along the mean of the normals round
it, in packed.npz and low.npz."""
import sys
from pathlib import Path

import bpy
import numpy as np

home, *names = sys.argv[sys.argv.index('--') + 1:]
for name in names:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    p = np.load(Path(home) / f'Props/{name}/Project/packed.npz')
    v, f, uv = p['co'], p['tri'], p['uv']
    n = len(f)
    me = bpy.data.meshes.new('low')
    me.vertices.add(len(v))
    me.vertices.foreach_set('co', v.astype(np.float32).ravel())
    me.loops.add(n * 3)
    me.loops.foreach_set('vertex_index', f.astype(np.int32).ravel())
    me.polygons.add(n)
    me.polygons.foreach_set('loop_start', np.arange(n, dtype=np.int32) * 3)
    me.uv_layers.new(name='UVMap').data.foreach_set('uv', uv.astype(np.float32).ravel())
    me.polygons.foreach_set('use_smooth', np.ones(n, bool))
    me.update(calc_edges=True)
    me.calc_tangents(uvmap='UVMap')
    T, N, s = np.zeros(n * 9, np.float32), np.zeros(n * 9, np.float32), np.zeros(n * 3, np.float32)
    me.loops.foreach_get('tangent', T)
    me.loops.foreach_get('normal', N)
    me.loops.foreach_get('bitangent_sign', s)
    T, N = T.reshape(-1, 3), N.reshape(-1, 3)
    l = np.linalg.norm(T, axis=1)
    bad = np.nonzero(~np.isfinite(l) | (l < .5) | (np.abs(s) != 1))[0]
    print('TANGENTS', name, 'bad corners', len(bad), 'normals off', int((np.abs(np.linalg.norm(N, axis=1) - 1) > .01).sum()),
          [('triangle', int(i // 3), 'corner', int(i % 3), 'at', v[f[i // 3, i % 3]].round(3).tolist()) for i in bad[:4]])
