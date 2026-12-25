"""Export the skeletal mesh (SKM) of a character for Unreal from the rig composition.

Run headless; the source .blend is opened read-only and never saved:
  blender -b --factory-startup SOURCE.blend --python export_skm_blender.py -- CONFIG.json REPO_ROOT

Writes into <staging>/:
  SKM_RobedSkeleton.fbx   armature (deform + skm.required_bones and ancestors) + skinned meshes,
                         rest pose, material slots renamed,
                         centimetre units and an identity root bone (see below)
  skm_rest.json          rest data for the Unreal build and its QA: armature-space bone matrices,
                         per-mesh triangle counts, material slots, bounding box, hand item check
"""
import bpy, json, sys, os, hashlib
from mathutils import Matrix, Vector


def export_bone_names(bones, required):
    """Keep deform bones, root and explicitly required auxiliaries with their ancestors."""
    if not isinstance(required, list) or any(not isinstance(n, str) or not n for n in required):
        raise ValueError('skm.required_bones must be a list of bone names')
    by_name = {b.name: b for b in bones}
    missing = set(required) - set(by_name)
    if missing:
        raise ValueError('required bones absent: ' + ', '.join(sorted(missing)))
    selected = {b.name for b in bones if b.use_deform or b.name == 'root'} | set(required)
    for name in list(selected):
        parent = by_name[name].parent
        while parent:
            selected.add(parent.name)
            parent = parent.parent
    return selected

argv = sys.argv[sys.argv.index("--") + 1:]
cfg = json.load(open(argv[0], encoding="utf-8"))
root = argv[1]
staging = os.path.join(root, cfg["staging"])
os.makedirs(staging, exist_ok=True)
skm = cfg["skm"]
scratch = os.path.normcase(os.path.join(os.path.abspath(root), "_tmp")) + os.sep
if os.path.normcase(os.path.abspath(bpy.data.filepath)).startswith(scratch):
    # comp_v5.blend lived in _tmp and was lost in a scratch clean-up: a source the pipeline reads stays with the character
    raise SystemExit("the SKM source blend is in _tmp (scratch, deleted after each job): keep it in the character's Rig/ folder")

arm = bpy.data.objects[skm["armature"]]
selected_bones = export_bone_names(arm.data.bones, skm.get('required_bones', []))
assert arm.name == "Armature", "the Unreal importer drops only an armature object named 'Armature'"
arm.data.pose_position = "REST"
# The FBX exporter writes the pose channels as the bone nodes' transforms. comp_v5 has no pose
# (checked: 0 of 81 bones posed after a Blender reimport), but a composition may carry one, so the
# copy is cleared to keep the file's node pose equal to its bind pose.
for pb in arm.pose.bones:
    pb.location = (0.0, 0.0, 0.0)
    pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
    pb.rotation_euler = (0.0, 0.0, 0.0)
    pb.rotation_axis_angle = (0.0, 0.0, 1.0, 0.0)
    pb.scale = (1.0, 1.0, 1.0)
for c in [c for pb in arm.pose.bones for c in pb.constraints]:
    c.mute = True
bpy.context.view_layer.update()

meshes = []
for src, part in skm["meshes"].items():
    o = bpy.data.objects[src]
    mods = [m for m in o.modifiers if m.type == "ARMATURE"]
    assert mods and mods[0].object == arm, f"{src}: no armature modifier on {arm.name}"
    o.name = f"{skm['name']}_{part}"
    meshes.append(o)

slots = skm["material_slots"]
used = set()
for o in meshes:
    for m in o.data.materials:
        assert m.name in slots or m.name in slots.values(), f"{o.name}: material {m.name} has no slot name"
for old, new in slots.items():
    m = bpy.data.materials.get(old)
    if m is None:
        raise SystemExit(f"material {old} not found")
    other = bpy.data.materials.get(new)
    if other is not None and other != m:
        other.name = new + "_unused"
    m.name = new

bpy.context.view_layer.objects.active = arm

