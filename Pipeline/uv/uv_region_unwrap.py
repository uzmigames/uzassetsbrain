"""UV of construction regions: one island per region, cut on the region borders, oriented and packed without rotation.
Blender background.

  blender -b REGIONS.blend --python uv_region_unwrap.py -- --object LOW --output OUT.blend --out-dir DIR
      [--margin 0.0052] [--slim-iterations 60] [--split-rounds 2] [--mask-size 4096]

Input: the face attributes UV_region and Material_ID written by uv_crease_regions.py (or any per-face region id).
No automatic chart soup (AGENTS.override.md section 3): islands are the construction regions,
each oriented with its 3D up as UV up, packed without rotation with 40 px padding at 4096, and the paint masks are the
ID rasterized in that UV.

1. Seams on every region border. A region with several boundary loops (the neck tube) is opened by the cheapest path
   between them, kept at the back and underneath; the remaining handles get the disk cuts of
   uv_construction_panels.disk_cuts.
2. ANGLE_BASED, then SLIM (MINIMUM_STRETCH, no flips), islands scaled to one texel density.
3. A region whose island flips, covers itself or stretches past --max-p90 (a lock folded over its lip, a doubly curved
   lock) is split into its two sides by a two-centre clustering of its face normals, then unwrapped again
   (--split-rounds times at most). Regions marked UV_whole (the face, the neck) are never split.
4. Each island is rotated so world +Z grows toward UV +V (world -Y, the front, for a flat island), then packed with
   rotate=False and --margin (0.0052 of the tile: about 21 px at 4096 per side, 40 px or more between islands).
Writes OUT.blend (UVMap only, attribute UV_island), and in --out-dir: report.json, layout-id.png (islands coloured by
Material_ID, outlined), layout-regions.png, M_<MATERIAL>.png masks at --mask-size.
"""
import argparse
import json
import math
import runpy
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np

PANELS = runpy.run_path(str(Path(__file__).with_name("uv_construction_panels.py")), run_name="lib")
MATERIALS = ("SKIN", "HAIR", "LASH", "BROW")
COLOURS = {"SKIN": (245, 195, 170), "HAIR": (210, 40, 25), "LASH": (30, 30, 30), "BROW": (150, 20, 10)}


def arguments(argv):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--object", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--out-dir", required=True)
    p.add_argument("--margin", type=float, default=0.0052)
    p.add_argument("--slim-iterations", type=int, default=60)
    p.add_argument("--split-rounds", type=int, default=2)
    p.add_argument("--max-p90", type=float, default=1.3, help="a region stretching past this anisotropy p90 is split")
    p.add_argument("--split-materials", default="SKIN,HAIR,LASH",
                   help="materials whose regions may be split into sides (HAIR left out: one island per lock)")
    p.add_argument("--fold-split-materials", default="SKIN,HAIR,LASH",
                   help="materials whose regions may split into their two sides when a fold survives the pinned solve "
                        "(two levels at most); separate from --split-materials, which governs the stretch splits")
    p.add_argument("--mask-size", type=int, default=4096)
    p.add_argument("--tip-cut-region", help="only re-unwrap these regions (comma separated) with a hidden tip-to-root "
                   "slit each, keeping every other UV corner; no split, repair or repack; the first failing region "
                   "ends the pass, a region missing a precondition is left unchanged")
    p.add_argument("--tip-cut-path", help="the recorded slit edges, comma separated; another computed path stops")
    p.add_argument("--density", help="texel density factors per material after the islands are equalised, as "
                                     "MATERIAL=F,... (SKIN=2: the face gets twice the hair's texels in a shared set)")
    p.add_argument("--sets", help="texture sets as NAME=MATERIAL,MATERIAL;NAME=MATERIAL (e.g. hair and "
                                  "skin in separate materials); each set is one material slot packed in its own 0-1")
    return p.parse_args(argv)


def face_attr(mesh, name):
    values = np.zeros(len(mesh.polygons), np.int32)
    mesh.attributes[name].data.foreach_get("value", values)
    return values


def edit(obj, op, **kw):
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    op(**kw)
    bpy.ops.object.mode_set(mode="OBJECT")


def refit(obj, region, bad, max_p90):
    """Regions the splits leave folded (a fan overlapping itself at the tip of a cut) are unwrapped again alone with
    ANGLE_BASED, CONFORMAL and a long SLIM; the first that leaves the island flip- and overlap-free (and within
    max_p90 when it can) is kept. Seams are unchanged. Returns {region: method or 'unresolved'}."""
    mesh = obj.data
    done = {}
    tries = (("ANGLE_BASED", {}), ("CONFORMAL", {}), ("MINIMUM_STRETCH", {"no_flip": True, "iterations": 500}))
    for r in bad:
        uv = mesh.uv_layers.active.data
        keep = {li: tuple(uv[li].uv) for p in mesh.polygons if region[p.index] == r for li in p.loop_indices}
        best = None
        for method, kw in tries:
            mesh.polygons.foreach_set("select", (region == r).tolist())
            bpy.context.tool_settings.mesh_select_mode = (False, False, True)
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.hide(unselected=True)
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.uv.unwrap(method=method, margin=0.001, **kw)
            bpy.ops.mesh.reveal(select=False)
            bpy.ops.object.mode_set(mode="OBJECT")
            m = PANELS["measure"](obj, region)
            clean = not (m["flipped"] & (m["tri_panel"] == r)).any() and PANELS["self_overlap"](obj, region, r) == 0
            if clean and (best is None or PANELS["panel_p90"](m, r) <= max_p90):
                best = method
                if PANELS["panel_p90"](m, r) <= max_p90:
                    break
        if best is None:
            uv = mesh.uv_layers.active.data
            for li, q in keep.items():
                uv[li].uv = q
        elif best != method:                     # the clean method was an earlier one: run it again
            mesh.polygons.foreach_set("select", (region == r).tolist())
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.hide(unselected=True)
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.uv.unwrap(method=best, margin=0.001, **dict(tries)[best])
            bpy.ops.mesh.reveal(select=False)
            bpy.ops.object.mode_set(mode="OBJECT")
        done[int(r)] = best or "unresolved"
    print("REFIT", done)
    return done


