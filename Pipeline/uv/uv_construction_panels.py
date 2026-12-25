"""UV by construction panels for hard-surface pieces (books, chests, armor plates). Blender background.

  blender -b PIECE.blend --python uv_construction_panels.py -- --object LOW --output OUT.blend
      [--min-panel-faces 60] [--min-panel-area-cm2 4] [--slim-iterations 60] [--report panels.json]

Each face is classified by its dominant world axis (+X, -X, +Y, -Y, +Z, -Z). Connected
faces with the same axis form a panel; panels smaller than the face/area limits are merged
into the neighbour that shares the longest boundary, so relief (rims, rivets, straps) stays
inside the surface it belongs to. Panel boundaries become seams, and each panel is unwrapped
ANGLE_BASED, then refined with SLIM (no flips). The face attribute UV_panel keeps the panel id.

Density normalization, packing and the UV gate are separate steps:
UV/normalize_uv_islands.py, then pack, then UV/validate_uv_mesh.py. Geometry is never edited.
"""
import argparse
import json
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np

AXES = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], float)
AXIS_NAMES = ["+X", "-X", "+Y", "-Y", "+Z", "-Z"]


def arguments():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--object", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--min-panel-faces", type=int, default=60)
    p.add_argument("--min-panel-area-cm2", type=float, default=4.0)
    p.add_argument("--slim-iterations", type=int, default=60)
    p.add_argument("--fallback-anisotropy", type=float, default=2.5, help="p90 above which a panel left after splitting is Smart-projected")
    p.add_argument("--fallback-folded-px", type=int, default=20, help="self-overlap pixels (512 px island raster) that trigger Smart projection")
    p.add_argument("--max-panel-anisotropy", type=float, default=1.6, help="area-weighted p90 above which a panel is split back")
    p.add_argument("--report")
    return p.parse_args(sys.argv[sys.argv.index("--") + 1:])


def classify(bm, world3):
    normals = np.array([world3 @ f.normal for f in bm.faces])
    normals /= np.linalg.norm(normals, axis=1, keepdims=True) + 1e-12
    return np.argmax(normals @ AXES.T, axis=1)


def components(bm, label):
    comp = -np.ones(len(bm.faces), int)
    count = 0
    for f in bm.faces:
        if comp[f.index] >= 0:
            continue
        stack = [f]
        comp[f.index] = count
        while stack:
            x = stack.pop()
            for e in x.edges:
                for g in e.link_faces:
                    if comp[g.index] < 0 and label[g.index] == label[f.index]:
                        comp[g.index] = count
                        stack.append(g)
        count += 1
    return comp, count


def merge_small(bm, panel, axis_of_panel, areas, min_faces, min_area, tiny_faces=8, group=None):
    """Merge panels below the limits into a compatible neighbour (axis not opposite), longest shared boundary first.

    A small panel with no compatible neighbour stays a panel of its own: folding it into a surface that faces
    the other way is what produces flipped and overlapping UVs.
    """
    frozen = set()
    while True:
        ids, counts = np.unique(panel, return_counts=True)
        panel_area = {i: areas[panel == i].sum() for i in ids}
        small = [i for i, c in zip(ids, counts) if (c < min_faces or panel_area[i] < min_area) and i not in frozen]
        if not small or len(ids) == 1:
            return panel
        small.sort(key=lambda i: panel_area[i])
        target = small[0]
        shared = {}
        for f in bm.faces:
            if panel[f.index] != target:
                continue
            for e in f.edges:
                for g in e.link_faces:
                    q = panel[g.index]
                    same_group = group is None or group.get(q) == group.get(target)
                    if q != target and same_group and AXES[axis_of_panel[q]] @ AXES[axis_of_panel[target]] >= 0:
                        shared[q] = shared.get(q, 0.0) + e.calc_length()
        if not shared and counts[list(ids).index(target)] <= tiny_faces:
            for f in bm.faces:                       # slivers on a fold: any neighbour is better than an island
                if panel[f.index] != target:
                    continue
                for e in f.edges:
                    for g in e.link_faces:
                        q = panel[g.index]
                        if q != target:
                            shared[q] = shared.get(q, 0.0) + e.calc_length()
        if not shared:
            frozen.add(target)
            continue
        dest = max(shared, key=shared.get)
        panel[panel == target] = dest


