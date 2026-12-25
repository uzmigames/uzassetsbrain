"""Split ONE rigged, painted creature mesh into the owner's delivery parts by its per-face region ID and export them.

Export step of the factory route (Docs/Production-Spec.md, route C step 9): the creature stays one mesh through the
whole chain; only the delivery is split, here, when the owner asked for parts. Run headless; the rig .blend is opened
read-only and never saved:

  blender -b --factory-startup --python-exit-code 2 --python export_split_regions_blender.py -- \
      --rig RIG.blend [--parts PARTS.json] --out OUT_DIR [--format fbx|glb|both] [--object MESH] [--name NAME] [--render]

Without --parts nothing is split: only the combined single mesh is exported, with the same preservation checks and
export conventions.

PARTS.json:
  {"name": "stylized knight",                      SKM name (SKM_<name>_<part>); --name overrides
   "id_attribute": "id_layer",                 INT face attribute of the low (part_low_uv_blender.py), or "material"
                                               to use the material slot name of each face as its label
   "legend": "id-manifest.json",               optional, relative to PARTS.json: layers[].id/name name the ID values
   "labels": {"0": "skin"},                    optional inline id -> name (wins over the legend)
   "parts": {"UpperBody": ["cloth_red", "steel"], "Head": ["skin", "eyes"], "Hair": ["hair"], "LowerBody": [...]}}
A label is a name (through legend/labels) or the integer ID itself.

Rules: every face goes to exactly one part (an unmapped label, a label mapped twice or an empty part fails before any
file is written). Each part is a copy of the source mesh with the other faces deleted: armature modifier and parent,
every vertex group and weight, UV maps, attributes and the corner normals of the source (re-set as custom normals,
so the border shading does not change); border vertices are duplicated, never moved. Unused material slots are dropped
per part. The combined single mesh (all faces) is exported too, for the monster delivery.

Export conventions are those of export_skm_blender.py: rest pose (pose channels cleared, constraints muted), armature
object named 'Armature', deform bones + root + ancestors (its export_bone_names), FBX for Unreal in centimetres with the
armature x100 applied and an identity root (root bone turned to +Y, roll 0), no embedded textures (the maps are
delivered by pack_textures.py / engine_check.py, which own sRGB and ORM). GLB in metres, +Y up, skinned, materials
and images from the node tree, as the glTF exporter packs them.

Writes OUT_DIR/SKM_<name>_<part>.{fbx,glb}, OUT_DIR/SKM_<name>.{fbx,glb} (combined), OUT_DIR/split-report.json (faces
per part and their sum against the source, per-label faces, material sections, vertex groups and weight sums,
measured vertex/UV/normal/weight preservation, file hashes, source hash before and after) and, with --render,
OUT_DIR/render-<part>.png (front orthographic Workbench view of each part, for the board).
"""
import argparse
import ast
import hashlib
import json
import math
import re
import struct
import sys
from pathlib import Path

SAFE = re.compile(r'^[A-Za-z][A-Za-z0-9_]{0,60}$')
ROOT = Path(__file__).resolve().parents[2]
TMP_FACE, TMP_VERT = '_split_orig_face', '_split_orig_vert'


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def exact_binds(path):
    """The inverse bind matrices of the GLB as exact rotations, each joint where it was; returns the largest change of an element. Blender keeps a bone
    that hangs almost straight down up to 4e-5 off a rotation, and delivery.cook_uzengine refused such a skin."""
    import numpy as np
    data, worst = bytearray(Path(path).read_bytes()), 0.0
    size = struct.unpack_from('<I', data, 12)[0]                   # the JSON chunk; the binary one follows it
    doc = json.loads(data[20:20 + size])
    for skin in doc.get('skins', []):
        accessor = doc['accessors'][skin['inverseBindMatrices']]
        at = 28 + size + doc['bufferViews'][accessor['bufferView']].get('byteOffset', 0) + accessor.get('byteOffset', 0)
        m = np.frombuffer(data, '<f4', 16 * accessor['count'], at).reshape(-1, 4, 4).astype(float).transpose(0, 2, 1)
        u, _, v = np.linalg.svd(m[:, :3, :3])
        exact, head = u @ v, -np.linalg.solve(m[:, :3, :3], m[:, :3, 3:])
        worst = max(worst, float(np.abs(exact - m[:, :3, :3]).max()))
        m[:, :3, :3], m[:, :3, 3:] = exact, -exact @ head
        data[at:at + 64 * len(m)] = m.transpose(0, 2, 1).astype('<f4').tobytes()
    Path(path).write_bytes(data)
    return worst


