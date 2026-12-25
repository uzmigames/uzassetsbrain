"""blender -b --factory-startup --python Pipeline/creature/low_from_packed_blender.py -- PACKED.npz LEGEND.json OUT.blend NAME_Low MATERIAL [SHIFT_Z]

A working low for the rig, built from the working mesh (co, tri, part, names, mat, uv; uz_uv.py) in the creature's Temp/. The registered low.blend is not opened:
it belongs to the runner, and the rig stage compares the finished rig with it. Same mesh data as finalize_blender.py writes, without its measurements and pictures:
one mesh, UVMap, id_layer, UV_region, ID colours, part_names. SHIFT_Z: the one given to finalize_blender.py."""
import json
import sys
from pathlib import Path

import bpy
import numpy as np

packed, legend, out, name, material, *shift = sys.argv[sys.argv.index('--') + 1:]
if not name.endswith('_Low'):
    raise SystemExit('the rig builders take one mesh named <Name>_Low')
z = np.load(packed)
co, tri, part = z['co'] + [0, 0, float(shift[0]) if shift else 0.], z['tri'], z['part'].astype(np.int32)
mat = z['mat'].astype(np.int32)[part]
rgb = np.array([layer['rgb'] for layer in json.loads(Path(legend).read_text(encoding='utf8'))['layers']]) / 255.
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
me = bpy.data.meshes.new(name)
me.from_pydata(co.tolist(), [], tri.tolist())
me.polygons.foreach_set('use_smooth', np.ones(len(tri), bool))
me.uv_layers.new(name='UVMap').data.foreach_set('uv', z['uv'].reshape(-1, 2).ravel().astype(np.float32))
me.materials.append(bpy.data.materials.new(material))
me.attributes.new('id_layer', 'INT', 'FACE').data.foreach_set('value', mat)
me.attributes.new('UV_region', 'INT', 'FACE').data.foreach_set('value', part)
me.color_attributes.new('ID', 'BYTE_COLOR', 'CORNER').data.foreach_set('color', np.c_[rgb[np.repeat(mat, 3)], np.ones(len(tri) * 3)].ravel())
me['part_names'] = json.dumps([str(n) for n in z['names']])
me.update()
if me.validate() or (np.array([tuple(p.vertices) for p in me.polygons]) != tri).any():
    raise SystemExit('Blender changed the mesh: faces or their order are not those of the packed file')
bpy.context.scene.collection.objects.link(bpy.data.objects.new(name, me))
Path(out).resolve().parent.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str(Path(out).resolve()))
print('LOW', out, len(co), 'vertices', len(tri), 'triangles', len(z['names']), 'parts')
