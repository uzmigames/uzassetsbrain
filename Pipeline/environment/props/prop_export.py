"""Called by prop_final.py:   blender -b --factory-startup --python prop_export.py -- PROP_DIR NAME OUT_DIR GLOW: from lods.npz and the maps of the paint
OUT/SM_<Name>.fbx (<Name>_LOD0-3 under one root, UV shared), OUT/SM_<Name>.glb (LOD0 with its maps)."""
import ctypes; ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x4000)
import bpy, sys, numpy as np
from pathlib import Path
D, name, out, glow = sys.argv[sys.argv.index('--') + 1:]; D, out, glow = Path(D).resolve(), Path(out).resolve(), float(glow); out.mkdir(parents=True, exist_ok=True); bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; z = np.load(D / 'lods.npz'); T = out / 'Textures'
m = bpy.data.materials.new(f'M_{name}'); m.use_nodes = True; m.use_backface_culling = True; N, Lk = m.node_tree.nodes, m.node_tree.links; b = next(n for n in N if n.type == 'BSDF_PRINCIPLED')


def tex(kind, colour):
    n = N.new('ShaderNodeTexImage'); n.image = bpy.data.images.load(str(T / f'T_{name}_{kind}.png')); n.image.colorspace_settings.name = 'sRGB' if colour else 'Non-Color'; return n


Lk.new(tex('BaseColor', True).outputs[0], b.inputs['Base Color']); o = tex('ORM', False); s = N.new('ShaderNodeSeparateColor'); Lk.new(o.outputs[0], s.inputs[0]); Lk.new(s.outputs[1], b.inputs['Roughness']); Lk.new(s.outputs[2], b.inputs['Metallic']); nm = N.new('ShaderNodeNormalMap'); Lk.new(tex('Normal', False).outputs[0], nm.inputs['Color']); Lk.new(nm.outputs[0], b.inputs['Normal'])
if glow > 0: Lk.new(tex('Emissive', True).outputs[0], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = glow
g = bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree'); g.interface.new_socket('Occlusion', socket_type='NodeSocketFloat', in_out='INPUT'); k = N.new('ShaderNodeGroup'); k.node_tree = g; Lk.new(s.outputs[0], k.inputs[0])          # where the glTF exporter looks for the occlusion
L = []
for i in range(4):
    if f'co{i}' not in z.files: break
    v, f, uv = z[f'co{i}'], z[f'tri{i}'], z[f'uv{i}']; me = bpy.data.meshes.new(f'{name}_LOD{i}'); me.from_pydata(v.tolist(), [], f.tolist()); assert len(me.polygons) == len(f); me.uv_layers.new(name='UVMap').data.foreach_set('uv', uv.astype(np.float32).ravel()); me.polygons.foreach_set('use_smooth', np.ones(len(f), bool)); me.materials.append(m); me.update(); q = bpy.data.objects.new(f'{name}_LOD{i}', me); sc.collection.objects.link(q); L.append(q)
root = bpy.data.objects.new(f'SM_{name}', None); sc.collection.objects.link(root)
for q in L: q.parent = root; q.select_set(True)
root.select_set(True); bpy.ops.export_scene.fbx(filepath=str(out / f'SM_{name}.fbx'), use_selection=True, object_types={'MESH', 'EMPTY'}, apply_unit_scale=True, apply_scale_options='FBX_SCALE_UNITS', axis_forward='-Z', axis_up='Y', mesh_smooth_type='OFF', use_tspace=False, path_mode='STRIP', bake_anim=False, add_leaf_bones=False)
for q in list(L[1:]) + [root]: q.select_set(False)
root.name = 'root'; L[0].parent = None; bpy.context.view_layer.objects.active = L[0]; L[0].name = f'SM_{name}'; bpy.ops.export_scene.gltf(filepath=str(out / f'SM_{name}.glb'), export_format='GLB', use_selection=True, export_apply=True, export_tangents=False, export_animations=False, export_image_format='AUTO')
print('PROP_EXPORT', [len(z[f'tri{i}']) for i in range(4) if f'tri{i}' in z.files])
