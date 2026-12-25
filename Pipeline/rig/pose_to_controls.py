"""Load a pose (export-skeleton local quaternions, pose JSON) into the Rigify control rig: limbs in FK, every control set to the
transform that makes its export bone match the pose (control = W_bone @ inv(rest_bone) @ rest_control, armature space), parents first.
Items (P["items"][KEY]: blend, object, parent_bone, matrix_local_in_bone or matrix_world; blend relative to the repository) are appended and
re-parented as in the pose JSON; "hide" lists objects of the scene that the posed items replace. Reports the export-bone error against the pose.
blender -b comp_cr.blend --python pose_to_controls.py -- POSE.json OUT.blend"""
import bpy, sys, json
from pathlib import Path
from mathutils import Matrix, Quaternion, Vector
a = sys.argv[sys.argv.index("--") + 1:]; P = json.load(open(a[0])); out = a[1]
ROOT = Path(__file__).resolve().parents[2]
sc = bpy.context.scene; src = bpy.data.objects["Armature"]; rig = bpy.data.objects["rig"]
def upd(): bpy.context.view_layer.update()
# 1. target world matrices of the export bones: constraints muted, pose applied
for pb in src.pose.bones:
    for c in pb.constraints: c.mute = True
    pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0)
for n, q in P["bones"].items(): src.pose.bones[n].rotation_quaternion = Quaternion(q)
for n, l in P.get("locations", {}).items(): src.pose.bones[n].location = Vector(l)
upd(); W = {pb.name: pb.matrix.copy() for pb in src.pose.bones}
for pb in src.pose.bones:
    pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0)
    for c in pb.constraints: c.mute = False
upd()
# 2. limbs to FK
for s in "lr":
    for p in (f"upperarm_parent_{s}", f"thigh_parent_{s}"):
        if p in rig.pose.bones and "IK_FK" in rig.pose.bones[p]: rig.pose.bones[p]["IK_FK"] = 1.0
# 3. controls -> export bones
MAP = {"spine_01_fk": "spine_01", "spine_02_fk": "spine_02", "spine_03_fk": "spine_03", "spine_04_fk": "spine_04", "spine_05_fk": "spine_05",
       "pelvis_fk": "pelvis", "neck": "neck_01", "head": "head", "jaw": "jaw"}
for s in "lr":
    MAP.update({f"clavicle_{s}": f"clavicle_{s}", f"upperarm_fk_{s}": f"upperarm_{s}", f"lowerarm_fk_{s}": f"lowerarm_{s}", f"hand_fk_{s}": f"hand_{s}",
                f"thigh_fk_{s}": f"thigh_{s}", f"calf_fk_{s}": f"calf_{s}", f"foot_fk_{s}": f"foot_{s}", f"ball_{s}": f"ball_{s}"})
    for f in ("index", "middle", "ring", "pinky", "thumb"):
        for k in ("01", "02", "03"): MAP[f"{f}_{k}_{s}"] = f"{f}_{k}_{s}"
        if f != "thumb": MAP[f"{f}_metacarpal_{s}"] = f"{f}_metacarpal_{s}"
def depth(pb):
    d = 0
    while pb.parent: pb = pb.parent; d += 1
    return d
ctrls = sorted([c for c in MAP if c in rig.pose.bones], key=lambda c: depth(src.pose.bones[MAP[c]]))   # export hierarchy order (rig depth puts MCH-deep FK hands after the metacarpals)
# pelvis translation goes through the torso master (pelvis_fk only rotates)
tor = rig.pose.bones["torso"]; tor.location = tor.bone.matrix_local.to_3x3().inverted() @ (W["pelvis"].translation - src.data.bones["pelvis"].matrix_local.translation); upd()
for c in ctrls:
    b = MAP[c]; Rb = src.data.bones[b].matrix_local; Rc = rig.data.bones[c].matrix_local
    T = W[b] @ Rb.inverted() @ Rc
    rig.pose.bones[c].matrix = T; upd()
# 4. items
def append(blend, name):
    with bpy.data.libraries.load(str(ROOT / blend), link=False) as (s_, d_): d_.objects = [name]
    o = d_.objects[0]; sc.collection.objects.link(o); return o
for n in P.get("hide", []):
    o = bpy.data.objects.get(n)
    if o: o.hide_render = True; o.hide_set(True)
for k, it in P.get("items", {}).items():
    o = append(it["blend"], it["object"]); o.parent = src; o.parent_type = "BONE"; o.parent_bone = it["parent_bone"]; upd()
    if "matrix_local_in_bone" in it:      # grip relative to the bone: the item follows the bone when the pose changes (world matrix only fits the original pose)
        Wi = src.matrix_world @ src.pose.bones[it["parent_bone"]].matrix @ Matrix(it["matrix_local_in_bone"])
        d = (Wi.translation - Matrix(it["matrix_world"]).translation).length * 1000; print("ITEM", k, "local-vs-world mm", round(d, 2)); o.matrix_world = Wi
    else: o.matrix_world = Matrix(it["matrix_world"])
    upd()
err = {n: (src.pose.bones[n].matrix.translation - W[n].translation).length * 1000 for n in W if src.pose.bones[n].constraints}
worst = sorted(err.items(), key=lambda t: -t[1])[:8]
rerr = max(max(abs(x - y) for r1, r2 in zip(src.pose.bones[n].matrix.to_3x3(), W[n].to_3x3()) for x, y in zip(r1, r2)) for n in W if src.pose.bones[n].constraints)
rw = sorted(((n, max(abs(x - y) for r1, r2 in zip(src.pose.bones[n].matrix.to_3x3(), W[n].to_3x3()) for x, y in zip(r1, r2))) for n in W if src.pose.bones[n].constraints), key=lambda t: -t[1])[:6]
print("ROT_WORST", [(k, round(v, 3)) for k, v in rw])
print("TRANSFER max pos err mm", round(max(err.values()), 3), "worst", [(k, round(v, 2)) for k, v in worst], "rot err", round(rerr, 5))
bpy.context.preferences.filepaths.save_version = 0; bpy.ops.wm.save_as_mainfile(filepath=out); print("POSE_CR_DONE")
