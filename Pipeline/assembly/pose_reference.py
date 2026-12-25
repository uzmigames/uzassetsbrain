"""Pose/placement reference: the user sets a pose or a part placement by hand and saves it; the agent reads the exact
numbers instead of a verbal "rotate it about 15 degrees", applies them to a new file and checks how close a result is.
Idea from the Stefan 3D AI animation workflow (save pose reference, then feedback refers to it).

Inside Blender (Text editor > Run Script, or the MCP `execute_blender_code` with this file): adds the sidebar tab
View3D > N > "Ref Pose" with Save / Compare / Apply for the selected objects and, in Pose Mode, the selected bones.

Headless (system Blender, private process; the input .blend is only read):
  blender -b IN.blend --python Pipeline/assembly/pose_reference.py -- save --out ref.json --objects A B [--bones all]
  blender -b IN.blend --python Pipeline/assembly/pose_reference.py -- compare --ref ref.json
  blender -b IN.blend --python Pipeline/assembly/pose_reference.py -- apply --ref ref.json --save-as OUT.blend

JSON: per object the world matrix and the local location / rotation (quaternion and Euler XYZ degrees) / scale, the
parent and a `uniform_scale` flag; per bone of a posed armature the local pose channels and the armature-space matrix.
`compare` reports the world translation (mm), rotation (deg) and scale ratio between the scene and the reference, per
item and as maxima. `apply` writes the local channels of the named items and saves to a new path only (refuses to
overwrite an existing file, including its input). Placement under the project rules is position, rotation and
uniform scale only: a reference with non-uniform object scale is flagged, never silently applied as a fit.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Quaternion

FORMAT = "pose-reference/1"


def _rows(m):
    return [list(r) for r in m]


def _quat_of(rot_mode, quat, euler, axis_angle):
    if rot_mode == "QUATERNION":
        return Quaternion(quat)
    if rot_mode == "AXIS_ANGLE":
        return Quaternion(axis_angle[1:], axis_angle[0])
    return euler.to_quaternion()


def _channels(item):
    q = _quat_of(item.rotation_mode, item.rotation_quaternion, item.rotation_euler, item.rotation_axis_angle)
    s = list(item.scale)
    return {
        "location": list(item.location),
        "rotation_mode": item.rotation_mode,
        "rotation_quaternion": list(q),
        "rotation_euler_deg": [math.degrees(v) for v in q.to_euler("XYZ")],
        "scale": s,
        "uniform_scale": max(s) - min(s) <= 1e-6 * max(abs(v) for v in s),
    }


def _set_channels(item, c):
    item.location = c["location"]
    q = Quaternion(c["rotation_quaternion"])
    mode = item.rotation_mode
    if mode == "QUATERNION":
        item.rotation_quaternion = q
    elif mode == "AXIS_ANGLE":
        axis, angle = q.to_axis_angle()
        item.rotation_axis_angle = [angle, *axis]
    else:
        item.rotation_euler = q.to_euler(mode)
    item.scale = c["scale"]


def capture(objects, bones="selected"):
    """Reference dict for `objects`; armatures in the list also store bones ('selected', 'all' or 'none')."""
    scene = bpy.context.scene
    ref = {"format": FORMAT, "blend": bpy.data.filepath, "frame": scene.frame_current,
           "unit_scale": scene.unit_settings.scale_length, "objects": {}}
    for ob in objects:
        entry = {"type": ob.type, "parent": ob.parent.name if ob.parent else None,
                 "parent_bone": ob.parent_bone or None, "matrix_world": _rows(ob.matrix_world), **_channels(ob)}
        if ob.type == "ARMATURE" and ob.pose and bones != "none":
            sel = [pb for pb in ob.pose.bones if bones == "all" or pb.select]  # Blender 5.x: selection lives on the pose bone
            entry["bones"] = {pb.name: {"matrix": _rows(pb.matrix), **_channels(pb)} for pb in sel}
        ref["objects"][ob.name] = entry
    return ref


def save_reference(path, objects=None, bones="selected"):
    objects = list(objects if objects is not None else bpy.context.selected_objects)
    if not objects:
        raise ValueError("nothing selected to save")
    ref = capture(objects, bones)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(ref, f, indent=1)
    return ref


def _delta(m_now, m_ref):
    a, b = Matrix(m_now), Matrix(m_ref)
    ta, ra, sa = a.decompose()
    tb, rb, sb = b.decompose()
    ang = math.degrees(ra.rotation_difference(rb).angle)
    return {"translation_mm": (ta - tb).length * 1000.0, "rotation_deg": min(ang, 360.0 - ang),
            "scale_ratio": [x / y if y else float("inf") for x, y in zip(sa, sb)]}


def compare(ref):
    """Scene vs reference, per object (world) and per bone (armature space); missing items listed."""
    out, missing = {}, []
    for name, e in ref["objects"].items():
        ob = bpy.data.objects.get(name)
        if ob is None:
            missing.append(name)
            continue
        out[name] = _delta(ob.matrix_world, e["matrix_world"])
        for bn, be in e.get("bones", {}).items():
            pb = ob.pose.bones.get(bn) if ob.pose else None
            if pb is None:
                missing.append(f"{name}:{bn}")
                continue
            out[f"{name}:{bn}"] = _delta(pb.matrix, be["matrix"])
    worst = {"translation_mm": max((d["translation_mm"] for d in out.values()), default=0.0),
             "rotation_deg": max((d["rotation_deg"] for d in out.values()), default=0.0),
             "scale_ratio_dev": max((abs(r - 1.0) for d in out.values() for r in d["scale_ratio"]), default=0.0)}
    return {"items": out, "max": worst, "missing": missing}


def apply_reference(ref, names=None):
    """Write the stored local channels (objects then bones). Returns the flags for non-uniform object scale."""
    flags = []
    for name, e in ref["objects"].items():
        if names and name not in names:
            continue
        ob = bpy.data.objects.get(name)
        if ob is None:
            continue
        if not e["uniform_scale"]:
            flags.append(name)
        _set_channels(ob, e)
        for bn, be in e.get("bones", {}).items():
            pb = ob.pose.bones.get(bn) if ob.pose else None
            if pb is not None:
                _set_channels(pb, be)
    bpy.context.view_layer.update()
    return flags


# ---------------------------------------------------------------- UI
class REFPOSE_Props(bpy.types.PropertyGroup):
    path: bpy.props.StringProperty(name="File", subtype="FILE_PATH", default="//Review/pose-reference.json")
    bones: bpy.props.EnumProperty(name="Bones", items=[("selected", "Selected", ""), ("all", "All", ""),
                                                       ("none", "None", "")], default="selected")
    report: bpy.props.StringProperty(name="Last result", default="")


def _abs(context):
    return bpy.path.abspath(context.scene.refpose.path)


class REFPOSE_OT_save(bpy.types.Operator):
    bl_idname = "refpose.save"
    bl_label = "Save reference"
    bl_description = "Save the selected objects (and posed bones) as the target placement/pose"

    def execute(self, context):
        p = context.scene.refpose
        ref = save_reference(_abs(context), bones=p.bones)
        n_b = sum(len(e.get("bones", {})) for e in ref["objects"].values())
        p.report = f"saved {len(ref['objects'])} objects, {n_b} bones, frame {ref['frame']}"
        self.report({"INFO"}, p.report)
        return {"FINISHED"}


class REFPOSE_OT_compare(bpy.types.Operator):
    bl_idname = "refpose.compare"
    bl_label = "Compare"
    bl_description = "Distance between the current scene and the saved reference"

    def execute(self, context):
        p = context.scene.refpose
        with open(_abs(context), encoding="utf-8") as f:
            r = compare(json.load(f))
        m = r["max"]
        p.report = (f"max {m['translation_mm']:.2f} mm, {m['rotation_deg']:.2f} deg, "
                    f"scale dev {m['scale_ratio_dev']:.4f}; missing {len(r['missing'])}")
        self.report({"INFO"}, p.report)
        return {"FINISHED"}


class REFPOSE_OT_apply(bpy.types.Operator):
    bl_idname = "refpose.apply"
    bl_label = "Apply"
    bl_description = "Set the stored channels on the scene items (undoable)"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        p = context.scene.refpose
        with open(_abs(context), encoding="utf-8") as f:
            flags = apply_reference(json.load(f))
        p.report = "applied" + (f"; NON-UNIFORM scale in {', '.join(flags)}" if flags else "")
        self.report({"WARNING"} if flags else {"INFO"}, p.report)
        return {"FINISHED"}


class REFPOSE_PT_panel(bpy.types.Panel):
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Ref Pose"
    bl_label = "Pose reference"

    def draw(self, context):
        p = context.scene.refpose
        col = self.layout.column()
        col.prop(p, "path")
        col.prop(p, "bones")
        col.operator("refpose.save", icon="FILE_TICK")
        col.operator("refpose.compare", icon="ARROW_LEFTRIGHT")
        col.operator("refpose.apply", icon="IMPORT")
        if p.report:
            col.label(text=p.report)


CLASSES = (REFPOSE_Props, REFPOSE_OT_save, REFPOSE_OT_compare, REFPOSE_OT_apply, REFPOSE_PT_panel)


def register():
    for c in CLASSES:
        if hasattr(bpy.types, c.__name__):
            bpy.utils.unregister_class(getattr(bpy.types, c.__name__))
        bpy.utils.register_class(c)
    bpy.types.Scene.refpose = bpy.props.PointerProperty(type=REFPOSE_Props)


# ---------------------------------------------------------------- CLI
def _cli(argv):
    import argparse
    ap = argparse.ArgumentParser(prog="pose_reference.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("save")
    s.add_argument("--out", required=True)
    s.add_argument("--objects", nargs="+", required=True)
    s.add_argument("--bones", choices=["selected", "all", "none"], default="all")
    c = sub.add_parser("compare")
    c.add_argument("--ref", required=True)
    a = sub.add_parser("apply")
    a.add_argument("--ref", required=True)
    a.add_argument("--save-as", required=True)
    a.add_argument("--only", nargs="+")
    args = ap.parse_args(argv)
    if args.cmd == "save":
        obs = [bpy.data.objects[n] for n in args.objects]
        ref = save_reference(args.out, obs, args.bones)
        print(json.dumps({"saved": args.out, "objects": list(ref["objects"])}))
        return
    with open(args.ref, encoding="utf-8") as f:
        ref = json.load(f)
    if args.cmd == "compare":
        print(json.dumps(compare(ref)))
        return
    out = os.path.abspath(args.save_as)
    if os.path.exists(out) or out == os.path.abspath(bpy.data.filepath):
        raise SystemExit(f"refusing to overwrite {out}")
    flags = apply_reference(ref, args.only)
    bpy.ops.wm.save_as_mainfile(filepath=out, copy=True)
    print(json.dumps({"saved_as": out, "non_uniform_scale": flags, "after": compare(ref)["max"]}))


if "--" in sys.argv and bpy.app.background:
    _cli(sys.argv[sys.argv.index("--") + 1:])
else:
    register()
