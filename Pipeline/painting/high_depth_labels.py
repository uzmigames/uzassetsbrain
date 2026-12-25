"""Material labels on the HIGH (v3) from a depth map: per vertex, the offset d (mm) of the surface outside the 30 mm iron post box of the
nearest post, plus thin-sheet detection (a facing surface within T mm behind) for the cloth. Labels as vertex colours
(iron grey, leather brown, cloth red, orb blue) for review renders and for the UzPainter ID bake.
blender -b high_v3w.blend --python label_high.py -- OUT.blend [rules.json]"""
import bpy, bmesh, sys, json, math, numpy as np
from mathutils.bvhtree import BVHTree
a = sys.argv[sys.argv.index("--") + 1:]; out = a[0]; R = json.load(open(a[1])) if len(a) > 1 else {}
PX, PY, H = R.get("px", 75.0), R.get("py", 70.0), R.get("half", 15.0)
D_IRON, D_WRAP = R.get("d_iron", 1.0), R.get("d_wrap", 6.0); Z_WRAP = R.get("z_wrap", [205.0, 300.0]); Z_CLOTH = R.get("z_cloth", [95.0, 300.0])
T_SHEET = R.get("sheet_mm", 3.0)
COL = {"ferro": (0.35, 0.36, 0.38, 1), "couro": (0.42, 0.22, 0.10, 1), "pano": (0.70, 0.06, 0.08, 1), "orbe": (0.10, 0.30, 1.0, 1)}
stats = {}
for o in [x for x in bpy.data.objects if x.type == "MESH"]:
    me = o.data; M = o.matrix_world
    if o.name.startswith("High-Orbe"): lab = np.full(len(me.vertices), 3)
    elif o.name.startswith("High-Ferro"): lab = np.zeros(len(me.vertices), int)
    else:
        bm = bmesh.new(); bm.from_mesh(me); bm.transform(M); bm.normal_update(); B = BVHTree.FromBMesh(bm); bm.verts.ensure_lookup_table()
        co = np.array([tuple(v.co) for v in bm.verts]) * 1000; nr = np.array([tuple(v.normal) for v in bm.verts])
        x, y, z = co[:, 0], co[:, 1], co[:, 2]; cx = np.sign(x) * PX; cy = np.sign(y) * PY
        dx, dy = np.abs(x - cx), np.abs(y - cy); d = np.maximum(dx, dy) - H; nearpost = (dx < H + 25) & (dy < H + 25)
        # depth = thickness under each point (ray along -normal to the next surface): cloth sheets < T_CLOTH mm, wrapped posts are solid
        t = np.load(R.get("thick", "thick.npy")) if o.name == "High-Fonte-Exterior" else np.full(len(co), 99.0)
        lab = np.zeros(len(co), int)
        cloth = (t < R.get("t_cloth", 2.2)) & (z > Z_CLOTH[0]) & (z < Z_CLOTH[1])
        wrap = nearpost & (t > R.get("t_solid", 15.0)) & (z > Z_WRAP[0]) & (z < Z_WRAP[1])
        lab[wrap] = 1
        lab[cloth] = 2
        grip = (z > 470) & (np.abs(x) < 57); lab[grip] = 1
        # island cleanup on the vertex graph: small regions fully enclosed by one other label take that label
        nb = [[e.other_vert(v).index for e in v.link_edges] for v in bm.verts]
        for _ in range(2):
            seen = np.zeros(len(lab), bool); changed = 0
            for s0 in np.flatnonzero(nearpost & (z > Z_CLOTH[0]) & (z < Z_WRAP[1])):
                if seen[s0]: continue
                L0 = lab[s0]; comp = [s0]; seen[s0] = True; border = set(); k = 0
                while k < len(comp) and len(comp) <= R.get("island_max", 4000):
                    for w in nb[comp[k]]:
                        if lab[w] == L0:
                            if not seen[w]: seen[w] = True; comp.append(w)
                        else: border.add(int(lab[w]))
                    k += 1
                if len(comp) <= R.get("island_max", 4000) and len(border) == 1:
                    nl = border.pop()
                    if (L0 == 0 and nl == 2) or (L0 == 2 and nl == 0 and len(comp) < R.get("speck_max", 300)) or (L0 == 1 and len(comp) < 300):
                        lab[comp] = nl; changed += len(comp)
            print("ISLANDS changed", changed)
        bm.free(); np.save(out.replace(".blend", "_vlab.npy"), lab)
    stats[o.name[:24]] = {k: int((lab == i).sum()) for i, k in enumerate(("ferro", "couro", "pano", "orbe")) if (lab == i).any()}
    ca = me.color_attributes.get("lab") or me.color_attributes.new("lab", "BYTE_COLOR", "POINT")
    cols = [COL[("ferro", "couro", "pano", "orbe")[int(l)]] for l in lab]; ca.data.foreach_set("color", [c for rgba in cols for c in rgba])
    me.color_attributes.active_color = ca
print("HIGH_LABELS", json.dumps({k: v for k, v in stats.items() if "Exterior" in k or "Orbe" in k}))
bpy.context.preferences.filepaths.save_version = 0; bpy.ops.wm.save_as_mainfile(filepath=out); print("LABEL_HIGH_DONE")
