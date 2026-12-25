"""Inside Blender (headless, --factory-startup): a part low with one material and one UV texture set per ID layer.

blender -b --factory-startup --python Pipeline/retopology/part_low_uv_blender.py -- --spec SPEC.json
        --labels LABELS.npy --out DIR --target-faces 4000 [--voxel 0.002] [--resolution 4096] [--min-density 30]

Current one-set garment route: add --single-set Outfit --method decimate --thin-sheet --unwrap xatlas.
It keeps original FACE id_layer and CORNER ID plus id-manifest.json; density cannot create extra sets.
One opaque 4K set, independent UV audit, fresh output directory, no source overwrite.

SPEC.json is the colour-ID labels spec (part_id_labels_blender.py): it names the high, its object, the legend and the
material names. LABELS.npy holds one material index per high face (legend order).

1. Low: a world-space copy of the high (or of --remesh-from), reduced by --method: quadriflow (voxel remesh, cleanup,
   QuadriFlow at the target face count, as retopo_quadriflow.py), decimate (collapse of the mesh itself) or
   voxel-decimate (voxel remesh, cleanup, then the collapse: layered cloth becomes one shell). Optional cut by distance
   to the high, projection onto the high along matching normals (at most --project-max), then folds and crossings are
   relaxed and projected again. The high is opened read-only and never saved.
2. Materials: each low face takes the majority label of the high faces nearest to its centre and its corners; a
   majority filter over edge neighbours removes single-face islands. Vertices on a material boundary slide onto the
   high's own boundary between the same two materials (nearest boundary edge midpoint within one low edge length) and
   back onto the high surface, so material edges follow the high instead of the low's stair steps.
   With --material-groups, the materials are groups of ID layers (Cloth = outer, tunic and linen); each face keeps its
   ID layer in the face attribute id_layer and the corner colours ID, for the painting masks.
3. UV: per material, its faces alone get seams (edges over --seam-angle, open borders, optional cuts of large islands)
   and are unwrapped (SLIM or angle based); folds are isolated and unwrapped again; after every island is packed, faces
   still overlapping inside an island or mirrored become single-triangle islands. Each material packs into its own
   0-1 square, split into more texture sets until the measured density reaches the floor (at most 8): one texture set
   per material. Density per set in px/cm at the given resolution is reported against the floor.
   --unwrap panels lays a garment out as panels: seams at the folds of the closed cloth shell (--seam-angle, e.g. 150:
   hems, cuffs and edges, so outside and inside become separate islands), at ID-layer borders and at the panel cuts
   (sleeves beyond |x|, front and back of y), large panels cut by --max-island-share, tubes cut open along their
   shortest path, islands turned so the world's up runs up the tile, packed concave and upright.
4. Triangulates the low (the bake, the FBX tangents and UzPainter then share the same triangles).
5. Writes DIR/low.blend (object <name>_Low, one material per set), DIR/low-report.json, and checker renders from the
   six axis views for review (DIR/checker-<view>.png).
"""
import argparse
import hashlib
import runpy
import json
import math
import subprocess
import sys
import time
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import single_set_contract


def arguments():
    p = argparse.ArgumentParser()
    p.add_argument('--spec', required=True)
    p.add_argument('--labels', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--target-faces', type=int, default=4000)
    p.add_argument('--voxel', type=float, default=0.002)
    p.add_argument('--resolution', type=int, default=4096)
    p.add_argument('--min-density', type=float, default=30.0)
    p.add_argument('--single-set', help='one opaque 4K material, original id_layer/ID retained; density diagnostic only')
    p.add_argument('--remesh-from', default=None,
                   help='closed mesh to remesh (SPEC.json naming "high", or a .blend with Mesh_0); the spec high stays '
                        'the target for labels, projection and bake')
    p.add_argument('--cull-distance', type=float, default=0.0,
                   help='remove low faces whose centre is farther than this (m) from the spec high (its cut region)')
    p.add_argument('--seam-angle', type=float, default=60.0,
                   help='edges sharper than this (degrees) become seams; 180 keeps only the open borders (anatomy)')
    p.add_argument('--back-seam', action='store_true',
                   help='add a seam along the back midline of each piece (edges between faces on both sides of the '
                        'piece centre in x, behind its centre in y): heads and necks')
    p.add_argument('--max-island-share', type=float, default=0.0,
                   help='cut UV islands larger than 1/N of the material area into chunks (cloth); 0 = off')
    p.add_argument('--refine-small', type=int, default=0,
                   help='materials with fewer low faces than this get their faces and two rings subdivided twice')
    p.add_argument('--unwrap', choices=['slim', 'angle', 'xatlas', 'panels', 'xatlas-pages'], default='slim',
                   help='slim: minimum stretch (closed, regular meshes); angle: angle based; xatlas: automatic charts '
                        '(Pipeline/uv/uv_xatlas_charts.py in Tools/mesh-venv), for decimated cloth whose sharp edges '
                        'would cut almost every face apart; panels: garment panels (see 3. above); xatlas-pages: '
                        'xatlas charts packed by xatlas into square pages at the density floor, one texture set per '
                        'page (no Blender repack, which lost most of the tile to the margins of thousands of charts)')
    p.add_argument('--xatlas-max-cost', type=float, default=4.0, help='xatlas chart cost (higher: larger charts)')
    p.add_argument('--xatlas-max-chart-area', type=float, default=0.0,
                   help='largest xatlas chart in m2 (0 = no limit): a simple low makes charts too large for one tile')
    p.add_argument('--xatlas-normal-weight', type=float, default=2.0,
                   help='xatlas normal-deviation weight (lower: larger charts across gentle folds)')
    p.add_argument('--panel-cuts', default='0.22,0',
                   help='panels: X,Y - faces beyond |x| = X are the sleeves (left and right), the others front or back '
                        'of y = Y; empty = no cuts')
    p.add_argument('--xatlas-materials', default='',
                   help='panels: comma-separated materials unwrapped by xatlas charts instead (hard trims)')
    p.add_argument('--material-groups', default='',
                   help='NAME=LAYER,LAYER;NAME=...: one material per group of ID layers (e.g. '
                        'Cloth=Outer,Tunic,Linen;Trims=Belt,Buckle); the ID layer stays per face')
    p.add_argument('--set-occupancy', type=float, default=0.5,
                   help='expected packed occupancy used to decide how many texture sets a material needs')
    p.add_argument('--name', default=None)
    p.add_argument('--preserve-sharp', action='store_true', help='QuadriFlow keeps sharp edges (hard parts)')
    p.add_argument('--pack-margin', type=float, default=0.0021,
                   help='island margin as a fraction of the tile (0.0021: ~17 px at 4096; 0.005: ~41 px)')
    p.add_argument('--method', choices=['quadriflow', 'decimate', 'voxel-decimate'], default='quadriflow',
                   help='quadriflow: voxel remesh + quads (closed solids, anatomy); decimate: collapse decimation of '
                        'the high itself (single-layer pieces); voxel-decimate: voxel remesh at --voxel, then the '
                        'collapse (layered cloth: the layers fuse into one shell and their relief goes to the bake)')
    p.add_argument('--thin-sheet', action='store_true',
                   help='thin cloth (sheets thinner than the low edges): no projection, unfold, untangle or boundary '
                        'snapping, whose nearest-point moves can cross the sheet; labels sampled on the high surface '
                        'facing the low face')
    p.add_argument('--cull-hidden', default='',
                   help='N:K - delete low faces from which fewer than K of N hemisphere rays escape the low itself '
                        '(inner layers that never show); empty = off')
    p.add_argument('--project-max', type=float, default=0.0,
                   help='largest move (m) when projecting the low onto the high; 0 = no limit')
    return p.parse_args(sys.argv[sys.argv.index('--') + 1:])


def repo(path):
    return (ROOT / path).resolve()


def clean_for_quadriflow(me):
    bm = bmesh.new(); bm.from_mesh(me)
    for _ in range(5):
        bad = [v for v in bm.verts if not v.is_manifold]
        if not bad:
            break
        bmesh.ops.delete(bm, geom=bad, context='VERTS')
    def short(e):
        a, b = e.verts[0].co, e.verts[1].co
        return all(abs(x - y) <= 1e-4 for x, y in zip(a, b))
    for _ in range(6):
        s_edges = [e for e in bm.edges if short(e)]
        if s_edges:
            bmesh.ops.collapse(bm, edges=s_edges, uvs=False)
        bad_faces = {f for e in bm.edges if len(e.link_faces) > 2 for f in e.link_faces}
        if bad_faces:
            bmesh.ops.delete(bm, geom=list(bad_faces), context='FACES')
        wires = [e for e in bm.edges if not e.link_faces]
        if wires:
            bmesh.ops.delete(bm, geom=wires, context='EDGES')
        loose = [v for v in bm.verts if not v.link_edges]
        if loose:
            bmesh.ops.delete(bm, geom=loose, context='VERTS')
        if not s_edges and not bad_faces and not wires:
            break
    bm.faces.ensure_lookup_table()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free(); me.update()


def activate(ob):
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    vl.objects.active = ob
    ob.select_set(True)


def uv_signed_area(me, poly):
    uv = me.uv_layers.active.data
    pts = [uv[i].uv for i in poly.loop_indices]
    s = 0.0
    for j in range(len(pts)):
        x0, y0 = pts[j]; x1, y1 = pts[(j + 1) % len(pts)]
        s += x0 * y1 - x1 * y0
    return s / 2


def mirrored_faces(me):
    """Faces with any UV triangle of negative area (a twisted quad can hide one inside a positive polygon)."""
    uv = me.uv_layers.active.data
    me.calc_loop_triangles()
    out = set()
    for tri in me.loop_triangles:
        (x0, y0), (x1, y1), (x2, y2) = (uv[li].uv for li in tri.loops)
        if (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0) < 0:
            out.add(tri.polygon_index)
    return out


def overlapping_faces(me, res=1024):
    """Faces whose UV triangles cover a texel centre another triangle also covers (centre sampling, so shared edges do
    not count)."""
    uv = me.uv_layers.active.data
    me.calc_loop_triangles()
    owner = np.full((res, res), -1, np.int64)
    clash = set()
    for tri in me.loop_triangles:
        p = np.array([uv[li].uv[:] for li in tri.loops]) * res
        x0, y0 = np.floor(p.min(0)).astype(int); x1, y1 = np.ceil(p.max(0)).astype(int)
        x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, res - 1), min(y1, res - 1)
        if x1 < x0 or y1 < y0:
            continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        a, b, c = p
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-12:
            continue
        l1 = ((b[1] - c[1]) * (xs - c[0]) + (c[0] - b[0]) * (ys - c[1])) / d
        l2 = ((c[1] - a[1]) * (xs - c[0]) + (a[0] - c[0]) * (ys - c[1])) / d
        inside = (l1 > 0) & (l2 > 0) & (l1 + l2 < 1)
        region = owner[y0:y1 + 1, x0:x1 + 1]
        hit = inside & (region >= 0) & (region != tri.polygon_index)
        if hit.any():
            clash.add(tri.polygon_index)
            clash.update(int(i) for i in np.unique(region[hit]))
        region[inside & (region < 0)] = tri.polygon_index
    return clash