def disk_cuts(bm, panel):
    """Seams that turn every panel into a topological disk: dual spanning tree, then prune primal leaves.

    Edges outside the dual spanning tree of a panel form a cut graph; repeatedly removing edges that end in a
    degree-1 vertex away from the panel boundary leaves only what is needed to open handles and join boundaries.
    """
    cuts = set()
    for pid in np.unique(panel):
        faces = [f for f in bm.faces if panel[f.index] == pid]
        inside = set(f.index for f in faces)
        interior = {}
        for f in faces:
            for e in f.edges:
                lf = [g.index for g in e.link_faces if g.index in inside]
                if len(lf) == 2 and len(e.link_faces) == 2:
                    interior[e.index] = e
        # dual BFS tree over interior edges
        seen = {faces[0].index}
        tree = set()
        queue = [faces[0]]
        while queue:
            f = queue.pop()
            for e in f.edges:
                if e.index not in interior:
                    continue
                g = next(x for x in e.link_faces if x.index != f.index)
                if g.index in inside and g.index not in seen:
                    seen.add(g.index); tree.add(e.index); queue.append(g)
        if len(seen) < len(inside):            # disconnected panel pieces get their own trees
            for f in faces:
                if f.index in seen:
                    continue
                seen.add(f.index); queue = [f]
                while queue:
                    h = queue.pop()
                    for e in h.edges:
                        if e.index not in interior:
                            continue
                        g = next(x for x in e.link_faces if x.index != h.index)
                        if g.index in inside and g.index not in seen:
                            seen.add(g.index); tree.add(e.index); queue.append(g)
        boundary_verts = set()
        for f in faces:
            for e in f.edges:
                if e.index not in interior:
                    boundary_verts.update(v.index for v in e.verts)
        graph = {i: e for i, e in interior.items() if i not in tree}
        degree = {}
        for e in graph.values():
            for v in e.verts:
                degree[v.index] = degree.get(v.index, 0) + 1
        changed = True
        while changed:
            changed = False
            for i in list(graph):
                e = graph[i]
                for v in e.verts:
                    if degree.get(v.index, 0) == 1 and v.index not in boundary_verts:
                        for w in e.verts:
                            degree[w.index] -= 1
                        del graph[i]; changed = True
                        break
        cuts.update(graph)
    return cuts


def unwrap_panels(obj, panel, slim_iterations):
    """Seams from panel borders + disk cuts, ANGLE_BASED then SLIM. Returns per-triangle anisotropy, flips and areas."""
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.faces.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    cuts = disk_cuts(bm, panel)
    seams = 0
    for e in bm.edges:
        lf = e.link_faces
        e.seam = bool(len(lf) != 2 or panel[lf[0].index] != panel[lf[1].index] or e.index in cuts)
        seams += int(e.seam)
    bm.to_mesh(mesh)
    bm.free()
    if not mesh.uv_layers:
        mesh.uv_layers.new(name="UVMap")
    view_layer = bpy.context.view_layer
    for o in view_layer.objects:
        o.select_set(False)
    view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.unwrap(method='ANGLE_BASED', margin=0.001)
    bpy.ops.uv.unwrap(method='MINIMUM_STRETCH', margin=0.001, no_flip=True, iterations=slim_iterations)
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode='OBJECT')
    m = measure(obj, panel)
    m.update({"seams": seams, "cuts": len(cuts)})
    return m


def measure(obj, panel):
    mesh = obj.data
    mesh.calc_loop_triangles()
    co = np.array([obj.matrix_world @ v.co for v in mesh.vertices])
    uvs = np.array([d.uv[:] for d in mesh.uv_layers.active.data])
    tri_loops = np.array([t.loops[:] for t in mesh.loop_triangles])
    tri_verts = np.array([t.vertices[:] for t in mesh.loop_triangles])
    tri_face = np.array([t.polygon_index for t in mesh.loop_triangles])
    x = co[tri_verts]
    u = uvs[tri_loops]
    e1 = x[:, 1] - x[:, 0]
    e2 = x[:, 2] - x[:, 0]
    L = np.linalg.norm(e1, axis=1)
    cx = (e1 * e2).sum(1) / np.maximum(L, 1e-15)
    cy = np.sqrt(np.maximum((e2 * e2).sum(1) - cx * cx, 0))
    Bm = np.zeros((len(x), 2, 2))
    Bm[:, 0, 0] = L
    Bm[:, 0, 1] = cx
    Bm[:, 1, 1] = cy
    Dm = np.stack((u[:, 1] - u[:, 0], u[:, 2] - u[:, 0]), axis=2)
    a3 = 0.5 * L * cy
    a2 = 0.5 * ((u[:, 1, 0] - u[:, 0, 0]) * (u[:, 2, 1] - u[:, 0, 1]) - (u[:, 1, 1] - u[:, 0, 1]) * (u[:, 2, 0] - u[:, 0, 0]))
    ok = (a3 > 1e-14) & (np.abs(a2) > 1e-14)
    aniso = np.full(len(x), 1e3)
    sv = np.linalg.svd(Dm[ok] @ np.linalg.inv(Bm[ok]), compute_uv=False)
    aniso[ok] = sv[:, 0] / sv[:, 1]
    return {"aniso": aniso, "flipped": a2 < 0, "area": a3, "tri_panel": panel[tri_face]}


