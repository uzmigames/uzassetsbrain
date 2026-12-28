"""Called by prop_bake.py and prop_final.py:   blender -b --factory-startup --python prop_fbx.py -- PROP_DIR NAME [low | high OUT_DIR]: work/low.fbx (one material, UV of packed.npz) and work/high.fbx (one material per region, in the colour of the legend, which the ID bake reads). `high OUT_DIR` writes only OUT_DIR/<Name>_High.fbx, for the delivery."""
import bpy, json, sys, numpy as np
from pathlib import Path
D, name, *only = sys.argv[sys.argv.index('--') + 1:]; D = Path(D).resolve(); W = D / 'work'; W.mkdir(exist_ok=True) if only[:1] != ['high'] else None


def mesh(tag, v, f, uv=None, mat=None, legend=None, to=W):
    bpy.ops.wm.read_factory_settings(use_empty=True); me = bpy.data.meshes.new(tag); n = len(f); me.vertices.add(len(v)); me.vertices.foreach_set('co', v.astype(np.float32).ravel()); me.loops.add(n * 3); me.loops.foreach_set('vertex_index', f.astype(np.int32).ravel()); me.polygons.add(n); me.polygons.foreach_set('loop_start', np.arange(n, dtype=np.int32) * 3)
    for l in legend: m = bpy.data.materials.new(l['material']); m.use_nodes = True; c = tuple(k / 255 for k in l['rgb']) + (1.,); m.diffuse_color = c; next(k for k in m.node_tree.nodes if k.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = c; me.materials.append(m)
    if mat is not None: me.polygons.foreach_set('material_index', mat.astype(np.int32))
    if uv is not None: me.uv_layers.new(name='UVMap').data.foreach_set('uv', uv.astype(np.float32).ravel())
    me.polygons.foreach_set('use_smooth', np.ones(n, bool)); me.update(calc_edges=True); assert not me.validate(), (tag, 'Blender had to repair the mesh'); o = bpy.data.objects.new(tag, me); bpy.context.scene.collection.objects.link(o); o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.export_scene.fbx(filepath=str(Path(to) / f'{tag}.fbx'), use_selection=True, object_types={'MESH'}, global_scale=1.0, apply_unit_scale=True, apply_scale_options='FBX_SCALE_UNITS', axis_forward='-Z', axis_up='Y', mesh_smooth_type='OFF', use_tspace=False, path_mode='STRIP', bake_anim=False, add_leaf_bones=False)


p = np.load(D / 'packed.npz'); n = 0
if only[:1] != ['high']: mesh('low', p['co'], p['tri'], p['uv'], None, [{'material': name, 'rgb': [200, 200, 200]}])
if only != ['low']: h = np.load(D / 'high.npz'); n = len(h['f']); mesh(f'{name}_High' if only else 'high', h['v'], h['f'], None, np.load(D / 'regions/labels.npy'), json.loads((D / 'regions/legend.json').read_text())['layers'], only[1] if only else W)
print('PROP_FBX', len(p['tri']), n)
