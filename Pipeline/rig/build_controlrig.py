"""Rigify control rig for the UE5-named export skeleton. Steps:
 1. metarig = exact copy of the export bones (head, tail, roll) for the chains below; chains connected (heads already sit on the
    parent tails, so nothing moves); Rigify types: basic_spine (pelvis..spine_05), super_head (neck..head), super_copy (jaw,
    clavicles, metacarpals), arm / leg (IK-FK with pole, 1 segment), super_finger (fingers and thumb, flexion about local X); a heel
    bone per foot for the leg's foot roll.
 2. generate the Rigify rig.
 3. every copied export bone gets Copy Transforms from its DEF- bone (same rest matrix, so the rest pose is identical).
 4. finger controls get hinge Limit Rotation constraints in local space (DIP/PIP: X only, -10..110; MCP: X -20..95, Z +-20), so a
    finger cannot bend sideways or backwards.
blender -b comp_v2.blend --python build_controlrig.py -- OUT.blend"""
import bpy, sys, math, json
import addon_utils
from mathutils import Vector
out = sys.argv[sys.argv.index("--") + 1]
bpy.ops.preferences.addon_enable(module="rigify")
src = bpy.data.objects["Armature"]
CHAINS = [("spines.basic_spine", ["pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05"], {"pivot_pos": 2}),
          ("spines.super_head", ["neck_01", "neck_02", "head"], {}), ("basic.super_copy", ["jaw"], {})]
for s in "lr":
    CHAINS += [("basic.super_copy", [f"clavicle_{s}"], {}),
               ("limbs.arm", [f"upperarm_{s}", f"lowerarm_{s}", f"hand_{s}"], {"segments": 1}),
               ("limbs.leg", [f"thigh_{s}", f"calf_{s}", f"foot_{s}", f"ball_{s}"], {"segments": 1})]
    for f in ("index", "middle", "ring", "pinky"):
        CHAINS += [("basic.super_copy", [f"{f}_metacarpal_{s}"], {}),
                   ("limbs.super_finger", [f"{f}_01_{s}", f"{f}_02_{s}", f"{f}_03_{s}"], {"primary_rotation_axis": "X"})]
    CHAINS += [("limbs.super_finger", [f"thumb_01_{s}", f"thumb_02_{s}", f"thumb_03_{s}"], {"primary_rotation_axis": "X"})]
names = [n for _, ch, _ in CHAINS for n in ch]
# 1. metarig
bpy.ops.object.mode_set(mode="OBJECT") if bpy.context.object and bpy.context.object.mode != "OBJECT" else None
md = bpy.data.armatures.new("metarig"); meta = bpy.data.objects.new("metarig", md); bpy.context.scene.collection.objects.link(meta)
meta.matrix_world = src.matrix_world.copy()
for o in bpy.context.view_layer.objects: o.select_set(False)
bpy.context.view_layer.objects.active = meta; meta.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
SB = src.data.bones
for n in names:
    b = SB[n]; e = md.edit_bones.new(n); e.head = b.head_local; e.tail = b.tail_local
    e.align_roll(b.matrix_local.to_3x3().col[2]); e.use_deform = True
for n in names:
    b = SB[n]; e = md.edit_bones[n]; p = b.parent
    while p is not None and p.name not in names: p = p.parent
    if p is not None:
        e.parent = md.edit_bones[p.name]
        e.use_connect = (b.head_local - p.tail_local).length < 1e-5 and not any(n == ch[0] for _, ch, _ in CHAINS if len(ch) > 1 and ch[0] == n and p.name not in ch)
# chain starts are not connected to bones outside their chain; inside a chain everything is connected
for _, ch, _ in CHAINS:
    md.edit_bones[ch[0]].use_connect = False
    for c in ch[1:]: md.edit_bones[c].use_connect = True
# heel bones (leg foot roll): at the back of the heel on the floor, pointing across the foot
for s, sx in (("l", 1), ("r", -1)):
    f = md.edit_bones[f"foot_{s}"]; h = md.edit_bones.new(f"heel_{s}"); back = Vector((f.head.x, f.head.y + 0.05, 0.02))
    h.head = back - Vector((0.04 * sx, 0, 0)); h.tail = back + Vector((0.04 * sx, 0, 0)); h.roll = 0; h.parent = f; h.use_connect = False; h.use_deform = False
