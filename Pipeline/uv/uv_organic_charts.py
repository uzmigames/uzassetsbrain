"""UV charts for organic pieces (bones, bodies, creatures). Blender background.

  blender -b PIECE.blend --python uv_organic_charts.py -- --object LOW --output OUT.blend
      [--chart-area-cm2 60] [--crease 6] [--lloyd 2] [--min-chart-faces 24] [--slim-iterations 200]
      [--max-chart-anisotropy 1.35] [--split-rounds 3] [--report charts.json]

The dominant-axis panels of uv_construction_panels.py suit hard-surface pieces; on tubular, branching shapes
(a skeleton) they explode into thousands of islands. Here charts are geodesic regions of similar area:
farthest-point seeds on the face graph, multi-source Dijkstra growth, Lloyd relaxation. Crossing a sharp edge
costs more (edge weight = centre distance x (1 + crease x (1 - n1.n2))), so chart borders settle on creases and
joints instead of open surface. Each chart is cut to a disk and unwrapped ANGLE_BASED + SLIM with the functions of
uv_construction_panels.py (disk_cuts / unwrap_panels); charts that still distort or fold are split in two and
unwrapped again. The face attribute UV_panel keeps the chart id.

Continue with the usual chain: uv_fold_repair_pack.py --mode repair -> normalize_uv_islands.py ->
uv_fold_repair_pack.py --mode pack -> validate_uv_mesh.py, then the checker review. Geometry is never edited.
"""
import argparse
import json
import runpy
import sys
from pathlib import Path

import heapq

import bmesh
import bpy
import numpy as np

PANELS = runpy.run_path(str(Path(__file__).with_name("uv_construction_panels.py")), run_name="lib")
FOLDS = runpy.run_path(str(Path(__file__).with_name("uv_fold_repair_pack.py")), run_name="lib")


def arguments():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--object", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--chart-area-cm2", type=float, default=60.0)
    p.add_argument("--crease", type=float, default=6.0)
    p.add_argument("--cut-dihedral", type=float, default=180.0, help="normal angle (deg) above which an edge is always a seam")
    p.add_argument("--hidden-visibility", type=float, default=0.0, help="faces with sky visibility below this are interior: own charts, Smart UV")
    p.add_argument("--lloyd", type=int, default=2)
    p.add_argument("--min-chart-faces", type=int, default=24)
    p.add_argument("--slim-iterations", type=int, default=200)
    p.add_argument("--max-chart-anisotropy", type=float, default=1.35)
    p.add_argument("--split-rounds", type=int, default=3)
    p.add_argument("--report")
    return p.parse_args(sys.argv[sys.argv.index("--") + 1:])


