"""Blender side of the xatlas organic UV chain: export the low's triangles, then apply the xatlas charts back.

  blender -b LOW.blend --python Pipeline/uv/uv_xatlas_apply.py -- export --object OBJ --out _tmp/<agent>/tris.npz
  (Tools/mesh-venv python) Pipeline/uv/uv_xatlas_charts.py --tris tris.npz --out xa.npz
  blender -b LOW.blend --python Pipeline/uv/uv_xatlas_apply.py -- apply --object OBJ --uv xa.npz --output OUT.blend

apply:
  - writes the per-corner UVs (same corner order as export; the low must be triangles and unchanged in between);
  - un-mirrors every island with negative signed UV area (xatlas mirrors ~half of them; mirrored islands break the
    tangent frame of game normal maps and the UV gate counts them as flipped);
  - gives islands with zero UV area (degenerate triangles) a tiny valid triangle;
  - marks seams at UV discontinuities and saves OUT.blend (no .blend1, no thumbnail).
Then: uv_fold_repair_pack.py --mode repair -> normalize_uv_islands.py -> uv_fold_repair_pack.py --mode pack ->
validate_uv_mesh.py (skill professional-uv, "Variant: full anatomy (00-Corpo, skeleton)").
"""
import argparse
import sys

import bmesh
import bpy
import numpy as np


def arguments():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    e = sub.add_parser("export")
    e.add_argument("--object", required=True)
    e.add_argument("--out", required=True)
    ap = sub.add_parser("apply")
    ap.add_argument("--object", required=True)
    ap.add_argument("--uv", required=True)
    ap.add_argument("--output", required=True)
    return p.parse_args(sys.argv[sys.argv.index("--") + 1:])


def signed_area(tri_uv):
    return 0.5 * ((tri_uv[:, 1, 0] - tri_uv[:, 0, 0]) * (tri_uv[:, 2, 1] - tri_uv[:, 0, 1])
                  - (tri_uv[:, 2, 0] - tri_uv[:, 0, 0]) * (tri_uv[:, 1, 1] - tri_uv[:, 0, 1]))


def export(a):
    o = bpy.data.objects[a.object]
    me = o.data
    if any(len(p.vertices) != 3 for p in me.polygons):
        raise SystemExit("the low must be triangulated before the UV chain (the bake uses the same triangles)")
    V = np.array([list(o.matrix_world @ v.co) for v in me.vertices], np.float32)
    F = np.array([list(p.vertices) for p in me.polygons], np.uint32)
    np.savez(a.out, V=V, F=F)
    print("XATLAS_EXPORT", V.shape, F.shape)


def apply(a):
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    o = bpy.data.objects[a.object]
    me = o.data
    uv = np.load(a.uv)["uv"]
    if len(uv) != len(me.polygons):
        raise SystemExit(f"UV file has {len(uv)} triangles, the low has {len(me.polygons)}: re-export")
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    lay = me.uv_layers.active
    buf = np.zeros((len(me.loops), 2), np.float32)
    for p in me.polygons:
        for k, li in enumerate(p.loop_indices):
            buf[li] = uv[p.index, k]
    parent = list(range(len(me.polygons)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    corner = {}
    for p in me.polygons:                                # islands = faces sharing a vertex at the same UV
        for li in p.loop_indices:
            key = (me.loops[li].vertex_index, round(float(buf[li, 0]), 7), round(float(buf[li, 1]), 7))
            if key in corner:
                r1, r2 = find(corner[key]), find(p.index)
                if r1 != r2:
                    parent[r1] = r2
            else:
                corner[key] = p.index
    roots = np.array([find(i) for i in range(len(me.polygons))])
    sa = signed_area(buf.reshape(-1, 3, 2))
    flipped = 0
    for r in np.unique(roots):
        fs = np.flatnonzero(roots == r)
        if sa[fs].sum() < 0:
            lis = np.array([li for f in fs for li in me.polygons[int(f)].loop_indices])
            cx = 0.5 * (buf[lis, 0].min() + buf[lis, 0].max())
            buf[lis, 0] = 2 * cx - buf[lis, 0]
            flipped += 1
    sa = signed_area(buf.reshape(-1, 3, 2))
    fixed = 0
    for r in np.unique(roots):
        fs = np.flatnonzero(roots == r)
        if abs(sa[fs]).sum() < 1e-14:
            for f in fs:
                lis = list(me.polygons[int(f)].loop_indices)
                base = buf[lis].mean(0)
                for k, li in enumerate(lis):
                    buf[li] = base + np.array([[0, 0], [2e-4, 0], [0, 2e-4]][k])
            fixed += 1
    lay.data.foreach_set("uv", buf.ravel())
    bm = bmesh.new()
    bm.from_mesh(me)
    uvl = bm.loops.layers.uv.active
    for e in bm.edges:
        lf = e.link_faces
        if len(lf) != 2:
            e.seam = True
            continue

        def at(f, v):
            return next(tuple(np.round(l[uvl].uv, 7)) for l in f.loops if l.vert == v)
        e.seam = any(at(lf[0], v) != at(lf[1], v) for v in e.verts)
    bm.to_mesh(me)
    bm.free()
    bpy.ops.wm.save_as_mainfile(filepath=a.output)
    print("XATLAS_APPLY", {"islands": int(len(np.unique(roots))), "unmirrored": flipped, "zero_area_fixed": fixed,
                           "seams": sum(1 for e in me.edges if e.use_seam)})


def main():
    a = arguments()
    {"export": export, "apply": apply}[a.command](a)


if __name__ == "__main__":
    main()
