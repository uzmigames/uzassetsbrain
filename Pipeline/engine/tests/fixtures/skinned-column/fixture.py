
import bpy, sys
out = sys.argv[sys.argv.index('--') + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)
data = bpy.data.armatures.new('Armature')
arm = bpy.data.objects.new('Armature', data)
bpy.context.scene.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='EDIT')
root = data.edit_bones.new('root'); root.head, root.tail = (0, 0, 0), (0, 0.05, 0)
spine = data.edit_bones.new('spine_01'); spine.head, spine.tail = (0, 0, 0.1), (0, 0, 0.7); spine.parent = root
head = data.edit_bones.new('head'); head.head, head.tail = (0, 0, 0.7), (0, 0, 1.2); head.parent = spine
bpy.ops.object.mode_set(mode='OBJECT')
data.bones['root'].use_deform = False
# a curved body (a flat-faced cube is a degenerate case for the LOD simplifier: planar collapses leave zero-area triangles)
bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=1.0)   # 4096 tris: a low-like density
body = bpy.context.object
body.name = 'Fixture_Low'
body.scale = (0.15, 0.1, 0.6); body.location = (0, 0, 0.6)
bpy.ops.object.transform_apply(location=True, rotation=False, scale=True)
body.data.materials.append(bpy.data.materials.new('Body'))
lower, upper = body.vertex_groups.new(name='spine_01'), body.vertex_groups.new(name='head')
for v in body.data.vertices:
    w = min(1.0, max(0.0, (v.co.z - 0.4) / 0.6))
    lower.add([v.index], 1.0 - w, 'REPLACE'); upper.add([v.index], w, 'REPLACE')
body.parent = arm
body.modifiers.new('Armature', 'ARMATURE').object = arm
bpy.ops.wm.save_as_mainfile(filepath=out + '/rig.blend')
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.3)
bpy.context.object.name = 'Mesh_0'
bpy.ops.wm.save_as_mainfile(filepath=out + '/high.blend')
print('ENGINE_FIXTURE')

bpy.ops.wm.open_mainfile(filepath=out + '/rig.blend')
mesh=bpy.data.objects['Fixture_Low']
for ob in bpy.context.view_layer.objects:
    ob.select_set(ob is mesh)
bpy.context.view_layer.objects.active=mesh
bpy.context.view_layer.update()
bpy.ops.export_scene.gltf(filepath=out+'/lod0-static.glb',export_format='GLB',use_selection=True,export_yup=True,
    export_normals=True,export_texcoords=True,export_materials='NONE',export_animations=False,
    export_skins=False,export_apply=False)
import json
uv=[tuple(x.uv) for x in mesh.data.uv_layers.active.data]
open(out+'/fixture-facts.json','w').write(json.dumps({'vertices':len(mesh.data.vertices),
    'faces':len(mesh.data.polygons),'height_m':float(mesh.dimensions.z),
    'uv_min':[min(v[i] for v in uv) for i in (0,1)],'uv_max':[max(v[i] for v in uv) for i in (0,1)],
    'uv_method':'Blender primitive_uv_sphere_add default UV; no normalization, packing or padding step'}))
