"""blender -b --factory-startup --python fbx_blender.py -- PROJECT_DIR OUT_DIR NAME ...     (started by make.py; works on the processor only)
PROJECT_DIR/<Name>.npz -> OUT_DIR/SM_<Name>.fbx: its levels under one root, four UV sets (picture, free for baked light, sway, leaf), the shading of the crown as vertex colour, its own normals kept."""
import ctypes
import sys
from pathlib import Path

import bpy
import numpy as np

ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x4000)
src, out, *names = sys.argv[sys.argv.index('--') + 1:]
for name in names:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene, z = bpy.context.scene, np.load(Path(src) / f'{name}.npz')
    looks = [bpy.data.materials.new(str(s)) for s in z['slots']]
    root = bpy.data.objects.new(f'SM_{name}', None)
    root['fbx_type'] = 'LodGroup'                                            # Unreal and Unity read the children as levels of detail
    scene.collection.objects.link(root)
    for i in range(int(z['levels'])):
        v, f = z[f'v{i}'], z[f'f{i}']
        me = bpy.data.meshes.new(f'{name}_LOD{i}')
        me.from_pydata(v.tolist(), [], f.tolist())
        assert len(me.polygons) == len(f)
        corner = f.ravel()
        flip = lambda a: np.c_[a[:, 0], 1 - a[:, 1]]                         # noqa: E731    V from the bottom, as Blender and FBX have it
        for title, a in (('UVMap', flip(z[f'uv{i}'])), ('Light', np.zeros((len(v), 2))), ('Sway', flip(z[f'sway{i}'])), ('Leaf', flip(z[f'leaf{i}']))):
            me.uv_layers.new(name=title).data.foreach_set('uv', a[corner].astype(np.float32).ravel())
        grey = np.clip(np.repeat(z[f'grey{i}'], 4, 1), 0, 1)
        grey[:, 3] = 1
        me.color_attributes.new('Col', 'BYTE_COLOR', 'CORNER').data.foreach_set('color', grey[corner].astype(np.float32).ravel())
        for m in looks:
            me.materials.append(m)
        me.polygons.foreach_set('material_index', z[f'm{i}'])
        me.polygons.foreach_set('use_smooth', np.ones(len(f), bool))
        me.normals_split_custom_set_from_vertices(z[f'n{i}'].astype(float).tolist())
        me.update()
        o = bpy.data.objects.new(f'{name}_LOD{i}', me)
        scene.collection.objects.link(o)
        o.parent = root
    for o in scene.objects:
        o.select_set(True)
    bpy.ops.export_scene.fbx(filepath=str(Path(out) / f'SM_{name}.fbx'), use_selection=True, object_types={'MESH', 'EMPTY'}, apply_unit_scale=True, apply_scale_options='FBX_SCALE_UNITS', axis_forward='-Z', axis_up='Y',
                             mesh_smooth_type='OFF', use_tspace=False, use_custom_props=True, path_mode='STRIP', bake_anim=False, add_leaf_bones=False, colors_type='LINEAR')
print('FBX', len(names), 'written')
