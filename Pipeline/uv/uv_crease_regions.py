"""Construction regions of a fused organic low from its creases (stylized heads: face, ears, neck, one region per
sculpted hair lock). Blender background.

  blender -b LOW.blend --python uv_crease_regions.py -- --object LOW --output OUT.blend
      [--seed NAME:SKIN|HAIR:x,y,z ...] [--groove 120] [--merge-barrier 60] [--min-region-cm2 1.5]
      [--report regions.json] [--preview-dir DIR]

No automatic chart soup (AGENTS.override.md section 3): islands are the construction regions,
cut on the ID boundaries and the real creases; the ID comes from the geometry, never from projected reference colours.

1. Concavity per vertex: the mean of n . (p_u - p_v) / |p_u - p_v|^2 over the one-ring (about the mean curvature,
   positive in a groove), on normals and values smoothed over the mesh so decimation noise does not cut.
2. Watershed: faces under --groove (1/m) form the basins; connected basins become regions, which then flood the
   groove faces in order of rising concavity. Two regions merge when the median concavity along their shared border
   is under --merge-barrier (no real crease between them); regions under --min-region-cm2 join the neighbour across
   their lowest border.
3. Seeds name regions: the region nearest to each seed point takes its name and material (SKIN, HAIR or LASH); every other
   region is HAIR, named Lock_NN from top to bottom. Face attributes: UV_region (region id) and Material_ID
   (the index in MATERIALS: 0 skin, 1 hair, 2 lash). Names and materials go to the report, in region id order.
Geometry and UVs are not changed; uv_region_unwrap.py cuts and unwraps the regions.
"""
import argparse
import heapq
import json
import sys
from collections import defaultdict
from pathlib import Path

import bmesh
import bpy
import numpy as np

MATERIALS = ("SKIN", "HAIR", "LASH", "BROW")


def arguments(argv):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--object", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--seed", action="append", default=[], help="NAME:SKIN|HAIR:x,y,z in world metres")
    p.add_argument("--groove", type=float, default=120.0, help="concavity (1/m) above which a face is a groove")
    p.add_argument("--merge-barrier", type=float, default=60.0)
    p.add_argument("--min-region-cm2", type=float, default=1.5)
    p.add_argument("--erode", type=int, default=0, help="face rings eroded from the basins before they are counted")
    p.add_argument("--keep-whole", default="Face,Neck",
                   help="region names the unwrap never splits (face attribute UV_whole = 1)")
    p.add_argument("--carve", action="append", default=[],
                   help="NAME:MATERIAL:FROM:sphere:x,y,z,r or NAME:MATERIAL:FROM:down:nz (see carve())")
    p.add_argument("--smooth-borders", type=int, default=3,
                   help="passes in which a face whose neighbours mostly share another region joins it (no spikes)")
    p.add_argument("--smooth", type=int, default=3, help="smoothing passes of normals and concavity")
    p.add_argument("--high", help="BLEND:OBJECT of the high: concavity is measured on it (its fine steps and grooves "
                                  "survive) and each low face takes the --high-percentile of the high vertices nearest it")
    p.add_argument("--high-percentile", type=float, default=90.0)
    p.add_argument("--report")
    p.add_argument("--preview-dir")
    return p.parse_args(argv)


def parse_seed(text):
    """NAME:SKIN|HAIR:x,y,z[:dx,dy,dz[:radius]]; with a direction the seed is the first face a ray from the point
    hits; the radius (metres) widens its marker for the split of a shared region."""
    name, material, xyz, *ray = text.split(":")
    radius = float(ray[1]) if len(ray) > 1 else 0.0
    if material not in MATERIALS:
        raise SystemExit(f"seed material must be one of {MATERIALS}: {text}")
    return name, material, np.array([float(c) for c in xyz.split(",")]), \
        (np.array([float(c) for c in ray[0].split(",")]) if ray else None), radius


def seed_faces(seeds, obj, centre):
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    M = obj.matrix_world
    tree = BVHTree.FromPolygons([M @ v.co for v in obj.data.vertices], [tuple(p.vertices) for p in obj.data.polygons])
    out = []
    for name, _, point, ray, _ in seeds:
        if ray is None:
            out.append(int(np.argmin(((centre - point) ** 2).sum(1))))
            continue
        hit = tree.ray_cast(Vector(point.tolist()), Vector(ray.tolist()).normalized(), 10.0)
        if hit[2] is None:
            raise SystemExit(f"seed {name}: the ray hits nothing")
        out.append(int(hit[2]))
    return out