def unwrap_regions(obj, region, rs, slim_iterations, relief=frozenset()):
    """Seams from the current regions (+ disk and hidden cuts), then ABF + SLIM on the regions `rs` only; every other
    island keeps its UV."""
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.faces.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    cuts = disk_cuts(bm, region, hidden_cuts(bm, region) | set(relief))
    for e in bm.edges:
        lf = e.link_faces
        e.seam = bool(len(lf) != 2 or region[lf[0].index] != region[lf[1].index] or e.index in cuts)
    bm.to_mesh(mesh)
    bm.free()
    select_only(mesh, np.isin(region, list(rs)))
    bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=0.001)
    bpy.ops.uv.unwrap(method="MINIMUM_STRETCH", margin=0.001, no_flip=True, iterations=slim_iterations)
    bpy.ops.mesh.reveal(select=False)
    bpy.ops.object.mode_set(mode="OBJECT")


def select_only(mesh, sel):
    """Edit mode with only `sel` faces visible and selected (UV operators then see only them)."""
    mesh.polygons.foreach_set("select", sel.tolist())
    bpy.context.tool_settings.mesh_select_mode = (False, False, True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.hide(unselected=True)
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")


def pinned_resolve(obj, region, r, rounds=6):
    """Folds left inside one island (fans overlapping at the tip of a cut): the faces of the overlapping pairs and a
    growing ring around them are solved again with SLIM while the rest of the island stays pinned; the round with the
    fewest overlapping + flipped triangles is kept. Returns that count."""
    mesh = obj.data
    vf = {}
    for p in mesh.polygons:
        for v in p.vertices:
            vf.setdefault(v, []).append(p.index)

    def state():
        """(overlapping pairs, flipped triangles, zero-area UV faces) of region r."""
        mesh.calc_loop_triangles()
        m = PANELS["measure"](obj, region)
        tri_face = np.array([t.polygon_index for t in mesh.loop_triangles])
        mine = m["tri_panel"] == r
        zero = set(tri_face[mine & (m["aniso"] >= 1e3)].tolist())
        return overlaps(mesh, region, r), int((m["flipped"] & mine).sum()), zero

    best = None
    for it in range(rounds):
        ov, fl, zero = state()
        uvl = mesh.uv_layers.active                  # fetched again: mode switches invalidate the reference
        snap = np.zeros(len(uvl.data) * 2, np.float32)
        uvl.data.foreach_get("uv", snap)
        score = len(ov) + fl + len(zero)
        if best is None or score < best[0]:
            best = (score, snap)
        if not score:
            break
        free = {a.polygon_index for a, b, _ in ov} | {b.polygon_index for a, b, _ in ov} | zero
        for _ in range(2 + it):
            free |= {g for f in list(free) for v in mesh.polygons[f].vertices for g in vf[v] if region[g] == r}
        fv = {v for f in free for v in mesh.polygons[f].vertices}
        for p in mesh.polygons:
            for li, v in zip(p.loop_indices, p.vertices):
                uvl.data[li].pin_uv = bool(region[p.index] == r and v not in fv)
        select_only(mesh, region == r)
        bpy.ops.uv.unwrap(method="MINIMUM_STRETCH", margin=0.0, no_flip=True, iterations=200)
        bpy.ops.mesh.reveal(select=False)
        bpy.ops.object.mode_set(mode="OBJECT")
        for d in mesh.uv_layers.active.data:
            d.pin_uv = False
    mesh.uv_layers.active.data.foreach_set("uv", best[1])
    return best[0]


def fold_scraps(obj, region, material, max_faces=2):
    """Islands of one or two faces join the same-material region they share most edges with. Returns the touched
    regions (to unwrap again)."""
    mesh = obj.data
    island = islands(mesh)
    counts = np.bincount(island)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.faces.ensure_lookup_table()
    touched = set()
    for k in np.flatnonzero(counts <= max_faces):
        faces = np.flatnonzero(island == k)
        around = [int(region[g.index]) for f in faces for e in bm.faces[f].edges for g in e.link_faces
                  if island[g.index] != k and material[g.index] == material[f]]
        if around:
            new = int(np.bincount(around).argmax())
            region[faces] = new
            touched.add(new)
    bm.free()
    return touched


def boundary_loops(bm, inside):
    """Vertex sets of the region's boundary loops (edges with one face in the region, or on the mesh border)."""
    edges = [e for f in inside for e in bm.faces[f].edges
             if sum(g.index in inside for g in e.link_faces) == 1]
    parent = {}

    def find(a):
        while parent.setdefault(a, a) != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for e in edges:
        parent[find(e.verts[0].index)] = find(e.verts[1].index)
    loops = {}
    for v in parent:
        loops.setdefault(find(v), set()).add(v)
    return list(loops.values())


def hidden_cuts(bm, region):
    """A region with several boundary loops (a tube, the neck) is opened by the cheapest path joining them; the cost
    of an edge grows toward the front (-Y) and the top of the region, so the cut runs at the back and underneath."""
    import heapq
    cuts = set()
    for r in np.unique(region):
        inside = set(np.flatnonzero(region == r).tolist())
        loops = boundary_loops(bm, inside)
        if len(loops) < 2:
            continue
        verts = {v.index: v for f in inside for v in bm.faces[f].verts}
        ys = np.array([v.co.y for v in verts.values()])
        zs = np.array([v.co.z for v in verts.values()])
        y0, y1, z0, z1 = ys.min(), ys.max(), zs.min(), zs.max()
        usable = {}
        for f in inside:
            for e in bm.faces[f].edges:
                if all(g.index in inside for g in e.link_faces) and len(e.link_faces) == 2:
                    usable[e.index] = e
        graph = {}
        for e in usable.values():
            a, b = e.verts
            mid = (a.co + b.co) / 2
            front = (y1 - mid.y) / max(y1 - y0, 1e-9)
            top = (mid.z - z0) / max(z1 - z0, 1e-9)
            w = e.calc_length() * (1 + 6 * front + 2 * top)
            graph.setdefault(a.index, []).append((b.index, w, e.index))
            graph.setdefault(b.index, []).append((a.index, w, e.index))
        joined = set(loops[0])
        for other in loops[1:]:
            dist = {v: 0.0 for v in joined}
            back = {}
            heap = [(0.0, v) for v in joined]
            heapq.heapify(heap)
            end = None
            while heap:
                d, v = heapq.heappop(heap)
                if d > dist.get(v, np.inf):
                    continue
                if v in other:
                    end = v
                    break
                for u, w, ei in graph.get(v, ()):
                    if d + w < dist.get(u, np.inf):
                        dist[u] = d + w
                        back[u] = (v, ei)
                        heapq.heappush(heap, (d + w, u))
            while end in back:
                end, ei = back[end]
                cuts.add(ei)
            joined |= other
    return cuts


def tip_cut(bm, inside, centre):
    """Edges of the hidden slit of a one-loop region (a lock is one disk; its far tip stretches when it is flattened
    whole): from the tip, the vertex farthest along the surface from the root boundary, to the boundary by the cheapest
    path. An edge costs its length x (1 + 6 x visibility), the visibility of a face being how much its normal looks
    away from `centre`, so the slit runs on the inner side. Returns the edge indices in order from the tip."""
    import heapq
    interior = [e for f in inside for e in bm.faces[f].edges
                if len(e.link_faces) == 2 and all(g.index in inside for g in e.link_faces)]
    interior = list({e.index: e for e in interior}.values())
    loops = boundary_loops(bm, inside)
    if len(loops) != 1:
        raise ValueError(f"tip cut needs one boundary loop, the region has {len(loops)}")
    root = loops[0]
    vis = {}
    for f in inside:
        face = bm.faces[f]
        radial = np.array(face.calc_center_median()[:]) - centre
        radial /= np.linalg.norm(radial) + 1e-12
        vis[f] = max(0.0, float(np.dot(np.array(face.normal[:]), radial)))
    graph = {}
    for e in interior:
        a, b = e.verts
        cost = e.calc_length() * (1 + 6 * max(vis[g.index] for g in e.link_faces))
        graph.setdefault(a.index, []).append((b.index, e.calc_length(), cost, e.index))
        graph.setdefault(b.index, []).append((a.index, e.calc_length(), cost, e.index))
    dist = {v: 0.0 for v in root}
    heap = [(0.0, v) for v in root]
    heapq.heapify(heap)
    while heap:
        d, v = heapq.heappop(heap)
        if d > dist.get(v, np.inf):
            continue
        for u, w, _, _ in graph.get(v, ()):
            if d + w < dist.get(u, np.inf):
                dist[u] = d + w
                heapq.heappush(heap, (d + w, u))
    tip = max((v for v in dist if v not in root), key=lambda v: dist[v])
    best, back, heap, end = {tip: 0.0}, {}, [(0.0, tip)], None
    while heap:
        d, v = heapq.heappop(heap)
        if v in root:
            end = v
            break
        if d > best.get(v, np.inf):
            continue
        for u, _, w, ei in graph.get(v, ()):
            if d + w < best.get(u, np.inf):
                best[u] = d + w
                back[u] = (v, ei)
                heapq.heappush(heap, (d + w, u))
    path, seen_vis = [], []
    while end in back:
        end, ei = back[end]
        path.append(ei)
        seen_vis.append(max(vis[g.index] for g in bm.edges[ei].link_faces))
    return path[::-1], max(seen_vis, default=0.0)


def uv_cuts(mesh, faces):
    """Interior edges of the face set whose two faces do not share the UVs of both edge vertices."""
    uv = mesh.uv_layers.active.data
    corner = {}
    for f in faces:
        p = mesh.polygons[f]
        for li, vi in zip(p.loop_indices, p.vertices):
            corner[(f, vi)] = tuple(uv[li].uv)
    owner = {}
    for f in faces:
        for ek in mesh.polygons[f].edge_keys:
            owner.setdefault(ek, []).append(f)
    return {ek for ek, fs in owner.items() if len(fs) == 2
            and any(corner[(fs[0], v)] != corner[(fs[1], v)] for v in ek)}, owner


def edge_islands(mesh, faces):
    """Number of UV islands of the face set, faces joined only across a shared UV edge."""
    cuts, owner = uv_cuts(mesh, faces)
    parent = {f: f for f in faces}

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for ek, fs in owner.items():
        if len(fs) == 2 and ek not in cuts:
            parent[find(fs[0])] = find(fs[1])
    return len({find(f) for f in faces})


def tip_cut_region(obj, region, r, slim_iterations, expected=None):
    """Re-unwrap region r alone with a hidden tip-to-root slit (tip_cut). The new island keeps the old island's UV
    centre and area and is oriented like the others; every other UV corner is left untouched.
    `expected`: the recorded slit edges; a different computed path raises instead of cutting elsewhere."""
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.faces.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    inside = set(np.flatnonzero(region == r).tolist())
    verts = {v.index for f in inside for v in bm.faces[f].verts}
    edges = {e.index for f in inside for e in bm.faces[f].edges}
    if len(verts) - len(edges) + len(inside) != 1:
        raise ValueError(f"region {r} is not a disk (Euler {len(verts) - len(edges) + len(inside)})")
    if uv_cuts(mesh, sorted(inside))[0]:
        raise ValueError(f"region {r} already has a UV cut inside")
    co = np.array([v.co[:] for v in bm.verts])
    path, vis = tip_cut(bm, inside, (co.min(0) + co.max(0)) / 2)
    if expected is not None and set(path) != set(expected):
        raise ValueError(f"computed slit {sorted(path)} differs from the recorded {sorted(expected)}")
    if vis >= 0.2:
        raise ValueError(f"region {r}: no inner-side slit (path visibility {vis:.2f})")
    for e in bm.edges:                           # only this region's border and slit become seams; the others stay
        if e.index in path or (sum(g.index in inside for g in e.link_faces) == 1):
            e.seam = True
    bm.to_mesh(mesh)
    bm.free()
    uv = mesh.uv_layers.active.data
    loops = np.array([li for f in sorted(inside) for li in mesh.polygons[f].loop_indices])
    old = np.array([uv[i].uv[:] for i in loops])

    def uv_area(pts):
        mesh.calc_loop_triangles()
        idx = {li: k for k, li in enumerate(loops)}
        return sum(abs(np.cross(*(pts[[idx[i] for i in t.loops[1:]]] - pts[idx[t.loops[0]]]))) / 2
                   for t in mesh.loop_triangles if t.polygon_index in inside)

    a0 = uv_area(old)
    select_only(mesh, region == r)
    bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=0.001)
    bpy.ops.uv.unwrap(method="MINIMUM_STRETCH", margin=0.001, no_flip=True, iterations=slim_iterations)
    bpy.ops.mesh.reveal(select=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    uv = mesh.uv_layers.active.data
    new = np.array([uv[i].uv[:] for i in loops])
    new = (new - new.mean(0)) * math.sqrt(a0 / max(uv_area(new), 1e-18)) + old.mean(0)
    for i, q in zip(loops, new):
        uv[i].uv = q
    island = np.zeros(len(region), np.int64)
    island[region == r] = 1
    orient(obj, island, only={1})
    return path, vis


def disk_cuts(bm, region, extra):
    """uv_construction_panels.disk_cuts with the `extra` edges already cut: the dual spanning tree never crosses them
    and their vertices count as boundary, so only the remaining handles get a cut."""
    cuts = set(extra)
    for pid in np.unique(region):
        faces = [bm.faces[i] for i in np.flatnonzero(region == pid)]
        inside = {f.index for f in faces}
        interior = {}
        for f in faces:
            for e in f.edges:
                if len(e.link_faces) == 2 and all(g.index in inside for g in e.link_faces) and e.index not in extra:
                    interior[e.index] = e
        seen, tree = set(), set()
        for root in faces:
            if root.index in seen:
                continue
            seen.add(root.index)
            stack = [root]
            while stack:
                f = stack.pop()
                for e in f.edges:
                    if e.index not in interior:
                        continue
                    g = next(x for x in e.link_faces if x.index != f.index)
                    if g.index not in seen:
                        seen.add(g.index)
                        tree.add(e.index)
                        stack.append(g)
        boundary = {v.index for f in faces for e in f.edges if e.index not in interior for v in e.verts}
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
                if any(degree.get(v.index, 0) == 1 and v.index not in boundary for v in e.verts):
                    for w in e.verts:
                        degree[w.index] -= 1
                    del graph[i]
                    changed = True
        cuts.update(graph)
    return cuts


def unpinch(bm, region):
    """A region touching itself at a single vertex (two fans of its faces around the vertex, joined by no edge) puts
    both fans on one UV point and they overlap; the smaller fan joins the region it shares most edges with."""
    region = region.copy()
    layer = bm.faces.layers.int.get("Material_ID")
    mat = np.array([f[layer] for f in bm.faces]) if layer else np.zeros(len(region), np.int64)
    for _ in range(6):
        moved = 0
        for v in bm.verts:
            by = {}
            for f in v.link_faces:
                by.setdefault(int(region[f.index]), []).append(f)
            for r, faces in by.items():
                if len(faces) < 2:
                    continue
                ids = {f.index for f in faces}
                comps, seen = [], set()
                for f in faces:
                    if f.index in seen:
                        continue
                    comp, stack = [f.index], [f]
                    seen.add(f.index)
                    while stack:
                        h = stack.pop()
                        for e in h.edges:
                            if v not in e.verts:
                                continue
                            for g in e.link_faces:
                                if g.index in ids and g.index not in seen:
                                    seen.add(g.index)
                                    comp.append(g.index)
                                    stack.append(g)
                    comps.append(comp)
                if len(comps) < 2:
                    continue
                for comp in sorted(comps, key=len)[:-1]:
                    around = [int(region[g.index]) for i in comp for e in bm.faces[i].edges for g in e.link_faces
                              if region[g.index] != r and mat[g.index] == mat[i]]
                    if around:
                        region[comp] = np.bincount(around).argmax()
                        moved += 1
        if not moved:
            break
    return region


def unwrap(obj, region, slim_iterations, relief=frozenset()):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    region[:] = unpinch(bm, region)
    cuts = disk_cuts(bm, region, hidden_cuts(bm, region) | set(relief))
    for e in bm.edges:
        lf = e.link_faces
        e.seam = bool(len(lf) != 2 or region[lf[0].index] != region[lf[1].index] or e.index in cuts)
    bm.to_mesh(obj.data)
    bm.free()
    edit(obj, bpy.ops.uv.unwrap, method="ANGLE_BASED", margin=0.001)
    edit(obj, bpy.ops.uv.unwrap, method="MINIMUM_STRETCH", margin=0.001, no_flip=True, iterations=slim_iterations)
    return len(cuts)


def clipped_area(a, b):
    """Area of the intersection of two UV triangles (Sutherland-Hodgman, as validate_uv_mesh.py)."""
    def cross(p, q):
        return p[..., 0] * q[..., 1] - p[..., 1] * q[..., 0]
    poly = [p for p in a]
    orient = 1.0 if cross(b[1] - b[0], b[2] - b[0]) >= 0 else -1.0
    for k in range(3):
        start, edge = b[k], b[(k + 1) % 3] - b[k]
        out, prev = [], poly[-1] if poly else None
        if prev is None:
            return 0.0
        dp = orient * cross(edge, prev - start)
        for cur in poly:
            dc = orient * cross(edge, cur - start)
            if (dc >= 0) != (dp >= 0):
                out.append(prev + (cur - prev) * (dp / (dp - dc)))
            if dc >= 0:
                out.append(cur)
            prev, dp = cur, dc
        poly = out
    if len(poly) < 3:
        return 0.0
    p = np.array(poly)
    return abs(np.sum(cross(p, np.roll(p, -1, axis=0)))) * 0.5


def overlaps(mesh, region, r):
    """Exact overlapping triangle pairs inside region r's island: [(tri_a, tri_b, shared mesh vertices)]."""
    tris = [t for t in mesh.loop_triangles if region[t.polygon_index] == r]
    if len(tris) < 2:
        return []
    uv = mesh.uv_layers.active.data
    pts = np.array([[uv[i].uv[:] for i in t.loops] for t in tris])
    lo, hi = pts.min(1), pts.max(1)
    out = []
    for i in range(len(tris) - 1):
        cand = np.flatnonzero((np.minimum(hi[i], hi[i + 1:]) - np.maximum(lo[i], lo[i + 1:]) > 1e-12).all(1)) + i + 1
        for j in cand:
            if clipped_area(pts[i], pts[j]) > 1e-12:
                out.append((tris[i], tris[j], set(tris[i].vertices) & set(tris[j].vertices)))
    return out


def failing(obj, region, m, max_p90=None):
    """Regions whose island flips, overlaps itself (exact triangle clipping) or (with max_p90) stretches past it."""
    obj.data.calc_loop_triangles()
    bad = []
    for r in np.unique(region):
        flips = int((m["flipped"] & (m["tri_panel"] == r)).sum())
        if flips or overlaps(obj.data, region, r) or (max_p90 and PANELS["panel_p90"](m, r) > max_p90):
            bad.append(int(r))
    return bad


def relief_cuts(mesh, region, bad):
    """Two triangles of one island overlapping around a shared vertex (a fan folded at the tip of a cut): the edge of
    the smaller triangle that leaves that vertex inside the region is cut, so the fan opens.
    Returns (edge indices, regions that received a cut)."""
    mesh.calc_loop_triangles()
    edge_of = {tuple(sorted(e.vertices)): e.index for e in mesh.edges}
    cuts, regions = set(), set()
    for r in bad:
        for a, b, shared in overlaps(mesh, region, r):
            if not shared:
                continue
            v = next(iter(shared))
            t = a if a.area <= b.area else b
            for w in t.vertices:
                if w != v and (min(v, w), max(v, w)) in edge_of:
                    cuts.add(edge_of[(min(v, w), max(v, w))])
                    regions.add(int(r))
                    break
    return cuts, regions


def split_sides(obj, region, r):
    """The two sides of a folded or doubly curved region (a lock's upper and under side): a two-centre spherical
    clustering of its face normals; pieces under a tenth of the region rejoin the side around them."""
    mesh = obj.data
    faces = np.flatnonzero(region == r)
    nrm = np.array([mesh.polygons[i].normal[:] for i in faces])
    area = np.array([mesh.polygons[i].area for i in faces])
    a = nrm[np.argmax(area)]
    b = nrm[np.argmin(nrm @ a)]
    for _ in range(12):
        side = (nrm @ a) >= (nrm @ b)
        if side.all() or not side.any():
            return region
        a = (nrm[side] * area[side, None]).sum(0)
        b = (nrm[~side] * area[~side, None]).sum(0)
        a /= np.linalg.norm(a) + 1e-12
        b /= np.linalg.norm(b) + 1e-12
    side = (nrm @ a) >= (nrm @ b)
    new = region.copy()
    nid = int(region.max()) + 1
    new[faces[~side]] = nid
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.faces.ensure_lookup_table()
    for _ in range(3):                           # small pieces of one side rejoin the other
        for lab in (r, nid):
            seen = set()
            for f in faces[new[faces] == lab]:
                if f in seen:
                    continue
                comp, stack = [f], [f]
                seen.add(f)
                while stack:
                    i = stack.pop()
                    for e in bm.faces[i].edges:
                        for g in e.link_faces:
                            if g.index not in seen and new[g.index] == lab:
                                seen.add(g.index)
                                comp.append(g.index)
                                stack.append(g.index)
                if len(comp) < len(faces) / 10:
                    new[comp] = nid if lab == r else r
    bm.free()
    return new


def islands(mesh):
    """Island id per face from shared UV corners."""
    uv = mesh.uv_layers.active.data
    parent = list(range(len(mesh.polygons)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    owner = {}
    for p in mesh.polygons:
        for li, vi in zip(p.loop_indices, p.vertices):
            key = (vi, round(uv[li].uv[0], 6), round(uv[li].uv[1], 6))
            if key in owner:
                parent[find(p.index)] = find(owner[key])
            else:
                owner[key] = p.index
    roots = np.array([find(i) for i in range(len(mesh.polygons))])
    return np.unique(roots, return_inverse=True)[1]


def orient(obj, island, only=None):
    """Rotate each island (or the islands in `only`) about its centre so world +Z grows toward +V (world -Y for a
    flat island)."""
    mesh = obj.data
    uv = mesh.uv_layers.active.data
    co = np.array([obj.matrix_world @ v.co for v in mesh.vertices])
    loops = [[] for _ in range(island.max() + 1)]
    for p in mesh.polygons:
        loops[island[p.index]].extend(zip(p.loop_indices, p.vertices))
    for k, items in enumerate(loops):
        if only is not None and k not in only:
            continue
        li = np.array([a for a, _ in items])
        vi = np.array([b for _, b in items])
        u = np.array([uv[i].uv[:] for i in li])
        A = np.c_[u, np.ones(len(u))]
        ext = np.ptp(co[vi], axis=0)
        up = co[vi, 2] if ext[2] > 0.3 * max(ext[0], ext[1]) else -co[vi, 1]
        grad = np.linalg.lstsq(A, up, rcond=None)[0][:2]
        if np.linalg.norm(grad) < 1e-12:
            continue
        angle = math.atan2(grad[0], grad[1])     # rotate the gradient onto +V
        c, s = math.cos(angle), math.sin(angle)
        centre = u.mean(0)
        d = u - centre
        rot = np.c_[c * d[:, 0] - s * d[:, 1], s * d[:, 0] + c * d[:, 1]] + centre
        for i, q in zip(li, rot):
            uv[i].uv = q


def raster(mesh, size, keep):
    """White where a triangle of a kept face covers the pixel (UV space, row 0 at V=1)."""
    img = np.zeros((size, size), np.uint8)
    uv = mesh.uv_layers.active.data
    for t in mesh.loop_triangles:
        if not keep[t.polygon_index]:
            continue
        pts = np.array([uv[i].uv[:] for i in t.loops]) * size
        x0, y0 = np.floor(pts.min(0)).astype(int)
        x1, y1 = np.ceil(pts.max(0)).astype(int)
        xs, ys = np.meshgrid(np.arange(max(x0, 0), min(x1 + 1, size)), np.arange(max(y0, 0), min(y1 + 1, size)))
        px, py = xs.ravel() + 0.5, ys.ravel() + 0.5
        (ax, ay), (bx, by), (cx, cy) = pts
        d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(d) < 1e-12:
            continue
        w0 = ((by - cy) * (px - cx) + (cx - bx) * (py - cy)) / d
        w1 = ((cy - ay) * (px - cx) + (ax - cx) * (py - cy)) / d
        inside = (w0 >= -1e-3) & (w1 >= -1e-3) & (1 - w0 - w1 >= -1e-3)
        img[size - 1 - ys.ravel()[inside], xs.ravel()[inside]] = 255
    return img


def save_png(path, rgb):
    h, w = rgb.shape[:2]
    img = bpy.data.images.new(path.stem, w, h)
    rgba = np.ones((h, w, 4), np.float32)
    rgba[..., :3] = rgb[::-1].astype(np.float32) / 255.0
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = str(path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def layouts(mesh, island, region, material, slot, set_names, out_dir, mask_size):
    """Per texture set: layout-id-SET.png (islands coloured by Material_ID, outlined) and layout-regions-SET.png."""
    size = 1024
    mesh.calc_loop_triangles()
    rng = np.random.default_rng(3)
    colours = rng.integers(60, 255, (region.max() + 1, 3))
    for k, set_name in enumerate(set_names):
        ident = np.zeros((size, size, 3), np.uint8)
        regions = np.zeros((size, size, 3), np.uint8)
        for r in np.unique(region[slot == k]):
            keep = region == r
            cover = raster(mesh, size, keep) > 0
            ident[cover] = COLOURS[MATERIALS[material[keep][0]]]
            regions[cover] = colours[r]
        for i in np.unique(island[slot == k]):   # island outlines on the ID layout
            cover = raster(mesh, size, island == i) > 0
            edge = cover & ~(np.roll(cover, 1, 0) & np.roll(cover, -1, 0) & np.roll(cover, 1, 1) & np.roll(cover, -1, 1))
            ident[edge] = (255, 255, 255)
        save_png(out_dir / f"layout-id-{set_name}.png", ident)
        save_png(out_dir / f"layout-regions-{set_name}.png", regions)
    for k, name in enumerate(MATERIALS):
        keep = material == k
        if keep.any():
            m = raster(mesh, mask_size, keep)
            save_png(out_dir / f"M_{name}.png", np.repeat(m[..., None], 3, axis=2))


def parse_sets(text, material):
    """[(set name, [material indices])]; without --sets one set 'Head' holds every material present."""
    if not text:
        return [("Head", sorted(set(material.tolist())))]
    sets = []
    for part in text.split(";"):
        name, mats = part.split("=")
        sets.append((name, [MATERIALS.index(m) for m in mats.split(",")]))
    missing = set(material.tolist()) - {m for _, ms in sets for m in ms}
    if missing:
        raise SystemExit(f"materials {[MATERIALS[m] for m in missing]} are in no texture set")
    return sets


def main():
    args = arguments(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    obj = bpy.data.objects[args.object]
    if not obj.users_scene:
        bpy.context.scene.collection.objects.link(obj)
    for o in bpy.context.view_layer.objects:
        o.select_set(o is obj)
    bpy.context.view_layer.objects.active = obj
    mesh = obj.data
    region = face_attr(mesh, "UV_region")
    material = face_attr(mesh, "Material_ID")
    whole = face_attr(mesh, "UV_whole") if "UV_whole" in mesh.attributes else np.zeros_like(region)
    if args.tip_cut_region is not None:
        expected = [int(x) for x in args.tip_cut_path.split(",")] if args.tip_cut_path else None
        rows, stop = [], None
        for r in (int(x) for x in args.tip_cut_region.split(",")):
            try:
                path, vis = tip_cut_region(obj, region, r, args.slim_iterations, expected)
            except ValueError as err:             # precondition not met: the region stays unchanged, pending
                rows.append({"region": r, "eligible": False, "reason": str(err)})
                continue
            mesh.calc_loop_triangles()
            m = PANELS["measure"](obj, region)
            uv = mesh.uv_layers.active.data
            zero = sum(1 for t in mesh.loop_triangles if region[t.polygon_index] == r and abs(np.cross(
                *(np.array([uv[i].uv[:] for i in t.loops[1:]]) - np.array(uv[t.loops[0]].uv[:])))) < 1e-14)
            faces = np.flatnonzero(region == r).tolist()
            slit = {tuple(sorted(mesh.edges[e].vertices)) for e in path}
            row = {"region": r, "eligible": True, "slit_edges": path, "slit_visibility_max": round(vis, 3),
                   "islands": edge_islands(mesh, faces), "uv_cuts_equal_slit": uv_cuts(mesh, faces)[0] == slit,
                   "anisotropy_p90": round(PANELS["panel_p90"](m, r), 3),
                   "flipped_triangles": int((m["flipped"] & (m["tri_panel"] == r)).sum()),
                   "overlapping_pairs": len(overlaps(mesh, region, r)), "zero_area_triangles": zero}
            row["pass"] = (row["anisotropy_p90"] <= args.max_p90 and row["islands"] == 1 and row["uv_cuts_equal_slit"]
                           and not row["flipped_triangles"] and not row["overlapping_pairs"] and not zero)
            rows.append(row)
            print("TIPCUT", json.dumps({k: v for k, v in row.items() if k != "slit_edges"}))
            if not row["pass"]:                   # the first failure ends the pass; nothing else is tried
                stop = r
                break
        report = {"object": args.object, "regions": rows, "stopped_at": stop,
                  "passed": [x["region"] for x in rows if x.get("pass")],
                  "ineligible": [x["region"] for x in rows if not x["eligible"]]}
        if len(rows) == 1 and rows[0]["eligible"]:
            report.update(rows[0])
        bpy.ops.wm.save_as_mainfile(filepath=args.output, copy=True)
        (out_dir / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
        print("TIPCUT_DONE", json.dumps({k: report[k] for k in ("stopped_at", "passed", "ineligible")}))
        return
    for u in list(mesh.uv_layers):
        mesh.uv_layers.remove(u)
    mesh.uv_layers.new(name="UVMap")
    splits = []
    relief = set()
    splittable = set(args.split_materials.split(","))
    fold_splittable = set(args.fold_split_materials.split(","))
    for round_ in range(args.split_rounds + 1):
        cuts = unwrap(obj, region, args.slim_iterations, relief)
        m = PANELS["measure"](obj, region)
        bad = failing(obj, region, m, args.max_p90)
        print("ROUND", round_, "regions", len(np.unique(region)), "failing", len(bad), "relief cuts", len(relief))
        if not bad or round_ == args.split_rounds:
            break
        new_relief, relieved = relief_cuts(mesh, region, bad)
        relieved = {r for r in relieved if new_relief - relief}
        relief |= new_relief
        for r in bad:
            if whole[region == r].any() or r in relieved or MATERIALS[material[region == r][0]] not in splittable:
                continue
            region = split_sides(obj, region, r)
            splits.append(r)
    refits = refit(obj, region, bad, args.max_p90) if bad else {}
    # scraps of one or two faces rejoin their lock; folds left inside an island get a pinned local solve, then (if
    # still folded) one split of that region into its two sides
    scraps = fold_scraps(obj, region, material)
    if scraps:
        unwrap_regions(obj, region, scraps, args.slim_iterations, relief)
    mesh.calc_loop_triangles()
    m = PANELS["measure"](obj, region)
    degenerate = set(m["tri_panel"][m["aniso"] >= 1e3].tolist())
    folded = [int(r) for r in np.unique(region) if r in degenerate or overlaps(mesh, region, r)]
    resolved = {}
    for r in folded:
        todo, left = [r], 0
        for depth in range(3):                   # pinned solve; a still folded piece splits in two (twice at most)
            nxt = []
            for q in todo:
                rest = pinned_resolve(obj, region, q)
                if (rest and depth < 2 and not whole[region == q].any()
                        and MATERIALS[material[region == q][0]] in fold_splittable):
                    before = int(region.max())
                    region = split_sides(obj, region, q)
                    pieces = [q] + ([int(region.max())] if region.max() > before else [])
                    unwrap_regions(obj, region, pieces, args.slim_iterations, relief)
                    splits.append(q)
                    nxt.extend(pieces)
                else:
                    left += rest
            todo = nxt
            if not todo:
                break
        resolved[r] = left
    print("RESOLVE scraps", sorted(scraps), "folded", resolved)
    island = islands(mesh)
    orient(obj, island)
    edit(obj, bpy.ops.uv.average_islands_scale)
    for spec in filter(None, (args.density or "").split(",")):   # e.g. SKIN=2: more texels for the face
        name, factor = spec.split("=")
        uv = mesh.uv_layers.active.data
        for k in np.unique(island[material == MATERIALS.index(name)]):
            loops = [li for f in np.flatnonzero(island == k) for li in mesh.polygons[f].loop_indices]
            pts = np.array([uv[li].uv[:] for li in loops])
            c = pts.mean(0)
            for li, q in zip(loops, (pts - c) * float(factor) + c):
                uv[li].uv = q
    sets = parse_sets(args.sets, material)
    mesh.materials.clear()
    for name, members in sets:
        mesh.materials.append(bpy.data.materials.get(name) or bpy.data.materials.new(name))
    slot = np.zeros(len(material), np.int32)
    for k, (_, members) in enumerate(sets):
        slot[np.isin(material, members)] = k
    mesh.polygons.foreach_set("material_index", slot)
    bpy.context.tool_settings.mesh_select_mode = (False, False, True)
    for k in range(len(sets)):                   # each set packed alone in its own 0-1 tile
        sel = slot == k
        mesh.polygons.foreach_set("select", sel.tolist())
        vsel = np.zeros(len(mesh.vertices), bool)
        for p in mesh.polygons:
            if sel[p.index]:
                vsel[list(p.vertices)] = True
        mesh.vertices.foreach_set("select", vsel.tolist())
        mesh.edges.foreach_set("select", [bool(vsel[e.vertices[0]] and vsel[e.vertices[1]]) for e in mesh.edges])
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.hide(unselected=True)       # the pack sees only this set
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.select_all(action="SELECT")
        bpy.ops.uv.pack_islands(rotate=False, scale=True, margin_method="FRACTION", margin=args.margin)
        bpy.ops.mesh.reveal(select=False)
        bpy.ops.object.mode_set(mode="OBJECT")
    m = PANELS["measure"](obj, region)
    island = islands(mesh)
    for name, values in (("UV_island", island), ("UV_region", region)):
        if name in mesh.attributes:
            mesh.attributes.remove(mesh.attributes[name])
        mesh.attributes.new(name, "INT", "FACE").data.foreach_set("value", values.astype(np.int32))
    bpy.ops.wm.save_as_mainfile(filepath=args.output, copy=True)
    w = m["area"]
    order = np.argsort(m["aniso"])
    p90 = float(np.interp(0.9 * w.sum(), np.cumsum(w[order]), m["aniso"][order]))
    mixed = [int(k) for k in np.unique(island) if len(np.unique(material[island == k])) > 1]
    per_region = [int(len(np.unique(island[region == r]))) for r in np.unique(region)]
    report = {"object": args.object, "faces": len(region), "regions": int(len(np.unique(region))),
              "islands": int(island.max() + 1), "regions_in_several_islands": int(sum(n > 1 for n in per_region)),
              "islands_mixing_materials": mixed, "split_regions": splits, "refit_regions": refits, "resolved_folds": resolved, "disk_cut_edges": int(cuts),
              "flipped_triangles": int(m["flipped"].sum()), "anisotropy_p90": round(p90, 3),
              "failing_after_splits": failing(obj, region, m, args.max_p90), "margin": args.margin,
              "texture_sets": [{"name": n, "materials": [MATERIALS[i] for i in ms],
                                "islands": int(len(np.unique(island[slot == k])))} for k, (n, ms) in enumerate(sets)]}
    (out_dir / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    layouts(mesh, island, region, material, slot, [n for n, _ in sets], out_dir, args.mask_size)
    print("UNWRAP", json.dumps({k: report[k] for k in ("regions", "islands", "regions_in_several_islands",
                                                        "flipped_triangles", "anisotropy_p90")}))


if __name__ == "__main__":
    main()