coll = md.collections.new("Rig")
for b in md.edit_bones: coll.assign(b)
bpy.ops.object.mode_set(mode="POSE")
coll.rigify_ui_row = 1
for rt, ch, params in CHAINS:
    pb = meta.pose.bones[ch[0]]; pb.rigify_type = rt
    for k, v in params.items():
        if hasattr(pb.rigify_parameters, k): setattr(pb.rigify_parameters, k, v)
        else: print("PARAM_MISSING", rt, k)
bpy.ops.object.mode_set(mode="OBJECT")
# 2. generate
bpy.context.view_layer.objects.active = meta; meta.select_set(True)
bpy.ops.pose.rigify_generate()
rig = meta.data.rigify_target_rig or next(o for o in bpy.data.objects if o.type == "ARMATURE" and o.name.startswith("RIG"))
print("RIG", rig.name, len(rig.data.bones), "bones")
# 3. offset bones: Rigify re-rolls the limb chains (arms ~12 deg, legs 162-180 deg about the bone axis), so each DEF bone gets a
#    child EXP-<name> with the export bone's exact rest head/tail/roll; the export bone copies EXP (rest identical, no twist)
for o in bpy.context.view_layer.objects: o.select_set(False)
bpy.context.view_layer.objects.active = rig; rig.select_set(True); bpy.ops.object.mode_set(mode="EDIT")
miss = []
for n in names:
    d = rig.data.edit_bones.get(f"DEF-{n}") or rig.data.edit_bones.get(f"ORG-{n}")
    if d is None: miss.append(n); continue
    b = SB[n]; e = rig.data.edit_bones.new(f"EXP-{n}"); e.head = b.head_local; e.tail = b.tail_local
    e.align_roll(b.matrix_local.to_3x3().col[2]); e.parent = d; e.use_connect = False; e.use_deform = False
bpy.ops.object.mode_set(mode="OBJECT")
bpy.context.view_layer.objects.active = src
for n in names:
    if n in miss: continue
    c = src.pose.bones[n].constraints.new("COPY_TRANSFORMS"); c.target = rig; c.subtarget = f"EXP-{n}"; c.name = "CR"
print("MISSING_DEF", miss)
# 4. finger hinge limits on the FK controls
lim = 0
for s in "lr":
    for f in ("index", "middle", "ring", "pinky", "thumb"):
        for k in ("01", "02", "03"):
            ctl = rig.pose.bones.get(f"{f}_{k}_{s}")
            if ctl is None: continue
            c = ctl.constraints.new("LIMIT_ROTATION"); c.owner_space = "LOCAL"; c.use_limit_x = c.use_limit_y = c.use_limit_z = True
            c.min_x, c.max_x = math.radians(-20 if k == "01" else -10), math.radians(95 if k == "01" else 110)
            c.min_y = c.max_y = 0.0
            c.min_z, c.max_z = (math.radians(-20), math.radians(20)) if k == "01" and f != "thumb" else (0.0, 0.0)
            if f == "thumb" and k == "01": c.min_x, c.max_x, c.min_z, c.max_z = math.radians(-60), math.radians(60), math.radians(-60), math.radians(60)
            lim += 1
print("FINGER_LIMITS", lim)
# check: rest pose identical
bpy.context.view_layer.update()
err = max((src.pose.bones[n].matrix.translation - src.data.bones[n].matrix_local.translation).length for n in names if n not in miss)
rerr = max((src.pose.bones[n].matrix.to_3x3() - src.data.bones[n].matrix_local.to_3x3()).median_scale if False else
           max(abs(a - b) for ra, rb in zip(src.pose.bones[n].matrix.to_3x3(), src.data.bones[n].matrix_local.to_3x3()) for a, b in zip(ra, rb)) for n in names if n not in miss)
print("REST_CHECK pos err mm", round(err * 1000, 5), "rot err", round(rerr, 7))
json.dump({"controls": sorted(b.name for b in rig.data.bones if not b.name.startswith(("DEF-", "ORG-", "MCH-"))),
           "def": sorted(b.name for b in rig.data.bones if b.name.startswith("DEF-"))}, open(out.replace(".blend", "_bones.json"), "w"), indent=0)
bpy.context.preferences.filepaths.save_version = 0; bpy.ops.wm.save_as_mainfile(filepath=out); print("CONTROLRIG_DONE")