def concavity(co, edges, normals, passes):
    """Per-vertex concavity (1/m) on Laplacian-smoothed normals, smoothed again over the one-ring."""
    n = len(co)
    a, b = edges[:, 0], edges[:, 1]
    deg = np.bincount(a, minlength=n) + np.bincount(b, minlength=n)
    nrm = normals.copy()
    for _ in range(passes):
        acc = nrm.copy()
        np.add.at(acc, a, nrm[b])
        np.add.at(acc, b, nrm[a])
        nrm = acc / (np.linalg.norm(acc, axis=1, keepdims=True) + 1e-12)
    d = co[b] - co[a]
    inv = 1.0 / np.maximum((d * d).sum(1), 1e-14)
    c = np.zeros(n)
    np.add.at(c, a, (nrm[a] * d).sum(1) * inv)
    np.add.at(c, b, -(nrm[b] * d).sum(1) * inv)
    c /= np.maximum(deg, 1)
    for _ in range(passes):
        acc = c.copy()
        np.add.at(acc, a, c[b])
        np.add.at(acc, b, c[a])
        c = acc / (deg + 1)
    return c


def high_concavity(spec, low, passes, percentile):
    """Concavity measured on the high, per low face: the percentile of the high vertices whose nearest low face it is."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    path, name = spec.rsplit(":", 1)
    with bpy.data.libraries.load(path) as (src, dst):
        dst.objects = [name]
    high = dst.objects[0]
    bpy.context.scene.collection.objects.link(high)
    bpy.context.view_layer.update()
    hm, H = high.data, high.matrix_world
    n = len(hm.vertices)
    co = np.empty(n * 3)
    hm.vertices.foreach_get("co", co)
    co = co.reshape(n, 3) @ np.array(H.to_3x3()).T + np.array(H.translation)
    nrm = np.empty(n * 3)
    hm.vertices.foreach_get("normal", nrm)
    nrm = nrm.reshape(n, 3) @ np.array(H.to_3x3().inverted().transposed()).T
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-12
    edges = np.empty(len(hm.edges) * 2, np.int64)
    hm.edges.foreach_get("vertices", edges)
    vc = concavity(co, edges.reshape(-1, 2), nrm, passes)
    lm, L = low.data, low.matrix_world
    tree = BVHTree.FromPolygons([L @ v.co for v in lm.vertices], [tuple(p.vertices) for p in lm.polygons])
    owner = np.array([tree.find_nearest(Vector(p))[2] for p in co])
    face_c = np.zeros(len(lm.polygons))
    order = np.argsort(owner, kind="stable")
    bounds = np.searchsorted(owner[order], np.arange(len(lm.polygons) + 1))
    for f in range(len(lm.polygons)):
        vals = vc[order[bounds[f]:bounds[f + 1]]]
        face_c[f] = np.percentile(vals, percentile) if len(vals) else np.nan
    missing = np.isnan(face_c)
    face_c[missing] = np.nanmedian(face_c)
    bpy.data.objects.remove(high, do_unlink=True)
    return face_c


def watershed(face_c, adjacency, area, groove, merge_barrier, min_area, erode=0):
    """Region per face: basins under the groove level (eroded by `erode` face rings so a thin bridge where a lock tip
    blends into the surface below does not join them), priority flood, then merges by border concavity and size."""
    F = len(face_c)
    basin = face_c < groove
    for _ in range(erode):
        basin = basin & np.array([all(basin[g] for g in adjacency[i]) for i in range(F)])
    region = np.full(F, -1, np.int64)
    rid = 0
    for start in np.argsort(face_c):
        if region[start] >= 0 or not basin[start]:
            continue
        region[start] = rid
        stack = [start]
        while stack:
            i = stack.pop()
            for g in adjacency[i]:
                if region[g] < 0 and basin[g]:
                    region[g] = rid
                    stack.append(g)
        rid += 1
    heap = [(face_c[g], g, region[i]) for i in np.flatnonzero(region >= 0) for g in adjacency[i] if region[g] < 0]
    heapq.heapify(heap)
    while heap:
        _, g, r = heapq.heappop(heap)
        if region[g] >= 0:
            continue
        region[g] = r
        for h in adjacency[g]:
            if region[h] < 0:
                heapq.heappush(heap, (face_c[h], h, r))
    if (region < 0).any():                       # a mesh island that is all groove becomes one region
        for start in np.flatnonzero(region < 0):
            if region[start] >= 0:
                continue
            region[start] = rid
            stack = [start]
            while stack:
                i = stack.pop()
                for g in adjacency[i]:
                    if region[g] < 0:
                        region[g] = rid
                        stack.append(g)
            rid += 1

    def borders():
        out = defaultdict(list)
        for i in range(F):
            for g in adjacency[i]:
                if g > i and region[g] != region[i]:
                    key = (min(region[i], region[g]), max(region[i], region[g]))
                    out[key].append(max(face_c[i], face_c[g]))
        return {k: float(np.median(v)) for k, v in out.items()}

    def relabel(mapping):
        for k in list(mapping):
            r = mapping[k]
            while mapping.get(r, r) != r:
                r = mapping[r]
            mapping[k] = r
        return np.array([mapping.get(r, r) for r in region])

    while True:                                  # no real crease between two regions: one region
        weak = sorted((v, k) for k, v in borders().items() if v < merge_barrier)
        if not weak:
            break
        mapping, used = {}, set()
        for _, (r1, r2) in weak:
            if r1 in used or r2 in used:
                continue
            mapping[r2] = r1
            used.update((r1, r2))
        region = relabel(mapping)
    while True:                                  # too small to be a construction region: joins its lowest border
        sizes = np.bincount(region, weights=area)
        small = [r for r in np.unique(region) if sizes[r] < min_area]
        if not small:
            break
        b = borders()
        mapping = {}
        for r in sorted(small, key=lambda r: sizes[r]):
            nb = [(v, k[0] if k[1] == r else k[1]) for k, v in b.items() if r in k and (k[0] if k[1] == r else k[1]) not in mapping]
            if nb:
                mapping[r] = min(nb)[1]
        if not mapping:
            break
        region = relabel(mapping)
    return np.unique(region, return_inverse=True)[1]


def split_by_seeds(region, markers, face_c, adjacency):
    """A region holding several seed markers (a lock lying flush on the face, an ear blending into the cheek) is split
    between them by a marker flood in rising concavity, so the border settles on the crease between the surfaces.
    A marker is the seed's faces: those within its radius, connected to it inside the region."""
    region = region.copy()
    by_region = defaultdict(list)
    for faces in markers:
        by_region[int(region[faces[0]])].append(faces)
    nxt = int(region.max()) + 1
    for r, group in by_region.items():
        if len(group) < 2:
            continue
        members = region == r
        label = np.full(len(region), -1, np.int64)
        heap = []
        for k, faces in enumerate(group):
            lab = r if k == 0 else nxt + k - 1
            for f in faces:
                if members[f] and label[f] < 0:
                    label[f] = lab
            heap.extend((face_c[g], g, lab) for f in faces for g in adjacency[f] if members[g] and label[g] < 0)
        heapq.heapify(heap)
        while heap:
            _, g, lab = heapq.heappop(heap)
            if label[g] >= 0:
                continue
            label[g] = lab
            for h in adjacency[g]:
                if members[h] and label[h] < 0:
                    heapq.heappush(heap, (face_c[h], h, lab))
        label[members & (label < 0)] = r
        region[members] = label[members]
        nxt += len(group) - 1
    return np.unique(region, return_inverse=True)[1]


