"""Normalize all UV islands by evaluated world-space area, including single triangles.

Blender background: --python normalize_uv_islands.py -- OBJECT PX TARGET_PX_CM OUTPUT.blend [FLOOR_PX_CM]
With FLOOR_PX_CM an island whose most compressed triangle would fall under the floor at the target is scaled up until
that triangle reaches the floor plus 2 % (at most twice the target scale): the prepaint gate allows no surface under
the floor, and the distortion inside a chart can leave a few triangles far under its average (measured: toe
tips at 0.58 of their foot chart, 25.6 px/cm in a 47 px/cm set).
Packing/overlap/checker validation is a separate mandatory step. No unwrap or geometry edit.
"""
import math

FLOOR_MARGIN, MAX_BOOST = 1.02, 2.0


def island_factor(ratio, area3, area2, min_density_px_cm=None, floor_px_cm=None):
    """(scale, boosted) of one island: the uniform scale giving the target ratio, raised so that its least dense
    triangle (min_density_px_cm before scaling) reaches the floor with the margin, up to MAX_BOOST times; pure."""
    factor = math.sqrt(ratio * area3 / area2)
    if not floor_px_cm or not min_density_px_cm:
        return factor, False
    needed = floor_px_cm * FLOOR_MARGIN / min_density_px_cm
    if needed <= factor:
        return factor, False
    return min(needed, factor * MAX_BOOST), True


def normalize_object(obj, resolution, target_px_cm, floor_px_cm=None):
    import bpy
    import numpy as np
    mesh = obj.data
    if obj.type != 'MESH' or not mesh.uv_layers.active:
        raise ValueError('Mesh with active UV required')
    if obj.modifiers or mesh.shape_keys:
        raise ValueError('Use a topology-frozen working mesh; modifiers/shape keys must be evaluated first')
    mesh.calc_loop_triangles()
    coords = np.array([obj.matrix_world @ v.co for v in mesh.vertices], dtype=float)
    uv = np.array([v.uv[:] for v in mesh.uv_layers.active.data], dtype=float)
    parent = list(range(len(mesh.polygons)))
    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    owners = {}
    for face in mesh.polygons:
        loops = list(face.loop_indices)
        for a, b in zip(loops, loops[1:] + loops[:1]):
            key = tuple(sorted(((mesh.loops[a].vertex_index, *uv[a]),
                                (mesh.loops[b].vertex_index, *uv[b]))))
            if key in owners:
                parent[root(face.index)] = root(owners[key])
            else:
                owners[key] = face.index
    groups = {}
    for face in mesh.polygons:
        groups.setdefault(root(face.index), {'faces': [], 'loops': [], 'area3': 0., 'area2': 0., 'min_density': None})
        group = groups[root(face.index)]
        group['faces'].append(face.index)
        group['loops'].extend(face.loop_indices)
    unit_scale = bpy.context.scene.unit_settings.scale_length
    for tri in mesh.loop_triangles:
        group = groups[root(tri.polygon_index)]
        a, b, c = coords[list(tri.vertices)] * unit_scale
        u, v, w = uv[list(tri.loops)]
        group['area3'] += float(np.linalg.norm(np.cross(b-a, c-a)) * .5)
        x, y = v-u, w-u
        tri3 = float(np.linalg.norm(np.cross(b-a, c-a)) * .5)
        tri2 = abs(float(x[0]*y[1]-x[1]*y[0])) * .5
        group['area2'] += tri2
        if tri3 > 1e-10:
            density = math.sqrt(tri2 / tri3) * resolution / 100
            group['min_density'] = density if group['min_density'] is None else min(group['min_density'], density)
    if any(g['area3'] <= 1e-20 or g['area2'] <= 1e-20 for g in groups.values()):
        raise ValueError('Zero-area island; repair before normalization')
    ratio = (target_px_cm * 100 / resolution) ** 2
    records = []
    for index, group in enumerate(groups.values()):
        loops = group['loops']
        factor, boosted = island_factor(ratio, group['area3'], group['area2'], group['min_density'], floor_px_cm)
        center = uv[loops].mean(axis=0)
        uv[loops] = center + (uv[loops] - center) * factor
        records.append({'island': index, 'faces': len(group['faces']),
                        'area_3d_m2': group['area3'], 'area_uv_before': group['area2'],
                        'density_before_px_cm': math.sqrt(group['area2']/group['area3'])*resolution/100,
                        'scale': factor, 'target_px_cm': target_px_cm, 'floor_boosted': boosted,
                        'min_density_after_px_cm': None if group['min_density'] is None else group['min_density'] * factor})
    mesh.uv_layers.active.data.foreach_set('uv', uv.ravel())
    mesh.update()
    return {'object': obj.name, 'uv_map': mesh.uv_layers.active.name,
            'method': 'Uniform per-island sqrt(target_area_ratio * world_area / uv_area), all islands; raised to the floor when given',
            'resolution': resolution, 'target_px_cm': target_px_cm, 'floor_px_cm': floor_px_cm,
            'floor_boosted_islands': sum(r['floor_boosted'] for r in records),
            'unit_scale_m': unit_scale, 'islands': records, 'packing_and_validation': 'pending'}


if __name__ == '__main__':
    import bpy, sys, json
    from pathlib import Path
    args = sys.argv[sys.argv.index('--')+1:]
    obj = bpy.data.objects[args[0]]
    result = normalize_object(obj, int(args[1]), float(args[2]), float(args[4]) if len(args) > 4 else None)
    output = Path(args[3])
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    bpy.ops.wm.save_as_mainfile(filepath=str(output))
    report_path = output.parent / 'report.json'
    report = json.loads(report_path.read_text(encoding='utf8')) if report_path.exists() else {}
    report['uv_normalization'] = result
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf8')
    print('NORMALIZED', obj.name, len(result['islands']), 'islands; packing and validation required')
