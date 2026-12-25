"""Low poly for organic or noisy Meshy highs: voxel remesh -> corrective smooth -> collapse decimation -> shrinkwrap.

  blender -b WORK.blend --python Pipeline/retopology/retopo_voxel_low.py -- --high 00-Corpo-High --low 00-Corpo-Low
      --voxel 0.0012 --target-tris 22000 [--smooth 2] [--feature-weight 0] --output _tmp/<agent>/low.blend

Why: direct decimation of a Meshy high inherits its pleats and spikes (00-Corpo: 412 edges with dihedral > 120 deg)
and every UV unwrap folds there. The voxel pass (1.2 mm on a 1.80 m character, 1.5 mm on the grimoire) removes
noise below the voxel size, which the normal bake brings back; the shrinkwrap pulls the decimated low back onto the
voxel surface. The voxel also fuses gaps smaller than itself (teeth, finger joints): check them in the fidelity
pairs. Hidden geometry of the high (parts buried inside other parts) is not represented in the low: the report
gives high->low distances; a large max with points inside the low volume is expected, visible far points are not.
--feature-weight > 0 keeps more triangles where curvature is high (vertex group on the decimation); 0 = uniform.
Voxel remesh output is quads: the decimation ratio is computed so the triangulated result has --target-tris.
"""
import argparse
import json
import sys

import bmesh
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree


def arguments():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--high", required=True)
    p.add_argument("--low", required=True, help="name of the low object to create (replaced if it exists)")
    p.add_argument("--voxel", type=float, required=True, help="voxel size in metres")
    p.add_argument("--target-tris", type=int, required=True)
    p.add_argument("--smooth", type=int, default=2, help="corrective smooth iterations after the remesh")
    p.add_argument("--feature-weight", type=float, default=0.0)
    p.add_argument("--output", required=True)
    return p.parse_args(sys.argv[sys.argv.index("--") + 1:])


def bvh(o):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.transform(o.matrix_world)
    return bm, BVHTree.FromBMesh(bm)


def main():
    a = arguments()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    sc, vl = bpy.context.scene, bpy.context.view_layer
    high = bpy.data.objects[a.high]
    old = bpy.data.objects.get(a.low)
    if old:
        bpy.data.objects.remove(old)
    low = high.copy()
    low.data = high.data.copy()
    low.name = low.data.name = a.low
    sc.collection.objects.link(low)
    low.modifiers.clear()
    vl.update()
    for o in list(vl.objects):
        o.select_set(False)
    vl.objects.active = low
    low.select_set(True)
    low.data.remesh_voxel_size = a.voxel
    low.data.remesh_voxel_adaptivity = 0
    bpy.ops.object.voxel_remesh()
    if a.smooth:
        sm = low.modifiers.new("sm", 'CORRECTIVE_SMOOTH')
        sm.factor = 0.5
        sm.iterations = a.smooth
        sm.smooth_type = 'SIMPLE'
        sm.use_only_smooth = True
        bpy.ops.object.modifier_apply(modifier="sm")
    ref = low.copy()
    ref.data = low.data.copy()
    sc.collection.objects.link(ref)
    if a.feature_weight > 0:
        vg = low.vertex_groups.new(name="keep")
        b = bmesh.new()
        b.from_mesh(low.data)
        b.normal_update()
        curv = np.zeros(len(b.verts))
        for v in b.verts:
            if v.link_edges:
                curv[v.index] = max(1 - v.normal.dot(e.other_vert(v).normal) for e in v.link_edges)
        for _ in range(3):                                   # spread so whole small features are kept
            nxt = curv.copy()
            for v in b.verts:
                nxt[v.index] = max([curv[v.index]] + [curv[e.other_vert(v).index] * 0.8 for e in v.link_edges])
            curv = nxt
        w = np.clip((curv - 0.02) / 0.15, 0, 1)
        for i in np.flatnonzero(w > 0):
            vg.add([int(i)], float(w[i]), 'REPLACE')
        b.free()
    quads = len(low.data.polygons)
    d = low.modifiers.new("d", 'DECIMATE')
    d.decimate_type = 'COLLAPSE'
    d.ratio = min(1.0, a.target_tris / (2.0 * quads))
    d.use_collapse_triangulate = True
    if a.feature_weight > 0:
        d.vertex_group = "keep"
        d.vertex_group_factor = a.feature_weight
        d.invert_vertex_group = True
    bpy.ops.object.modifier_apply(modifier="d")
    sw = low.modifiers.new("sw", 'SHRINKWRAP')
    sw.target = ref
    sw.wrap_method = 'NEAREST_SURFACEPOINT'
    bpy.ops.object.modifier_apply(modifier="sw")
    bpy.data.objects.remove(ref)
    for p in low.data.polygons:
        p.use_smooth = True
    low.data.materials.clear()
    hb, ht = bvh(high)
    lb, lt = bvh(low)
    hb.verts.ensure_lookup_table()
    idx = np.random.default_rng(0).choice(len(hb.verts), min(40000, len(hb.verts)), replace=False)
    d_hl = np.array([lt.find_nearest(hb.verts[i].co)[3] for i in idx])
    d_lh = np.array([ht.find_nearest(v.co)[3] for v in lb.verts])
    print("VOXEL_LOW", json.dumps({"voxel_mm": a.voxel * 1000, "tris": len(low.data.polygons), "smooth": a.smooth,
                                   "high_to_low_mm_p50_p95_p99_max": np.percentile(d_hl * 1000, [50, 95, 99, 100]).round(3).tolist(),
                                   "low_to_high_mm_p50_p95_p99_max": np.percentile(d_lh * 1000, [50, 95, 99, 100]).round(3).tolist()}))
    bpy.ops.wm.save_as_mainfile(filepath=a.output, copy=True)


if __name__ == "__main__":
    main()
