"""Construction seams + unwrap for ring garments (sash, wrapped belt cloth): band strips, knot, hanging tails.

  blender -b LOW.blend --python Pipeline/uv/uv_ring_garment_seams.py -- OUT.blend CONFIG_JSON

Labels every face of the low (named 25-Faixa-Cintura-Low in the pilot; edit OBJECT below for another piece), marks
seams where labels change, and unwraps with MINIMUM_STRETCH. Then run the usual chain: uv_fold_repair_pack.py
--mode repair -> normalize_uv_islands.py -> uv_fold_repair_pack.py --mode pack -> validate_uv_mesh.py.
CONFIG (metres/degrees): centre [x, y] of the ring; cuts_deg (half-planes through the ring axis cutting the band into
strips short enough for the target density, e.g. [90, 0, 180, -90]); tail_z / front_y (tails = faces below tail_z in
front of front_y); knot_c / knot_r (ellipsoid of the knot); min_faces (fragments merged into the dominant neighbour);
front_smooth; split_k {label: k} (k-means charts on normal + position, e.g. the knot "2": 2); ray_sides (split each
tail into the two sides of the cloth with thickness rays, ray_max); tube_cut / band_z / fringe_z / rim_label
(experimental tail cuts, did not converge on the pilot); card_mat (material index kept as its own label); slim_iter.
Band: outer/inner by smoothed radial normal, cut at cuts_deg -> long low-distortion strips (pilot p90 ~1.05).
Limitation (pilot 25-Faixa-Cintura): voxel lows fuse the folded layers of thin hanging tails; no cut scheme flattened
them below p90 ~1.8. Rebuild such tails as clean cloth geometry instead of fighting their UV.
"""
import bpy, bmesh, sys, json, math
import numpy as np
a = sys.argv[sys.argv.index('--')+1:]; out = a[0]; C = json.loads(a[1])
bpy.context.preferences.filepaths.save_version = 0; bpy.context.preferences.filepaths.file_preview_type = 'NONE'
OBJECT = "25-Faixa-Cintura-Low"
o = bpy.data.objects[OBJECT]
bm = bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table(); bm.edges.ensure_lookup_table()
M = o.matrix_world
cen = np.array([(M @ f.calc_center_median())[:] for f in bm.faces]); nor = np.array([(M.to_3x3() @ f.normal).normalized()[:] for f in bm.faces])
cx, cy = C["centre"]
rad = cen[:, :2] - [cx, cy]; rad /= np.linalg.norm(rad, axis=1, keepdims=True) + 1e-12
nr = (nor[:, :2] * rad).sum(1)
lab = np.full(len(cen), -1)
card = np.array([f.material_index == C.get("card_mat", -99) for f in bm.faces])
tail = (cen[:, 2] < C["tail_z"]) & (cen[:, 1] < C["front_y"]) & ~card
knot = (~tail) & ~card & (np.linalg.norm((cen - np.array(C["knot_c"])) / np.array(C["knot_r"]), axis=1) < 1.0)
# smoothed sign fields over face adjacency
adj = [[e2.index for e in f.edges for e2 in e.link_faces if e2.index != f.index] for f in bm.faces]
def smooth(v, it=6):
    v = v.astype(float)
    for _ in range(it): v = np.array([0.5 * v[i] + 0.5 * np.mean(v[adj[i]]) if adj[i] else v[i] for i in range(len(v))])
    return v
outer = smooth(nr) > 0
front = smooth(-nor[:, 1], C.get('front_smooth', 12)) > 0
lab[~tail & ~knot & ~card & outer] = 0; lab[~tail & ~knot & ~card & ~outer] = 1; lab[knot] = 2; lab[card] = 9
if C.get("tube_cut"):
    lab[tail & (cen[:, 0] < 0)] = 3; lab[tail & (cen[:, 0] >= 0)] = 5
    if C.get("band_z"):                                               # short horizontal ribbons, each cut once vertically
        for k_, zb_ in enumerate(sorted(C["band_z"], reverse=True)):
            fz = tail & (cen[:, 2] < zb_); lab[fz] = np.where(cen[fz, 0] < 0, 3, 5) + 10 * (k_ + 1)
    elif C.get("fringe_z"):
        fz = tail & (cen[:, 2] < C["fringe_z"]); lab[fz] = lab[fz] + 10
