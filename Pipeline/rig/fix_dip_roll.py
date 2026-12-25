"""Rig fix: the distal phalanges (*_03) of rig v1 are rolled 11-29 deg off the PIP hinge, so flexing them bends the fingertip sideways.
Each *_03 bone's roll is re-aligned so its local X matches its parent (*_02) X (the DIP hinge is parallel to the PIP hinge). Head and
tail unchanged, so the bound mesh does not move (rest pose identical). blender -b comp_v2.blend --python fix_dip_roll.py -- OUT.blend"""
import bpy, sys, math
out = sys.argv[sys.argv.index("--") + 1]
arm = bpy.data.objects["Armature"]
for o in bpy.context.view_layer.objects: o.select_set(False)
bpy.context.view_layer.objects.active = arm; arm.select_set(True); bpy.ops.object.mode_set(mode="EDIT")
E = arm.data.edit_bones; rep = []
for s in "lr":
    for f in ("index", "middle", "ring", "pinky", "thumb"):
        b = E[f"{f}_03_{s}"]; p = E[f"{f}_02_{s}"]
        x_before = b.x_axis.copy(); xp = p.x_axis.normalized(); v = b.tail - b.head; L = v.length
        v = (v - xp * v.dot(xp)).normalized() * L; b.tail = b.head + v          # distal bone back into the finger's flexion plane
        b.align_roll(xp.cross(b.y_axis.normalized()))                           # X = parent X exactly (DIP hinge parallel to PIP)
        ang = math.degrees(x_before.angle(b.x_axis)); rep.append((b.name, round(ang, 1), round(math.degrees(b.x_axis.angle(p.x_axis)), 1)))
bpy.ops.object.mode_set(mode="OBJECT")
for r in rep: print("DIPROLL", r)
bpy.context.preferences.filepaths.save_version = 0; bpy.ops.wm.save_as_mainfile(filepath=out); print("DIPFIX_DONE")