def mat4(m):
    return [list(r) for r in m]

bones = {}
for b in arm.data.bones:
    if b.name not in selected_bones:
        continue
    bones[b.name] = {"parent": b.parent.name if b.parent else None,
                     "matrix_local": mat4(arm.matrix_world @ b.matrix_local),
                     "head": list(arm.matrix_world @ b.head_local)}

info = {"source_blend": bpy.data.filepath, "units": "metres, Blender armature space, before the export fix",
        "bones": bones, "meshes": {},
        "bone_export_policy": {"required": skm.get('required_bones', []),
                               "included": sorted(selected_bones),
                               "excluded": sorted(b.name for b in arm.data.bones if b.name not in selected_bones)}}
lo = [1e9] * 3; hi = [-1e9] * 3
for o in meshes:
    me = o.data
    info["meshes"][o.name] = {"tris": sum(len(p.vertices) - 2 for p in me.polygons),
                              "verts": len(me.vertices),
                              "slots": [m.name for m in me.materials]}
    for v in me.vertices:
        w = o.matrix_world @ v.co
        for i in range(3):
            lo[i] = min(lo[i], w[i]); hi[i] = max(hi[i], w[i])
info["bbox_m"] = {"min": lo, "max": hi}
info["tris_total"] = sum(m["tris"] for m in info["meshes"].values())

hat = bpy.data.objects.get("10-Chapeu-v8-Low-Game")
if hat is not None and hat.parent == arm and hat.parent_bone:
    hb = arm.data.bones[hat.parent_bone]
    rel = (arm.matrix_world @ hb.matrix_local).inverted() @ hat.matrix_world
    info["hat_in_composition"] = {"bone": hat.parent_bone, "matrix_bone_space": mat4(rel)}


# Unreal folds the armature's unit scale and the root bone's orientation into the root bone
# (measured: root scale 100 and roll 90 with metres and Blender's up-pointing root, for every axis
# option). Exported copy only: centimetre scene units with the armature scaled x100 and applied,
# and the root bone (no skin weights) turned to point +Y with roll 0 -> identity root in Unreal.
assert not any("root" in o.vertex_groups for o in meshes), "root bone carries skin weights"
bpy.ops.object.mode_set(mode="EDIT")
rb = arm.data.edit_bones["root"]
rb.tail = rb.head + Vector((0.0, rb.length, 0.0))
rb.roll = 0.0
bpy.ops.object.mode_set(mode="OBJECT")
bpy.context.scene.unit_settings.scale_length = 0.01
arm.scale = (100.0, 100.0, 100.0)
bpy.context.view_layer.update()
for o in bpy.context.view_layer.objects:
    o.select_set(o == arm or o in meshes)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

fbx = os.path.join(staging, skm["name"] + ".fbx")
# FBX deform-only mode otherwise drops unweighted auxiliary leaves. This changes
# only the in-memory export copy; the source blend is never saved.
for b in arm.data.bones:
    b.use_deform = b.name in selected_bones
bpy.ops.export_scene.fbx(
    filepath=fbx, use_selection=True, object_types={"ARMATURE", "MESH"},
    add_leaf_bones=False, use_armature_deform_only=True,
    primary_bone_axis="Y", secondary_bone_axis="X",
    apply_scale_options="FBX_SCALE_UNITS", bake_anim=False,
    mesh_smooth_type="FACE", use_tspace=False, use_mesh_modifiers=False,
    path_mode="STRIP", embed_textures=False)
info["fbx"] = os.path.relpath(fbx, root).replace("\\", "/")
info["fbx_sha256"] = hashlib.sha256(open(fbx, "rb").read()).hexdigest()
info["fbx_units"] = "cm (scene unit scale 0.01, armature x100 applied), root bone identity"
json.dump(info, open(os.path.join(staging, "skm_rest.json"), "w"), indent=1)
print("EXPORTED", fbx, info["tris_total"], "tris", len(bones), "bones")
