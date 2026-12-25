"""Construction operations for a rigid piece in world coordinates (Blender in the background): place the mesh by the
fit parameters, mirror the good half of a symmetric piece and apply the per-axis proportion computed from the views.
CATALOG_JSON_BEGIN
{
  "schema": 2,
  "id": "assembly-piece-world-ops",
  "stages": ["fit", "geometry"],
  "status": "candidate",
  "runtime": "Blender 5.2 in the background (--factory-startup); bpy, bmesh, numpy",
  "inputs": {
    "world": "npz {v, f} (full mesh in <name>_full.npz and the mean of the decimated mesh in <name>.npz) + JSON {params: [rotvec, t, log scale]} from place_by_reference_views.py",
    "mirror": ".blend with the object <NAME>-High in world coordinates; plane y = Y0",
    "proportion": ".blend with the object + JSON {t, s, mean} from place_by_reference_views.py proportion"
  },
  "outputs": {"blend": "new .blend with the object <NAME>-High (absolute path in --out)"},
  "effects": {"files": "writes only the output .blend", "shared_app": false},
  "usage": "blender -b [input.blend] --factory-startup --python Pipeline/assembly/piece_world_ops.py -- <world|mirror|proportion> ...",
  "archetypes": ["plate-armour", "shoulder-accessory"],
  "limits": [
    "mirror applies to a piece that is symmetric in the reference; choose Y0 where the surface is tangent to the plane (apex), otherwise the seam becomes a hard edge",
    "proportion builds the proportion of the new piece ITSELF; never use it to deform an approved piece to fit another",
    "Absolute output paths: in the background, a relative path ended up in C:/"
  ]
}
CATALOG_JSON_END

  world       -- world --npz M.npz --params P.json --name NAME --out OUT.blend
  mirror      -- mirror --name NAME --y0 Y0 --keep front|back [--sy 1.0] --out OUT.blend      (on the open .blend)
  proportion  -- proportion --name NAME --cfg A.json --out OUT.blend                           (on the open .blend)
"""
import argparse
import json
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector


def args():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("world")
    w.add_argument("--npz", required=True)
    w.add_argument("--params", required=True)
    w.add_argument("--name", required=True)
    w.add_argument("--out", required=True)
    m = sub.add_parser("mirror")
    m.add_argument("--name", required=True)
    m.add_argument("--y0", type=float, required=True)
    m.add_argument("--keep", choices=("front", "back"), required=True)
    m.add_argument("--sy", type=float, default=1.0)
    m.add_argument("--out", required=True)
    p = sub.add_parser("proportion")
    p.add_argument("--name", required=True)
    p.add_argument("--cfg", required=True)
    p.add_argument("--out", required=True)
    return ap.parse_args(sys.argv[sys.argv.index("--") + 1:])


def rot(p):
    rv = Vector(p[:3])
    return np.array(Matrix.Rotation(rv.length, 3, rv.normalized())) if rv.length > 1e-12 else np.eye(3)


def world(a):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    F = np.load(a.npz.replace(".npz", "_full.npz"))
    c = np.load(a.npz)["v"].mean(0)
    p = np.array(json.load(open(a.params))["params"])
    V = ((F["v"] - c) * float(np.exp(p[6]))) @ rot(p).T + p[3:6]
    me = bpy.data.meshes.new(a.name + "-High")
    me.from_pydata(V.tolist(), [], F["f"].tolist())
    me.update()
    for poly in me.polygons:
        poly.use_smooth = True
    o = bpy.data.objects.new(a.name + "-High", me)
    bpy.context.scene.collection.objects.link(o)
    return o


def mirror(a):
    o = bpy.data.objects[a.name + "-High"]
    me = o.data
    o.data.transform(Matrix.Translation((0, -a.y0, 0)))
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, 0),
                           plane_no=(0, 1, 0) if a.keep == "front" else (0, -1, 0), clear_outer=True, clear_inner=False)
    bm.to_mesh(me)
    bm.free()
    for x in bpy.data.objects:
        x.select_set(x == o)
    bpy.context.view_layer.objects.active = o
    m = o.modifiers.new("mir", "MIRROR")
    m.use_axis = (False, True, False)
    m.use_mirror_merge = True
    m.merge_threshold = 0.0004
    m.use_clip = True
    bpy.ops.object.modifier_apply(modifier=m.name)
    o.data.transform(Matrix.Diagonal((1.0, a.sy, 1.0, 1.0)))
    o.data.transform(Matrix.Translation((0, a.y0, 0)))
    for poly in o.data.polygons:
        poly.use_smooth = True
    return o


def proportion(a):
    o = bpy.data.objects[a.name + "-High"]
    c = json.load(open(a.cfg))
    s = c["s"]
    o.data.transform(Matrix.Translation(Vector(c["t"])) @ Matrix.Diagonal((s[0], s[1], s[2], 1.0)) @ Matrix.Translation(-Vector(c["mean"])))
    o.data.update()
    return o


def main():
    a = args()
    o = {"world": world, "mirror": mirror, "proportion": proportion}[a.cmd](a)
    bpy.ops.wm.save_as_mainfile(filepath=a.out)
    print("PIECE_WORLD_OPS", a.cmd, o.name, len(o.data.polygons), [round(x, 4) for x in o.dimensions])


main()
