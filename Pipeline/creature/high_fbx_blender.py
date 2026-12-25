"""blender -b --factory-startup --python high_fbx_blender.py -- HIGH.blend OBJECT REGIONS_DIR OUT.fbx: the accepted high as FBX, one material per region, each in the colour of the legend (UzPainter bakes the ID from the material colour). The input is never saved."""
import bpy, json, sys, numpy as np
from pathlib import Path
blend, name, regions, out = sys.argv[sys.argv.index('--') + 1:]; bpy.ops.wm.open_mainfile(filepath=str(Path(blend).resolve()), load_ui=False); high = bpy.data.objects[name]; me = high.data; lab = np.load(Path(regions) / 'labels.npy').astype(np.int32); assert len(lab) == len(me.polygons), (len(lab), len(me.polygons)); me.materials.clear()
for l in json.loads((Path(regions) / 'legend.json').read_text(encoding='utf-8'))['layers']:
    m = bpy.data.materials.new(l['material']); c = tuple(v / 255 for v in l['rgb']) + (1.,); m.diffuse_color = c; m.use_nodes = True; next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = c; me.materials.append(m)
me.polygons.foreach_set('material_index', lab); me.update()
for o in bpy.context.view_layer.objects: o.select_set(o is high)
bpy.context.view_layer.objects.active = high; out = Path(out).resolve(); out.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.export_scene.fbx(filepath=str(out), use_selection=True, object_types={'MESH'}, global_scale=1.0, apply_unit_scale=True, apply_scale_options='FBX_SCALE_UNITS', axis_forward='-Z', axis_up='Y', mesh_smooth_type='OFF', use_tspace=False, path_mode='STRIP', bake_anim=False, add_leaf_bones=False)
z = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', z); z = z.reshape(-1, 3); print('HIGH_FBX', len(me.polygons), 'faces', np.bincount(lab), 'z', z[:, 2].min().round(4), z[:, 2].max().round(4))