def panel_p90(m, i):
    ts = m["tri_panel"] == i
    w = m["area"][ts]
    if w.sum() <= 0:
        return 0.0
    order = np.argsort(m["aniso"][ts])
    return float(np.interp(0.9 * w.sum(), np.cumsum(w[order]), m["aniso"][ts][order]))


def planar_fallback(obj, panel, m, axis, limit):
    """Panels SLIM leaves distorted get a planar projection along their axis when that is better and flip-free."""
    mesh = obj.data
    uv_layer = mesh.uv_layers.active.data
    co = np.array([obj.matrix_world @ v.co for v in mesh.vertices])
    used = []
    for pid in np.unique(panel):
        before = panel_p90(m, pid)
        if before <= limit:
            continue
        faces = np.flatnonzero(panel == pid)
        d = AXES[np.bincount(axis[faces], minlength=6).argmax()]
        up = np.array([0, 0, 1.0]) if abs(d[2]) < 0.9 else np.array([0, 1.0, 0])
        e2 = up - (up @ d) * d
        e2 /= np.linalg.norm(e2)
        e1 = np.cross(e2, d)
        old = {}
        for f in faces:
            poly = mesh.polygons[f]
            for li, vi in zip(poly.loop_indices, poly.vertices):
                old[li] = tuple(uv_layer[li].uv)
                uv_layer[li].uv = (float(co[vi] @ e1), float(co[vi] @ e2))
        trial = measure(obj, panel)
        after = panel_p90(trial, pid)
        flips = int((trial["flipped"] & (trial["tri_panel"] == pid)).sum())
        if after < before and flips == 0:
            m.update(trial)
            used.append({"panel": int(pid), "p90_slim": round(before, 3), "p90_planar": round(after, 3)})
        else:
            for li, uv in old.items():
                uv_layer[li].uv = uv
    return used


def self_overlap(obj, panel, pid, res=512):
    """Pixels covered twice inside one panel's own UV island (strict interiors, so shared edges never count)."""
    mesh = obj.data
    mesh.calc_loop_triangles()
    uvs = np.array([d.uv[:] for d in mesh.uv_layers.active.data])
    tris = [uvs[list(t.loops)] for t in mesh.loop_triangles if panel[t.polygon_index] == pid]
    if not tris:
        return 0
    allp = np.concatenate(tris)
    lo = allp.min(0)
    span = max(float((allp.max(0) - lo).max()), 1e-9)
    cnt = np.zeros((res + 2, res + 2), np.int16)
    for t in tris:
        q = (t - lo) / span * res
        x0, y0 = np.floor(q.min(0)).astype(int)
        x1, y1 = np.ceil(q.max(0)).astype(int)
        X, Y = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        (ax, ay), (bx, by), (cx, cy) = q
        den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(den) < 1e-12:
            continue
        w0 = ((by - cy) * (X - cx) + (cx - bx) * (Y - cy)) / den
        w1 = ((cy - ay) * (X - cx) + (ax - cx) * (Y - cy)) / den
        ins = (w0 > 1e-3) & (w1 > 1e-3) & (1 - w0 - w1 > 1e-3)
        cnt[(Y[ins] - 0.5).astype(int), (X[ins] - 0.5).astype(int)] += 1
    return int((cnt > 1).sum())


def smart_fallback(obj, panel, m, limit_p90, limit_fold):
    """Panels that still fold or stretch after splitting are re-projected with Smart UV (angle split) on their faces only.

    Each resulting UV island becomes its own panel id. Returns the new panel array and the list of re-projected panels.
    """
    mesh = obj.data
    targets = [int(i) for i in np.unique(panel)
               if self_overlap(obj, panel, i) > limit_fold or panel_p90(m, i) > limit_p90]
    if not targets:
        return panel, []
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.faces.ensure_lookup_table()
    for f in bm.faces:
        f.select_set(bool(panel[f.index] in targets))
    bm.to_mesh(mesh)
    bm.free()
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.0, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.object.mode_set(mode='OBJECT')
    # new ids from the UV islands of the re-projected faces
    uvs = [tuple(np.round(d.uv[:], 6)) for d in mesh.uv_layers.active.data]
    parent = {}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    edge_owner = {}
    for poly in mesh.polygons:
        if panel[poly.index] not in targets:
            continue
        parent.setdefault(poly.index, poly.index)
        loops = list(poly.loop_indices)
        verts = list(poly.vertices)
        for k in range(len(loops)):
            a_, b_ = (verts[k], uvs[loops[k]]), (verts[(k + 1) % len(loops)], uvs[loops[(k + 1) % len(loops)]])
            key = (a_, b_) if a_ < b_ else (b_, a_)
            if key in edge_owner:
                ra, rb = find(edge_owner[key]), find(poly.index)
                if ra != rb:
                    parent[ra] = rb
            else:
                edge_owner[key] = poly.index
    nxt = panel.max() + 1
    mapping = {}
    for f in parent:
        r = find(f)
        if r not in mapping:
            mapping[r] = nxt
            nxt += 1
        panel[f] = mapping[r]
    _, panel = np.unique(panel, return_inverse=True)
    return panel, targets


