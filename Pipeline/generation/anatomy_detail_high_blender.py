"""Extract donor eyes/teeth/hands or construct an unfitted reusable human nail plate.

Run headless Blender. Sources preserve donor coordinates, UVs and materials;
fit and artistic acceptance are explicitly pending.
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
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'Pipeline/generation'))
from part_high_import_blender import geometry_digest, points, VIEWS, standard


def nail_plate():
    # Rounded rectangle perimeter, convex across width, slightly domed lengthwise.
    vertices, faces = [], []
    segments, rings = 64, 16
    vertices.append((0, -0.0018, 0))
    for ring in range(1, rings + 1):
        r = ring / rings
        for i in range(segments):
            t = 2 * math.pi * i / segments
            x = 0.005 * r * math.copysign(abs(math.cos(t)) ** 0.65, math.cos(t))
            z = 0.006 * r * math.copysign(abs(math.sin(t)) ** 0.65, math.sin(t))
            y = -0.0018 * (1 - (x / 0.005) ** 2) - 0.00025 * (1 - (z / 0.006) ** 2)
            vertices.append((x, y, z))
    vertices[0] = (0, -0.00205, 0)
    for i in range(segments):
        faces.append((0, 1 + i, 1 + (i + 1) % segments))
    for ring in range(rings - 1):
        a, b = 1 + ring * segments, 1 + (ring + 1) * segments
        for i in range(segments):
            j = (i + 1) % segments
            faces.append((a + i, b + i, b + j, a + j))
    mesh = bpy.data.meshes.new('ReusableNailPlate')
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    ob = bpy.data.objects.new('NailPlate_Unfitted', mesh)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    solid = ob.modifiers.new('Plate thickness', 'SOLIDIFY')
    solid.thickness = 0.00035
    solid.offset = -1
    bevel = ob.modifiers.new('Rounded rim', 'BEVEL')
    bevel.width = 0.00012
    bevel.segments = 3
    bevel.limit_method = 'ANGLE'
    for modifier in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    for polygon in ob.data.polygons:
        polygon.use_smooth = True
    material = bpy.data.materials.new('Nails_Authoring')
    material.use_nodes = True
    ob.data.materials.append(material)
    return ob


def donor_hands(donor, forearm_m=0.08, body='Body'):
    """Both donor hands with a forearm stub, cut from the donor body in its rest pose, as one object Mesh_0.

    Per side, a vertex is kept when it lies past the plane forearm_m before the wrist (hand_<s> head) along the
    elbow-to-wrist axis, near that axis (6 cm on the forearm, 15 cm on the hand) and on that side of the body.
    Faces keep only when all their vertices are kept. Coordinates, UVs, materials and vertex groups are the
    donor's; nothing is moved, scaled or mirrored."""
    with bpy.data.libraries.load(str(Path(donor).resolve()), link=False) as (source, target):
        if body not in source.objects:
            raise ValueError(f'Donor lacks exact object {body}')
        target.objects = list(source.objects)
    for ob in target.objects:
        if ob is not None:
            bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.update()
    ob = bpy.data.objects[body]
    rig = ob.parent if ob.parent and ob.parent.type == 'ARMATURE' else next(
        (o for o in bpy.data.objects if o.type == 'ARMATURE'), None)
    if ob.type != 'MESH' or rig is None:
        raise ValueError('Donor body mesh and armature required')
    world = np.array(ob.matrix_world)
    co = np.empty(len(ob.data.vertices) * 3)
    ob.data.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3) @ world[:3, :3].T + world[:3, 3]
    keep = np.zeros(len(co), bool)
    sides = {}
    for side, sign in (('l', 1), ('r', -1)):
        bones = rig.data.bones
        if f'hand_{side}' not in bones or f'lowerarm_{side}' not in bones:
            raise ValueError(f'Donor rig lacks hand_{side}/lowerarm_{side}')
        wrist = np.array(rig.matrix_world @ bones[f'hand_{side}'].head_local)
        elbow = np.array(rig.matrix_world @ bones[f'lowerarm_{side}'].head_local)
        axis = (wrist - elbow) / np.linalg.norm(wrist - elbow)
        rel = co - wrist
        t = rel @ axis
        radial = np.linalg.norm(rel - np.outer(t, axis), axis=1)
        mask = (t > -forearm_m) & (co[:, 0] * sign > 0) & (radial < np.where(t < 0, 0.06, 0.15))
        keep |= mask
        tip = bones.get(f'middle_03_{side}')
        sides[side] = {'wrist_m': wrist.tolist(), 'elbow_m': elbow.tolist(), 'axis': axis.tolist(),
                       'middle_tip_m': list(rig.matrix_world @ tip.tail_local) if tip else None,
                       'vertices': int(mask.sum()), 'forearm_stub_m': forearm_m}
    hands = ob.copy()
    hands.data = ob.data.copy()
    bpy.context.collection.objects.link(hands)
    hands.parent = None
    hands.matrix_world = ob.matrix_world.copy()
    for modifier in list(hands.modifiers):
        hands.modifiers.remove(modifier)
    bm = bmesh.new()
    bm.from_mesh(hands.data)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if any(not keep[v.index] for v in f.verts)], context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.to_mesh(hands.data)
    bm.free()
    for other in [o for o in bpy.data.objects if o is not hands]:
        bpy.data.objects.remove(other, do_unlink=True)
    hands.name = 'Mesh_0'
    hands.data.name = 'Mesh_0'
    for side in sides:
        sign = 1 if side == 'l' else -1
        sides[side]['vertices_kept'] = sum(1 for v in hands.data.vertices if v.co.x * sign > 0)
        if sides[side]['middle_tip_m']:
            sides[side]['wrist_to_middle_tip_m'] = float(np.linalg.norm(
                np.array(sides[side]['middle_tip_m']) - np.array(sides[side]['wrist_m'])))
    return hands, sides


