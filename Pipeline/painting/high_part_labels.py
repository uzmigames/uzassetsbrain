"""Label hardware parts (buckle frames, pins, rivets) on a single-surface high and bake the label onto the low UV.

For highs that come as one fused surface (Meshy): metal has no material ID, so each part is described in world space
and labelled per vertex, then baked high->low like any material mask. Recipe (parts JSON) is stored in the piece
report so the mask can be rebuilt without temporary files.

  blender -b piece.blend --python high_part_labels.py -- dump --high HIGH --out high.npz
  python high_part_labels.py label --high-npz high.npz --parts parts.json --out metal_vert.npy [--report R.json]
  blender -b piece.blend --python high_part_labels.py -- bake --high HIGH --low LOW --weights metal_vert.npy
          --out metal.npy [--resolution 2048 --ray 0.006 --cage 0.003 --margin 16]
  python high_part_labels.py inject --work W --mask metal.npy      (puts the baked label in W/raster.npz as L)

parts.json: {"world_parts": [...]} or a list; each part (metres, world space of the piece):
  {"name", "type": "rod",   "axis": [[x,y,z], ...], "tol": 0.0021, "away_min": 0.15}
      a vertex is metal when it is within tol of the rod axis polyline AND its normal points away from the axis
      (keeps the strap under the bar out)
  {"name", "type": "dome",  "apex": [x,y,z], "core": 0.0025, "radius": 0.0049, "shell": 0.0006}
      sphere fitted to the vertices within core of the apex; metal = vertices on that sphere (|d - R| < shell),
      on the apex side, within radius of the dome axis (keeps the flat strap around a rivet out)
  {"name", "type": "added", "index_range": [i0, i1], "center": [x,y,z], "radius": 0.006}
      geometry appended to the high (e.g. rivet domes added later): vertex index range near center
Afterwards, pinholes are closed (a vertex joins when >= 60% of its neighbours are metal, two passes).
Axis points are rod-surface picks pushed by the rod radius along the view (see the piece report for how they were
picked); check the result in several views before baking (uniform colour per label on the high).
"""
import argparse
import json
import sys