elif C.get("ray_sides"):
    # two sides of the thin cloth: a ray through the thickness pairs opposite faces; BFS 2-colouring where
    # neighbours keep the side and ray partners take the opposite one (majority vote over constraints)
    from mathutils.bvhtree import BVHTree
    bm.normal_update(); tree = BVHTree.FromBMesh(bm)
    tf = np.flatnonzero(tail); partner = {}
    for i in tf:
        f = bm.faces[int(i)]; c0 = f.calc_center_median(); n0 = f.normal
        hit = tree.ray_cast(c0 - n0 * 1e-5, -n0, C.get("ray_max", 0.006))
        if hit[0] is not None and hit[2] is not None and tail[hit[2]] and hit[2] != i: partner.setdefault(int(i), []).append(int(hit[2])); partner.setdefault(int(hit[2]), []).append(int(i))
    side = np.zeros(len(lab), int)
    for comp_seed in tf:
        if side[comp_seed]: continue
        side[comp_seed] = 1; queue = [int(comp_seed)]
        while queue:
            f0 = queue.pop(0)
            for g in adj[f0]:
                if tail[g] and not side[g]:
                    votes = side[f0] + sum(-side[h] for h in partner.get(g, []) if side[h])
                    side[g] = 1 if votes >= 0 else -1; queue.append(g)
            for g in partner.get(f0, []):
                if not side[g]: side[g] = -side[f0]; queue.append(g)
    sideA = side > 0
    lab[tail & (cen[:, 0] < 0) & sideA] = 3; lab[tail & (cen[:, 0] < 0) & ~sideA] = 4
    lab[tail & (cen[:, 0] >= 0) & sideA] = 5; lab[tail & (cen[:, 0] >= 0) & ~sideA] = 6
    if C.get("rim_label"):                                           # unpaired faces = rounded rim of the cloth
        rim = np.zeros(len(lab), bool); rim[[i for i in tf if int(i) not in partner]] = True
        lab[rim & (cen[:, 0] < 0)] = 7; lab[rim & (cen[:, 0] >= 0)] = 8
    if C.get("fringe_z"):                                            # fringe zone (alpha-cut threads) apart from the cloth
        fz = tail & (cen[:, 2] < C["fringe_z"])
        lab[fz] = lab[fz] + 10
    print("RAY_PAIRS", len(partner), "of", len(tf))
else:
    lab[tail & (cen[:, 0] < 0) & front] = 3; lab[tail & (cen[:, 0] < 0) & ~front] = 4
    lab[tail & (cen[:, 0] >= 0) & front] = 5; lab[tail & (cen[:, 0] >= 0) & ~front] = 6
# clean-up: same-label fragments under min_faces join the dominant neighbouring label (repeat until stable)
from collections import Counter
for _ in range(10):
    seen = np.zeros(len(lab), bool); changed = 0
    for s0 in range(len(lab)):
        if seen[s0]: continue
        comp, st = [s0], [s0]; seen[s0] = True
        while st:
            f0 = st.pop()
            for g in adj[f0]:
                if not seen[g] and lab[g] == lab[s0]: seen[g] = True; comp.append(g); st.append(g)
        if len(comp) < C.get("min_faces", 12):
            nb = Counter(lab[g] for f0 in comp for g in adj[f0] if lab[g] != lab[s0])
            if nb: lab[comp] = nb.most_common(1)[0][0]; changed += 1
    if not changed: break
# folded regions (knot, tail halves) split into k charts by k-means on normal + position, then fragments merged again
def kmeans(X, k, it=30, seed=0):
    rng = np.random.default_rng(seed); Cc = X[rng.choice(len(X), k, replace=False)]
    for _ in range(it):
        d = ((X[:, None, :] - Cc[None]) ** 2).sum(2); a_ = d.argmin(1)
        Cc = np.array([X[a_ == j].mean(0) if (a_ == j).any() else Cc[j] for j in range(k)])
    return a_
