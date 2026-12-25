"""Construction seams + unwrap for tube pieces (bracers, greaves, cuffs): outer/inner shell, longitudinal cuts.

  blender -b LOW.blend --python Pipeline/uv/uv_tube_seams.py -- --object LOW --output OUT.blend
      [--cuts-deg 0] [--toward 0 0.04] [--min-faces 12] [--slim-iterations 100]

Tube axis = first principal axis of the largest mesh component. Each face of that component is labelled outer or inner
by its normal against the radial direction (smoothed over face neighbours), so the leather wall splits along its rims.
Each shell is cut by half-planes through the axis at --cuts-deg, measured around the axis from the direction that
points to --toward (world x, y of the body's vertical centre line): 0 puts the seam on the side facing the body, where
it is least visible. One cut opens a closed shell into a disc; an open "C" shell needs none but tolerates one.
Smaller mesh components (buckles, loose strap ends) keep one label each; box-like closed parts (low buckle bars) are
split into top + long walls (one strip), each end wall and the bottom. Straps bridging an open side or fused
loops leave handles: disk cuts (dual spanning tree, pruned) open every region into a disk, keeping the planned cuts. Fragments under --min-faces join the
dominant neighbouring label. Seams = label changes + cuts; unwrap ANGLE_BASED, then MINIMUM_STRETCH (SLIM, no flips).
A cylinder or cone unrolls without distortion, so the shells stay large, low-distortion islands; the voxel low's
fused strap undercuts end up as folds handled by the usual chain:
  uv_fold_repair_pack.py --mode repair -> normalize_uv_islands.py -> uv_fold_repair_pack.py --mode pack ->
  validate_uv_mesh.py
Pilot: robed skeleton 21/22 bracers (xatlas gave 105+ charts on 2.5k tris and ignored --max-cost).
"""
import argparse
from collections import Counter
import json
import math
import sys

import bmesh
import bpy
import numpy as np


def arguments():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--object", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--cuts-deg", type=float, nargs="*", default=[0.0])
    p.add_argument("--toward", type=float, nargs=2, default=[0.0, 0.04])
    p.add_argument("--min-faces", type=int, default=12)
    p.add_argument("--slim-iterations", type=int, default=100)
    return p.parse_args(sys.argv[sys.argv.index("--") + 1:])


def components(bm):
    comp = np.full(len(bm.faces), -1)
    k = 0
    for f in bm.faces:
        if comp[f.index] >= 0:
            continue
        st = [f]
        comp[f.index] = k
        while st:
            g = st.pop()
            for e in g.edges:
                for h in e.link_faces:
                    if comp[h.index] < 0:
                        comp[h.index] = k
                        st.append(h)
        k += 1
    return comp


def disk_cuts(bm, lab, seam):
    """Extra seams that open every label region into a topological disk (straps bridging an open side, handles):
    dual spanning tree over edges that are neither label borders nor seams already, then prune the cut graph's
    leaves that are not on a border (same idea as uv_construction_panels.disk_cuts, but existing seams count as
    borders, so the planned longitudinal cuts stay where they were put)."""
    interior = {e.index: e for e in bm.edges
                if len(e.link_faces) == 2 and not seam[e.index] and lab[e.link_faces[0].index] == lab[e.link_faces[1].index]}
    seen = np.zeros(len(bm.faces), bool)
    tree = set()
    for f in bm.faces:
        if seen[f.index]:
            continue
        seen[f.index] = True
        queue = [f]
        while queue:
            h = queue.pop()
            for e in h.edges:
                if e.index in interior:
                    g = e.link_faces[0] if e.link_faces[1].index == h.index else e.link_faces[1]
                    if not seen[g.index]:
                        seen[g.index] = True
                        tree.add(e.index)
                        queue.append(g)
    border = set()
    for e in bm.edges:
        if e.index not in interior:
            border.update(v.index for v in e.verts)
    graph = {i: e for i, e in interior.items() if i not in tree}
    degree = Counter(v.index for e in graph.values() for v in e.verts)
    changed = True
    while changed:
        changed = False
        for i in list(graph):
            e = graph[i]
            if any(degree[v.index] == 1 and v.index not in border for v in e.verts):
                for v in e.verts:
                    degree[v.index] -= 1
                del graph[i]
                changed = True
    return set(graph)


