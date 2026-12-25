"""Repair UV self-overlaps (folds) and pack with a pixel margin. Blender background.

  blender -b PIECE.blend --python uv_fold_repair_pack.py -- --object LOW --output OUT.blend
      [--mode repair|pack|both] [--resolution 512] [--margin-px 9.2] [--max-iterations 10] [--no-rotate]

repair: pack temporarily so islands do not overlap each other, find triangles that overlap
        (exact Sutherland-Hodgman clipping, neighbours included), grow one face ring around
        them, split that region by dominant world axis and project each piece planar along its
        axis (a planar projection of faces facing one axis cannot fold). Repeat until zero; the
        last rounds project single faces along their own normal.
pack:   CONCAVE pack with CARDINAL rotation and an ADD margin of margin-px/resolution.
        9.2 px at 512 gives >= 16 px between islands and >= 8 px to the tile border, which the
        gate in validate_uv_mesh.py requires. Run normalize_uv_islands.py between repair and pack.
Geometry is never edited. Typical chain (grimoire v3):
  uv_construction_panels.py -> --mode repair -> normalize_uv_islands.py -> --mode pack -> validate_uv_mesh.py
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import bmesh
import bpy
import numpy as np

AXES = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], float)


def clip(subject, clipper):
    out = subject
    for i in range(3):
        a, b = clipper[i], clipper[(i + 1) % 3]
        inp, out = out, []
        if not inp:
            break

        def side(p):
            return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
        s = inp[-1]
        for e in inp:
            if side(e) >= 0:
                if side(s) < 0:
                    t = side(s) / (side(s) - side(e))
                    out.append((s[0] + t * (e[0] - s[0]), s[1] + t * (e[1] - s[1])))
                out.append(e)
            elif side(s) >= 0:
                t = side(s) / (side(s) - side(e))
                out.append((s[0] + t * (e[0] - s[0]), s[1] + t * (e[1] - s[1])))
            s = e
    return out


def area(poly):
    if len(poly) < 3:
        return 0.0
    return 0.5 * abs(sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly))))


def overlapping_faces(mesh):
    mesh.calc_loop_triangles()
    uv = np.array([d.uv[:] for d in mesh.uv_layers.active.data])
    tris = [(uv[list(t.loops)], t.polygon_index) for t in mesh.loop_triangles]

    def ccw(t):
        return t if (t[1][0] - t[0][0]) * (t[2][1] - t[0][1]) - (t[1][1] - t[0][1]) * (t[2][0] - t[0][0]) > 0 else t[[0, 2, 1]]
    grid = {}
    for i, (t, _) in enumerate(tris):
        lo = np.floor(t.min(0) * 200).astype(int)
        hi = np.floor(t.max(0) * 200).astype(int)
        for gx in range(lo[0], hi[0] + 1):
            for gy in range(lo[1], hi[1] + 1):
                grid.setdefault((gx, gy), []).append(i)
    bad, seen = set(), set()
    for cell in grid.values():
        for a in range(len(cell)):
            for b in range(a + 1, len(cell)):
                i, j = cell[a], cell[b]
                if (i, j) in seen:
                    continue
                seen.add((i, j))
                ti, tj = tris[i][0], tris[j][0]
                if (ti.max(0) < tj.min(0)).any() or (tj.max(0) < ti.min(0)).any():
                    continue
                if area(clip([tuple(p) for p in ccw(ti)], [tuple(p) for p in ccw(tj)])) > 1e-12:
                    bad.add(tris[i][1])
                    bad.add(tris[j][1])
    return bad


def pack_options(margin, rotate=True):
    """pack_islands arguments: CONCAVE, ADD margin; quarter-turn rotation unless the islands must keep their
    orientation (--no-rotate: construction UVs oriented by the pattern tool, AGENTS.override 'packed without rotation')."""
    return {'rotate': rotate, 'rotate_method': 'CARDINAL', 'scale': True, 'margin_method': 'ADD', 'margin': margin,
            'shape_method': 'CONCAVE'}


def pack(margin, rotate=True):
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(**pack_options(margin, rotate))
    bpy.ops.object.mode_set(mode='OBJECT')


def preserved_state(obj, selected_loops):
    """Exact geometry, corner order, normals, weights and untouched UV evidence."""
    me = obj.data
    values = {
        'vertices': [tuple(v.co) for v in me.vertices],
        'edges': [tuple(e.vertices) for e in me.edges],
        'corners': [l.vertex_index for l in me.loops],
        'faces': [(p.loop_start, p.loop_total, p.material_index, p.use_smooth) for p in me.polygons],
        'normals': [tuple(n.vector) for n in me.corner_normals],
        'weights': [[(g.group, g.weight) for g in v.groups] for v in me.vertices],
        'groups': [g.name for g in obj.vertex_groups],
        'materials': [m.name if m else None for m in me.materials],
        'matrix': [tuple(row) for row in obj.matrix_world],
        'other_uvs': {layer.name: [tuple(v.uv) for i, v in enumerate(layer.data)
                                 if layer != me.uv_layers.active or i not in selected_loops]
                     for layer in me.uv_layers},
    }
    return hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()


def pack_material(obj, material, resolution, margin_px):
    """Pack existing charts; edit only selected UV corners on the source object."""
    if resolution <= 0 or not np.isfinite(margin_px) or margin_px <= 0 or margin_px * 2 >= resolution:
        raise ValueError('Positive resolution/padding with room for the atlas required')
    me = obj.data
    if not me.uv_layers.active:
        raise ValueError('Active UV layer required')
    faces = [p for p in me.polygons if me.materials[p.material_index] and me.materials[p.material_index].name == material]
    if not faces:
        raise ValueError(f'No faces use material {material}')
    loops = [li for face in faces for li in face.loop_indices]
    before = preserved_state(obj, set(loops))
    work_mesh = bpy.data.meshes.new('__MaterialUVPack')
    work = bpy.data.objects.new('__MaterialUVPack', work_mesh)
    bpy.context.scene.collection.objects.link(work)
    try:
        work_mesh.from_pydata([tuple(v.co) for v in me.vertices], [], [tuple(p.vertices) for p in faces])
        work.matrix_world = obj.matrix_world.copy()
        uv = work_mesh.uv_layers.new(name='UVMap')
        for target, source in zip(uv.data, loops):
            target.uv = me.uv_layers.active.data[source].uv
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from normalize_uv_islands import normalize_object
        normalization = normalize_object(work, resolution, 1.0)
        for other in bpy.context.view_layer.objects:
            other.select_set(False)
        work.select_set(True)
        bpy.context.view_layer.objects.active = work
        # Bring all existing UDIM charts near tile 1001 without changing their shapes.
        values = np.array([v.uv[:] for v in uv.data])
        values = (values - values.min(0)) / max(float(np.ptp(values, axis=0).max()), 1e-12)
        uv.data.foreach_set('uv', values.ravel())
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.select_all(action='SELECT')
        border = margin_px / resolution
        bpy.ops.uv.pack_islands(rotate=True, rotate_method='CARDINAL', scale=True,
                               margin_method='FRACTION', margin=border / (1 - 2 * border),
                               shape_method='CONCAVE', udim_source='CLOSEST_UDIM')
        bpy.ops.object.mode_set(mode='OBJECT')
        values = np.array([v.uv[:] for v in work_mesh.uv_layers.active.data])
        values = values * (1 - 2 * border) + border
        if not np.isfinite(values).all() or values.min() < border - 1e-6 or values.max() > 1 - border + 1e-6:
            raise ValueError('Packed UVs outside tile 1001')
        for source, value in zip(loops, values):
            me.uv_layers.active.data[source].uv = value
        after = preserved_state(obj, set(loops))
        if before != after:
            raise ValueError('Geometry, normals, weights or unselected UVs changed')
        # Exact upper-edge UVs belong to the tile containing the face, not its neighbour.
        tiles = set()
        for face in me.polygons:
            coords = [me.uv_layers.active.data[i].uv for i in face.loop_indices]
            xmin, xmax = min(v.x for v in coords), max(v.x for v in coords)
            ymin, ymax = min(v.y for v in coords), max(v.y for v in coords)
            for x in range(math.floor(xmin), max(math.floor(xmin), math.ceil(xmax) - 1) + 1):
                for y in range(math.floor(ymin), max(math.floor(ymin), math.ceil(ymax) - 1) + 1):
                    tiles.add((x, y))
        return {'passed': True, 'material': material, 'faces': len(faces), 'corners': len(loops),
                'object': obj.name,
                'material_count': len({p.material_index for p in me.polygons}),
                'uv_tiles_count': len(tiles),
                'resolution': resolution, 'padding_per_side_px': margin_px,
                'preserved_sha256_before': before, 'preserved_sha256_after': after,
                'chart_count': len(normalization['islands']), 'uv_bounds': [values.min(0).tolist(), values.max(0).tolist()],
                'validation': 'pending independent material UV audit', 'rebake_required': True}
    finally:
        if bpy.context.object and bpy.context.object.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        bpy.data.objects.remove(work, do_unlink=True)
        bpy.data.meshes.remove(work_mesh)
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)


def repair(obj, iterations):
    mesh = obj.data
    log = []
    for it in range(iterations):
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.select_all(action='SELECT')
        bpy.ops.uv.average_islands_scale()
        bpy.ops.object.mode_set(mode='OBJECT')
        pack(0.01)
        bad = overlapping_faces(mesh)
        log.append(len(bad))
        print("REPAIR_ITER", it, "folded_faces", len(bad), flush=True)
        if not bad:
            break
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.faces.ensure_lookup_table()
        bm.normal_update()
        grow = set(bad)
        single = it >= iterations - 4
        if not single:
            for f in list(grow):
                for e in bm.faces[f].edges:
                    for g in e.link_faces:
                        grow.add(g.index)
        # World-space normals: the projection below uses world coordinates. With local normals an object with a
        # rotation in its matrix got planar projections along the wrong axis and mirrored faces (shoulder pads 19/20).
        rot = obj.matrix_world.to_3x3()
        wn = {f: np.array((rot @ bm.faces[f].normal).normalized()) for f in grow}
        key = {f: (i if single else int(np.argmax(AXES @ wn[f]))) for i, f in enumerate(grow)}
        for e in bm.edges:
            lf = e.link_faces
            if len(lf) == 2:
                a, b = lf[0].index, lf[1].index
                if (a in grow) != (b in grow) or (a in grow and b in grow and key[a] != key[b]):
                    e.seam = True
        lay = bm.loops.layers.uv.active
        world = obj.matrix_world
        for f in grow:
            d = wn[f] if single else AXES[key[f]]
            d = d / np.linalg.norm(d)
            up = np.array([0, 0, 1.0]) if abs(d[2]) < 0.9 else np.array([0, 1.0, 0])
            e2 = up - (up @ d) * d
            e2 /= np.linalg.norm(e2)
            e1 = np.cross(e2, d)
            for loop in bm.faces[f].loops:
                c = np.array(world @ loop.vert.co)
                loop[lay].uv = (float(c @ e1), float(c @ e2))
        bm.to_mesh(mesh)
        bm.free()
    return log


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--object', help='otherwise select the unique mesh using --material')
    p.add_argument("--output", required=True)
    p.add_argument("--mode", choices=["repair", "pack", "both"], default="both")
    p.add_argument("--resolution", type=int, default=512)
    p.add_argument("--margin-px", type=float, default=9.2)
    p.add_argument("--max-iterations", type=int, default=10)
    p.add_argument('--material', help='pack only this material; preserves all other UV corners; requires --mode pack')
    p.add_argument('--report', help='optional JSON preservation report for material-scoped packing')
    p.add_argument('--no-rotate', action='store_true', help='pack without rotating islands (oriented construction UVs)')
    a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if Path(a.output).resolve() == Path(bpy.data.filepath).resolve():
        raise ValueError('Output must differ from source blend')
    if Path(a.output).exists():
        raise ValueError('Output already exists')
    if a.material and a.mode != 'pack':
        raise ValueError('--material supports pack only; no geometry or chart repair')
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    if a.object:
        obj = bpy.data.objects[a.object]
    else:
        candidates = [o for o in bpy.data.objects if o.type == 'MESH' and a.material
                      and any(m and m.name == a.material for m in o.data.materials)]
        if len(candidates) != 1:
            raise ValueError('Specify --object; material does not identify one mesh')
        obj = candidates[0]
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    vl.objects.active = obj
    obj.select_set(True)
    log = repair(obj, a.max_iterations) if a.mode in ("repair", "both") else []
    material_report = None
    if a.material:
        material_report = pack_material(obj, a.material, a.resolution, a.margin_px)
    elif a.mode in ("pack", "both"):
        pack(a.margin_px / a.resolution, rotate=not a.no_rotate)
    bpy.ops.wm.save_as_mainfile(filepath=a.output)
    if a.report and material_report:
        Path(a.report).write_text(json.dumps(material_report, indent=2), encoding='utf8')
    print("UV_FOLD_PACK_DONE", {"mode": a.mode, "repair_iterations": log, "margin_px": a.margin_px, "resolution": a.resolution,
                                "rotate": not a.no_rotate})


if __name__ == "__main__":
    main()