def smooth_borders(region, adjacency, passes):
    """A face with at least two edge neighbours in one other region joins it: the border loses its one-triangle
    spikes and notches. Regions keep their identity; a region is never emptied."""
    region = region.copy()
    for _ in range(passes):
        new = region.copy()
        sizes = np.bincount(region)
        for i, nb in enumerate(adjacency):
            others = [region[g] for g in nb if region[g] != region[i]]
            if len(others) >= 2:
                vals, counts = np.unique(others, return_counts=True)
                if counts.max() >= 2 and sizes[region[i]] > 1:
                    new[i] = vals[counts.argmax()]
        if (new == region).all():
            break
        region = new
    # a region the smoothing cut in pieces keeps its largest piece; the others join the region around them
    for r in np.unique(region):
        faces = np.flatnonzero(region == r)
        seen, comps = set(), []
        for f in faces:
            if f in seen:
                continue
            comp, stack = [f], [f]
            seen.add(f)
            while stack:
                i = stack.pop()
                for g in adjacency[i]:
                    if g not in seen and region[g] == r:
                        seen.add(g)
                        comp.append(g)
                        stack.append(g)
            comps.append(comp)
        for comp in sorted(comps, key=len)[:-1]:
            around = [region[g] for i in comp for g in adjacency[i] if region[g] != r]
            if around:
                region[comp] = np.bincount(around).argmax()
    return np.unique(region, return_inverse=True)[1]