def load_export_bone_names():
    """The SKM exporter's bone policy, read without executing that script."""
    source = Path(__file__).resolve().parent / 'export_skm_blender.py'
    node = next(n for n in ast.parse(source.read_text(encoding='utf-8')).body
                if isinstance(n, ast.FunctionDef) and n.name == 'export_bone_names')
    scope = {}
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(source), 'exec'), scope)
    return scope['export_bone_names']


def label_names(spec, base):
    """ID value -> name from the legend file and the inline labels (inline wins)."""
    names = {}
    if spec.get('legend'):
        legend = json.loads((base / spec['legend']).read_text(encoding='utf-8'))
        for i, layer in enumerate(legend.get('layers', [])):
            names[int(layer.get('id', i))] = str(layer.get('name') or layer.get('colour'))
    for key, value in (spec.get('labels') or {}).items():
        names[int(key)] = str(value)
    return names


def resolve_parts(parts, face_labels, names=None):
    """Map every present face label to exactly one part.

    parts: {part: [label, ...]}; a label is an int ID or a name. face_labels: the distinct labels on the mesh (ints
    for an INT attribute, names for materials). names: ID -> name. Returns (label -> part, unused declared labels).
    Raises ValueError on an unsafe part name, an unknown name, a label mapped twice, an unmapped face label or an
    empty part."""
    names = names or {}
    if not isinstance(parts, dict) or not parts:
        raise ValueError('parts must be a non-empty {part: [labels]} object')
    by_name = {}
    for value, name in names.items():
        if name in by_name:
            raise ValueError(f'legend name {name!r} names two ID values')
        by_name[name] = value
    present = set(face_labels)
    owner, unused = {}, []
    for part, labels in parts.items():
        if not SAFE.fullmatch(part):
            raise ValueError(f'part name {part!r} is not a safe identifier')
        if not isinstance(labels, list) or not labels:
            raise ValueError(f'{part}: labels must be a non-empty list')
        for label in labels:
            key = label
            if isinstance(label, str) and label not in present:
                if label not in by_name:
                    raise ValueError(f'{part}: label {label!r} is not in the legend')
                key = by_name[label]
            if key in owner:
                raise ValueError(f'label {label!r} is mapped twice ({owner[key]} and {part})')
            owner[key] = part
            if key not in present:
                unused.append(label)
    unmapped = sorted(present - set(owner), key=str)
    if unmapped:
        shown = [f'{v} ({names[v]})' if v in names else str(v) for v in unmapped]
        raise ValueError('face labels mapped to no part: ' + ', '.join(shown))
    empty = [p for p in parts if not any(owner.get(l) == p for l in present)]
    if empty:
        raise ValueError('parts with no faces: ' + ', '.join(empty))
    return owner, unused