def exact_overlapping_faces(me):
    """Faces whose UV triangles overlap another triangle with positive area: the exact test of validate_uv_mesh.py
    (Sutherland-Hodgman clipping over a 64 x 64 grid of candidate pairs), so no overlap hides under a texel."""
    uvd = me.uv_layers.active.data
    me.calc_loop_triangles()
    tris = np.array([[uvd[li].uv[:] for li in tri.loops] for tri in me.loop_triangles], np.float64).reshape(-1, 3, 2)
    owner = np.array([tri.polygon_index for tri in me.loop_triangles])
    if not len(tris):
        return set()

    def cross(a, b):
        return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]

    def clipped_area(a, b):
        poly = [q.copy() for q in a]
        orient = 1 if cross(b[1] - b[0], b[2] - b[0]) >= 0 else -1
        for k in range(3):
            start, edge, out = b[k], b[(k + 1) % 3] - b[k], []
            if not poly:
                return 0.0
            prev = poly[-1]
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
        q = np.array(poly)
        return abs(np.sum(cross(q, np.roll(q, -1, axis=0)))) * 0.5
    mins, maxs = tris.min(1), tris.max(1)
    lo, hi = np.floor(mins * 64).astype(int), np.floor(maxs * 64).astype(int)
    bins = {}
    for i in range(len(tris)):
        for x in range(lo[i, 0], hi[i, 0] + 1):
            for y in range(lo[i, 1], hi[i, 1] + 1):
                bins.setdefault((x, y), []).append(i)
    checked, faces = set(), set()
    for bucket in bins.values():
        for pos, i in enumerate(bucket):
            for j in bucket[pos + 1:]:
                if (i, j) in checked or owner[i] == owner[j]:
                    continue
                checked.add((i, j))
                if np.any(np.minimum(maxs[i], maxs[j]) - np.maximum(mins[i], mins[j]) <= 1e-12):
                    continue
                if clipped_area(tris[i], tris[j]) > 1e-12:
                    faces.update((int(owner[i]), int(owner[j])))
    return faces


def cut_large_islands(obj, limit_m2):
    """Mark seams that cut every island larger than limit_m2 into chunks along its longest axis; returns the number
    of edges marked."""
    me = obj.data
    nf = len(me.polygons)
    parent = list(range(nf))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    edge_faces = {}
    for f in me.polygons:
        for key in f.edge_keys:
            edge_faces.setdefault(key, []).append(f.index)
    seam = {e.key for e in me.edges if e.use_seam}
    for key, fs in edge_faces.items():
        if key in seam:
            continue
        for g in fs[1:]:
            ra, rb = find(fs[0]), find(g)
            if ra != rb:
                parent[ra] = rb
    roots = np.array([find(i) for i in range(nf)])
    centres = np.array([f.center[:] for f in me.polygons])
    areas = np.array([f.area for f in me.polygons])
    chunk = np.full(nf, -1, np.int64)
    for r in np.unique(roots):
        idx = np.flatnonzero(roots == r)
        area = areas[idx].sum()
        if area <= limit_m2:
            continue
        pts = centres[idx]
        axis = int(np.argmax(pts.max(0) - pts.min(0)))
        n = int(np.ceil(area / limit_m2))
        order = idx[np.argsort(pts[:, axis])]
        cum = np.cumsum(areas[order])
        chunk[order] = np.minimum((cum / area * n).astype(np.int64), n - 1) + r * 1000
    marked = 0
    key_to_edge = {e.key: e for e in me.edges}
    for key, fs in edge_faces.items():
        if len(fs) == 2 and chunk[fs[0]] >= 0 and chunk[fs[0]] != chunk[fs[1]] and key not in seam:
            key_to_edge[key].use_seam = True
            marked += 1
    me.update()
    return marked


