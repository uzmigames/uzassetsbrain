"""Unwrap authored construction regions without changing topology or face labels.

Blender -b --python uv_strict_regions_blender.py -- --manifest PLAN.json --out NEW_DIRECTORY
No retopology, inferred cuts, region splits, merging or artistic acceptance.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import runpy
import sys

import bpy
import numpy as np

HELPERS = runpy.run_path(str(Path(__file__).with_name('uv_region_unwrap.py')), run_name='strict_uv_helpers')
RESOLUTION = 4096
PADDING = 40


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def attribute(mesh, name):
    attr = mesh.attributes.get(name)
    if attr is None or attr.domain != 'FACE' or attr.data_type != 'INT':
        raise ValueError(f'{name} must be an integer face attribute')
    values = np.empty(len(mesh.polygons), np.int32)
    attr.data.foreach_get('value', values)
    return values


def snapshot(ob):
    mesh = ob.data
    digest = hashlib.sha256()
    for data, key, count, dtype in [(mesh.vertices, 'co', len(mesh.vertices)*3, np.float32),
                                   (mesh.loops, 'vertex_index', len(mesh.loops), np.int32),
                                   (mesh.polygons, 'loop_total', len(mesh.polygons), np.int32)]:
        values = np.empty(count, dtype)
        data.foreach_get(key, values)
        digest.update(values.tobytes())
    return {'geometry_sha256': digest.hexdigest(),
            'region_sha256': hashlib.sha256(attribute(mesh, 'UV_region').tobytes()).hexdigest(),
            'id_sha256': hashlib.sha256(attribute(mesh, 'Material_ID').tobytes()).hexdigest(),
            'matrix_world': [list(row) for row in ob.matrix_world]}


def validate(plan):
    if plan.get('schema') != 'strict-construction-uv-v1':
        raise ValueError('Unsupported strict UV manifest')
    objects = plan.get('objects', [])
    names = [entry['object'] for entry in objects]
    actual = {ob.name for ob in bpy.context.scene.objects if ob.type == 'MESH'}
    if len(names) != len(set(names)) or set(names) != actual or not names:
        raise ValueError('Manifest must cover every mesh object exactly once')
    data_ids = set()
    for entry in objects:
        if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*', entry['texture_set']):
            raise ValueError('Texture set name must be a portable identifier')
        ob = bpy.context.scene.objects[entry['object']]
        if ob.modifiers or ob.constraints or ob.animation_data or ob.data.shape_keys or ob.hide_get() or ob.hide_viewport:
            raise ValueError('Author a static clean low before strict UV')
        if ob.data.as_pointer() in data_ids:
            raise ValueError('Shared mesh datablocks must be made independent before UV')
        data_ids.add(ob.data.as_pointer())
        region, material = attribute(ob.data, 'UV_region'), attribute(ob.data, 'Material_ID')
        if not len(region) or not len(ob.data.vertices):
            raise ValueError('Empty mesh')
        mapping = entry.get('regions', [])
        ids = [r['id'] for r in mapping]
        labels = [r['name'] for r in mapping]
        if (any(type(i) is not int for i in ids) or len(ids) != len(set(ids))
                or set(ids) != set(region.tolist()) or len(labels) != len(set(labels))
                or any(not isinstance(label, str) or not label.strip() for label in labels)):
            raise ValueError('Named regions must cover every face region exactly once')
        id_names = entry.get('material_ids', {})
        if set(id_names) != {str(i) for i in np.unique(material)} or any(not v for v in id_names.values()):
            raise ValueError('Named material IDs must cover every face ID')
        for record in mapping:
            if type(record['material_id']) is not int or set(material[region == record['id']]) != {record['material_id']}:
                raise ValueError('One declared material ID per construction region required')
        if not np.isfinite(np.array([v.co[:] for v in ob.data.vertices])).all():
            raise ValueError('Nonfinite low geometry')
    return objects


def active(objects):
    for ob in bpy.context.view_layer.objects:
        ob.select_set(ob in objects)
    bpy.context.view_layer.objects.active = objects[0]


def unwrap(ob, records):
    active([ob])
    mesh = ob.data
    for layer in list(mesh.uv_layers):
        mesh.uv_layers.remove(layer)
    mesh.uv_layers.new(name='UVMap')
    mesh.uv_layers.active = mesh.uv_layers['UVMap']
    region = attribute(mesh, 'UV_region')
    owners = {}
    for face in mesh.polygons:
        for li in face.loop_indices:
            owners.setdefault(mesh.loops[li].edge_index, []).append(face.index)
    # Existing authored seams remain. Only declared region borders become additional seams.
    for index, faces in owners.items():
        if len(faces) > 2:
            raise ValueError('Nonmanifold edge requires authored topology repair')
        if len(faces) == 1 or len({int(region[f]) for f in faces}) > 1:
            mesh.edges[index].use_seam = True
    bpy.context.tool_settings.mesh_select_mode = (False, False, True)
    for record in records:
        selected = region == record['id']
        mesh.polygons.foreach_set('select', selected)
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.hide(unselected=True)
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.select_all(action='SELECT')
        bpy.ops.uv.unwrap(method='ANGLE_BASED', margin=0.001)
        bpy.ops.mesh.reveal(select=False)
        bpy.ops.object.mode_set(mode='OBJECT')
    for record in records:
        loops, uv = region_uv(ob, record['id'])
        angle = math.radians(orientation(ob, record['id'])[0])
        c, s = math.cos(angle), math.sin(angle)
        centre = uv.mean(0)
        delta = uv - centre
        rotated = np.c_[c*delta[:, 0]-s*delta[:, 1], s*delta[:, 0]+c*delta[:, 1]] + centre
        for li, value in zip(loops, rotated):
            mesh.uv_layers.active.data[li].uv = value


def islands(mesh):
    """Edge-connected UV islands; sharing only a point does not join two regions."""
    parents = list(range(len(mesh.polygons)))
    def find(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i
    edge_owner = {}
    uv = mesh.uv_layers.active.data
    for face in mesh.polygons:
        indices = list(face.loop_indices)
        for a, b in zip(indices, indices[1:] + indices[:1]):
            key = tuple(sorted(((mesh.loops[a].vertex_index, *np.round(uv[a].uv[:], 7)),
                                (mesh.loops[b].vertex_index, *np.round(uv[b].uv[:], 7)))))
            if key in edge_owner:
                parents[find(face.index)] = find(edge_owner[key])
            else:
                edge_owner[key] = face.index
    return np.array([find(i) for i in range(len(parents))])


def region_uv(ob, region_id):
    region = attribute(ob.data, 'UV_region')
    loops = [li for f in ob.data.polygons if region[f.index] == region_id for li in f.loop_indices]
    uv = np.array([ob.data.uv_layers.active.data[li].uv[:] for li in loops])
    return loops, uv


def orientation(ob, region_id):
    loops, uv = region_uv(ob, region_id)
    points = np.array([ob.matrix_world @ ob.data.vertices[ob.data.loops[li].vertex_index].co for li in loops])
    up = points[:, 2]
    if np.ptp(up) <= 1e-12:
        raise ValueError('Region has no measurable world-Z up direction')
    grad = np.linalg.lstsq(np.c_[uv, np.ones(len(uv))], up, rcond=None)[0][:2]
    if np.linalg.norm(grad) < 1e-12:
        raise ValueError('Region has no measurable world-Z up direction')
    angle = math.degrees(math.atan2(float(grad[0]), float(grad[1])))
    return angle, 'world_Z'


def pack(objects):
    active(objects)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.reveal(select=True)
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=False, shape_method='AABB', scale=True,
                          margin_method='FRACTION', margin=2*PADDING/RESOLUTION)
    bpy.ops.object.mode_set(mode='OBJECT')
    # Explicit border inset; conservative doubled pack gap covers this uniform shrink.
    pad = PADDING / RESOLUTION
    for ob in objects:
        for corner in ob.data.uv_layers.active.data:
            corner.uv = (pad + (1-2*pad)*corner.uv.x, pad + (1-2*pad)*corner.uv.y)


def measure(entries):
    regions, boxes, colours = [], {}, {}
    for entry in entries:
        ob = bpy.context.scene.objects[entry['object']]
        region = attribute(ob.data, 'UV_region')
        labels = islands(ob.data)
        for label in np.unique(labels):
            if len(np.unique(region[labels == label])) != 1:
                raise ValueError('UV island mixes named regions')
        for record in entry['regions']:
            if len(np.unique(labels[region == record['id']])) != 1:
                raise ValueError('Construction region became multiple UV islands')
            _, uv = region_uv(ob, record['id'])
            if not np.isfinite(uv).all():
                raise ValueError('Nonfinite UV')
            angle, up_axis = orientation(ob, record['id'])
            if abs(angle) > .1:
                raise ValueError('Construction region not upright after packing')
            lower, upper = uv.min(0), uv.max(0)
            border = float(min(lower.min(), (1-upper).min()) * RESOLUTION)
            if border < PADDING - .001:
                raise ValueError('UV border below 40 pixels')
            boxes.setdefault(entry['texture_set'], []).append((lower, upper))
            colour_index = colours.get(entry['texture_set'], 0)
            colours[entry['texture_set']] = colour_index + 1
            regions.append({'object': ob.name, **record, 'texture_set': entry['texture_set'],
                            'uv_islands': 1, 'up_angle_degrees': angle, 'up_axis': up_axis, 'border_px': border,
                            'layout_colour_rgb': palette(colour_index),
                            'faces': int(np.sum(region == record['id']))})
        ob.data.calc_loop_triangles()
        for triangle in ob.data.loop_triangles:
            uv = np.array([ob.data.uv_layers.active.data[i].uv[:] for i in triangle.loops])
            area2 = float(np.linalg.det(np.array([uv[1]-uv[0], uv[2]-uv[0]])))
            if area2 <= 1e-14:
                raise ValueError('Flipped or zero-area UV triangle')
    gaps = {}
    for name, rects in boxes.items():
        distances = []
        for i, (lo, hi) in enumerate(rects):
            for other_lo, other_hi in rects[i+1:]:
                delta = np.maximum(0, np.maximum(lo-other_hi, other_lo-hi))
                distances.append(float(np.linalg.norm(delta)*RESOLUTION))
        gaps[name] = min(distances) if distances else None
        if distances and min(distances) < PADDING - .001:
            raise ValueError('Conservative island-box gap below 40 pixels')
    return regions, gaps


def palette(index):
    return ((index*67+85)%220+20, (index*113+45)%220+20, (index*37+140)%220+20)


def evidence(entries, out):
    sets = sorted({e['texture_set'] for e in entries})
    outputs = []
    for name in sets:
        selected = [e for e in entries if e['texture_set'] == name]
        ids = sorted({label for e in selected for label in e['material_ids'].values()})
        layout = np.zeros((RESOLUTION, RESOLUTION, 3), np.uint8)
        for index, label in enumerate(ids):
            mask = np.zeros((RESOLUTION, RESOLUTION), np.uint8)
            for entry in selected:
                ob = bpy.context.scene.objects[entry['object']]
                material = attribute(ob.data, 'Material_ID')
                accepted = [int(k) for k, value in entry['material_ids'].items() if value == label]
                mask |= HELPERS['raster'](ob.data, RESOLUTION, np.isin(material, accepted))
            safe = re.sub(r'[^A-Za-z0-9_-]', '_', label)
            path = out / f'{name}-ID-{index:02d}-{safe}.png'
            HELPERS['save_png'](path, np.repeat(mask[:, :, None], 3, axis=2))
            outputs.append(str(path))
            layout[mask > 0] = palette(index)
        path = out / f'{name}-layout-id.png'
        HELPERS['save_png'](path, layout)
        outputs.append(str(path))
        # Region layout uses the exact declared face membership, not projected reference colours.
        layout[:] = 0
        index = 0
        for entry in selected:
            ob = bpy.context.scene.objects[entry['object']]
            region = attribute(ob.data, 'UV_region')
            for record in entry['regions']:
                mask = HELPERS['raster'](ob.data, RESOLUTION, region == record['id'])
                layout[mask > 0] = palette(index)
                index += 1
        path = out / f'{name}-layout-regions.png'
        HELPERS['save_png'](path, layout)
        outputs.append(str(path))
    return outputs


def run(manifest, out):
    manifest = Path(manifest).resolve()
    manifest_sha256 = sha(manifest)
    plan = json.loads(manifest.read_text(encoding='utf-8'))
    source = (manifest.parent / plan['blend']).resolve()
    if sha(source) != plan['blend_sha256']:
        raise ValueError('Authored low source hash changed')
    out = Path(out).resolve()
    if out.exists() or source.is_relative_to(out):
        raise ValueError('Output must be a new directory separate from the authored source')
    bpy.ops.wm.open_mainfile(filepath=str(source))
    bpy.context.view_layer.update()
    entries = validate(plan)
    before = {entry['object']: snapshot(bpy.context.scene.objects[entry['object']]) for entry in entries}
    for entry in entries:
        ob = bpy.context.scene.objects[entry['object']]
        unwrap(ob, entry['regions'])
        ob.data.materials.clear()
        ob.data.materials.append(bpy.data.materials.get(entry['texture_set']) or bpy.data.materials.new(entry['texture_set']))
        for face in ob.data.polygons:
            face.material_index = 0
    for name in sorted({e['texture_set'] for e in entries}):
        pack([bpy.context.scene.objects[e['object']] for e in entries if e['texture_set'] == name])
    rows, gaps = measure(entries)
    after = {entry['object']: snapshot(bpy.context.scene.objects[entry['object']]) for entry in entries}
    if after != before:
        raise ValueError('Authored geometry, transforms, region membership or IDs changed')
    out.mkdir(parents=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    blend = out / 'low.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(blend), compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(blend))
    validate(plan)
    if {e['object']: snapshot(bpy.context.scene.objects[e['object']]) for e in entries} != before:
        raise ValueError('Saved low changed membership or geometry')
    rows, gaps = measure(entries)
    images = evidence(entries, out)
    if sha(source) != plan['blend_sha256'] or sha(manifest) != manifest_sha256:
        raise ValueError('Authored source or manifest changed during UV')
    report = {'status': 'pending', 'adapter_checks': 'pass', 'artistic_status': 'pending',
        'scope': 'Strict authored-region UV only; complete low/UV gates and visual review still required',
        'blend': str(blend), 'blend_sha256': sha(blend), 'source': str(source), 'source_sha256': sha(source),
        'manifest_sha256': manifest_sha256, 'resolution': RESOLUTION, 'padding_px': PADDING,
        'texture_sets': sorted({entry['texture_set'] for entry in entries}),
        'geometry_and_membership_unchanged': True, 'object_snapshots': before, 'regions': rows,
        'conservative_box_gap_px': gaps, 'flipped_triangles': 0, 'zero_area_triangles': 0,
        'exact_overlap': 'pending existing gate', 'stretch': 'pending existing gate',
        'self_intersections': 'pending existing gate', 'high_fidelity': 'pending existing gate',
        'images': [{'path': path, 'sha256': sha(path)} for path in images]}
    (out / 'report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    print(json.dumps(run(args.manifest, args.out), indent=2))
