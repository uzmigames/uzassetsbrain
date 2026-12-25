"""Inside Blender (headless): the skinned mesh of an animation stage as an Unreal FBX, with the skeleton conventions of the
clip FBX of Pipeline/rig/chain_quadruped_anim_blender.py (centimetres, root +Y roll 0, armature x100 applied, deform bones
only), so the clips import onto its skeleton. For trying a creature in the engine before its engine_check attempt
(Pipeline/engine/ue_creature_import.py); the registered delivery is engine_export_stage.py. The .blend is never saved.

  blender -b --factory-startup ANIMATIONS.blend --python Pipeline/engine/export_creature_skm_blender.py -- NAME OUT.fbx"""
import sys

import bpy
from mathutils import Vector

name, out = sys.argv[sys.argv.index('--') + 1:]
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
mesh = next(o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' for m in o.modifiers))
if arm.animation_data:
    arm.animation_data.action = None
for pb in arm.pose.bones:
    pb.location, pb.rotation_quaternion, pb.rotation_euler, pb.scale = (0, 0, 0), (1, 0, 0, 0), (0, 0, 0), (1, 1, 1)
for o in bpy.context.view_layer.objects:
    o.select_set(False)
bpy.context.view_layer.objects.active = arm
arm.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
root = arm.data.edit_bones['root']
root.tail = root.head + Vector((0.0, root.length, 0.0))
root.roll = 0.0
bpy.ops.object.mode_set(mode='OBJECT')
bpy.context.scene.unit_settings.scale_length = 0.01
arm.scale = (100.0, 100.0, 100.0)
bpy.context.view_layer.update()
mesh.select_set(True)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
mesh.data.materials.clear()
mesh.data.materials.append(bpy.data.materials.new(f'M_{name}_Body'))
mesh.name = f'SKM_{name}'
bpy.ops.export_scene.fbx(
    filepath=out, use_selection=True, object_types={'ARMATURE', 'MESH'}, add_leaf_bones=False,
    use_armature_deform_only=True, primary_bone_axis='Y', secondary_bone_axis='X',
    apply_scale_options='FBX_SCALE_UNITS', bake_anim=False, mesh_smooth_type='FACE', use_tspace=False,
    use_mesh_modifiers=False, path_mode='STRIP', embed_textures=False)
print('EXPORTED', out, len(mesh.data.vertices), 'vertices', sum(b.use_deform for b in arm.data.bones), 'deform bones')
