"""Fixture of uv_region_unwrap.py --tip-cut-region: a curved cone lock (open root loop, closed tip; region 0, HAIR)
unwrapped whole as one disk, beside a flat patch (region 1, SKIN) with its own UV.
  blender -b --python blender_tip_cut_fixture.py -- build OUT.blend   (prints BUILD {"p90": ...})
  blender -b FILE.blend --python blender_tip_cut_fixture.py -- check   (prints CHECK {...})"""
import json
import runpy
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np

PANELS = runpy.run_path(str(Path(__file__).resolve().parents[1] / "uv_construction_panels.py"), run_name="lib")
mode, *rest = sys.argv[sys.argv.index("--") + 1:]


def regions(me):
    r = np.zeros(len(me.polygons), np.int32)
    me.attributes["UV_region"].data.foreach_get("value", r)
    return r


if mode == "build":
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=False, cap_tris=False, segments=16, radius1=0.02, radius2=0.0, depth=0.12)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=4, use_grid_fill=True)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-6)
    for v in bm.verts:                           # bend the lock: the tip curls over to one side
        t = (v.co.z + 0.06) / 0.12
        v.co.x += 0.08 * t * t
        v.co.z -= 0.02 * t * t
    lock = len(bm.faces)
    patch = bmesh.ops.create_grid(bm, x_segments=4, y_segments=4, size=0.02)
    for v in patch["verts"]:
        v.co.x -= 0.08
    me = bpy.data.meshes.new("Lock")
    bm.to_mesh(me)
    ob = bpy.data.objects.new("Lock", me)
    bpy.context.scene.collection.objects.link(ob)
    region = np.array([0 if i < lock else 1 for i in range(len(me.polygons))], np.int32)
    me.attributes.new("UV_region", "INT", "FACE").data.foreach_set("value", region)
    me.attributes.new("Material_ID", "INT", "FACE").data.foreach_set("value", np.where(region == 0, 1, 0))
    me.uv_layers.new(name="UVMap")
    for e in me.edges:
        e.use_seam = False
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=0.05)
    bpy.ops.object.mode_set(mode="OBJECT")
    m = PANELS["measure"](ob, region)
    bpy.ops.wm.save_as_mainfile(filepath=rest[0])
    print("BUILD " + json.dumps({"p90": PANELS["panel_p90"](m, 0)}))
else:
    me = bpy.data.objects["Lock"].data
    uv = me.uv_layers.active.data
    region = regions(me)
    print("CHECK " + json.dumps({"uv": [list(uv[i].uv) for i in range(len(me.loops))],
                                 "region": region.tolist(),
                                 "corners": [[p.index, li, vi] for p in me.polygons
                                             for li, vi in zip(p.loop_indices, p.vertices)]}))