def donor_region(donor, region):
    """A face subset of a registered source high (object Mesh_0), in its own coordinates: the faces whose vertices all
    satisfy the region rule at the rule's world placement. Rule (JSON): matrix_world (4x4 placement the limits are
    measured at), y_min, and a z limit per x given as edge_x / edge_z (interpolated) plus tuck_m. Nothing is moved,
    scaled or added; coordinates, UVs and materials are the donor's."""
    rule = json.loads(Path(region).read_text(encoding='utf-8'))
    with bpy.data.libraries.load(str(Path(donor).resolve()), link=False) as (source, target):
        if 'Mesh_0' not in source.objects:
            raise ValueError('Region donor lacks object Mesh_0')
        target.objects = ['Mesh_0']
    ob = target.objects[0]
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.update()
    co = np.empty(len(ob.data.vertices) * 3)
    ob.data.vertices.foreach_get('co', co)
    local = co.reshape(-1, 3)
    placement = np.array(rule['matrix_world'])       # the object's world matrix at which the limits were measured
    world = local @ placement[:3, :3].T + placement[:3, 3]
    limit = np.interp(world[:, 0], rule['edge_x'], rule['edge_z']) + rule['tuck_m']
    keep = (world[:, 2] <= limit) & (world[:, 1] >= rule['y_min'])
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.verts.ensure_lookup_table()
    removed = [f for f in bm.faces if any(not keep[v.index] for v in f.verts)]
    bmesh.ops.delete(bm, geom=removed, context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()
    return ob, {'rule': rule, 'faces_removed': len(removed), 'faces_kept': len(ob.data.polygons)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kind', choices=['eyes', 'teeth', 'nails', 'hands', 'region'], required=True)
    parser.add_argument('--forearm-m', type=float, default=0.08, help='hands: forearm stub kept before the wrist')
    parser.add_argument('--region', help='region: JSON rule for a face subset of the donor source high')
    parser.add_argument('--donor')
    parser.add_argument('--out', required=True)
    parser.add_argument('--name', required=True)
    parser.add_argument('--image', required=True)
    a = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    if Path(a.name).name != a.name or a.name in ('.', '..'):
        parser.error('name must be a filename stem')
    if not Path(a.image).is_file():
        parser.error('Reference image missing')
    if a.kind != 'nails' and (not a.donor or not Path(a.donor).is_file()):
        parser.error('eyes/teeth/hands require an existing donor blend')
    out = Path(a.out).resolve()
    high, review = out / 'high', out / 'review'
    blend = high / f'{a.name}.blend'
    if blend.exists() or (high / 'import-report.json').exists():
        raise FileExistsError('Output exists; use a new directory')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    donor_hash = None
    hands = None
    if a.kind == 'nails':
        ob = nail_plate()
    elif a.kind == 'hands':
        donor_hash = hashlib.sha256(Path(a.donor).read_bytes()).hexdigest()
        ob, hands = donor_hands(a.donor, a.forearm_m)
    elif a.kind == 'region':
        if not a.region or not Path(a.region).is_file():
            parser.error('region requires --region JSON')
        donor_hash = hashlib.sha256(Path(a.donor).read_bytes()).hexdigest()
        ob, hands = donor_region(a.donor, a.region)
    else:
        donor_hash = hashlib.sha256(Path(a.donor).read_bytes()).hexdigest()
        wanted = a.kind.title()
        with bpy.data.libraries.load(str(Path(a.donor).resolve()), link=False) as (source, target):
            if wanted not in source.objects:
                raise ValueError(f'Donor lacks exact object {wanted}; available: {source.objects}')
            target.objects = [wanted]
        ob = target.objects[0]
        if ob.type != 'MESH' or not len(ob.data.vertices):
            raise ValueError('Donor component is not a nonempty mesh')
        bpy.context.collection.objects.link(ob)
        bpy.context.view_layer.update()
        world = ob.matrix_world.copy()
        ob.parent = None
        ob.matrix_world = world
        # Source is an unposed authoring mesh; armature binding is a later stage.
        for modifier in list(ob.modifiers):
            if modifier.type == 'ARMATURE':
                ob.modifiers.remove(modifier)
    before = geometry_digest(ob)
    material_names = [m.name if m else None for m in ob.data.materials]
    vertices = points([ob])
    if not np.isfinite(vertices).all():
        raise ValueError('Nonfinite source coordinates')
    center = Vector((vertices.min(0) + vertices.max(0)) / 2)
    size = float(np.max(vertices.max(0) - vertices.min(0)))
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1
    camera = bpy.data.objects.new('AnatomyReviewCamera', bpy.data.cameras.new('AnatomyReviewCamera'))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.type = 'ORTHO'
    camera.data.clip_start = 0.001
    evidence = standard.apply(ROOT / 'Pipeline/render/Render-Comparison-Standard.json', preset='ref_match')
    device = standard.use_gpu(scene)
    clay = bpy.data.materials.new('Review neutral clay')
    clay.use_nodes = True
    shader = clay.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (0.38, 0.38, 0.38, 1)
    shader.inputs['Roughness'].default_value = 0.6
    high.mkdir(parents=True, exist_ok=True)
    review.mkdir(parents=True, exist_ok=True)
    renders = {}
    scene.view_layers[0].material_override = clay
    for view, direction in VIEWS.items():
        camera.location = center + Vector(direction).normalized() * max(size * 4, 1)
        camera.rotation_euler = (center - camera.location).to_track_quat('-Z', 'Y').to_euler()
        projected = vertices @ np.asarray(camera.rotation_euler.to_matrix())
        extent = projected.max(0) - projected.min(0)
        aspect = scene.render.resolution_x / scene.render.resolution_y
        camera.data.ortho_scale = max(float(extent[1]), float(extent[0]) / aspect) / 0.9
        path = review / f'clay-{view}.png'
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        renders[view] = {'render': str(path), 'image': str(Path(a.image).resolve()) if view == 'front' else None}
    scene.view_layers[0].material_override = None
    if geometry_digest(ob) != before or material_names != [m.name if m else None for m in ob.data.materials]:
        raise RuntimeError('Source geometry, UVs or materials changed during review')
    if donor_hash and hashlib.sha256(Path(a.donor).read_bytes()).hexdigest() != donor_hash:
        raise RuntimeError('Donor changed during extraction')
    bpy.ops.wm.save_as_mainfile(filepath=str(blend), compress=True)
    report = {'status': 'pass', 'status_scope': 'Source extraction/construction and review images only',
              'artistic_status': 'pending', 'fit_status': 'pending', 'pivot_status': 'pending_fit',
              'kind': a.kind, 'blend': str(blend), 'donor': a.donor, 'donor_sha256': donor_hash,
              'components': [{'name': ob.name, 'vertices': len(ob.data.vertices),
                              'triangles': sum(len(p.vertices)-2 for p in ob.data.polygons),
                              'materials': material_names, 'local_geometry_uv_digest': before,
                              'material_faces': [{'index': i, 'name': name, 'polygons': sum(p.material_index == i for p in ob.data.polygons)} for i, name in enumerate(material_names)],
                              'face_attributes': [{'name': attr.name, 'type': attr.data_type, 'count': len(attr.data)} for attr in ob.data.attributes if attr.domain == 'FACE'],
                              'semantic_region_labels': 'No tooth/gum or corneal-shell semantic labels asserted'}],
              'bbox_m': {'min': vertices.min(0).tolist(), 'max': vertices.max(0).tolist()},
              'renders': renders, 'render_standard': evidence, 'device': device,
              'nail_instances': {'source': ob.name, 'required': [f'{side}_{digit}' for side in ['L', 'R']
                                 for digit in ['thumb', 'index', 'middle', 'ring', 'little']],
                                 'status': 'One reusable plate; ten fitted instances pending; dimensions provisional'}
                                if a.kind == 'nails' else None,
              'hands': hands if a.kind == 'hands' else None,
              'region': hands if a.kind == 'region' else None}
    (high / 'import-report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print('ANATOMY_DETAIL_HIGH', json.dumps({'blend': str(blend), 'kind': a.kind}))


if __name__ == '__main__':
    main()