def island_roots(bm):
    """Union-find root of every face over the manifold edges that are not seams."""
    parent = list(range(len(bm.faces)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for e in bm.edges:
        if not e.seam and len(e.link_faces) == 2:
            ra, rb = find(e.link_faces[0].index), find(e.link_faces[1].index)
            if ra != rb:
                parent[ra] = rb
    return [find(i) for i in range(len(bm.faces))]


def panel_seams(piece, cuts):
    """Seams between ID layers (face attribute id_layer) and between garment panels: sleeves beyond |x| = cuts[0]
    (left, right), front and back of y = cuts[1]. Returns the number of edges marked."""
    me = piece.data
    nf = len(me.polygons)
    layer = np.zeros(nf, np.int64)
    if 'id_layer' in me.attributes:
        me.attributes['id_layer'].data.foreach_get('value', layer)
    centre = np.array([f.center[:] for f in me.polygons]).reshape(-1, 3)
    region = np.zeros(nf, np.int64)
    if cuts:
        xc, yc = cuts
        region = np.where(np.abs(centre[:, 0]) > xc, np.where(centre[:, 0] > 0, 2, 3), np.where(centre[:, 1] < yc, 0, 1))
    marked = 0
    fa, fb, fe = face_adjacency(me)
    cut = (layer[fa] != layer[fb]) | (region[fa] != region[fb])
    for ei in np.unique(fe[cut]):
        e = me.edges[int(ei)]
        if not e.use_seam:
            e.use_seam = True
            marked += 1
    me.update()
    return marked


def open_tubes(piece, passes=60):
    """Cut every island with more than one boundary loop (a sleeve between armhole and cuff, a strip around the body)
    along the shortest edge path between two of its loops, and every closed island between two far vertices, until each
    island is a disk that unwraps without tearing. Returns the number of edges cut."""
    import heapq
    me = piece.data
    total = 0
    for _ in range(passes):
        bm = bmesh.new(); bm.from_mesh(me)
        bm.faces.ensure_lookup_table(); bm.edges.ensure_lookup_table(); bm.verts.ensure_lookup_table()
        roots = island_roots(bm)
        faces_of = {}
        for i, r in enumerate(roots):
            faces_of.setdefault(r, []).append(i)
        new_cuts = []
        for r, fs in faces_of.items():
            fset = set(fs)
            edges = {e.index for i in fs for e in bm.faces[i].edges}
            border = {ei for ei in edges if bm.edges[ei].seam or len(bm.edges[ei].link_faces) != 2
                      or any(f.index not in fset for f in bm.edges[ei].link_faces)}
            vparent = {}

            def vfind(x):
                while vparent[x] != x:
                    vparent[x] = vparent[vparent[x]]
                    x = vparent[x]
                return x
            for ei in border:                       # boundary loops: border edges joined at shared vertices
                a_, b_ = (v.index for v in bm.edges[ei].verts)
                vparent.setdefault(a_, a_); vparent.setdefault(b_, b_)
                ra, rb = vfind(a_), vfind(b_)
                if ra != rb:
                    vparent[ra] = rb
            loops = {}
            for v in vparent:
                loops.setdefault(vfind(v), set()).add(v)
            adj = {}
            for ei in edges:
                if ei in border:
                    continue
                e = bm.edges[ei]
                a_, b_ = e.verts[0].index, e.verts[1].index
                w = e.calc_length()
                adj.setdefault(a_, []).append((b_, w, ei)); adj.setdefault(b_, []).append((a_, w, ei))

            def shortest(sources, targets):
                dist = {s: 0.0 for s in sources}; came = {}
                heap = [(0.0, s) for s in sources]
                while heap:
                    d0, u = heapq.heappop(heap)
                    if d0 > dist[u]:
                        continue
                    if u in targets:
                        path = []
                        while u in came:
                            u, ei = came[u]
                            path.append(ei)
                        return path, dist
                    for w_, l_, ei in adj.get(u, ()):
                        if d0 + l_ < dist.get(w_, 1e18):
                            dist[w_] = d0 + l_; came[w_] = (u, ei); heapq.heappush(heap, (d0 + l_, w_))
                return [], dist
            if len(loops) >= 2:
                sets = list(loops.values())
                path, _d = shortest(sets[0], set().union(*sets[1:]))
                new_cuts.extend(path)
            elif not loops and adj:
                _p, d1 = shortest({next(iter(adj))}, set())
                v1 = max(d1, key=d1.get)
                _p, d2 = shortest({v1}, set())
                v2 = max(d2, key=d2.get)
                path, _d = shortest({v1}, {v2})
                new_cuts.extend(path)
        bm.free()
        if not new_cuts:
            break
        for ei in new_cuts:
            me.edges[ei].use_seam = True
        total += len(new_cuts)
        me.update()
    return total


def align_grain(piece):
    """Turn every UV island so the world's up axis runs up the tile (+V): fabric grain upright for painting. Islands
    lying flat (up has no direction on them) keep their orientation. Returns the number of islands turned."""
    me = piece.data
    uvd = me.uv_layers.active.data
    nl = len(me.loops)
    buf = np.empty(nl * 2); uvd.foreach_get('uv', buf); buf = buf.reshape(-1, 2)
    co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    loop_v = np.empty(nl, np.int64); me.loops.foreach_get('vertex_index', loop_v)
    parent = list(range(len(me.polygons)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    corner = {}
    for f in me.polygons:                             # islands: faces sharing a vertex at the same UV
        for li in f.loop_indices:
            key = (int(loop_v[li]), round(float(buf[li, 0]), 6), round(float(buf[li, 1]), 6))
            if key in corner:
                r1, r2 = find(corner[key]), find(f.index)
                if r1 != r2:
                    parent[r1] = r2
            else:
                corner[key] = f.index
    up = np.array([0.0, 0.0, 1.0])
    acc = {}
    for f in me.polygons:
        li = list(f.loop_indices)[:3]
        p0, p1, p2 = co[loop_v[li[0]]], co[loop_v[li[1]]], co[loop_v[li[2]]]
        u0, u1, u2 = buf[li[0]], buf[li[1]], buf[li[2]]
        n = np.cross(p1 - p0, p2 - p0)
        area = np.linalg.norm(n) / 2
        if area < 1e-12:
            continue
        n /= 2 * area
        tvec = up - n * (up @ n)                       # the up axis in the face plane
        ab = np.linalg.lstsq(np.stack([p1 - p0, p2 - p0], 1), tvec, rcond=None)[0]
        r = find(f.index)
        acc[r] = acc.get(r, 0) + (ab[0] * (u1 - u0) + ab[1] * (u2 - u0)) * area
    roots = np.array([find(i) for i in range(len(me.polygons))])
    loops_of = {}
    for f in me.polygons:
        loops_of.setdefault(int(roots[f.index]), []).extend(f.loop_indices)
    turned = 0
    for r, lis in loops_of.items():
        v = acc.get(r)
        if v is None or np.linalg.norm(v) < 1e-12:
            continue
        phi = math.pi / 2 - math.atan2(v[1], v[0])
        if abs(phi) < 1e-4:
            continue
        lis = np.array(lis)
        c = buf[lis].mean(0)
        rot = np.array([[math.cos(phi), -math.sin(phi)], [math.sin(phi), math.cos(phi)]])
        buf[lis] = (buf[lis] - c) @ rot.T + c
        turned += 1
    uvd.foreach_set('uv', buf.ravel())
    me.update()
    return turned


XATLAS_PYTHON = ROOT / 'Tools/mesh-venv/Scripts/python.exe'
XATLAS_CHARTS = ROOT / 'Pipeline/uv/uv_xatlas_charts.py'


def xatlas_unwrap(piece, work, resolution, texels_per_unit=0.0, max_cost=4.0, normal_weight=2.0, max_chart_area=0.0):
    """Replace the piece's UVs by xatlas charts (the skill's chain: uv_xatlas_charts.py in Tools/mesh-venv): the piece is
    triangulated, the atlas aspect restored, mirrored charts flipped back, and seams marked at chart borders so later
    unwraps of single faces keep the charts. Returns the chart count."""
    me = piece.data
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3], quad_method='BEAUTY', ngon_method='BEAUTY')
    bm.to_mesh(me); bm.free(); me.update()
    work.mkdir(parents=True, exist_ok=True)
    tris, charts = work / f'{piece.name}.npz', work / f'{piece.name}-xa.npz'
    np.savez(tris, V=np.array([v.co[:] for v in me.vertices], np.float32),
             F=np.array([list(f.vertices) for f in me.polygons], np.uint32))
    cmd = [str(XATLAS_PYTHON), str(XATLAS_CHARTS), '--tris', str(tris), '--out', str(charts),
           '--resolution', str(resolution), '--max-cost', str(max_cost), '--normal-deviation-weight', str(normal_weight)]
    if texels_per_unit > 0:
        cmd += ['--texels-per-unit', str(texels_per_unit), '--padding', '12']  # >= 16 px exact gap (validate_uv_mesh): 10 gave 15.0
    if max_chart_area > 0:
        cmd += ['--max-chart-area', str(max_chart_area)]
    if texels_per_unit > 0:                           # pages: every chart must fit one page (extent <= half its boundary)
        cmd += ['--max-boundary-length', str(round(1.4 * resolution / texels_per_unit, 3))]
    run = subprocess.run(cmd, capture_output=True, text=True)
    if run.returncode != 0:
        raise RuntimeError('xatlas failed: ' + run.stdout[-400:] + run.stderr[-400:])
    data = np.load(charts)
    wh = data['atlas_wh'].astype(np.float64)
    pages = data['page'] if 'page' in data.files else None
    uv = data['uv'].astype(np.float64) * (1.0 if pages is not None else (wh / wh.max()))
    if pages is not None:                             # keep every chart >= 8 px inside its page border (validate_uv_mesh)
        border = 8.5 / resolution
        uv = border + uv * (1 - 2 * border)
    buf = np.zeros((len(me.loops), 2), np.float64)
    for f in me.polygons:
        for k, li in enumerate(f.loop_indices):
            buf[li] = uv[f.index, k]
    parent = list(range(len(me.polygons)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    corner = {}
    for f in me.polygons:                             # charts: faces sharing a vertex at the same UV
        for li in f.loop_indices:
            key = (me.loops[li].vertex_index, round(float(buf[li, 0]), 7), round(float(buf[li, 1]), 7))
            if key in corner:
                r1, r2 = find(corner[key]), find(f.index)
                if r1 != r2:
                    parent[r1] = r2
            else:
                corner[key] = f.index
    roots = np.array([find(i) for i in range(len(me.polygons))])
    tri = buf.reshape(-1, 3, 2)
    area = 0.5 * ((tri[:, 1, 0] - tri[:, 0, 0]) * (tri[:, 2, 1] - tri[:, 0, 1])
                  - (tri[:, 2, 0] - tri[:, 0, 0]) * (tri[:, 1, 1] - tri[:, 0, 1]))
    for r in ([] if pages is not None else np.unique(roots)):    # pages: winding fixed by xatlas, charts final
        fs = np.flatnonzero(roots == r)
        if area[fs].sum() < 0:                        # xatlas mirrors about half of the charts
            lis = np.array([li for f in fs for li in me.polygons[int(f)].loop_indices])
            cx = 0.5 * (buf[lis, 0].min() + buf[lis, 0].max())
            buf[lis, 0] = 2 * cx - buf[lis, 0]
    me.uv_layers.active.data.foreach_set('uv', buf.astype(np.float32).ravel())
    bm = bmesh.new(); bm.from_mesh(me)
    uvl = bm.loops.layers.uv.active
    for e in bm.edges:
        lf = e.link_faces
        if len(lf) != 2:
            e.seam = True
            continue
        uv0 = {l.vert: tuple(np.round(l[uvl].uv, 6)) for l in lf[0].loops}
        uv1 = {l.vert: tuple(np.round(l[uvl].uv, 6)) for l in lf[1].loops}
        e.seam = any(uv0[v] != uv1[v] for v in e.verts)
    bm.to_mesh(me); bm.free(); me.update()
    if pages is not None:
        return int(len(np.unique(roots))), pages
    return int(len(np.unique(roots)))


def pack_all(obj):
    """Pack every island of the object into 0-1 at its own scale, without merging overlaps."""
    activate(obj)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(rotate=False, margin_method='FRACTION', margin=0.002)
    bpy.ops.object.mode_set(mode='OBJECT')


def pack_and_density(obj, resolution, upright=False, margin=0.0021):
    """Pack the object's islands at equal scale into its own 0-1 square; return the density in px/cm. upright: no
    rotation (garment panels keep their grain up) and the concave packer, which fills around irregular panels.
    margin: fraction of the tile around each island (0.0021: about 17 px between islands at 4096; 0.005: about 41 px,
    the toolbox uv.islands --padding 40 gate)."""
    activate(obj)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.average_islands_scale()
    # 0.0021 of the tile around each island: about 17 px between islands and 8.6 px to the border at 4096
    if upright:
        bpy.ops.uv.pack_islands(rotate=False, shape_method='CONCAVE', margin_method='FRACTION', margin=margin)
    else:
        bpy.ops.uv.pack_islands(rotate=True, margin_method='FRACTION', margin=margin)
    bpy.ops.object.mode_set(mode='OBJECT')
    me = obj.data
    uv = me.uv_layers.active.data
    area3, areauv = 0.0, 0.0
    for f in me.polygons:
        area3 += f.area * 1e4
        pts = [uv[i].uv for i in f.loop_indices]
        for j in range(1, len(pts) - 1):
            (x0, y0), (x1, y1), (x2, y2) = pts[0], pts[j], pts[j + 1]
            areauv += abs((x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)) / 2
    return resolution * math.sqrt(areauv / area3) if area3 > 0 else float('inf')


def split_into_sets(piece, base, k):
    """Split one material piece into k texture sets of whole UV islands, balanced by area along its longest axis.
    Returns the k objects (the piece keeps the first set); each carries a new material <base>_<i>."""
    me = piece.data
    nf = len(me.polygons)
    parent = list(range(nf))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    edge_faces = {}
    for f in me.polygons:
        for key in f.edge_keys:
            edge_faces.setdefault(key, []).append(f.index)
    seam = {e.key for e in me.edges if e.use_seam}
    for key, fs in edge_faces.items():
        if key in seam:
            continue
        for g in fs[1:]:
            ra, rb = find(fs[0]), find(g)
            if ra != rb:
                parent[ra] = rb
    roots = np.array([find(i) for i in range(nf)])
    centres = np.array([f.center[:] for f in me.polygons])
    areas = np.array([f.area for f in me.polygons])
    axis = int(np.argmax(centres.max(0) - centres.min(0)))
    islands = {}
    for i, r in enumerate(roots):
        islands.setdefault(r, []).append(i)
    group = np.zeros(nf, np.int64)
    if len(islands) < 50 * k:
        # few large islands (a simple low): largest first into the set with the least area, or one big island sinks
        # a set under the density floor and the material ends in eight sets (robe v19: 183 islands in 7 sets)
        load = np.zeros(k)
        for r in sorted(islands, key=lambda r: -float(areas[islands[r]].sum())):
            g = int(np.argmin(load))
            group[islands[r]] = g
            load[g] += areas[islands[r]].sum()
    else:
        order = sorted(islands, key=lambda r: float(np.average(centres[islands[r], axis], weights=areas[islands[r]] + 1e-12)))
        total = areas.sum()
        acc, g = 0.0, 0
        for r in order:
            if acc >= total * (g + 1) / k and g < k - 1:
                g += 1
            group[islands[r]] = g
            acc += areas[islands[r]].sum()
    template = bpy.data.materials[base]
    slots = []
    for j in range(k):
        mat = template.copy()
        mat.name = f'{base}_{j + 1}'
        me.materials.append(mat)
        slots.append(len(me.materials) - 1)
    me.polygons.foreach_set('material_index', np.array(slots, np.int32)[group])
    me.update()
    before = {o.name for o in bpy.context.scene.objects}
    activate(piece)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.separate(type='MATERIAL')
    bpy.ops.object.mode_set(mode='OBJECT')
    return [piece] + [o for o in bpy.context.scene.objects if o.name not in before and o.type == 'MESH']


def repack_free(obj, groups, work, resolution, tag):
    """Move each group of faces (an island, its UV shape and scale kept) into the free space of the page
    (Pipeline/uv/uv_free_space_pack.py, 18 px gap, 10 px border). Returns the number of faces moved."""
    me = obj.data
    uvd = me.uv_layers.active.data
    moved = [f for g in groups for f in g]
    if not moved:
        return 0
    corners = {f: list(me.polygons[f].loop_indices) for f in range(len(me.polygons))}
    tri = lambda f: [uvd[li].uv[:] for li in corners[f]][:3]
    gone = set(moved)
    keep = [f for f in corners if f not in gone and len(corners[f]) == 3]
    inp, out = work / f'{obj.name}-{tag}.npz', work / f'{obj.name}-{tag}.json'
    work.mkdir(parents=True, exist_ok=True)
    np.savez(inp, old_tris=np.array([tri(f) for f in keep], np.float64),
             new_tris=np.array([tri(f) for f in moved], np.float64),
             new_island=np.array([k for k, g in enumerate(groups) for _ in g]))
    run = subprocess.run(['python', str(ROOT / 'Pipeline/uv/uv_free_space_pack.py'), str(inp), str(out),
                          '--res', str(resolution), '--gap', '18', '--border', '10'], capture_output=True, text=True)
    if run.returncode or not out.is_file():
        print('FREE_SPACE_PACK_FAILED', obj.name, tag, len(moved), run.stdout[-200:])  # validate_uv_mesh reports the rest
        return 0
    placed = json.loads(out.read_text(encoding='utf-8'))
    for k, g in enumerate(groups):
        t = placed[str(k)]
        rad = math.radians(t['deg'])
        c, s_ = math.cos(rad), math.sin(rad)
        for f in g:
            for li in corners[f]:
                u, v = uvd[li].uv
                uvd[li].uv = (u * c - v * s_ - t['lo'][0] + t['offset'][0], u * s_ + v * c - t['lo'][1] + t['offset'][1])
    me.update()
    return len(moved)


def place_overlaps(obj, work, resolution, rounds=2):
    """xatlas pages can leave a few triangles overlapping a neighbour chart: those faces leave their charts and go, as
    their own islands, into the free space of the page. Returns the number of faces moved."""
    moved = 0
    for r in range(rounds):
        faces = sorted(exact_overlapping_faces(obj.data))
        if not faces:
            break
        moved += repack_free(obj, [[f] for f in faces], work, resolution, f'overlaps-{r}')
    return moved


def tight_island_groups(obj, work, resolution, gap=17.0):
    """Islands closer than `gap` px to another (Pipeline/uv/uv_tight_islands.py, the edge-connected islands of
    validate_uv_mesh.py, boundaries sampled every half pixel): the faces of the smaller island of every tight pair."""
    me = obj.data
    uvd = me.uv_layers.active.data
    work.mkdir(parents=True, exist_ok=True)
    inp, out = work / f'{obj.name}-tight.npz', work / f'{obj.name}-tight.json'
    np.savez(inp, tris=np.array([[uvd[li].uv[:] for li in p.loop_indices][:3] for p in me.polygons], np.float64),
             vid=np.array([[me.loops[li].vertex_index for li in p.loop_indices][:3] for p in me.polygons], np.int64))
    run = subprocess.run(['python', str(ROOT / 'Pipeline/uv/uv_tight_islands.py'), str(inp), str(out),
                          '--res', str(resolution), '--gap', str(gap)], capture_output=True, text=True)
    if run.returncode or not out.is_file():
        print('TIGHT_ISLANDS_FAILED', obj.name, run.stdout[-200:], run.stderr[-200:])
        return []
    return json.loads(out.read_text(encoding='utf-8'))['move']


def corner_contact_groups(me):
    """Edge-connected UV islands that touch another only at a UV corner (xatlas charts joined through one vertex):
    validate_uv_mesh.py reads them as a 0 px gap. Returns the faces of the smaller island of every contact."""
    uvd = me.uv_layers.active.data
    parent = list(range(len(me.polygons)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    key = lambda li: (me.loops[li].vertex_index, round(uvd[li].uv[0], 6), round(uvd[li].uv[1], 6))
    edges = {}
    for poly in me.polygons:
        lis = list(poly.loop_indices)
        for k in range(len(lis)):
            e = tuple(sorted((key(lis[k]), key(lis[(k + 1) % len(lis)]))))
            if e in edges:
                a, b = find(edges[e]), find(poly.index)
                if a != b:
                    parent[a] = b
            else:
                edges[e] = poly.index
    island = [find(i) for i in range(len(me.polygons))]
    members = {}
    for f, r in enumerate(island):
        members.setdefault(r, []).append(f)
    corner, small = {}, set()
    for poly in me.polygons:
        for li in poly.loop_indices:
            uv = (round(uvd[li].uv[0], 6), round(uvd[li].uv[1], 6))
            other = corner.setdefault(uv, island[poly.index])
            if other != island[poly.index]:
                a, b = other, island[poly.index]
                small.add(a if len(members[a]) <= len(members[b]) else b)
    return [members[r] for r in sorted(small)]


def assign_pages(piece, base, page_of):
    """One texture set per xatlas page: faces of page p take material <base>_<p+1> and the piece is separated by
    material. Returns the set objects in page order."""
    me = piece.data
    template = bpy.data.materials[base]
    slots = []
    for j in range(int(page_of.max()) + 1):
        mat = template.copy()
        mat.name = f'{base}_{j + 1}'
        me.materials.append(mat)
        slots.append(len(me.materials) - 1)
    me.polygons.foreach_set('material_index', np.array(slots, np.int32)[page_of])
    me.update()
    before = {o.name for o in bpy.context.scene.objects}
    activate(piece)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.separate(type='MATERIAL')
    bpy.ops.object.mode_set(mode='OBJECT')
    subs = [piece] + [o for o in bpy.context.scene.objects if o.name not in before and o.type == 'MESH']
    return sorted(subs, key=lambda s: s.data.materials[s.data.polygons[0].material_index].name)


def face_adjacency(me):
    nf = len(me.polygons)
    loop_edges = np.empty(len(me.loops), np.int64); me.loops.foreach_get('edge_index', loop_edges)
    loop_face = np.repeat(np.arange(nf), [p.loop_total for p in me.polygons])
    order = np.argsort(loop_edges, kind='stable')
    e, f = loop_edges[order], loop_face[order]
    same = e[1:] == e[:-1]
    return f[:-1][same], f[1:][same], e[:-1][same]


def main():
    a = arguments()
    single_set_contract.check_options(a)
    t0 = time.time()
    spec = json.loads(Path(a.spec).read_text(encoding='utf-8'))
    legend = json.loads(repo(spec['legend']).read_text(encoding='utf-8'))
    names = [spec.get('materials', {}).get(l['colour'], l['colour'].title()) for l in legend['layers']]
    rgb = [tuple(c / 255.0 for c in l['rgb']) for l in legend['layers']]
    high_labels = np.load(a.labels).astype(np.int64)
    source_hashes = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in
                     (Path(a.spec).resolve(), Path(a.labels).resolve(), repo(spec['high']).resolve(), repo(spec['legend']).resolve())} if a.single_set else {}
    if a.single_set and (len(set(names)) != len(names) or not len(high_labels) or high_labels.min() < 0 or high_labels.max() >= len(names)):
        raise ValueError('single-set legend names and original face IDs must be unambiguous')
    out = Path(a.out).resolve()
    if a.single_set and any((out / name).exists() for name in ('low.blend', 'low-sets.blend', 'low-report.json', 'id-manifest.json')):
        raise ValueError('single-set outputs already exist; use a fresh attempt directory')
    out.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(repo(spec['high'])), load_ui=False)
    src = bpy.data.objects[spec.get('object', 'Mesh_0')]
    if not src.users_scene:
        # a placed.blend written without a scene reads back with an identity matrix_world until linked
        # (Docs/Lessons/fit-placed-blend-outside-scene-reads-identity.md)
        bpy.context.scene.collection.objects.link(src)
        bpy.context.view_layer.update()
    if len(src.data.polygons) != len(high_labels):
        raise ValueError('labels do not match the high faces')
    part = a.name or Path(spec['high']).stem
    # world-space high copy (metres) for sampling, and the remesh proxy
    high = bpy.data.objects.new('HighWorld', src.data.copy())
    bpy.context.scene.collection.objects.link(high)
    high.data.transform(src.matrix_world)
    high.matrix_world = Matrix.Identity(4)
    hm = high.data
    hm.calc_loop_triangles()
    hco = np.empty(len(hm.vertices) * 3); hm.vertices.foreach_get('co', hco); hco = hco.reshape(-1, 3)
    tri_v = np.empty(len(hm.loop_triangles) * 3, np.int64); hm.loop_triangles.foreach_get('vertices', tri_v)
    tri_f = np.empty(len(hm.loop_triangles), np.int64); hm.loop_triangles.foreach_get('polygon_index', tri_f)
    htree = BVHTree.FromPolygons(hco.tolist(), tri_v.reshape(-1, 3).tolist())
    remesh_mesh = hm
    if a.remesh_from:
        rpath = Path(a.remesh_from).resolve()
        if rpath.suffix.lower() == '.json':
            rpath = repo(json.loads(rpath.read_text(encoding='utf-8'))['high'])
        with bpy.data.libraries.load(str(rpath), link=False) as (rsrc, rdst):
            rdst.objects = [spec.get('object', 'Mesh_0')]
        rob = rdst.objects[0]
        bpy.context.scene.collection.objects.link(rob)
        bpy.context.view_layer.update()
        remesh_mesh = rob.data.copy()
        remesh_mesh.transform(rob.matrix_world)
        bpy.data.objects.remove(rob, do_unlink=True)
    low = bpy.data.objects.new(f'{part}_Low', remesh_mesh.copy())
    bpy.context.scene.collection.objects.link(low)
    activate(low)
    if a.method in ('decimate', 'voxel-decimate'):
        if a.method == 'voxel-decimate':
            mod = low.modifiers.new('voxel', 'REMESH')
            mod.mode = 'VOXEL'; mod.voxel_size = a.voxel; mod.adaptivity = 0.0
            with bpy.context.temp_override(object=low, active_object=low, selected_objects=[low]):
                bpy.ops.object.modifier_apply(modifier=mod.name)
            clean_for_quadriflow(low.data)
        low.data.calc_loop_triangles()
        tri_count = len(low.data.loop_triangles)
        mod = low.modifiers.new('decimate', 'DECIMATE')
        mod.decimate_type = 'COLLAPSE'
        mod.ratio = min(1.0, (a.target_faces * 2) / max(1, tri_count))
        mod.use_collapse_triangulate = True
        with bpy.context.temp_override(object=low, active_object=low, selected_objects=[low]):
            bpy.ops.object.modifier_apply(modifier=mod.name)
    else:
        mod = low.modifiers.new('voxel', 'REMESH')
        mod.mode = 'VOXEL'; mod.voxel_size = a.voxel; mod.adaptivity = 0.0
        with bpy.context.temp_override(object=low, active_object=low, selected_objects=[low]):
            bpy.ops.object.modifier_apply(modifier=mod.name)
        clean_for_quadriflow(low.data)
        with bpy.context.temp_override(object=low, active_object=low, selected_objects=[low], selected_editable_objects=[low]):
            bpy.ops.object.quadriflow_remesh(target_faces=a.target_faces, use_mesh_symmetry=False, use_preserve_sharp=a.preserve_sharp,
                                             use_preserve_boundary=False, smooth_normals=False, mode='FACES', seed=0)
    t1 = time.time()
    lm = low.data
    if a.single_set:
        bm = bmesh.new(); bm.from_mesh(lm)
        bmesh.ops.triangulate(bm, faces=list(bm.faces), quad_method='BEAUTY', ngon_method='BEAUTY')
        bm.to_mesh(lm); bm.free(); lm.update()
    culled = 0
    if a.cull_distance > 0:
        bm = bmesh.new(); bm.from_mesh(lm)
        far = [f for f in bm.faces if (lambda h: h[0] is None or h[3] > a.cull_distance)(htree.find_nearest(f.calc_center_median()))]
        culled = len(far)
        bmesh.ops.delete(bm, geom=far, context='FACES')
        loose = [v for v in bm.verts if not v.link_faces]
        bmesh.ops.delete(bm, geom=loose, context='VERTS')
        bm.to_mesh(lm); bm.free(); lm.update()
    hidden_culled = 0
    if a.cull_hidden:
        # faces that never show: fewer than K of N hemisphere rays from the face leave the low (Fibonacci directions)
        n_rays, keep_min = (int(x) for x in a.cull_hidden.split(':'))
        ltree = BVHTree.FromPolygons([v.co.copy() for v in lm.vertices], [tuple(f.vertices) for f in lm.polygons])
        k_ = np.arange(n_rays) + 0.5
        cz = 1 - k_ / n_rays
        rr = np.sqrt(1 - cz * cz)
        phi = k_ * math.pi * (3 - math.sqrt(5))
        local = np.stack([rr * np.cos(phi), rr * np.sin(phi), cz], 1)
        hidden = []
        for f in lm.polygons:
            n = f.normal
            if n.length < 0.5:
                continue
            tan1 = n.orthogonal().normalized()
            tan2 = n.cross(tan1)
            origin = f.center + n * 0.0005
            escapes = 0
            for lx, ly, lz in local:
                if ltree.ray_cast(origin, tan1 * lx + tan2 * ly + n * lz, 5.0)[0] is None:
                    escapes += 1
                    if escapes >= keep_min:
                        break
            if escapes < keep_min:
                hidden.append(f.index)
        bm = bmesh.new(); bm.from_mesh(lm); bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.faces[i] for i in hidden], context='FACES')
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
        bm.to_mesh(lm); bm.free(); lm.update()
        hidden_culled = len(hidden)
    # project the remeshed vertices back onto the high surface (QuadriFlow smooths them slightly), only onto high
    # geometry that faces the same way: on thin features the nearest point can lie on the opposite side
    lm.update()
    projected = 0
    for v in ([] if a.thin_sheet else lm.vertices):
        hit = htree.find_nearest(v.co)
        if hit[0] is not None and hit[1].dot(v.normal) > 0.3 and (a.project_max <= 0 or hit[3] <= a.project_max):
            v.co = hit[0]
            projected += 1
    lm.update()
    folds_found, crossings_found = [], []
    for _pass in range(0 if a.thin_sheet else 2):   # untangling can fold a face and unfolding can cross two: repeat both
        # unfold: a low face whose normal opposes the high surface under it is a fold of a thin feature; relax its
        # vertices toward their neighbours and project them again, a few rounds
        for _ in range(3):
            bad = [f for f in lm.polygons if (lambda h: h[0] is not None and h[1].dot(f.normal) < -0.25)(htree.find_nearest(f.center))]
            folds_found.append(len(bad))
            if not bad:
                break
            verts = {i for f in bad for i in f.vertices}
            nbrs = {i: set() for i in verts}
            for e in lm.edges:
                a0, b0 = e.vertices
                if a0 in nbrs:
                    nbrs[a0].add(b0)
                if b0 in nbrs:
                    nbrs[b0].add(a0)
            new_co = {i: sum((lm.vertices[j].co for j in nbrs[i]), Vector()) / max(1, len(nbrs[i])) for i in verts}
            for i, c in new_co.items():
                lm.vertices[i].co = c
            lm.update()
            for i in verts:
                v = lm.vertices[i]
                hit = htree.find_nearest(v.co)
                if hit[0] is not None and hit[1].dot(v.normal) > 0.3:
                    v.co = hit[0]
            lm.update()
        # untangle: faces of the low that cross each other without sharing a vertex (tight gaps such as fingers) get their
        # vertices relaxed toward their neighbours and projected again, a few rounds
        for _ in range(4):
            lm.calc_loop_triangles()
            lco = [v.co.copy() for v in lm.vertices]
            ltris = [tuple(tri.vertices) for tri in lm.loop_triangles]
            ltree = BVHTree.FromPolygons(lco, ltris)
            bad = set()
            for i, j in ltree.overlap(ltree):
                if i < j and not set(ltris[i]) & set(ltris[j]):
                    bad.update(ltris[i]); bad.update(ltris[j])
            crossings_found.append(len(bad))
            if not bad:
                break
            nbrs = {i: set() for i in bad}
            for e in lm.edges:
                a0, b0 = e.vertices
                if a0 in nbrs:
                    nbrs[a0].add(b0)
                if b0 in nbrs:
                    nbrs[b0].add(a0)
            for i in bad:
                if nbrs[i]:
                    lm.vertices[i].co = lm.vertices[i].co.lerp(sum((lm.vertices[j].co for j in nbrs[i]), Vector()) / len(nbrs[i]), 0.6)
            lm.update()
            for i in bad:
                v = lm.vertices[i]
                hit = htree.find_nearest(v.co)
                if hit[0] is not None and hit[1].dot(v.normal) > 0.3 and (hit[0] - v.co).length < 0.002:
                    v.co = hit[0]
            lm.update()
    def high_triangle(p, n):
        """The high triangle under p: the nearest one, or on a thin sheet the nearest facing like n within 2 mm."""
        if a.thin_sheet:
            best = None
            for h in htree.find_nearest_range(p, 0.002):
                if h[1].dot(n) > 0.3 and (best is None or h[3] < best[3]):
                    best = h
            if best is not None:
                return best[2]
        hit = htree.find_nearest(p)
        return hit[2] if hit[0] is not None else None

    # labels per low face: majority of the high faces nearest to its centre and corners
    nf = len(lm.polygons)
    k = len(names)
    counts = np.zeros((nf, k), np.int32)
    for f in lm.polygons:
        pts = [f.center] + [lm.vertices[i].co.lerp(f.center, 0.35) for i in f.vertices]
        for p in pts:
            ti = high_triangle(p, f.normal)
            if ti is not None:
                counts[f.index, high_labels[tri_f[ti]]] += 1
    labels = counts.argmax(1)
    fa, fb, fe = face_adjacency(lm)
    for _ in range(2):
        cnt = np.zeros((nf, k), np.int32)
        np.add.at(cnt, (fa, labels[fb]), 1); np.add.at(cnt, (fb, labels[fa]), 1)
        alone = cnt[np.arange(nf), labels] == 0
        labels[alone] = cnt[alone].argmax(1)
    refined = 0
    small = [i for i in range(k) if 0 < (labels == i).sum() < a.refine_small] if a.refine_small else []
    if small:
        for _ in range(2):
            bm = bmesh.new(); bm.from_mesh(lm); bm.faces.ensure_lookup_table()
            region = {f for f in bm.faces if labels[f.index] in small}
            for _ in range(2):
                region |= {g for f in list(region) for v in f.verts for g in v.link_faces}
            edges = list({e for f in region for e in f.edges})
            bmesh.ops.subdivide_edges(bm, edges=edges, cuts=1, use_grid_fill=True)
            bm.to_mesh(lm); bm.free(); lm.update()
            for v in lm.vertices:
                hit = htree.find_nearest(v.co)
                if hit[0] is not None and hit[1].dot(v.normal) > 0.3 and (hit[0] - v.co).length < 0.003:
                    v.co = hit[0]
            lm.update()
            nf = len(lm.polygons)
            counts = np.zeros((nf, k), np.int32)
            for f in lm.polygons:
                for pt in [f.center] + [lm.vertices[i].co.lerp(f.center, 0.35) for i in f.vertices]:
                    hit = htree.find_nearest(pt)
                    if hit[0] is not None:
                        counts[f.index, high_labels[tri_f[hit[2]]]] += 1
            labels = counts.argmax(1)
            refined += 1
        fa, fb, fe = face_adjacency(lm)
        for _ in range(2):
            cnt = np.zeros((nf, k), np.int32)
            np.add.at(cnt, (fa, labels[fb]), 1); np.add.at(cnt, (fb, labels[fa]), 1)
            alone = cnt[np.arange(nf), labels] == 0
            labels[alone] = cnt[alone].argmax(1)
    # material boundaries of the high: edge midpoints between faces of two different labels, per pair
    hf_a, hf_b, hf_e = face_adjacency(hm)
    la, lb = high_labels[hf_a], high_labels[hf_b]
    cut = la != lb
    hedges = np.empty(len(hm.edges) * 2, np.int64); hm.edges.foreach_get('vertices', hedges); hedges = hedges.reshape(-1, 2)
    mids = (hco[hedges[hf_e[cut], 0]] + hco[hedges[hf_e[cut], 1]]) / 2
    pairs = np.sort(np.stack([la[cut], lb[cut]], 1), 1)
    trees = {}
    for pa, pb in {tuple(p) for p in pairs.tolist()}:
        sel = np.flatnonzero((pairs[:, 0] == pa) & (pairs[:, 1] == pb))
        kd = KDTree(len(sel))
        for j, i in enumerate(sel):
            kd.insert(mids[i], j)
        kd.balance()
        trees[(pa, pb)] = (kd, mids[sel])
    # low boundary vertices: the label pair of their faces; slide to the high boundary of the same pair
    vert_labels = [set() for _ in lm.vertices]
    for f in lm.polygons:
        for i in f.vertices:
            vert_labels[i].add(int(labels[f.index]))
    edge_len = np.mean([(lm.vertices[e.vertices[0]].co - lm.vertices[e.vertices[1]].co).length for e in lm.edges])
    moved = 0
    for v in ([] if a.thin_sheet else lm.vertices):
        ls = sorted(vert_labels[v.index])
        if len(ls) != 2 or tuple(ls) not in trees:
            continue
        kd, pts = trees[tuple(ls)]
        co, j, dist = kd.find(v.co)
        if dist <= edge_len:
            hit = htree.find_nearest(Vector(co))
            v.co = hit[0] if hit[0] is not None else Vector(co)
            moved += 1
    lm.update()
    t2 = time.time()
    # the ID layer of every face, kept for the painting masks whatever the material split
    layer_names = list(names)
    if a.single_set:
        for attribute in ('id_layer', 'ID'):
            if attribute in lm.attributes:
                lm.attributes.remove(lm.attributes[attribute])
    lm.attributes.new('id_layer', 'INT', 'FACE').data.foreach_set('value', labels.astype(np.int32))
    id_col = lm.color_attributes.new('ID', 'BYTE_COLOR', 'CORNER')
    corner_rgb = np.array(rgb)[np.repeat(labels, [len(f.vertices) for f in lm.polygons])]
    id_col.data.foreach_set('color', np.concatenate([corner_rgb, np.ones((len(corner_rgb), 1))], 1).ravel())
    before_uv = single_set_contract.signatures(lm, with_uv=False) if a.single_set else None
    material_of = labels
    groups = {}
    if a.single_set:
        a.material_groups = a.single_set + '=' + ','.join(names)
    if a.material_groups:
        for item in a.material_groups.split(';'):
            gname, members = item.split('=')
            groups[gname.strip()] = [m.strip() for m in members.split(',')]
        unknown = [m for ms in groups.values() for m in ms if m not in names]
        missing = [n for n in names if not any(n in ms for ms in groups.values())]
        if unknown or missing:
            raise ValueError(f'material groups: unknown layers {unknown}, layers in no group {missing}')
        group_names = list(groups)
        material_of = np.array([next(i for i, g in enumerate(group_names) if names[l] in groups[g]) for l in labels])
        rgb = [rgb[names.index(groups[g][0])] for g in group_names]
        names = group_names
    # materials, one per set
    lm.materials.clear()
    for n, c in zip(names, rgb):
        mat = bpy.data.materials.new(f'{part}_{n}')
        mat.diffuse_color = (*c, 1.0)
        lm.materials.append(mat)
    lm.polygons.foreach_set('material_index', np.asarray(material_of).astype(np.int32))
    lm.update()
    # UV: each material unwrapped and packed into its own 0-1 square. The low is split by material so every operator
    # acts on one whole object, then joined and welded back (UVs live on the loops, so welding keeps them).
    uv = lm.uv_layers.new(name='UVMap')
    lm.uv_layers.active = uv
    activate(low)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.separate(type='MATERIAL')
    bpy.ops.object.mode_set(mode='OBJECT')
    pieces = [o for o in bpy.context.scene.objects if o.type == 'MESH' and o.name.startswith(low.name)]
    unwrap_method = {}
    split_sets = {}
    capped_sets = []
    final_pieces = []
    panel_cuts = tuple(float(v) for v in a.panel_cuts.split(',')) if a.panel_cuts else ()
    xatlas_materials = {m.strip() for m in a.xatlas_materials.split(',') if m.strip()}
    for piece in pieces:
        piece_material = piece.data.materials[piece.data.polygons[0].material_index].name[len(part) + 1:]
        use_xatlas = a.unwrap in ('xatlas', 'xatlas-pages') or (a.unwrap == 'panels' and piece_material in xatlas_materials)
        paged = a.unwrap == 'xatlas-pages'
        panels = a.unwrap == 'panels' and not use_xatlas
        activate(piece)
        bpy.ops.object.mode_set(mode='EDIT')
        # seams by construction: sharp creases (over 60 degrees) and the open borders the material split left
        bpy.ops.mesh.select_all(action='DESELECT')
        if a.seam_angle < 180:
            bpy.ops.mesh.edges_select_sharp(sharpness=math.radians(a.seam_angle))
            bpy.ops.mesh.mark_seam(clear=False)
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.mesh.region_to_loop()
        bpy.ops.mesh.mark_seam(clear=False)
        bpy.ops.object.mode_set(mode='OBJECT')
        back = 0
        if a.back_seam:
            pm = piece.data
            cx = float(np.mean([v.co.x for v in pm.vertices])); cy = float(np.mean([v.co.y for v in pm.vertices]))
            centres = [f.center for f in pm.polygons]
            edge_faces = {}
            for f in pm.polygons:
                for key in f.edge_keys:
                    edge_faces.setdefault(key, []).append(f.index)
            for e in pm.edges:
                fs = edge_faces.get(e.key, [])
                if len(fs) == 2:
                    c0, c1 = centres[fs[0]], centres[fs[1]]
                    if (c0.x < cx) != (c1.x < cx) and min(c0.y, c1.y) > cy and not e.use_seam:
                        e.use_seam = True
                        back += 1
            pm.update()
        panel_marked = panel_seams(piece, panel_cuts) if panels else 0
        cuts = 0
        if a.max_island_share > 0:
            capacity_m2 = (a.resolution / a.min_density) ** 2 / 1e4 * 0.25
            limit = min(capacity_m2, sum(f.area for f in piece.data.polygons) / a.max_island_share)
            cuts = cut_large_islands(piece, limit)
        tube_cuts = open_tubes(piece) if panels else 0
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        charts = 0
        page_of = None
        if paged:
            bpy.ops.object.mode_set(mode='OBJECT')
            charts, page_of = xatlas_unwrap(piece, out / 'xatlas', a.resolution, a.min_density * 100 * 1.02,
                                            a.xatlas_max_cost, a.xatlas_normal_weight, a.xatlas_max_chart_area)
            bpy.ops.object.mode_set(mode='EDIT')
        elif use_xatlas:
            bpy.ops.object.mode_set(mode='OBJECT')
            charts = xatlas_unwrap(piece, out / 'xatlas', a.resolution, max_chart_area=a.xatlas_max_chart_area)
            bpy.ops.object.mode_set(mode='EDIT')
        elif a.unwrap == 'angle':
            bpy.ops.uv.unwrap(method='ANGLE_BASED', fill_holes=True, correct_aspect=True, margin=0.0)
        else:
            bpy.ops.uv.unwrap(method='MINIMUM_STRETCH', fill_holes=True, correct_aspect=True, margin=0.0,
                              no_flip=True, iterations=100)
        bpy.ops.object.mode_set(mode='OBJECT')
        method = (f'xatlas pages: {charts} charts on {int(page_of.max()) + 1} pages' if paged else
                  f'xatlas {charts} charts' if use_xatlas else
                  f'panels: folds over {a.seam_angle:g} deg, {panel_marked} panel and ID border edges, '
                  f'{tube_cuts} tube-opening edges, slim' if panels else
                  {'slim': 'seams+slim', 'angle': 'seams+angle'}[a.unwrap])
        for retry in range(0 if use_xatlas else 2):
            folded = overlapping_faces(piece.data, res=2048)
            if not folded:
                break
            # isolate the folded faces and their neighbours as their own islands, then unfold again
            bpy.ops.object.mode_set(mode='EDIT')
            bpy.ops.mesh.select_mode(type='FACE')
            bpy.ops.mesh.select_all(action='DESELECT')
            bm = bmesh.from_edit_mesh(piece.data)
            bm.faces.ensure_lookup_table()
            for i in folded:
                bm.faces[i].select_set(True)
            bmesh.update_edit_mesh(piece.data)
            bpy.ops.mesh.select_more()
            bpy.ops.mesh.region_to_loop()
            bpy.ops.mesh.mark_seam(clear=False)
            bpy.ops.mesh.select_all(action='SELECT')
            bpy.ops.uv.unwrap(method='MINIMUM_STRETCH', fill_holes=True, correct_aspect=True, margin=0.0,
                              no_flip=True, iterations=100)
            bpy.ops.object.mode_set(mode='OBJECT')
            method = f'seams+slim, folds isolated x{retry + 1}'
        folded = set() if use_xatlas else overlapping_faces(piece.data, res=2048)
        if folded:
            # last resort for folds the seams could not open: project only those faces and their ring by angle
            bpy.ops.object.mode_set(mode='EDIT')
            bpy.ops.mesh.select_mode(type='FACE')
            bpy.ops.mesh.select_all(action='DESELECT')
            bm = bmesh.from_edit_mesh(piece.data)
            bm.faces.ensure_lookup_table()
            for i in folded:
                bm.faces[i].select_set(True)
            bmesh.update_edit_mesh(piece.data)
            bpy.ops.mesh.select_more()
            bpy.ops.uv.smart_project(angle_limit=math.radians(45), island_margin=0.0, area_weight=0.0,
                                     correct_aspect=True, scale_to_bounds=False)
            bpy.ops.object.mode_set(mode='OBJECT')
            method += f', {len(folded)} folded faces projected by angle'
        flipped_faces = [] if paged else sorted(mirrored_faces(piece.data))
        if flipped_faces:
            # a face still mirrored after the folds were opened becomes its own island, unwrapped without flips
            bpy.ops.object.mode_set(mode='EDIT')
            bpy.ops.mesh.select_mode(type='FACE')
            bpy.ops.mesh.select_all(action='DESELECT')
            bm = bmesh.from_edit_mesh(piece.data)
            bm.faces.ensure_lookup_table()
            for i in flipped_faces:
                bm.faces[i].select_set(True)
            bmesh.update_edit_mesh(piece.data)
            bpy.ops.mesh.region_to_loop()
            bpy.ops.mesh.mark_seam(clear=False)
            bpy.ops.mesh.select_all(action='DESELECT')
            bm = bmesh.from_edit_mesh(piece.data)
            bm.faces.ensure_lookup_table()
            for i in flipped_faces:
                bm.faces[i].select_set(True)
            bmesh.update_edit_mesh(piece.data)
            bpy.ops.uv.unwrap(method='ANGLE_BASED', fill_holes=False, correct_aspect=True, margin=0.0)
            bpy.ops.object.mode_set(mode='OBJECT')
            method += f', {len(flipped_faces)} mirrored faces re-unwrapped alone'
        if panels:
            method += f', {align_grain(piece)} islands turned upright'
        if paged:
            # xatlas packed the pages: assign one texture set per page and keep every chart where it is
            base = piece.data.materials[piece.data.polygons[0].material_index].name
            n_pages = int(page_of.max()) + 1
            unwrap_method[piece.name] = method
            if n_pages == 1:
                final_pieces.append(piece)
                continue
            subs = assign_pages(piece, base, page_of)
            moved = sum(place_overlaps(s, out / 'xatlas', a.resolution) for s in subs)
            split = sum(repack_free(s, corner_contact_groups(s.data), out / 'xatlas', a.resolution, 'contacts') for s in subs)
            split += sum(repack_free(s, tight_island_groups(s, out / 'xatlas', a.resolution), out / 'xatlas', a.resolution, 'tight')
                         for s in subs)
            unwrap_method[piece.name] = method + (f', {moved} overlapping faces moved into free page space, '
                                                  f'{split} faces of corner-touching or tight islands moved apart')
            split_sets[base] = [s.data.materials[s.data.polygons[0].material_index].name for s in subs]
            final_pieces.extend(subs)
            continue
        # the partial unwraps above pack their islands over the others: separate every island first, so only
        # overlaps inside an island (real folds) are left to find
        pack_all(piece)
        stubborn = sorted(mirrored_faces(piece.data) | overlapping_faces(piece.data, res=4096)
                          | exact_overlapping_faces(piece.data))
        if stubborn:
            bpy.ops.object.mode_set(mode='EDIT')
            bpy.ops.mesh.select_mode(type='FACE')
            bpy.ops.mesh.select_all(action='DESELECT')
            bm = bmesh.from_edit_mesh(piece.data)
            bm.faces.ensure_lookup_table()
            # triangles: a twisted quad unwrapped alone can keep one flipped triangle
            tris = bmesh.ops.triangulate(bm, faces=[bm.faces[i] for i in stubborn])['faces']
            for f in tris:
                for e in f.edges:
                    e.seam = True
                f.select_set(True)
            bmesh.update_edit_mesh(piece.data)
            bpy.ops.uv.unwrap(method='ANGLE_BASED', fill_holes=False, correct_aspect=True, margin=0.0)
            bpy.ops.object.mode_set(mode='OBJECT')
            method += f', {len(stubborn)} faces left overlapping or mirrored made single-face islands'
        flipped = len(mirrored_faces(piece.data))
        if flipped:
            method += f', {flipped} faces still mirrored'
        if back:
            method += f', back midline seam of {back} edges'
        if cuts:
            method += f', {cuts} seam edges cutting large islands'
        unwrap_method[piece.name] = method
        base = piece.data.materials[piece.data.polygons[0].material_index].name
        pending, done = [(piece, base, 0)], []
        while pending:
            obj, name, depth = pending.pop(0)
            density = pack_and_density(obj, a.resolution, upright=panels, margin=a.pack_margin)
            if a.single_set or density >= a.min_density or depth >= 2 or len(obj.data.polygons) < 2:
                done.append(obj)
                continue
            if depth == 0:
                # sets by surface: one tile holds resolution^2 * occupancy / floor^2 cm2; the single-set pack of
                # thousands of charts loses most of the tile to margins and overstated the need (robe v4: Outer in 7
                # sets at 33 to 46 px/cm). Then the fewest sets that all reach the floor: when one falls short the
                # material is split again with one set more (robe v5: halving the short sets gave 7 sets again).
                area_cm2 = sum(f.area for f in obj.data.polygons) * 1e4
                k = max(2, math.ceil(area_cm2 * a.min_density ** 2 / (a.resolution ** 2 * a.set_occupancy)))
                while True:
                    keep = obj.copy()
                    keep.data = obj.data.copy()
                    subs = split_into_sets(obj, name, min(k, 8))
                    short = [s for s in subs if pack_and_density(s, a.resolution, upright=panels, margin=a.pack_margin) < a.min_density]
                    if not short or k >= 8:
                        break
                    for s in subs:
                        mesh_ = s.data
                        bpy.data.objects.remove(s, do_unlink=True)
                        bpy.data.meshes.remove(mesh_)
                    for j in range(k):
                        mat_ = bpy.data.materials.get(f'{name}_{j + 1}')
                        if mat_ is not None:
                            bpy.data.materials.remove(mat_)
                    bpy.context.scene.collection.objects.link(keep)
                    obj = keep
                    k += 1
                if k >= 8 and short:
                    capped_sets.append({'material': name, 'requested_sets': k + 1})
                keep_mesh = keep.data                  # the unused backup of the last split
                bpy.data.objects.remove(keep, do_unlink=True)
                bpy.data.meshes.remove(keep_mesh)
            else:
                k = 2
                subs = split_into_sets(obj, name, k)
            names_now = [s.data.materials[s.data.polygons[0].material_index].name for s in subs]
            split_sets.setdefault(base, [])
            if name in split_sets[base]:
                split_sets[base].remove(name)
            split_sets[base].extend(names_now)
            pending.extend((s, nm, depth + 1) for s, nm in zip(subs, names_now))
        if split_sets.get(base):
            split_sets[base] = sorted(set(split_sets[base]), key=lambda s: [int(x) if x.isdigit() else x for x in s.replace('_', ' ').split()])
        final_pieces.extend(done)
    # the separate sets, for the per-set UV audit (validate_uv_mesh.py audits one object at a time)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    bpy.ops.wm.save_as_mainfile(filepath=str(out / 'low-sets.blend'), compress=True, copy=True)
    pieces = final_pieces
    for o in bpy.context.view_layer.objects:
        o.select_set(o in pieces)
    bpy.context.view_layer.objects.active = pieces[0]
    bpy.ops.object.join()
    low = bpy.context.view_layer.objects.active
    low.name = f'{part}_Low'
    lm = low.data
    activate(low)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    if not a.single_set:
        bpy.ops.mesh.remove_doubles(threshold=1e-6)
    bpy.ops.object.mode_set(mode='OBJECT')
    # the join may reorder or drop slots: restore the legend order by material identity
    current = [m.name if m else None for m in lm.materials]
    want = []
    for n in names:
        want.extend(split_sets.get(f'{part}_{n}', [f'{part}_{n}']))
    names = [w[len(part) + 1:] for w in want]
    remap = np.array([want.index(c) if c in want else 0 for c in current] or [0])
    idx = remap[np.array([f.material_index for f in lm.polygons])]
    lm.materials.clear()
    for n in want:
        lm.materials.append(bpy.data.materials[n])
    lm.polygons.foreach_set('material_index', idx.astype(np.int32))
    lm.update()
    # game lows are triangles: triangulate before the bake, so the bake, the FBX tangents and UzPainter use the same
    # triangles (head v6: 134 n-gons left the FBX without tangents and UzPainter's own split smeared the normal map)
    bm = bmesh.new(); bm.from_mesh(lm)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3], quad_method='BEAUTY', ngon_method='BEAUTY')
    bm.to_mesh(lm); bm.free(); lm.update()
    labels = np.array([f.material_index for f in lm.polygons])
    nf = len(lm.polygons)
    t3 = time.time()
    # density per set: px/cm at the resolution = R * sqrt(uv area / 3D area in cm^2)
    density = {}
    uvd = lm.uv_layers.active.data
    for i, n in enumerate(names):
        area3, areauv = 0.0, 0.0
        for f in lm.polygons:
            if f.material_index != i:
                continue
            area3 += f.area * 1e4
            pts = [uvd[li].uv for li in f.loop_indices]
            s = 0.0
            for j in range(1, len(pts) - 1):
                (x0, y0), (x1, y1), (x2, y2) = pts[0], pts[j], pts[j + 1]
                s += abs((x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)) / 2
            areauv += s
        if area3 > 0:
            density[n] = {'surface_cm2': round(area3, 1), 'uv_occupancy': round(areauv, 4),
                          'px_per_cm': round(a.resolution * math.sqrt(areauv / area3), 1),
                          'floor_met': None if a.single_set else a.resolution * math.sqrt(areauv / area3) >= a.min_density}
    bpy.data.objects.remove(high, do_unlink=True)
    for o in list(bpy.data.objects):
        if o is not low and o.type == 'MESH':
            o.hide_render = True
    report = {'schema': 'part-low-uv-v1', 'part': part, 'spec': str(Path(a.spec).resolve()),
              'method': a.method, 'thin_sheet': a.thin_sheet, 'cull_hidden': a.cull_hidden, 'hidden_culled_faces': hidden_culled, 'project_max_m': a.project_max, 'target_faces': a.target_faces, 'voxel_m': a.voxel, 'faces': nf, 'vertices': len(lm.vertices),
              'tris': sum(len(p.vertices) - 2 for p in lm.polygons),
              'materials': {n: int((labels == i).sum()) for i, n in enumerate(names)},
              'material_groups': groups, 'id_layers': layer_names, 'panel_cuts': list(panel_cuts),
              'boundary_vertices_snapped': moved, 'mean_edge_m': round(float(edge_len), 5),
              'vertices_projected_to_high': projected, 'preserve_sharp': a.preserve_sharp,
              'folded_faces_per_round': folds_found, 'crossing_vertices_per_round': crossings_found, 'remesh_from': a.remesh_from, 'culled_faces': culled,
              'unwrap': unwrap_method, 'split_sets': split_sets, 'seam_angle_deg': a.seam_angle,
              'small_material_refinements': refined, 'capped_sets': capped_sets,
              'texture_sets': density, 'resolution': a.resolution, 'min_density_px_per_cm': None if a.single_set else a.min_density,
              'seconds': {'remesh': round(t1 - t0, 1), 'labels': round(t2 - t1, 1), 'uv': round(t3 - t2, 1)}}
    if a.single_set:
        after_uv = single_set_contract.signatures(lm)
        if after_uv['geometry_id_sha256'] != before_uv['geometry_id_sha256']:
            raise RuntimeError('single-set UV changed low geometry or original face IDs')
        if len(lm.materials) != 1 or any(f.material_index != 0 for f in lm.polygons):
            raise RuntimeError('single-set material consolidation failed')
        manifest = {'schema': 'piece-id-manifest-v1', 'object': low.name, 'material': lm.materials[0].name,
                    'face_attribute': 'id_layer', 'corner_colour_attribute': 'ID', 'uv_map': lm.uv_layers.active.name,
                    'source_sha256': source_hashes,
                    'layers': [dict(id=i, name=n, colour=legend['layers'][i]['colour'], rgb=legend['layers'][i]['rgb'])
                               for i, n in enumerate(layer_names)],
                    'before_uv': before_uv, 'saved_mesh': after_uv,
                    'geometry_and_ids_preserved_during_uv': True}
        report.update(single_set=True, material_count=1, uv_tiles_count=1,
                      id_manifest='id-manifest.json', geometry_and_ids_preserved_during_uv=True,
                      artistic_status='pending', density_occupancy_chart_count='diagnostic_only')
    # checker material per set for review renders (a copy of the file only)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    bpy.ops.wm.save_as_mainfile(filepath=str(out / 'low.blend'), compress=True)
    checker = bpy.data.images.new('Checker', 1024, 1024)
    checker.generated_type = 'COLOR_GRID'
    for mat in lm.materials:
        mat.use_nodes = True
        nt = mat.node_tree
        tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = checker
        bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
        nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.light = 'STUDIO'
    scene.display.shading.color_type = 'TEXTURE'
    scene.render.resolution_x = scene.render.resolution_y = 900
    cam = bpy.data.objects.new('ChkCam', bpy.data.cameras.new('ChkCam'))
    scene.collection.objects.link(cam); scene.camera = cam
    cam.data.type = 'ORTHO'
    co = np.array([v.co[:] for v in lm.vertices])
    centre = Vector(((co.min(0) + co.max(0)) / 2).tolist())
    cam.data.ortho_scale = float((co.max(0) - co.min(0)).max()) * 1.15
    for vname, d in (('front', (0, -1, 0)), ('back', (0, 1, 0)), ('left', (1, 0, 0)), ('right', (-1, 0, 0)),
                     ('top', (0, 0, 1)), ('bottom', (0, 0, -1))):
        dv = Vector(d); f = -dv
        upw = Vector((0, 1, 0)) if abs(d[2]) > 0.9 else Vector((0, 0, 1))
        right = f.cross(upw).normalized(); up = right.cross(f).normalized()
        cam.matrix_world = Matrix.Translation(centre + dv * 2) @ Matrix((right, up, -f)).transposed().to_4x4()
        scene.render.filepath = str(out / f'checker-{vname}.png')
        bpy.ops.render.render(write_still=True)
    if a.single_set:
        old_argv = sys.argv
        try:
            sys.argv = [str(ROOT / 'Pipeline/uv/validate_uv_mesh.py'), '--', low.name, '4096']
            runpy.run_path(sys.argv[0], run_name='__main__')
        finally:
            sys.argv = old_argv
        report['uv_validation'] = json.loads((out / 'report.json').read_text(encoding='utf8'))['uv_validation']
        report['status'] = 'pass' if report['uv_validation']['numerical_gate_pass'] else 'fail'
        manifest['low_blend_sha256'] = hashlib.sha256((out / 'low.blend').read_bytes()).hexdigest()
        (out / 'id-manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf8')
        if any(hashlib.sha256(Path(path).read_bytes()).hexdigest() != value for path, value in source_hashes.items()):
            raise RuntimeError('single-set source files changed during execution')
    (out / 'low-report.json').write_text(json.dumps(report, indent=1), encoding='utf-8')
    if a.single_set and report['status'] != 'pass':
        raise RuntimeError('single-set numerical UV gate failed; see low-report.json')
    print('LOW_UV', json.dumps({kk: report[kk] for kk in ('faces', 'tris', 'materials', 'boundary_vertices_snapped',
                                                           'texture_sets')}), flush=True)


main()