def carve(text, region, names, centre, normals, adjacency):
    """NAME:MATERIAL:FROM:sphere:x,y,z,r  or  NAME:MATERIAL:FROM:down:nz -- the faces of region FROM inside the
    sphere (an eye socket behind its rim) or facing down past nz (the neck's cut cap) become region NAME; the part
    connected to the largest carved piece is kept, so FROM stays one connected surface around it."""
    name, material, source, kind, value = text.split(":")
    if material not in MATERIALS:
        raise SystemExit(f"carve material must be one of {MATERIALS}: {text}")
    src = [r for r, n in enumerate(names) if n[0] == source]
    if not src:
        raise SystemExit(f"carve {name}: no region named {source}")
    member = region == src[0]
    if kind == "sphere":
        x, y, z, r = (float(c) for c in value.split(","))
        pick = member & (np.linalg.norm(centre - np.array([x, y, z]), axis=1) < r)
    elif kind == "down":
        pick = member & (normals[:, 2] < float(value))
    else:
        raise SystemExit(f"carve kind must be sphere or down: {text}")
    seen, best = set(), []
    for f in np.flatnonzero(pick):
        if f in seen:
            continue
        comp, stack = [f], [f]
        seen.add(f)
        while stack:
            i = stack.pop()
            for g in adjacency[i]:
                if g not in seen and pick[g]:
                    seen.add(g)
                    comp.append(g)
                    stack.append(g)
        if len(comp) > len(best):
            best = comp
    if not best:
        print(f"CARVE {name}: no face of {source} selected; nothing carved")
        return region, names
    region = region.copy()
    region[best] = len(names)
    return region, names + [(name, material)]


def marker(seed, radius, region, centre, adjacency):
    """Faces of the seed's region within `radius` metres of it, connected to it."""
    out, stack = {seed}, [seed]
    while stack:
        i = stack.pop()
        for g in adjacency[i]:
            if g not in out and region[g] == region[seed] and np.linalg.norm(centre[g] - centre[seed]) < radius:
                out.add(g)
                stack.append(g)
    return sorted(out)


