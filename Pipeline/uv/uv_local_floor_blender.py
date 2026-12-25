"""Inside Blender (headless): local texel-density floor of a UDIM low, geometry untouched.

  blender -b --factory-startup LOW.blend --python Pipeline/uv/uv_local_floor_blender.py -- --material Bone
          --floor 30 --resolution 4096 --out OUT.blend --sets-out SETS.blend --work DIR [--max-scale 1.3]

The UV islands of the material (edge-connected: both corners of a shared edge carry the same UV) are measured per
triangle (texel density = sqrt(texel area / surface area), px/cm). An island whose least dense positive-area triangle
is under the floor plus 2 % is scaled about its UV centre until that triangle reaches it (at most --max-scale; the rule
of Pipeline/uv/normalize_uv_islands.py FLOOR_PX_CM); --dry-run prints the required scales and the islands over the cap
without packing; the report gives the surface fraction still under the floor
afterwards and the islands held at the cap; the scaled islands of a UDIM
tile leave their place and go into the free space of the same tile (Pipeline/uv/uv_free_space_pack.py: 18 px gap,
10 px border, --cell 4 px occupancy cells, the other islands locked; the tiles are packed in parallel); the ones that
do not fit go to the two emptiest tiles, then to new tiles after the last one (at most 3). Every other island keeps its UV exactly. OUT.blend is the corrected low;
SETS.blend has one object per tile (UV shifted into 0-1, material <base>_<k>) for Pipeline/uv/validate_uv_mesh.py.
Prints LOCAL_FLOOR {json}: per tile the islands scaled, their largest scale and the islands that found no free space;
Triangles still under the floor at the cap leave their chart as single-triangle islands scaled to the floor; the rest of
such a chart is split into its edge-connected pieces (pieces joined only at a corner are packed apart). Exit 1 when
any island could not be placed, any surface stays under the floor, or the per-tile export does not cover every face of
the material. Areas are in metres (scene unit scale applied, as Pipeline/uv/validate_uv_mesh.py). The input file is
only read."""
import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[2]


def weighted_quantile(d, w, q):
    order = np.argsort(d)
    cum = np.cumsum(w[order]) / w.sum()
    return float(d[order][min(np.searchsorted(cum, q), len(d) - 1)])