def _blender_main(argv):
    import bpy
    import numpy as np
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("dump"); d.add_argument("--high", required=True); d.add_argument("--out", required=True)
    b = sub.add_parser("bake")
    for k in ("--high", "--low", "--weights", "--out"):
        b.add_argument(k, required=True)
    b.add_argument("--resolution", type=int, default=2048); b.add_argument("--ray", type=float, default=0.006)
    b.add_argument("--cage", type=float, default=0.003); b.add_argument("--margin", type=int, default=16)
    a = p.parse_args(argv)
    hi = bpy.data.objects[a.high]
    if a.cmd == "dump":
        me = hi.data; me.calc_loop_triangles()
        t = np.zeros(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get("vertices", t)
        co = np.zeros(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", co)
        no = np.zeros(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("normal", no)
        mw = np.array(hi.matrix_world)
        if not np.allclose(mw, np.eye(4), atol=1e-6):
            raise ValueError("high must have its transform applied (world == local)")
        np.savez(a.out, co=co.reshape(-1, 3), no=no.reshape(-1, 3), tris=t.reshape(-1, 3))
        print("HIGH_DUMP_DONE", json.dumps({"vertices": len(me.vertices), "triangles": len(t) // 3}))
        return
    lo = bpy.data.objects[a.low]; w = np.load(a.weights).astype(np.float32)
    if len(w) != len(hi.data.vertices):
        raise ValueError(f"weights {len(w)} != high vertices {len(hi.data.vertices)}")
    att = hi.data.attributes.new("PartMask", "FLOAT", "POINT"); att.data.foreach_set("value", w)
    sc = bpy.context.scene; sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 1
    for c in bpy.data.collections:
        c.hide_render = False; c.hide_viewport = False

    def vis(lc):
        lc.exclude = False; lc.hide_viewport = False
        for ch in lc.children:
            vis(ch)
    vis(bpy.context.view_layer.layer_collection)
    m = bpy.data.materials.new("PartEmit"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = "PartMask"; at.attribute_type = "GEOMETRY"
    em = nt.nodes.new("ShaderNodeEmission"); o = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(at.outputs["Fac"], em.inputs["Color"]); nt.links.new(em.outputs[0], o.inputs["Surface"])
    hi.data.materials.clear(); hi.data.materials.append(m)
    img = bpy.data.images.new("part_bake", a.resolution, a.resolution, float_buffer=True, is_data=True)
    lm = bpy.data.materials.new("LowBake"); lm.use_nodes = True
    tn = lm.node_tree.nodes.new("ShaderNodeTexImage"); tn.image = img; lm.node_tree.nodes.active = tn
    lo.data.materials.clear(); lo.data.materials.append(lm)
    for ob in bpy.context.view_layer.objects:
        ob.select_set(False)
    for ob in (hi, lo):
        ob.hide_set(False); ob.hide_render = False; ob.select_set(True)
    bpy.context.view_layer.objects.active = lo
    bpy.ops.object.bake(type="EMIT", use_selected_to_active=True, cage_extrusion=a.cage, max_ray_distance=a.ray,
                        margin=a.margin, margin_type="EXTEND")
    px = np.array(img.pixels[:], np.float32).reshape(a.resolution, a.resolution, 4)[..., 0]   # row 0 = v 0
    np.save(a.out, px)
    print("PART_BAKE_DONE", json.dumps({"resolution": a.resolution, "fraction_gt_0.5": float((px > 0.5).mean())}))


def _label(a):
    import numpy as np
    import scipy.sparse as sp
    from scipy.spatial import cKDTree
    h = np.load(a.high_npz); co = h["co"].astype(np.float64); no = h["no"].astype(np.float64); T = h["tris"]
    no /= np.linalg.norm(no, axis=1, keepdims=True) + 1e-12
    data = json.loads(open(a.parts, encoding="utf-8").read())
    parts = data["world_parts"] if isinstance(data, dict) else data
    n = len(co); tree = cKDTree(co); metal = np.zeros(n, bool); rep = []
    for part in parts:
        if part["type"] == "rod":
            pts = np.array(part["axis"], float)
            seg = np.concatenate([np.linspace(pts[i], pts[i + 1], 40) for i in range(len(pts) - 1)])
            tol = part["tol"]
            cand = np.unique(np.concatenate([np.array(x, int) for x in tree.query_ball_point(seg, tol + 0.0005)]))
            dd, ii = cKDTree(seg).query(co[cand])
            away = ((co[cand] - seg[ii]) * no[cand]).sum(1) / (dd + 1e-12)
            sel = cand[(dd < tol) & (away > part["away_min"])]
        elif part["type"] == "dome":
            _, v0 = tree.query(part["apex"]); apex = co[v0]
            core = np.array(tree.query_ball_point(apex, part["core"]), int); X = co[core]
            sol = np.linalg.lstsq(np.c_[2 * X, np.ones(len(X))], (X ** 2).sum(1), rcond=None)[0]
            c = sol[:3]; R = np.sqrt(sol[3] + c @ c)
            cand = np.array(tree.query_ball_point(apex, part["radius"] * 1.6), int)
            dist = np.linalg.norm(co[cand] - c, axis=1)
            ax = (apex - c) / np.linalg.norm(apex - c); rel = co[cand] - c
            rad = np.linalg.norm(rel - np.outer(rel @ ax, ax), axis=1)
            sel = cand[(np.abs(dist - R) < part["shell"]) & (rad < part["radius"]) & ((rel @ ax) > 0)]
        elif part["type"] == "added":
            ids = np.arange(part["index_range"][0], min(part["index_range"][1], n))
            sel = ids[np.linalg.norm(co[ids] - np.array(part["center"]), axis=1) < part["radius"]]
        else:
            raise ValueError("unknown part type: " + part["type"])
        metal[sel] = True
        rep.append({"name": part["name"], "type": part["type"], "vertices": int(len(sel))})
    e = np.unique(np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0)
    A = sp.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)).tocsr(); A = A + A.T
    deg = np.asarray(A.sum(1)).ravel()
    for _ in range(2):
        metal |= ((A @ metal.astype(float)) / np.maximum(deg, 1)) >= 0.6
    np.save(a.out, metal.astype(np.float32))
    out = {"parts": rep, "metal_vertices": int(metal.sum()), "vertices": n}
    if a.report:
        open(a.report, "w", encoding="utf-8").write(json.dumps(out, indent=1))
    print("PART_LABELS_DONE", json.dumps(out))


def _inject(a):
    import numpy as np
    rz = dict(np.load(f"{a.work}/raster.npz")); m = np.load(a.mask); valid = rz["tri_id"] >= 0
    if m.shape != valid.shape:
        raise ValueError(f"mask {m.shape} != raster {valid.shape}: bake at the fields resolution")
    rz["L"] = np.where(valid, m, 0).astype(rz["L"].dtype)
    np.savez(f"{a.work}/raster.npz", **rz)
    print("PART_INJECT_DONE", json.dumps({"fraction_of_valid_gt_0.5": float((rz["L"][valid] > 0.5).mean())}))


def main():
    if "bpy" in sys.modules or "--" in sys.argv and sys.argv[0].lower().endswith("blender.exe"):
        _blender_main(sys.argv[sys.argv.index("--") + 1:]); return
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    lb = sub.add_parser("label"); lb.add_argument("--high-npz", required=True); lb.add_argument("--parts", required=True)
    lb.add_argument("--out", required=True); lb.add_argument("--report")
    ij = sub.add_parser("inject"); ij.add_argument("--work", required=True); ij.add_argument("--mask", required=True)
    a = p.parse_args()
    {"label": _label, "inject": _inject}[a.cmd](a)


try:
    import bpy  # noqa: F401  (inside Blender)
except ImportError:
    pass
main()