def preview(obj, region, names, out_dir):
    """Flat colour per region, six orthographic views (front, back, left, right, top, front three-quarter)."""
    from mathutils import Matrix, Vector
    out_dir.mkdir(parents=True, exist_ok=True)
    mesh = obj.data
    rng = np.random.default_rng(7)
    mesh.materials.clear()
    import colorsys
    skin_tones = iter([(1.0, 0.85, 0.7), (0.3, 0.9, 0.3), (0.3, 0.6, 1.0), (1.0, 1.0, 0.2), (1.0, 1.0, 1.0)] * 9)
    for r in range(region.max() + 1):
        m = bpy.data.materials.new(f"R{r}")
        skin = names[r][1] == "SKIN"
        col = next(skin_tones) if skin else colorsys.hsv_to_rgb(rng.uniform(0.7, 1.1) % 1, rng.uniform(0.5, 0.9),
                                                                 rng.uniform(0.4, 0.9))
        m.diffuse_color = (*col, 1)
        mesh.materials.append(m)
    for p in mesh.polygons:
        p.material_index = int(region[p.index])
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.view_settings.view_transform = "Standard"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    scene.render.resolution_x = scene.render.resolution_y = 900
    co = np.array([obj.matrix_world @ v.co for v in mesh.vertices])
    lo, hi = co.min(0), co.max(0)
    centre = Vector(((lo + hi) / 2).tolist())
    cam = bpy.data.objects.new("RegionCam", bpy.data.cameras.new("RegionCam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = float((hi - lo).max()) * 1.15
    scene.collection.objects.link(cam)
    scene.camera = cam
    views = {"front": (0, -1, 0), "back": (0, 1, 0), "left": (1, 0, 0), "right": (-1, 0, 0), "top": (0, -0.02, 1),
             "threequarter": (0.7071, -0.7071, 0)}
    for view, d in views.items():
        dv = Vector(d).normalized()
        f = -dv
        right = f.cross(Vector((0, 0, 1))).normalized()
        up = right.cross(f).normalized()
        cam.matrix_world = Matrix.Translation(centre + dv * 2) @ Matrix((right, up, -f)).transposed().to_4x4()
        scene.render.filepath = str(out_dir / f"regions-{view}.png")
        bpy.ops.render.render(write_still=True)


def main():
    args = arguments(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    obj = bpy.data.objects[args.object]
    if not obj.users_scene:
        bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.update()
    mesh = obj.data
    M = obj.matrix_world
    co = np.array([M @ v.co for v in mesh.vertices])
    normals = np.array([(M.to_3x3() @ v.normal).normalized() for v in mesh.vertices])
    edges = np.array([e.vertices[:] for e in mesh.edges])
    vc = concavity(co, edges, normals, args.smooth)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.faces.ensure_lookup_table()
    adjacency = [[g.index for e in f.edges for g in e.link_faces if g is not f] for f in bm.faces]
    face_verts = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    face_c = np.array([vc[fv].mean() for fv in face_verts])
    if args.high:
        face_c = high_concavity(args.high, obj, args.smooth, args.high_percentile)
    area =np.array([p.area for p in mesh.polygons]) * abs(M.determinant()) ** (2 / 3)
    region = watershed(face_c, adjacency, area, args.groove, args.merge_barrier, args.min_region_cm2 * 1e-4,
                       args.erode)
    R = int(region.max()) + 1
    centre = np.array([co[fv].mean(0) for fv in face_verts])
    seeds = [parse_seed(text) for text in args.seed]
    seed_face = seed_faces(seeds, obj, centre)
    markers = [marker(f, seed[4], region, centre, adjacency) for seed, f in zip(seeds, seed_face)]
    region = split_by_seeds(region, markers, face_c, adjacency)
    region = smooth_borders(region, adjacency, args.smooth_borders)
    R = int(region.max()) + 1
    names = [None] * R
    for (name, material, *_), f in zip(seeds, seed_face):
        names[int(region[f])] = (name, material)
    rest = [r for r in range(R) if names[r] is None]
    top = {r: centre[region == r][:, 2].mean() for r in rest}
    for k, r in enumerate(sorted(rest, key=lambda r: -top[r])):
        names[r] = (f"Lock_{k + 1:02d}", "HAIR")
    normals = np.array([(M.to_3x3() @ p.normal).normalized()[:] for p in mesh.polygons])
    for text in args.carve:
        region, names = carve(text, region, names, centre, normals, adjacency)
    R = len(names)
    material =np.array([MATERIALS.index(names[r][1]) for r in region], np.int32)
    keep = set(filter(None, args.keep_whole.split(",")))
    whole = np.array([1 if names[r][0] in keep else 0 for r in region], np.int32)
    for attr, values in (("UV_region", region.astype(np.int32)), ("Material_ID", material), ("UV_whole", whole)):
        if attr in mesh.attributes:
            mesh.attributes.remove(mesh.attributes[attr])
        mesh.attributes.new(attr, "INT", "FACE").data.foreach_set("value", values)
    sizes = np.bincount(region, weights=area, minlength=R)
    report = {"object": args.object, "faces": len(region), "regions": R,
              "params": {"groove": args.groove, "merge_barrier": args.merge_barrier,
                         "min_region_cm2": args.min_region_cm2, "smooth": args.smooth},
              "concavity_p50_p90_p99": [round(float(np.percentile(face_c, q)), 1) for q in (50, 90, 99)],
              "region_list": [{"id": r, "name": names[r][0], "material": names[r][1],
                               "faces": int((region == r).sum()), "area_cm2": round(float(sizes[r] * 1e4), 2)}
                              for r in range(R)]}
    bpy.ops.wm.save_as_mainfile(filepath=args.output, copy=True)
    if args.preview_dir:
        preview(obj, region, names, Path(args.preview_dir))
    if args.report:
        Path(args.report).write_text(json.dumps(report, indent=1), encoding="utf-8")
    print("REGIONS", json.dumps({k: report[k] for k in ("faces", "regions", "concavity_p50_p90_p99")}))


if __name__ == "__main__":
    main()
