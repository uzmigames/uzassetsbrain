"""Replace a part of a fused Meshy mesh with a separately generated part (a new skull on the old body).
Blender background, two commands:

  blender -b BASE.blend --python Pipeline/assembly/swap_fused_part.py -- dump --object Body-High --out base_mesh.npz
  blender -b PART.blend --python ... -- dump --object Skull --out part_mesh.npz
  (python Pipeline/assembly/fit_part_icp.py ... --out fit.npz)
  blender -b BASE.blend --python ... -- swap --base-object Body-High --part-blend PART.blend --part-object Skull
      --fit fit.npz --params params.json --output _tmp/high_v2.blend [--join]

swap:
  1. appends the part and applies the fit (world = s R part + t);
  2. subtracts each cutter from the part with the Manifold boolean (part must be closed and manifold: Meshy output is).
     A cutter is a rounded prism: box "min"/"max", optional concave front "arc": [centre_y, radius] (D-shaped profile),
     "bevel" (m), optional "noise": [amplitude, scale] (dense voxel remesh + clouds displacement, so the cut surface
     reads as broken bone instead of a flat plastic wall);
  3. drops loose bits of the part smaller than "min_part_new" vertices (remnants between cutters);
  4. deletes the base faces above "zbase" except those inside the kept region ("keep": |x| < ax, y0 < y < y1 —
     y1_top above zy — and z < z1: the old cervical column going up into the new skull base), drops loose bits,
     caps the openings and relaxes the cap ring (so the cut top is not a flat plate);
  5. --join merges both into the base object (one high for the voxel low and the bake).
Why not delete faces with boxes: Meshy fuses jaw, webbing and neck into one closed volume; box deletions leave
visible boxes or open holes into the hollow cranium, and keeping the fused stub shows a flat-bottomed block. The
boolean keeps everything closed. Keep a backdrop where a cut would open a see-through window (the gap between the
mandible ramus and the maxilla must stay dark): lower lateral cutter, taller central cutter.
"""
import argparse
import json
import sys
import time

import bmesh
import bpy
import mathutils
import numpy as np


def arguments():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    d = sub.add_parser("dump")
    d.add_argument("--object", required=True)
    d.add_argument("--out", required=True)
    s = sub.add_parser("swap")
    s.add_argument("--base-object", required=True)
    s.add_argument("--part-blend", required=True)
    s.add_argument("--part-object", required=True)
    s.add_argument("--fit", required=True)
    s.add_argument("--params", required=True, help="JSON string or path to a JSON file")
    s.add_argument("--output", required=True)
    s.add_argument("--join", action="store_true")
    return p.parse_args(sys.argv[sys.argv.index("--") + 1:])


def dump(a):
    o = bpy.data.objects[a.object]
    M = np.array(o.matrix_world)
    me = o.data
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
    ev = np.empty(len(me.edges) * 2, np.int32)
    me.edges.foreach_get("vertices", ev)
    np.savez(a.out, co=co.astype(np.float32), edges=ev.reshape(-1, 2))
    print("DUMP", a.object, len(co))


def loose_parts(bm):
    bm.verts.ensure_lookup_table()
    seen, parts = set(), []
    for v in bm.verts:
        if v.index in seen:
            continue
        st, comp = [v], []
        seen.add(v.index)
        while st:
            x = st.pop()
            comp.append(x)
            for e in x.link_edges:
                y = e.other_vert(x)
                if y.index not in seen:
                    seen.add(y.index)
                    st.append(y)
        parts.append(comp)
    return parts