def main(argv):
    import bpy
    import bmesh
    import numpy as np
    from mathutils import Vector

    p = argparse.ArgumentParser(description='Split a rigged creature mesh by region ID and export the parts.')
    p.add_argument('--rig', required=True)
    p.add_argument('--parts', help='PARTS.json; without it only the combined mesh is exported (no split)')
    p.add_argument('--out', required=True)
    p.add_argument('--format', choices=('fbx', 'glb', 'both'), default='both')
    p.add_argument('--object', help='the mesh to split, when the armature drives several')
    p.add_argument('--name', help='SKM name; default PARTS.json name')
    p.add_argument('--render', action='store_true', help='front orthographic render of each part')
    a = p.parse_args(argv)

    rig, out = Path(a.rig).resolve(), Path(a.out).resolve()
    parts_path = Path(a.parts).resolve() if a.parts else None
    if not rig.is_file() or rig.suffix.lower() != '.blend':
        raise SystemExit(f'--rig must be a .blend file: {rig}')
    if rig.is_relative_to(ROOT / '_tmp'):
        raise SystemExit('the rig is in _tmp (scratch, deleted after each job): keep it with the character')
    if (out / 'split-report.json').exists():
        raise SystemExit(f'{out / "split-report.json"} exists: use a fresh output folder')
    spec = json.loads(parts_path.read_text(encoding='utf-8')) if parts_path else {}
    name = a.name or spec.get('name')
    if not name or not SAFE.fullmatch(name):
        raise SystemExit('a safe SKM name is required (--name or PARTS.json name)')
    # no split: the faces are labelled by their material slot only for the report's per-material counts
    attribute = spec.get('id_attribute', 'id_layer') if parts_path else 'material'
    names = label_names(spec, parts_path.parent) if parts_path else {}
    source_sha = sha(rig)

    bpy.ops.wm.open_mainfile(filepath=str(rig), load_ui=False)
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    candidates = [o for o in bpy.data.objects if o.type == 'MESH'
                  and any(m.type == 'ARMATURE' and m.object for m in o.modifiers)]
    if a.object:
        src = bpy.data.objects.get(a.object)
        if src not in candidates:
            raise SystemExit(f'{a.object}: not a mesh with an armature modifier')
    elif len(candidates) != 1:
        raise SystemExit('pass --object: skinned meshes are ' + ', '.join(o.name for o in candidates))
    else:
        src = candidates[0]
    arm = next(m.object for m in src.modifiers if m.type == 'ARMATURE' and m.object)
    me = src.data
    nf, nv, nl = len(me.polygons), len(me.vertices), len(me.loops)

    # per-face labels
    if attribute == 'material':
        slot_names = [m.name if m else '<none>' for m in me.materials] or ['<none>']
        idx = np.zeros(nf, np.int64); me.polygons.foreach_get('material_index', idx)
        face_label = np.array([slot_names[i] for i in idx], dtype=object)
    else:
        attr = me.attributes.get(attribute)
        if attr is None or attr.domain != 'FACE' or attr.data_type not in ('INT', 'INT8'):
            raise SystemExit(f'{src.name}: no integer face attribute {attribute!r}')
        face_label = np.zeros(nf, np.int64); attr.data.foreach_get('value', face_label)
    present = sorted(set(face_label.tolist()), key=str)
    owner, unused, part_names = {}, [], []
    if parts_path:
        try:
            owner, unused = resolve_parts(spec.get('parts'), present, names)
        except ValueError as exc:
            raise SystemExit(f'parts mapping refused: {exc}')
        part_names = list(spec['parts'])
    face_part = np.array([part_names.index(owner[l]) for l in face_label.tolist()] if parts_path else [], np.int64)

    # rest pose on the in-memory copy, as export_skm_blender.py
    for o in bpy.data.objects:
        if o.name == 'Armature' and o is not arm:
            o.name = 'Armature_unused'
    arm.name = 'Armature'
    arm.data.pose_position = 'REST'
    for pb in arm.pose.bones:
        pb.location = (0.0, 0.0, 0.0); pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.rotation_euler = (0.0, 0.0, 0.0); pb.rotation_axis_angle = (0.0, 0.0, 1.0, 0.0); pb.scale = (1.0, 1.0, 1.0)
        for c in pb.constraints:
            c.mute = True
    bpy.context.view_layer.update()

    # source data for the preservation checks
    me.attributes.new(TMP_FACE, 'INT', 'FACE').data.foreach_set('value', np.arange(nf, dtype=np.int32))
    me.attributes.new(TMP_VERT, 'INT', 'POINT').data.foreach_set('value', np.arange(nv, dtype=np.int32))
    src_co = np.zeros(nv * 3); me.vertices.foreach_get('co', src_co); src_co = src_co.reshape(-1, 3)
    src_nrm = np.zeros(nl * 3); me.corner_normals.foreach_get('vector', src_nrm); src_nrm = src_nrm.reshape(-1, 3)
    src_lv = np.zeros(nl, np.int64); me.loops.foreach_get('vertex_index', src_lv)
    src_start = np.zeros(nf, np.int64); me.polygons.foreach_get('loop_start', src_start)
    src_uv = {}
    for layer in me.uv_layers:
        buf = np.zeros(nl * 2); layer.data.foreach_get('uv', buf); src_uv[layer.name] = buf.reshape(-1, 2)
    groups = [g.name for g in src.vertex_groups]
    src_w = [tuple(sorted((g.group, g.weight) for g in v.groups)) for v in me.vertices]

    def weight_sums(weights):
        sums = {}
        for row in weights:
            for gi, w in row:
                sums[groups[gi]] = sums.get(groups[gi], 0.0) + w
        return sums

    def drop_unused_slots(mesh):
        mi = np.zeros(len(mesh.polygons), np.int64); mesh.polygons.foreach_get('material_index', mi)
        used = sorted(set(mi.tolist()))
        mats = [mesh.materials[i] if i < len(mesh.materials) else None for i in used]
        remap = np.zeros(max(used) + 1 if used else 1, np.int64); remap[used] = np.arange(len(used))
        mesh.materials.clear()
        for m in mats:
            mesh.materials.append(m)
        mesh.polygons.foreach_set('material_index', remap[mi].astype(np.int32))
        return [{'material': m.name if m else None, 'faces': int((remap[mi] == i).sum())} for i, m in enumerate(mats)]

    def measure(obj):
        mesh = obj.data
        pf, pv, pl = len(mesh.polygons), len(mesh.vertices), len(mesh.loops)
        of = np.zeros(pf, np.int64); mesh.attributes[TMP_FACE].data.foreach_get('value', of)
        ov = np.zeros(pv, np.int64); mesh.attributes[TMP_VERT].data.foreach_get('value', ov)
        start = np.zeros(pf, np.int64); mesh.polygons.foreach_get('loop_start', start)
        total = np.zeros(pf, np.int64); mesh.polygons.foreach_get('loop_total', total)
        offset = np.arange(pl) - np.repeat(start, total)
        orig_loop = np.repeat(src_start[of], total) + offset
        lv = np.zeros(pl, np.int64); mesh.loops.foreach_get('vertex_index', lv)
        if not np.array_equal(ov[lv], src_lv[orig_loop]):
            raise SystemExit(f'{obj.name}: corner order changed during the split')
        return mesh, of, ov, orig_loop

    # parts: a copy of the source each, other faces deleted (border vertices duplicated, never moved)
    coll = bpy.context.scene.collection
    exports, report_parts, failures = {}, {}, []
    for pi, part in enumerate(part_names):
        obj = src.copy(); obj.data = me.copy(); obj.name = obj.data.name = f'SKM_{name}_{part}'
        coll.objects.link(obj)
        bm = bmesh.new(); bm.from_mesh(obj.data); bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if face_part[f.index] != pi], context='FACES')
        bm.to_mesh(obj.data); bm.free()
        mesh, of, ov, orig_loop = measure(obj)
        mesh.normals_split_custom_set(src_nrm[orig_loop].tolist())
        exports[part] = obj
    combined = src
    combined.name = f'SKM_{name}'
    exports_all = dict(exports); exports_all['_combined'] = combined

    seen = np.zeros(nf, np.int64)
    vert_use = np.zeros(nv, np.int64)
    for key, obj in exports_all.items():
        mesh, of, ov, orig_loop = measure(obj)
        sections = drop_unused_slots(mesh)
        nrm = np.zeros(len(mesh.loops) * 3); mesh.corner_normals.foreach_get('vector', nrm); nrm = nrm.reshape(-1, 3)
        cos = np.clip((nrm * src_nrm[orig_loop]).sum(1), -1.0, 1.0)
        co = np.zeros(len(mesh.vertices) * 3); mesh.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
        uv_delta = 0.0
        for layer_name, src_layer in src_uv.items():
            layer = mesh.uv_layers.get(layer_name)
            if layer is None:
                failures.append(f'{obj.name}: UV map {layer_name} lost'); continue
            buf = np.zeros(len(mesh.loops) * 2); layer.data.foreach_get('uv', buf)
            uv_delta = max(uv_delta, float(np.abs(buf.reshape(-1, 2) - src_layer[orig_loop]).max(initial=0.0)))
        weights = [tuple(sorted((g.group, g.weight) for g in v.groups)) for v in mesh.vertices]
        mismatch = sum(1 for i, row in enumerate(weights) if row != src_w[ov[i]])
        sums = weight_sums(weights)
        expected = weight_sums([src_w[i] for i in ov])
        entry = {
            'object': obj.name, 'faces': len(mesh.polygons), 'vertices': len(mesh.vertices),
            'tris': int(sum(len(f.vertices) - 2 for f in mesh.polygons)),
            'faces_per_label': {str(l): int((face_label[of] == l).sum()) for l in sorted(set(face_label[of].tolist()), key=str)},
            'material_sections': sections,
            'vertex_groups': len(obj.vertex_groups), 'vertex_groups_source': len(groups),
            'armature_modifier': [m.object.name for m in obj.modifiers if m.type == 'ARMATURE' and m.object],
            'parent': obj.parent.name if obj.parent else None,
            'weight_sums': {g: round(w, 6) for g, w in sorted(sums.items()) if w},
            'weight_sum_total': round(sum(sums.values()), 6),
            'weight_sums_match_source_vertices': all(abs(sums.get(g, 0) - w) <= 1e-6 for g, w in expected.items()),
            'weight_mismatched_vertices': mismatch,
            'max_vertex_move_m': float(np.abs(co - src_co[ov]).max(initial=0.0)),
            'max_uv_delta': uv_delta,
            'max_normal_angle_deg': float(np.degrees(np.arccos(cos.min(initial=1.0)))),
            'uv_maps': [l.name for l in mesh.uv_layers]}
        if key != '_combined':
            np.add.at(seen, of, 1); np.add.at(vert_use, ov, 1)
            entry['labels'] = spec['parts'][key]
        if entry['vertex_groups'] != len(groups) or mismatch or not entry['weight_sums_match_source_vertices']:
            failures.append(f'{obj.name}: vertex groups or weights changed')
        if entry['max_vertex_move_m'] > 0.0:
            failures.append(f'{obj.name}: vertices moved by {entry["max_vertex_move_m"]} m')
        if uv_delta > 1e-6:
            failures.append(f'{obj.name}: UVs changed by {uv_delta}')
        if entry['max_normal_angle_deg'] > 0.5:
            failures.append(f'{obj.name}: corner normals changed by {entry["max_normal_angle_deg"]:.3f} deg')
        if entry['armature_modifier'] != [arm.name] or obj.parent != src.parent:
            failures.append(f'{obj.name}: armature binding changed')
        report_parts[key] = entry
    if part_names and not (seen == 1).all():
        failures.append(f'faces not in exactly one part: {int((seen != 1).sum())}')
    for obj in exports_all.values():
        for attr_name in (TMP_FACE, TMP_VERT):
            obj.data.attributes.remove(obj.data.attributes[attr_name])
    combined_entry = report_parts.pop('_combined')
    report = {'schema': 'split-regions-v1', 'status': 'fail', 'name': name, 'split': bool(part_names),
              'source_blend': str(rig), 'source_sha256_before': source_sha,
              'parts_spec': str(parts_path) if parts_path else None,
              'parts_spec_sha256': sha(parts_path) if parts_path else None, 'mesh': src.data.name, 'armature': arm.name,
              'id_attribute': attribute, 'label_names': {str(k): v for k, v in sorted(names.items())},
              'labels_present': [str(l) for l in present], 'declared_labels_absent': [str(l) for l in unused],
              'faces_source': nf, 'faces_parts_sum': int(sum(e['faces'] for e in report_parts.values())),
              'every_face_in_exactly_one_part': bool((seen == 1).all()) if part_names else None,
              'border_vertices_duplicated': int((vert_use > 1).sum()),
              'parts': report_parts, 'combined': combined_entry, 'failures': failures}
    if (part_names and report['faces_parts_sum'] != nf) or combined_entry['faces'] != nf:
        failures.append('face sum of the parts differs from the source')
    out.mkdir(parents=True, exist_ok=True)
    if failures:
        report['failures'] = failures
        (out / 'split-report.json').write_text(json.dumps(report, indent=1), encoding='utf-8')
        raise SystemExit('split refused: ' + '; '.join(failures))

    # bone policy of the SKM exporter, shared by both formats
    export_bone_names = load_export_bone_names()
    selected_bones = export_bone_names(arm.data.bones, [])
    if 'root' in arm.data.bones and any('root' in o.vertex_groups and any(
            g.group == o.vertex_groups['root'].index and g.weight > 0 for v in o.data.vertices for g in v.groups)
            for o in exports_all.values()):
        raise SystemExit('root bone carries skin weights')
    for b in arm.data.bones:
        b.use_deform = b.name in selected_bones
    report['bones_exported'] = sorted(selected_bones)

    def select(obj):
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        for o in (arm, obj):
            o.hide_set(False); o.hide_viewport = False; o.hide_select = False; o.select_set(True)
        bpy.context.view_layer.objects.active = arm

    files = {k: {} for k in list(exports) + ['_combined']}

    if a.render:
        scene = bpy.context.scene
        scene.render.engine = 'BLENDER_WORKBENCH'
        scene.display.shading.light = 'STUDIO'
        scene.display.shading.color_type = 'TEXTURE'
        scene.render.resolution_x = scene.render.resolution_y = 1024
        scene.render.film_transparent = False
        if scene.world is None:
            scene.world = bpy.data.worlds.new('SplitBoard')
        scene.world.color = (0.55, 0.55, 0.55)   # light-grey board background
        scene.render.image_settings.file_format = 'PNG'
        cam = bpy.data.objects.new('SplitFrontCam', bpy.data.cameras.new('SplitFrontCam'))
        coll.objects.link(cam); scene.camera = cam
        cam.data.type = 'ORTHO'; cam.rotation_euler = (math.pi / 2, 0.0, 0.0)
        hidden = {o: o.hide_render for o in scene.objects}
        for part, obj in exports.items():
            for o in scene.objects:
                o.hide_render = o not in (obj, arm, cam)
            pts = [obj.matrix_world @ v.co for v in obj.data.vertices]   # bound_box is stale after the split
            lo = Vector([min(q[i] for q in pts) for i in range(3)]); hi = Vector([max(q[i] for q in pts) for i in range(3)])
            centre = (lo + hi) / 2
            cam.data.ortho_scale = max(hi.x - lo.x, hi.z - lo.z) * 1.15 or 1.0
            cam.location = (centre.x, lo.y - 10.0, centre.z)
            cam.data.clip_end = (hi.y - lo.y) + 20.0
            path = out / f'render-{part}.png'
            scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
            files[part]['render'] = {'path': path.name, 'sha256': sha(path)}
        for o, h in hidden.items():
            o.hide_render = h

    if a.format in ('glb', 'both'):   # metres, +Y up
        for key, obj in list(exports.items()) + [('_combined', combined)]:
            select(obj)
            path = out / f'{obj.name}.glb'
            bpy.ops.export_scene.gltf(filepath=str(path), export_format='GLB', use_selection=True,
                                      export_skins=True, export_def_bones=True, export_animations=False,
                                      export_apply=False, export_yup=True, export_normals=True,
                                      export_texcoords=True, export_materials='EXPORT')
            exact_binds(path)
            files[key]['glb'] = {'path': path.name, 'sha256': sha(path)}

    if a.format in ('fbx', 'both'):   # Unreal: centimetres, identity root (export_skm_blender.py)
        if 'root' in arm.data.bones:
            select(arm)
            bpy.ops.object.mode_set(mode='EDIT')
            rb = arm.data.edit_bones['root']
            rb.tail = rb.head + Vector((0.0, rb.length, 0.0)); rb.roll = 0.0
            bpy.ops.object.mode_set(mode='OBJECT')
        else:
            report['fbx_warning'] = 'no root bone: Unreal folds the armature scale and orientation into the top bone'
        for o in (arm, *exports_all.values()):
            o.hide_set(False); o.hide_viewport = False; o.hide_select = False
        bpy.context.scene.unit_settings.scale_length = 0.01
        arm.scale = (100.0, 100.0, 100.0)
        bpy.context.view_layer.update()
        for o in bpy.context.view_layer.objects:
            o.select_set(o == arm or o in exports_all.values())
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        for key, obj in list(exports.items()) + [('_combined', combined)]:
            select(obj)
            path = out / f'{obj.name}.fbx'
            bpy.ops.export_scene.fbx(
                filepath=str(path), use_selection=True, object_types={'ARMATURE', 'MESH'},
                add_leaf_bones=False, use_armature_deform_only=True,
                primary_bone_axis='Y', secondary_bone_axis='X',
                apply_scale_options='FBX_SCALE_UNITS', bake_anim=False,
                mesh_smooth_type='FACE', use_tspace=False, use_mesh_modifiers=False,
                path_mode='STRIP', embed_textures=False)
            files[key]['fbx'] = {'path': path.name, 'sha256': sha(path)}
        report['fbx_units'] = 'cm (scene unit scale 0.01, armature x100 applied), root bone identity'

    for key, entry in files.items():
        (report['combined'] if key == '_combined' else report['parts'][key])['files'] = entry
    report['source_sha256_after'] = sha(rig)
    report['source_unchanged'] = report['source_sha256_after'] == source_sha
    report['status'] = 'pass' if report['source_unchanged'] else 'fail'
    if not report['source_unchanged']:
        report['failures'].append('source blend changed during the export')
    (out / 'split-report.json').write_text(json.dumps(report, indent=1), encoding='utf-8')
    print('SPLIT_REGIONS', report['status'], json.dumps({p: e['faces'] for p, e in report['parts'].items()}),
          'sum', report['faces_parts_sum'], 'of', nf)
    if report['status'] != 'pass':
        raise SystemExit(1)


if __name__ == '__main__':
    main(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