for key, k in C.get("split_k", {}).items():
    m = lab == int(key)
    if m.sum() < 2 * k: continue
    X = np.c_[nor[m], (cen[m] - cen[m].mean(0)) / C.get("split_pos_scale", 0.02)]
    lab[m] = int(key) * 10 + kmeans(X, k)
for _ in range(10):
    seen = np.zeros(len(lab), bool); changed = 0
    for s0 in range(len(lab)):
        if seen[s0]: continue
        comp, st = [s0], [s0]; seen[s0] = True
        while st:
            f0 = st.pop()
            for g in adj[f0]:
                if not seen[g] and lab[g] == lab[s0]: seen[g] = True; comp.append(g); st.append(g)
        if len(comp) < C.get("min_faces", 12):
            nb = Counter(lab[g] for f0 in comp for g in adj[f0] if lab[g] != lab[s0])
            if nb: lab[comp] = nb.most_common(1)[0][0]; changed += 1
    if not changed: break
TC = {}
for L_, d_ in [(l_, -1.0 if l_ % 10 == 3 else 1.0) for l_ in np.unique(lab) if l_ % 10 in (3, 5) and l_ >= 3 and l_ < 100]:
    m_ = lab == L_
    if m_.any():
        c_ = cen[m_].mean(0); w_ = (cen[m_, 0] - c_[0]) * d_
        TC[L_] = {"c": c_, "dir": d_, "wmin": float(np.percentile(w_, C.get("rim_pct", 55)))}
for e in bm.edges:
    lf = e.link_faces
    if len(lf) != 2: continue
    i, j = lf[0].index, lf[1].index
    seam = lab[i] != lab[j]
    # cuts across the band at the given angles: faces on opposite sides of the half-plane through the axis
    if lab[i] in (0, 1) and lab[j] in (0, 1):
        for cd in C["cuts_deg"]:
            dv = np.array([math.cos(math.radians(cd)), math.sin(math.radians(cd))])
            ri, rj = cen[i, :2] - [cx, cy], cen[j, :2] - [cx, cy]
            if ri @ dv > 0 and rj @ dv > 0 and (ri[0] * dv[1] - ri[1] * dv[0]) * (rj[0] * dv[1] - rj[1] * dv[0]) < 0: seam = True
    if C.get("tube_cut") and lab[i] == lab[j] and lab[i] % 10 in (3, 5) and lab[i] < 100 and lab[i] in TC:
        g_ = TC[lab[i]]; d_ = g_["dir"]
        wi, wj = (cen[i, 0] - g_["c"][0]) * d_, (cen[j, 0] - g_["c"][0]) * d_
        if wi > g_["wmin"] and wj > g_["wmin"] and (cen[i, 1] - g_["c"][1]) * (cen[j, 1] - g_["c"][1]) < 0: seam = True
    e.seam = bool(seam)
LAB = bm.faces.layers.int.new("uvlab")
for f in bm.faces: f[LAB] = int(lab[f.index])
bm.to_mesh(o.data); o.data.update()
for x in bpy.context.view_layer.objects: x.select_set(x == o)
bpy.context.view_layer.objects.active = o
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.unwrap(method='MINIMUM_STRETCH', margin=0.002, fill_holes=True, iterations=C.get('slim_iter', 10))
if C.get("smart_labels"):                                             # folded knot/tails: charts by normal angle
    bpy.context.tool_settings.mesh_select_mode = (False, False, True); bpy.ops.mesh.select_all(action='DESELECT')
    eb = bmesh.from_edit_mesh(o.data); L2 = eb.faces.layers.int.get("uvlab")
    for f in eb.faces:
        if f[L2] in C["smart_labels"]: f.select_set(True)
    bmesh.update_edit_mesh(o.data)
    bpy.ops.uv.smart_project(angle_limit=math.radians(C.get("smart_angle", 45)), island_margin=0.002, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
bpy.ops.object.mode_set(mode='OBJECT')
o.data.attributes.remove(o.data.attributes["uvlab"])
counts = {int(k): int((lab == k).sum()) for k in np.unique(lab)}
print("SEAMS", json.dumps({"labels": counts, "seam_edges": sum(1 for e in o.data.edges if e.use_seam)}))
bpy.ops.wm.save_as_mainfile(filepath=out)