def sky_visibility(bm, world, rays=24, reach=0.5):
    """Fraction of hemisphere rays from each face that escape the mesh (1 = open surface, ~0 = interior cavity)."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    b = bm.copy()
    b.transform(world)
    b.normal_update()
    tree = BVHTree.FromBMesh(b)
    dirs = np.random.default_rng(0).normal(size=(rays, 3))
    dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
    vis = np.zeros(len(b.faces))
    for f in b.faces:
        c, n = f.calc_center_median(), f.normal
        open_ = 0
        for d in dirs:
            dv = Vector(d)
            if dv.dot(n) <= 0:
                dv = -dv
            open_ += tree.ray_cast(c + n * 1e-4, dv, reach)[0] is None
        vis[f.index] = open_ / rays
    b.free()
    return vis


def face_graph(bm, world, crease, cut_dihedral=180.0, group=None):
    """Adjacency list of the face graph (Blender's Python has no scipy). Edges sharper than cut_dihedral (angle
    between face normals, degrees) are left out: pleats and fused-bone creases become mandatory chart borders."""
    centres = np.array([world @ f.calc_center_median() for f in bm.faces])
    normals = np.array([(world.to_3x3() @ f.normal).normalized() for f in bm.faces])
    adj = [[] for _ in range(len(centres))]
    for e in bm.edges:
        lf = e.link_faces
        if len(lf) == 2:
            i, j = lf[0].index, lf[1].index
            bend = 1.0 - float(normals[i] @ normals[j])
            if bend > 1.0 - np.cos(np.radians(cut_dihedral)):
                continue
            if group is not None and group[i] != group[j]:        # hidden interior and visible surface never share a chart
                continue
            w = float(np.linalg.norm(centres[i] - centres[j])) * (1.0 + crease * min(max(bend, 0.0), 2.0)) + 1e-9
            adj[i].append((j, w))
            adj[j].append((i, w))
    return adj, centres


def subgraph(adj, nodes):
    index = {int(n): k for k, n in enumerate(nodes)}
    return [[(index[j], w) for j, w in adj[int(n)] if j in index] for n in nodes]


def grow(adj, seeds):
    """Multi-source Dijkstra: (label = index of the nearest seed, distance)."""
    n = len(adj)
    dist = np.full(n, np.inf)
    label = np.full(n, -1)
    heap = []
    for k, s in enumerate(seeds):
        dist[s] = 0.0
        label[s] = k
        heap.append((0.0, s, k))
    heapq.heapify(heap)
    while heap:
        d, u, k = heapq.heappop(heap)
        if d > dist[u]:
            continue
        for v, w in adj[u]:
            nd = d + w
            if nd < dist[v]:
                dist[v] = nd
                label[v] = k
                heapq.heappush(heap, (nd, v, k))
    return label, dist


def fps(adj, k, start):
    seeds = [start]
    for _ in range(k - 1):
        _, dist = grow(adj, seeds)
        dist[~np.isfinite(dist)] = -1
        seeds.append(int(np.argmax(dist)))
    return seeds


def lloyd(g, centres, areas, seeds, rounds):
    label, _ = grow(g, seeds)
    for _ in range(rounds):
        new = []
        for i in range(len(seeds)):
            idx = np.flatnonzero(label == i)
            if len(idx) == 0:
                new.append(seeds[i])
                continue
            c = (centres[idx] * areas[idx, None]).sum(0) / areas[idx].sum()
            new.append(int(idx[np.argmin(np.linalg.norm(centres[idx] - c, axis=1))]))
        seeds = new
        label, _ = grow(g, seeds)
    return label, seeds


def merge_tiny(bm, label, min_faces):
    changed = True
    while changed:
        changed = False
        ids, counts = np.unique(label, return_counts=True)
        for pid, cnt in zip(ids, counts):
            if cnt >= min_faces:
                continue
            border = {}
            for f in np.flatnonzero(label == pid):
                for e in bm.faces[int(f)].edges:
                    for h in e.link_faces:
                        if label[h.index] != pid:
                            border[label[h.index]] = border.get(label[h.index], 0) + e.calc_length()
            if border:
                label[label == pid] = max(border, key=border.get)
                changed = True
    _, label = np.unique(label, return_inverse=True)
    return label


def normal_split(bm, world, sel, parts):
    """Split a folding chart by face orientation (k-means on normals), each cluster kept connected.
    Cup and ring shapes (eye sockets, nasal rim) overlap when unwrapped whole; inside and outside of the cup do not."""
    n = np.array([(world.to_3x3() @ bm.faces[int(i)].normal).normalized() for i in sel])
    c = [n[0]]
    for _ in range(parts - 1):
        c.append(n[np.argmin(np.max(np.stack([n @ ci for ci in c], 1), 1))])
    c = np.array(c)
    for _ in range(8):
        lab = np.argmax(n @ c.T, 1)
        for k in range(parts):
            if (lab == k).any():
                v = n[lab == k].sum(0)
                c[k] = v / (np.linalg.norm(v) + 1e-12)
    lab = np.argmax(n @ c.T, 1)
    index = {int(f): k for k, f in enumerate(sel)}
    comp = -np.ones(len(sel), int)
    count = 0
    for start in range(len(sel)):                         # connected pieces of each orientation cluster
        if comp[start] >= 0:
            continue
        comp[start] = count
        stack = [start]
        while stack:
            u = stack.pop()
            for e in bm.faces[int(sel[u])].edges:
                for h in e.link_faces:
                    v = index.get(h.index)
                    if v is not None and comp[v] < 0 and lab[v] == lab[u]:
                        comp[v] = count
                        stack.append(v)
        count += 1
    return comp


def main():
    a = arguments()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    obj = bpy.data.objects[a.object]
    if obj.modifiers or obj.data.shape_keys is not None:
        raise SystemExit("Use a topology-frozen low: no modifiers or shape keys")
    world = obj.matrix_world
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.normal_update()
    scale = float(np.cbrt(abs(np.linalg.det(np.array(world.to_3x3())))))
    areas = np.array([f.calc_area() for f in bm.faces]) * scale * scale * 1e4          # cm2
    hidden = None
    if a.hidden_visibility > 0:
        vis = sky_visibility(bm, world)
        hidden = (vis < a.hidden_visibility).astype(int)
    g, centres = face_graph(bm, world, a.crease, a.cut_dihedral, hidden)
    k = max(2, int(round(areas.sum() / a.chart_area_cm2)))
    if hidden is not None:
        k = max(2, int(round(areas[hidden == 0].sum() / a.chart_area_cm2)))
        vis_faces = np.flatnonzero(hidden == 0)
        start = int(vis_faces[np.argmax(centres[vis_faces, 2])])
        seeds = fps(g, k, start)
        seeds = [s_ for s_ in seeds if hidden[s_] == 0] or [start]
    else:
        seeds = fps(g, k, int(np.argmax(centres[:, 2])))
    label, seeds = lloyd(g, centres, areas, seeds, a.lloyd)
    if (label < 0).any():                                   # pockets closed off by seams: their own charts
        top = label.max() + 1
        for f in np.flatnonzero(label < 0):
            if label[f] >= 0:
                continue
            stack = [f]
            label[f] = top
            while stack:
                u = stack.pop()
                for v, _ in g[u]:
                    if label[v] < 0:
                        label[v] = top
                        stack.append(v)
            top += 1
    label = merge_tiny(bm, label, a.min_chart_faces)
    m = PANELS["unwrap_panels"](obj, label, a.slim_iterations)
    rounds = []
    for _ in range(a.split_rounds):
        bad = []
        folded = np.array(sorted(FOLDS["overlapping_faces"](obj.data)), dtype=np.int64)   # exact clipping, not a raster
        fold_count = np.bincount(label[folded], minlength=label.max() + 1) if len(folded) else np.zeros(label.max() + 1, int)
        for pid in np.unique(label):
            p90 = PANELS["panel_p90"](m, pid)
            sel = np.flatnonzero(label == pid)
            folds = int(fold_count[pid])
            if hidden is not None and hidden[sel].mean() > 0.5:
                continue                                             # interior chart: Smart UV at the end
            if (p90 > a.max_chart_anisotropy or folds > 0) and len(sel) >= 2 * a.min_chart_faces:
                parts = 3 if folds > 12 and len(sel) >= 3 * a.min_chart_faces else 2
                if folds > 0:
                    sub_label = normal_split(bm, world, sel, parts)            # cut along the bend, not through the middle
                else:
                    sub = subgraph(g, sel)
                    sub_label, _ = grow(sub, fps(sub, parts, int(np.argmax(centres[sel, 2]))))
                top = label.max()
                for q in range(1, int(sub_label.max()) + 1):
                    label[sel[sub_label == q]] = top + q
                bad.append({"chart": int(pid), "p90": round(float(p90), 3), "folded_faces": folds, "parts": parts})
        if not bad:
            break
        rounds.append(bad)
        label = merge_tiny(bm, label, max(4, a.min_chart_faces // 3))      # keep fold splits apart
        m = PANELS["unwrap_panels"](obj, label, a.slim_iterations)
    # crumpled charts (thin spines, teeth) that still fold: Smart UV on their faces only -> planar groups, no folds
    folded = np.array(sorted(FOLDS["overlapping_faces"](obj.data)), dtype=np.int64)
    smart = sorted(set(int(c) for c in label[folded])) if len(folded) else []
    if hidden is not None:
        smart = sorted(set(smart) | set(int(c) for c in np.unique(label[hidden == 1])))
    if smart:
        only = lambda m_, i_: 0.0                                # targets chosen here by exact folds, not by p90
        PANELS["smart_fallback"].__globals__["self_overlap"] = lambda o_, p_, i_: 1 if int(i_) in smart else 0
        PANELS["smart_fallback"].__globals__["panel_p90"] = only
        label, _ = PANELS["smart_fallback"](obj, label, m, 99.0, 0)
        seams = m["seams"]
        m = PANELS["measure"](obj, label)
        m["seams"] = seams
    final_folds = len(FOLDS["overlapping_faces"](obj.data))
    attr = obj.data.attributes.get("UV_panel") or obj.data.attributes.new("UV_panel", 'INT', 'FACE')
    attr.data.foreach_set("value", label.astype(np.int32))
    p90s = [PANELS["panel_p90"](m, pid) for pid in np.unique(label)]
    report = {"object": a.object, "area_cm2": round(float(areas.sum()), 1), "seed_charts": k, "charts": int(len(np.unique(label))),
              "chart_area_cm2": a.chart_area_cm2, "crease": a.crease, "split_charts_per_round": [len(r) for r in rounds], "seams": int(m["seams"]),
              "chart_p90_max": round(float(max(p90s)), 3), "chart_p90_median": round(float(np.median(p90s)), 3),
              "folded_faces_left": final_folds, "rounds_used": len(rounds), "smart_projected_charts": len(smart), "hidden_faces": int(hidden.sum()) if hidden is not None else 0}
    bm.free()
    bpy.ops.wm.save_as_mainfile(filepath=a.output)
    if a.report:
        Path(a.report).write_text(json.dumps(report, indent=1), encoding="utf-8")
    print("UV_ORGANIC_DONE", json.dumps(report))


if __name__ == "__main__":
    main()
