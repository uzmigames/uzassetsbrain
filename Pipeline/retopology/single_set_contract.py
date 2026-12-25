"""One-set garment policy and ID/UV provenance, independent of Blender imports."""
import hashlib
import json
import re


def check_options(a):
    if not a.single_set:
        return
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]*', a.single_set):
        raise ValueError('--single-set requires a safe material name')
    if a.method != 'decimate' or not a.thin_sheet or a.unwrap != 'xatlas' or a.resolution != 4096:
        raise ValueError('--single-set requires --method decimate --thin-sheet --unwrap xatlas --resolution 4096')
    if any((a.remesh_from, a.cull_distance, a.cull_hidden, a.project_max, a.refine_small,
            a.material_groups, a.max_island_share)):
        raise ValueError('--single-set forbids remesh, cull, projection, refinement, manual groups and density-driven cuts')


def digest(value):
    return hashlib.sha256(json.dumps(value, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def cyclic(values):
    """Keep complete corners and winding; never sort U and V independently."""
    return min(tuple(values[i:] + values[:i]) for i in range(len(values)))


def signatures(mesh, with_uv=True):
    layer = mesh.attributes.get('id_layer')
    colour = mesh.color_attributes.get('ID')
    if layer is None or layer.domain != 'FACE' or layer.data_type != 'INT':
        raise ValueError('missing FACE/INT id_layer')
    if colour is None or colour.domain != 'CORNER':
        raise ValueError('missing CORNER ID colour')
    geometry, corners, ids = [], [], []
    for face in mesh.polygons:
        identity = int(layer.data[face.index].value)
        ids.append(identity)
        positions = [tuple(mesh.vertices[i].co) for i in face.vertices]
        geometry.append((identity, cyclic(positions)))
        if with_uv:
            rows = [(positions[i], tuple(mesh.uv_layers.active.data[li].uv), tuple(colour.data[li].color))
                    for i, li in enumerate(face.loop_indices)]
            corners.append((identity, cyclic(rows)))
    result = {'geometry_id_sha256': digest(sorted(geometry)), 'face_ids_sha256': digest(ids),
              'faces': len(ids), 'id_counts': {str(i): ids.count(i) for i in sorted(set(ids))}}
    if with_uv:
        result['per_corner_uv_id_sha256'] = digest(sorted(corners))
    return result