def cutter_object(C):
    lo, hi = np.array(C["min"], float), np.array(C["max"], float)
    bm = bmesh.new()
    if "arc" in C:
        yc, R = C["arc"]
        xs = np.linspace(lo[0], hi[0], 97)
        poly = [(x, yc - np.sqrt(max(R * R - x * x, 0.0))) for x in xs] + [(hi[0], hi[1]), (lo[0], hi[1])]
        bot = [bm.verts.new((x, y, lo[2])) for x, y in poly]
        top = [bm.verts.new((x, y, hi[2])) for x, y in poly]
        bm.faces.new(bot[::-1])
        bm.faces.new(top)
        for i in range(len(poly)):
            j = (i + 1) % len(poly)
            bm.faces.new((bot[i], bot[j], top[j], top[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    else:
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            v.co = mathutils.Vector(lo + (np.array(v.co) + 0.5) * (hi - lo))
    me = bpy.data.meshes.new("cutter")
    bm.to_mesh(me)
    bm.free()
    cut = bpy.data.objects.new("cutter", me)
    bpy.context.scene.collection.objects.link(cut)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = cut
    cut.select_set(True)
    bv = cut.modifiers.new("bv", 'BEVEL')
    bv.width = C.get("bevel", 0.004)
    bv.segments = 5
    bv.limit_method = 'ANGLE'
    bv.angle_limit = np.radians(30)
    bpy.ops.object.modifier_apply(modifier="bv")
    if C.get("noise"):
        amp, scale = C["noise"]
        rm = cut.modifiers.new("rm", 'REMESH')
        rm.mode = 'VOXEL'
        rm.voxel_size = C.get("voxel", 0.0006)
        bpy.ops.object.modifier_apply(modifier="rm")
        tx = bpy.data.textures.new("n", 'CLOUDS')
        tx.noise_scale = scale
        tx.noise_depth = 3
        dp = cut.modifiers.new("dp", 'DISPLACE')
        dp.texture = tx
        dp.texture_coords = 'GLOBAL'
        dp.strength = amp
        dp.mid_level = 0.5
        bpy.ops.object.modifier_apply(modifier="dp")
    return cut


def swap(a):
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    P = json.loads(open(a.params, encoding="utf-8").read() if a.params.endswith(".json") else a.params)
    f = np.load(a.fit)
    M = np.eye(4)
    M[:3, :3] = float(f["s"]) * f["R"]
    M[:3, 3] = f["t"]
    with bpy.data.libraries.load(a.part_blend) as (src, dst):
        dst.objects = [a.part_object]
    part = dst.objects[0]
    bpy.context.scene.collection.objects.link(part)
    part.data.transform(mathutils.Matrix(M.tolist()))
    for i, C in enumerate(P["cutters"]):
        cut = cutter_object(C)
        t0 = time.time()
        mod = part.modifiers.new("cut", 'BOOLEAN')
        mod.operation = 'DIFFERENCE'
        mod.object = cut
        mod.solver = P.get("solver", 'MANIFOLD')
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        bpy.context.view_layer.objects.active = part
        bpy.ops.object.modifier_apply(modifier="cut")
        print("SWAP_CUT", i, round(time.time() - t0, 1), "s, faces", len(part.data.polygons))
        bpy.data.objects.remove(cut)
    bm = bmesh.new()
    bm.from_mesh(part.data)
    parts = loose_parts(bm)
    bmesh.ops.delete(bm, geom=[v for c in parts if len(c) < P.get("min_part_new", 5000) for v in c], context='VERTS')
    bm.to_mesh(part.data)
    bm.free()
    base = bpy.data.objects[a.base_object]
    base.data.transform(base.matrix_world)
    base.matrix_world = mathutils.Matrix.Identity(4)
    K = P["keep"]
    bm = bmesh.new()
    bm.from_mesh(base.data)

    def kill(c):
        if c.z <= P["zbase"]:
            return False
        y1 = K["y1"] if c.z < K.get("zy", 9.0) else K.get("y1_top", K["y1"])
        return not (abs(c.x) < K["ax"] and K["y0"] < c.y < y1 and c.z < K["z1"])
    bad = [fc for fc in bm.faces if any(kill(v.co) for v in fc.verts)]
    bmesh.ops.delete(bm, geom=bad, context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    parts_b = loose_parts(bm)
    bmesh.ops.delete(bm, geom=[v for c in parts_b if len(c) < P.get("min_part_base", 2000) for v in c], context='VERTS')
    bnd = [e for e in bm.edges if e.is_boundary]
    ring = {v for e in bnd for v in e.verts}
    caps = bmesh.ops.holes_fill(bm, edges=bnd, sides=0)["faces"]
    bmesh.ops.triangulate(bm, faces=caps, quad_method='BEAUTY', ngon_method='BEAUTY')
    capf = [fc for fc in bm.faces if all(v in ring for v in fc.verts)]
    bmesh.ops.subdivide_edges(bm, edges=list({e for fc in capf for e in fc.edges if not e.is_boundary}), cuts=2, use_grid_fill=True)
    near = [v for v in bm.verts if v.co.z > P["zbase"] and v.co.z > K["z1"] - 0.006]
    for _ in range(20):
        bmesh.ops.smooth_vert(bm, verts=near, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.to_mesh(base.data)
    bm.free()
    report = {"part_faces": len(part.data.polygons), "base_faces_removed": len(bad), "base_cap_edges": len(bnd),
              "part_loose_parts": sorted((len(c) for c in parts), reverse=True)[:5]}
    if a.join:
        for o in bpy.context.view_layer.objects:
            o.select_set(o in (base, part))
        bpy.context.view_layer.objects.active = base
        bpy.ops.object.join()
        base.data.materials.clear()
        bm = bmesh.new()
        bm.from_mesh(base.data)
        report.update({"joined_faces": len(base.data.polygons), "non_manifold_edges": sum(1 for e in bm.edges if not e.is_manifold),
                       "boundary_edges": sum(1 for e in bm.edges if e.is_boundary)})
        bm.free()
    bpy.ops.wm.save_as_mainfile(filepath=a.output)
    print("SWAP_DONE", json.dumps(report))


def main():
    a = arguments()
    {"dump": dump, "swap": swap}[a.command](a)


if __name__ == "__main__":
    main()