def main():
    a = arguments()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    obj = bpy.data.objects[a.object]
    if obj.modifiers or (obj.data.shape_keys is not None):
        raise SystemExit("Use a topology-frozen low: no modifiers or shape keys")
    mesh = obj.data
    world3 = np.array(obj.matrix_world.to_3x3())
    scale = float(np.cbrt(abs(np.linalg.det(world3))))
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    areas = np.array([f.calc_area() for f in bm.faces]) * scale * scale * 1e4      # cm2
    axis = classify(bm, world3)
    raw, count = components(bm, axis)
    axis_of_panel = {i: int(np.bincount(axis[raw == i], minlength=6).argmax()) for i in range(count)}
    panel = merge_small(bm, raw.copy(), axis_of_panel, areas, a.min_panel_faces, a.min_panel_area_cm2)
    _, panel = np.unique(panel, return_inverse=True)
    m = unwrap_panels(obj, panel, a.slim_iterations)
    # refinement: a panel that still distorts goes back to its unmerged axis components (small ones merge
    # only among themselves, inside that panel)
    # refinement: a panel that still distorts or folds over itself goes back to its axis components;
    # small pieces merge only inside the same original panel. Repeat while it helps.
    split = []
    for _round in range(3):
        origin = panel.copy()
        bad = []
        for i in np.unique(panel):
            folds = self_overlap(obj, panel, i)
            if panel_p90(m, i) > a.max_panel_anisotropy or folds > 0:
                sel = panel == i
                sub_ids = np.unique(raw[sel])
                if len(sub_ids) > 1:
                    bad.append({"panel": int(i), "folded_px": folds, "p90": round(panel_p90(m, i), 3)})
                    panel[sel] = panel.max() + 1 + np.searchsorted(sub_ids, raw[sel])
        if not bad:
            break
        split.append(bad)
        _, panel = np.unique(panel, return_inverse=True)
        group = {int(pid): int(np.unique(origin[panel == pid])[0]) for pid in np.unique(panel)}
        panel = merge_small(bm, panel, {int(i): int(np.bincount(axis[panel == i], minlength=6).argmax()) for i in np.unique(panel)},
                            areas, a.min_panel_faces, a.min_panel_area_cm2, group=group)
        _, panel = np.unique(panel, return_inverse=True)
        raw_split = raw
        m = unwrap_panels(obj, panel, a.slim_iterations)
    planar = planar_fallback(obj, panel, m, axis, a.max_panel_anisotropy)
    panel, smart = smart_fallback(obj, panel, m, a.fallback_anisotropy, a.fallback_folded_px)
    if smart:
        m.update(measure(obj, panel))
    bm.free()
    attr = mesh.attributes.get("UV_panel") or mesh.attributes.new("UV_panel", 'INT', 'FACE')
    attr.data.foreach_set("value", panel.astype(np.int32))
    summary = []
    for i in np.unique(panel):
        sel = panel == i
        ts = m["tri_panel"] == i
        summary.append({"panel": int(i), "faces": int(sel.sum()), "area_cm2": round(float(areas[sel].sum()), 2),
                        "axis": AXIS_NAMES[np.bincount(axis[sel], minlength=6).argmax()],
                        "anisotropy_p90": round(panel_p90(m, i), 3), "flipped_triangles": int((m["flipped"] & ts).sum()),
                        "folded_px": self_overlap(obj, panel, i)})
    report = {"object": a.object, "panels": len(summary), "seam_edges": int(m["seams"]), "disk_cut_edges": int(m["cuts"]),
              "split_for_distortion": split, "planar_fallback": planar, "smart_fallback_panels": smart, "min_panel_faces": a.min_panel_faces, "min_panel_area_cm2": a.min_panel_area_cm2,
              "max_panel_anisotropy": a.max_panel_anisotropy,
              "method": "dominant-axis panels; small panels merged into compatible neighbours; disk cuts (dual tree + leaf pruning); "
                        "ANGLE_BASED + SLIM no_flip; panels above max anisotropy split back into axis components",
              "panel_summary": summary}
    bpy.ops.wm.save_as_mainfile(filepath=a.output)
    if a.report:
        Path(a.report).write_text(json.dumps(report, indent=1), encoding="utf-8")
    print("UV_PANELS_DONE", json.dumps({k: v for k, v in report.items() if k != "panel_summary"}))


if __name__ == "__main__":
    main()