def main():
    argv = sys.argv[sys.argv.index('--') + 1:]
    p = argparse.ArgumentParser()
    p.add_argument('--material', default='Bone')
    p.add_argument('--floor', type=float, default=30.0)
    p.add_argument('--resolution', type=int, default=4096)
    p.add_argument('--max-scale', type=float, default=1.3)
    p.add_argument('--out', required=True)
    p.add_argument('--sets-out', required=True)
    p.add_argument('--work', required=True)
    p.add_argument('--dry-run', action='store_true', help='print the required island scales and stop')
    p.add_argument('--cell', type=int, default=4, help='packer occupancy cell in px (4: a 1024 grid at 4096)')
    p.add_argument('--python', default='python', help='the system python that runs the packer')
    a = p.parse_args(argv)
    sys_python = a.python
    work = Path(a.work)
    work.mkdir(parents=True, exist_ok=True)
    low = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('_Low'))
    me = low.data
    mat = next((i for i, m in enumerate(me.materials) if m and m.name == a.material), None)
    if mat is None:
        raise SystemExit(f'no material {a.material}')
    uvd = me.uv_layers.active.data
    faces = [f.index for f in me.polygons if f.material_index == mat]
    if any(len(me.polygons[f].loop_indices) != 3 for f in faces):
        raise SystemExit('the low must be triangulated')
    unit = bpy.context.scene.unit_settings.scale_length                  # metres per Blender unit, as the validator
    V = np.array([(low.matrix_world @ v.co)[:] for v in me.vertices]) * unit
    loops = {f: list(me.polygons[f].loop_indices) for f in faces}
    uv = {f: np.array([uvd[li].uv[:] for li in loops[f]]) for f in faces}
    vid = {f: [me.loops[li].vertex_index for li in loops[f]] for f in faces}
    tile = {f: tuple(np.floor(uv[f].mean(0)).astype(int)) for f in faces}
    # edge-connected UV islands
    parent = {f: f for f in faces}

    def root(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    corner_uv = {}
    for f in faces:
        for k, v in enumerate(vid[f]):
            corner_uv[(f, v)] = tuple(np.round(uv[f][k], 7))
    edge_faces = {}
    for f in faces:
        vs = vid[f]
        for i in range(3):
            key = tuple(sorted((vs[i], vs[(i + 1) % 3])))
            edge_faces.setdefault(key, []).append(f)
    for (va, vb), fs in edge_faces.items():
        if len(fs) == 2:
            f1, f2 = fs
            if corner_uv[(f1, va)] == corner_uv[(f2, va)] and corner_uv[(f1, vb)] == corner_uv[(f2, vb)]:
                r1, r2 = root(f1), root(f2)
                if r1 != r2:
                    parent[r1] = r2
    islands = {}
    for f in faces:
        islands.setdefault(root(f), []).append(f)
    # density per triangle (px/cm)
    res = a.resolution

    def density(f, uvs):
        p3 = V[vid[f]]
        area3 = np.linalg.norm(np.cross(p3[1] - p3[0], p3[2] - p3[0])) / 2 * 1e4            # cm2
        q = uvs * res
        area2 = abs((q[1, 0] - q[0, 0]) * (q[2, 1] - q[0, 1]) - (q[2, 0] - q[0, 0]) * (q[1, 1] - q[0, 1])) / 2
        return math.sqrt(area2 / area3) if area3 > 1e-12 else None, area3
    target = a.floor * 1.02
    scaled, need = {}, {}
    for key, fs in islands.items():
        d, w = [], []
        for f in fs:
            dd, ww = density(f, uv[f])
            if dd is not None:
                d.append(dd); w.append(ww)
        if not d:
            continue
        low_d = float(np.min(d))                    # the island's least dense positive-area triangle
        if low_d < target:
            need[key] = target / low_d
            scaled[key] = min(need[key], a.max_scale)
    over = sorted(v for v in need.values() if v > a.max_scale)
    left = [f for k, sc in scaled.items() for f in islands[k]                 # still under after the island scale
            if (density(f, uv[f])[0] or 0) * sc < a.floor]
    if a.dry_run:                                       # required scales only, nothing packed or saved
        req = np.array(sorted(need.values())) if need else np.array([1.0])
        print('LOCAL_FLOOR_DRY ' + json.dumps({'islands': len(islands), 'need_scaling': len(need),
              'required_scale_p50_p90_max': [round(float(np.percentile(req, q)), 4) for q in (50, 90, 100)],
              'over_cap': len(over), 'over_cap_area_cm2': round(sum(sum(density(f, uv[f])[1] for f in islands[k])
                                                                 for k in need if need[k] > a.max_scale), 2),
              'triangles_left_under_floor': len(left), 'their_area_cm2': round(sum(density(f, uv[f])[1] for f in left), 2),
              'their_texel_area_fraction_of_a_tile_at_floor': round(sum(density(f, uv[f])[1] for f in left) * (target / 100) ** 2
                                                                    * 1e4 / res ** 2, 4)}))
        sys.exit(0)
    for f in left:                                      # a triangle still under the floor at the island's cap leaves its
        for k in [k for k in scaled if f in islands[k]]:   # chart as its own island, scaled to the floor (the single
            islands[k].remove(f)                        # triangles of the owner's UV route)
            if not islands[k]:
                del islands[k], scaled[k]
        islands[-1 - f] = [f]
        scaled[-1 - f] = target / density(f, uv[f])[0]
    # what is left of a chart after a detachment can be pieces joined only at a corner: each edge-connected piece
    # becomes its own island (with the chart's scale), so the packer separates them (the validator sees them apart)
    split = 0
    for k in [k for k in scaled if isinstance(k, int) and k >= 0]:
        members = set(islands[k])
        comp = {f: f for f in members}

        def croot(x):
            while comp[x] != x:
                comp[x] = comp[comp[x]]
                x = comp[x]
            return x
        for f in members:
            vs = vid[f]
            for i in range(3):
                for g in edge_faces[tuple(sorted((vs[i], vs[(i + 1) % 3])))]:
                    if g != f and g in members and croot(g) != croot(f) and                             corner_uv[(f, vs[i])] == corner_uv[(g, vs[i])] and                             corner_uv[(f, vs[(i + 1) % 3])] == corner_uv[(g, vs[(i + 1) % 3])]:
                        comp[croot(g)] = croot(f)
        pieces = {}
        for f in islands[k]:
            pieces.setdefault(croot(f), []).append(f)
        if len(pieces) > 1:
            split += len(pieces) - 1
            sc = scaled.pop(k)
            del islands[k]
            for n, fs in enumerate(pieces.values()):
                key = (k, n)
                islands[key], scaled[key] = fs, sc
    report = {'islands': len(islands), 'scaled': len(scaled), 'detached_triangles': len(left), 'charts_split': split,
              'max_scale': round(max(scaled.values()), 4) if scaled else 1.0,
              'tiles': {}, 'overflow': 0, 'new_tiles': [], 'unplaced': 0}
    cur = dict(tile)                                    # the tile each face is in now
    shape = {}                                          # scaled island triangles in its source tile's local frame
    for k, sc in scaled.items():
        off = np.array(tile[islands[k][0]], float)
        local = {f: uv[f] - off for f in islands[k]}
        c = np.mean(np.vstack(list(local.values())), 0)
        shape[k] = [c + (local[f] - c) * sc for f in islands[k]]
    number = lambda t: int(1 + t[0] + 10 * t[1])

    def prepare(t, keys, vacate):
        """Packer input for placing `keys` into tile t (the faces of `vacate` leave their place first)."""
        off = np.array(t, float)
        gone = {f for k in vacate for f in islands[k]}
        keep = [f for f in faces if cur[f] == t and f not in gone]
        name = f'tile-{number(t)}-{len(report["tiles"])}-{len(keys)}'
        inp, out = work / f'{name}.npz', work / f'{name}.json'
        old = np.array([np.array([uvd[li].uv[:] for li in loops[f]]) - off for f in keep]) if keep else np.zeros((0, 3, 2))
        np.savez(inp, old_tris=old, new_tris=np.array([tri for k in keys for tri in shape[k]]),
                 new_island=np.array([n for n, k in enumerate(keys) for _ in shape[k]]))
        return [sys_python, str(ROOT / 'Pipeline/uv/uv_free_space_pack.py'), str(inp), str(out), '--res', str(res),
                '--cell', str(a.cell), '--gap', '18', '--border', '10', '--skip-unfit'], out

    def apply(t, keys, out):
        """Moves the placed islands of `keys` into tile t; returns the keys that did not fit."""
        off = np.array(t, float)
        placed = json.loads(out.read_text(encoding='utf-8'))
        left = []
        for n, k in enumerate(keys):
            tr = placed.get(str(n))
            if tr is None:
                left.append(k)
                continue
            rad = math.radians(tr['deg'])
            cs, sn = math.cos(rad), math.sin(rad)
            for f, tri in zip(islands[k], shape[k]):
                for li, (u, v) in zip(loops[f], tri):
                    uvd[li].uv = (u * cs - v * sn - tr['lo'][0] + tr['offset'][0] + off[0],
                                  u * sn + v * cs - tr['lo'][1] + tr['offset'][1] + off[1])
                cur[f] = t
        udim = str(1000 + number(t))
        report['tiles'][udim] = report['tiles'].get(udim, 0) + len(keys) - len(left)
        return left

    def pack_all(jobs):
        """jobs: [(tile, keys, vacate)], tiles distinct; the packers run in parallel. Returns the keys left over."""
        from concurrent.futures import ThreadPoolExecutor
        prepared = [(t, keys, *prepare(t, keys, vacate)) for t, keys, vacate in jobs]
        with ThreadPoolExecutor(max_workers=min(8, len(prepared) or 1)) as pool:
            runs = list(pool.map(lambda j: subprocess.run(j[2], capture_output=True, text=True), prepared))
        left = []
        for (t, keys, cmd, out), run in zip(prepared, runs):
            if run.returncode or not out.is_file():
                raise SystemExit(f'uv_free_space_pack.py failed on tile {number(t)}: {(run.stdout + run.stderr)[-300:]}')
            left += apply(t, keys, out)
        return left
    by_tile = {}
    for k in scaled:
        by_tile.setdefault(tile[islands[k][0]], []).append(k)
    overflow = pack_all([(t, keys, keys) for t, keys in sorted(by_tile.items())])   # first into their own tiles
    report['overflow'] = len(overflow)
    existing = sorted({tile[f] for f in faces}, key=number)
    used = lambda t: sum(1 for f in faces if cur[f] == t)
    for t in sorted(existing, key=used)[:2]:             # then the two emptiest tiles, then new tiles after the last
        if not overflow:
            break
        overflow = pack_all([(t, overflow, overflow)])
    last = max(number(t) for t in existing)
    while overflow and len(report['new_tiles']) < 3:
        last += 1
        t = ((last - 1) % 10, (last - 1) // 10)
        report['new_tiles'].append(1000 + last)            # UDIM number
        overflow = pack_all([(t, overflow, overflow)])
    report['unplaced'] = len(overflow)
    under, total = 0.0, 0.0                             # residual: surface still under the floor after the cap
    for f in faces:
        dd, ww = density(f, np.array([uvd[li].uv[:] for li in loops[f]]))
        if dd is not None:
            total += ww
            under += ww if dd < a.floor else 0.0
    report['area_fraction_under_floor_after'] = under / total
    report['capped_islands'] = sum(1 for v in scaled.values() if v >= a.max_scale)
    me.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(a.out).resolve()), compress=True)
    # one object per tile for the page validator
    tiles = sorted({cur[f] for f in faces})              # the final tiles, new ones included
    base = low.name.replace('_Low', '')
    exported = 0
    for t in tiles:
        ob = low.copy()
        ob.data = low.data.copy()
        ob.name = f'{low.name}.T{1001 + t[0] + 10 * t[1]}'
        bpy.context.scene.collection.objects.link(ob)
        m2 = ob.data
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(m2)
        uvl = bm.loops.layers.uv.active
        drop = [f for f in bm.faces if f.material_index != mat or
                tuple(np.floor(np.mean([l[uvl].uv[:] for l in f.loops], 0)).astype(int)) != t]
        exported += len(bm.faces) - len(drop)
        bmesh.ops.delete(bm, geom=drop, context='FACES')
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
        for f in bm.faces:
            for l in f.loops:
                l[uvl].uv = (l[uvl].uv[0] - t[0], l[uvl].uv[1] - t[1])
        bm.to_mesh(m2)
        bm.free()
        m2.materials.clear()
        m2.materials.append(bpy.data.materials.new(f'{base}_{a.material}_{1 + t[0] + 10 * t[1]}'))
        for poly in m2.polygons:
            poly.material_index = 0
    bpy.data.objects.remove(low)
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(a.sets_out).resolve()), compress=True)
    report['exported_faces'], report['source_faces'] = exported, len(faces)
    print('LOCAL_FLOOR ' + json.dumps(report))
    sys.exit(1 if report['unplaced'] or under > 0 or exported != len(faces) else 0)


main()
