"""Material/UDIM atlas partitioning without changing source UV corner tuples."""
import math

import numpy as np

from covered_regions import surface_areas


def tile_offset(tile):
    if isinstance(tile, bool) or not isinstance(tile, int) or tile < 1001:
        raise ValueError('udim_tile must be an integer >= 1001')
    number = tile - 1001
    return np.array([number % 10, number // 10], float)


def validate_sets(sets):
    if not isinstance(sets, list) or not sets:
        raise ValueError('texture_sets must be a nonempty list')
    names = set()
    for item in sets:
        name = item.get('name')
        if not isinstance(name, str) or not name.strip() or name in names:
            raise ValueError('Texture set names must be nonempty and unique')
        names.add(name)
        if 'material_slots' not in item and 'udim_tile' not in item:
            raise ValueError('Texture set needs material_slots and/or udim_tile')
        if 'material_slots' in item and (not item['material_slots'] or any(
                isinstance(s, bool) or not isinstance(s, int) or s < 0 for s in item['material_slots'])):
            raise ValueError('material_slots must be nonempty nonnegative integer indices')
        tile_offset(item.get('udim_tile', 1001))
        for key in ('authoring_resolution', 'delivery_resolution'):
            size = item[key]
            if isinstance(size, bool) or not isinstance(size, int) or not 32 <= size <= 16384:
                raise ValueError('Invalid set resolution: ' + key)


def subset_mesh(mesh, faces, offset=(0, 0)):
    faces = np.asarray(faces, int)
    count = len(mesh['indices'])
    face_fields = {'indices', 'uv', 'normals', 'tangents', 'bitangent_sign', 'material_slots', 'polygon_indices'}
    result = {}
    for key, value in mesh.items():
        if key in face_fields or key.startswith('attr_'):
            if len(value) != count:
                raise ValueError('Invalid face array: ' + key)
            result[key] = np.asarray(value)[faces]
        else:
            result[key] = value
    result['uv'] = result['uv'] - np.asarray(offset)
    result['source_face_ids'] = faces
    return result


def partition_sets(mesh, sets):
    validate_sets(sets)
    uv = np.asarray(mesh['uv'], float)
    if not np.isfinite(uv).all():
        raise ValueError('Non-finite UV')
    materials = np.asarray(mesh.get('material_slots', np.zeros(len(uv), int)))
    if any('material_slots' in item for item in sets) and 'material_slots' not in mesh:
        raise ValueError('Declared material sets require mesh material_slots')
    if materials.shape != (len(uv),) or not np.isfinite(materials).all() or (materials != np.floor(materials)).any():
        raise ValueError('Invalid mesh material_slots')
    masks, partitions, out_of_tile = [], [], []
    for item in sets:
        offset = tile_offset(item.get('udim_tile', 1001))
        # Centroids assign straddling triangles for diagnosis; all corners certify bounds.
        local = uv - offset
        mask = np.ones(len(uv), bool)
        if 'material_slots' in item:
            mask &= np.isin(materials, item['material_slots'])
        if 'udim_tile' in item:
            center = local.mean(axis=1)
            mask &= ((center >= 0) & (center < 1)).all(axis=1)
        outside = ((local < -1e-7) | (local > 1+1e-7)).any(axis=(1, 2))
        out_of_tile.extend(np.flatnonzero(mask & outside).tolist())
        faces = np.flatnonzero(mask)
        masks.append(mask)
        partitions.append((item, subset_mesh(mesh, faces, offset)))
    assignment_count = np.sum(masks, axis=0)
    if (assignment_count > 1).any():
        raise ValueError('Texture set selectors overlap; every face must have exactly one set')
    face_sets = np.full(len(uv), -1, int)
    for i, mask in enumerate(masks):
        face_sets[mask] = i
    # A continuous chart cannot cross a UDIM boundary, even along a triangle edge.
    edges, crossing_edges = {}, []
    for face, ids in enumerate(mesh['indices']):
        for a, b in ((0, 1), (1, 2), (2, 0)):
            key = (int(materials[face]), tuple(sorted(((int(ids[a]), *np.round(uv[face, a], 7)),
                                                     (int(ids[b]), *np.round(uv[face, b], 7))))))
            for other in edges.get(key, []):
                if face_sets[other] >= 0 and face_sets[face] >= 0 and face_sets[other] != face_sets[face]:
                    crossing_edges.append([other, face])
            edges.setdefault(key, []).append(face)
    report = dict(unassigned_faces=np.flatnonzero(assignment_count == 0).tolist(),
                  outside_declared_tile_faces=sorted(set(out_of_tile)),
                  continuous_island_cross_tile_edges=crossing_edges,
                  empty_sets=[item['name'] for item, part in partitions if not len(part['indices'])])
    report['status'] = 'fail' if any(report.values()) else 'pass'
    return partitions, face_sets, report


def authoring_budget(mesh, density_px_cm=30, target_occupancy=.75):
    if not np.isfinite(density_px_cm) or density_px_cm < 30:
        raise ValueError('Budget policy density must be at least 30 px/cm')
    if not np.isfinite(target_occupancy) or not 0 < target_occupancy <= 1:
        raise ValueError('target_occupancy must be in (0, 1]')
    area = float(surface_areas(mesh).sum())
    if not np.isfinite(area) or area <= 0:
        raise ValueError('Budget needs positive finite 3D surface area')
    pixels = area * (density_px_cm * 100)**2
    capacity = 4096**2 * target_occupancy
    return dict(surface_m2=area, policy_density_px_cm=density_px_cm, target_occupancy=target_occupancy,
                required_texels=pixels, usable_texels_per_4k_set=capacity,
                required_4k_sets=math.ceil(pixels / capacity), fractional_4k_sets=pixels / capacity,
                method='ceil(surface_m2 * (density_px_cm * 100)^2 / (4096^2 * target_occupancy))',
                limit='Area lower bound; seams, padding, shape and material partitions can require more sets')
