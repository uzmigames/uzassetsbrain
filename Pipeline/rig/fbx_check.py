"""Export the rig + skinned meshes to FBX with Unreal settings, reimport in a clean scene and compare bones/weights.
blender -b RIG.blend --python fbx_check.py -- OUT.fbx MESH [MESH...]"""
import bpy, sys
a = sys.argv[sys.argv.index("--") + 1:]; out = a[0]; meshes = a[1:]
arm = bpy.data.objects["Armature"]
for p in arm.pose.bones: p.rotation_mode = "XYZ"; p.rotation_euler = (0, 0, 0); p.location = (0, 0, 0)
for o in bpy.context.view_layer.objects: o.select_set(o is arm or o.name in meshes)
src_bones = [b.name for b in arm.data.bones if b.use_deform]
src_groups = {m: sorted(g.name for g in bpy.data.objects[m].vertex_groups) for m in meshes}
bpy.ops.export_scene.fbx(filepath=out, use_selection=True, object_types={"ARMATURE", "MESH"}, add_leaf_bones=False, use_armature_deform_only=True,
                         primary_bone_axis="Y", secondary_bone_axis="X", apply_scale_options="FBX_SCALE_UNITS", bake_anim=False, mesh_smooth_type="FACE")
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=out, automatic_bone_orientation=False)
arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]; A = arms[0]
names = [b.name for b in A.data.bones]; roots = [b.name for b in A.data.bones if b.parent is None]
print("REIMPORT armature object:", A.name, "bones:", len(names), "roots:", roots, "scale:", tuple(round(v, 4) for v in A.scale))
print("missing deform bones:", sorted(set(src_bones) - set(names)), "extra:", sorted(set(names) - set(src_bones))[:10])
for o in bpy.data.objects:
    if o.type == "MESH": print("MESH", o.name, "groups", len(o.vertex_groups), "verts", len(o.data.vertices))
print("pelvis head", tuple(round(v, 4) for v in (A.matrix_world @ A.data.bones["pelvis"].head_local)))