def main():
    a = arguments()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    o = bpy.data.objects[a.object]
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.faces.ensure_lookup_table()
    M = o.matrix_world
    cen = np.array([(M @ f.calc_center_median())[:] for f in bm.faces])
    nor = np.array([(M.to_3x3() @ f.normal).normalized()[:] for f in bm.faces])
    area = np.array([f.calc_area() for f in bm.faces])
    adj = [[h.index for e in f.edges for h in e.link_faces if h.index != f.index] for f in bm.faces]
    comp = components(bm)
    main_c = Counter(comp.tolist()).most_common(1)[0][0]
    m = comp == main_c
    c0 = np.average(cen[m], axis=0, weights=area[m])
    _, _, vt = np.linalg.svd((cen[m] - c0) * np.sqrt(area[m])[:, None], full_matrices=False)
    ax = vt[0] / np.linalg.norm(vt[0])
    rad = cen - c0 - np.outer((cen - c0) @ ax, ax)
    rad /= np.linalg.norm(rad, axis=1, keepdims=True) + 1e-12
    nr = (nor * rad).sum(1)
    for _ in range(6):
        nr = np.array([0.5 * nr[i] + 0.5 * np.mean(nr[adj[i]]) if adj[i] else nr[i] for i in range(len(nr))])
    lab = np.where(m, np.where(nr > 0, 0, 1), 10 + comp)
    # small closed parts (box-like buckle bars added to the low): top + the two long walls form one developable strip,
    # each end wall and the bottom are their own pieces; a closed box cannot open as one disc without folding
    for cpt in np.unique(comp[~m]):
        mk = comp == cpt
        if mk.sum() < 6:
            continue
        cc = cen[mk] - cen[mk].mean(0)
        e_long = np.linalg.svd(cc, full_matrices=False)[2][0]
        rad_c = cen[mk].mean(0) - c0 - ax * ((cen[mk].mean(0) - c0) @ ax)
        rad_c /= np.linalg.norm(rad_c) + 1e-12
        idx = np.flatnonzero(mk)
        for i in idx:
            dn, dl = nor[i] @ rad_c, nor[i] @ e_long
            lab[i] = 10 * (cpt + 1) * 10 + (0 if dn > 0.6 or (abs(dl) < 0.6 and dn > -0.6) else 1 if dl >= 0.6 else 2 if dl <= -0.6 else 3)
    # reference direction: from the axis toward the body centre line, perpendicular to the axis
    tw = np.array([a.toward[0], a.toward[1], c0[2]]) - c0
    ref = tw - ax * (tw @ ax)
    ref /= np.linalg.norm(ref)
    side = np.cross(ax, ref)
    for _ in range(10):
        seen = np.zeros(len(lab), bool)
        changed = 0
        for s0 in range(len(lab)):
            if seen[s0]:
                continue
            group, st = [s0], [s0]
            seen[s0] = True
            while st:
                f0 = st.pop()
                for g in adj[f0]:
                    if not seen[g] and lab[g] == lab[s0]:
                        seen[g] = True
                        group.append(g)
                        st.append(g)
            if len(group) < a.min_faces and lab[s0] < 100:
                nb = Counter(lab[g] for f0 in group for g in adj[f0] if lab[g] != lab[s0])
                if nb:
                    lab[group] = nb.most_common(1)[0][0]
                    changed += 1
        if not changed:
            break
    cuts = [np.cos(math.radians(d)) * ref + np.sin(math.radians(d)) * side for d in a.cuts_deg]
    for e in bm.edges:
        lf = e.link_faces
        if len(lf) != 2:
            e.seam = len(lf) == 1
            continue
        i, j = lf[0].index, lf[1].index
        seam = bool(lab[i] != lab[j])
        if not seam and lab[i] in (0, 1):
            ri, rj = cen[i] - c0, cen[j] - c0
            for dv in cuts:
                pn = np.cross(ax, dv)                      # normal of the half-plane through the axis
                if ri @ dv > 0 and rj @ dv > 0 and (ri @ pn) * (rj @ pn) < 0:
                    seam = True
        e.seam = bool(seam)
    bm.edges.ensure_lookup_table()
    extra = disk_cuts(bm, lab, [e.seam for e in bm.edges])
    for i in extra:
        bm.edges[i].seam = True
    seams = sum(1 for e in bm.edges if e.seam)
    bm.to_mesh(o.data)
    o.data.update()
    bm.free()
    if not o.data.uv_layers:
        o.data.uv_layers.new(name="UVMap")
    for x in bpy.context.view_layer.objects:
        x.select_set(x == o)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.unwrap(method='ANGLE_BASED', margin=0.002, fill_holes=True)
    bpy.ops.uv.unwrap(method='MINIMUM_STRETCH', margin=0.002, fill_holes=True, no_flip=True, iterations=a.slim_iterations)
    bpy.ops.object.mode_set(mode='OBJECT')
    counts = {int(k): int((lab == k).sum()) for k in np.unique(lab)}
    print("TUBE_SEAMS", json.dumps({"axis": ax.round(4).tolist(), "centre": c0.round(4).tolist(),
                                    "labels_faces": counts, "seam_edges": seams, "disk_cut_edges": len(extra), "cuts_deg": a.cuts_deg}))
    bpy.ops.wm.save_as_mainfile(filepath=a.output)


if __name__ == "__main__":
    main()
