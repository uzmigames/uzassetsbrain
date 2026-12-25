"""Import an equipment GLB without anatomical normalization or mesh edits.

Run in headless Blender. Uniform size is provisional; fit, pivot and artistic
acceptance remain pending. The source keeps its mesh components and materials.
Reference/render boards are assembled by the system-Python generation wrapper.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'Pipeline' / 'render'))
sys.path.insert(0, str(ROOT / 'Pipeline' / 'qa'))
import blender_render_standard as standard
from construction_counts_blender import construction_counts  # noqa: E402  (counts in every import report)

VIEWS = {'front': (0, -1, 0), 'back': (0, 1, 0), 'side': (1, 0, 0),
         'three_quarter': (1, -1, 0)}


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--glb', required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--name', required=True)
    parser.add_argument('--height-m', required=True, type=float)
    parser.add_argument('--images', required=True, nargs='+')
    parser.add_argument('--views', required=True, nargs='+', choices=VIEWS)
    parser.add_argument('--mirror-pair', action='store_true')
    parser.add_argument('--preserve-transform', action='store_true',
                        help='an authored GLB already in its metre coordinates: no recentring or rescaling')
    parser.add_argument('--details', type=json.loads, default=[],
                        help='JSON list of close views: name, azimuth, elevation, width_m, at [x, y, z]')
    parser.add_argument('--count-triangles', type=int, default=0,
                        help='take the construction counts on a decimated copy of about this many triangles (0: the full mesh)')
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    a = parser.parse_args(argv)
    if not math.isfinite(a.height_m) or a.height_m <= 0:
        parser.error('height-m must be finite and positive')
    if not 1 <= len(a.images) <= 4 or len(a.images) != len(a.views):
        parser.error('Provide 1-4 images and the same number of views')
    if len(set(a.views)) != len(a.views):
        parser.error('Views must be distinct')
    if Path(a.name).name != a.name or a.name in ('.', '..'):
        parser.error('name must be a filename stem')
    for path in [a.glb, *a.images]:
        if not Path(path).is_file():
            parser.error(f'Missing input: {path}')
    return a


def counted(meshes, triangles=0):
    """construction_counts of the meshes; with `triangles`, of a decimated copy of a heavier high (one level cut of a
    2.9 M triangle high takes 30 s). The high itself is not touched and the report says what was measured."""
    total = sum(len(p.vertices) - 2 for ob in meshes for p in ob.data.polygons)
    if not triangles or total <= triangles:
        return construction_counts(meshes)
    copies = []
    for ob in meshes:
        copy = ob.copy()
        copy.data = ob.data.copy()
        bpy.context.scene.collection.objects.link(copy)
        copy.modifiers.new('count_copy', 'DECIMATE').ratio = triangles / total
        copies.append(copy)
    graph = bpy.context.evaluated_depsgraph_get()
    for copy in copies:
        light = bpy.data.meshes.new_from_object(copy.evaluated_get(graph))
        copy.modifiers.clear()
        copy.data = light
    bpy.context.view_layer.update()
    counts = construction_counts(copies)
    counts['measured_on'] = {'what': 'decimated copy, used for the counts only; the high is whole',
                             'triangles': sum(len(p.vertices) - 2 for ob in copies for p in ob.data.polygons),
                             'high_triangles': total}
    for copy in copies:
        bpy.data.objects.remove(copy)
    return counts


def points(meshes):
    arrays = []
    for ob in meshes:
        vertices = np.empty(len(ob.data.vertices) * 3, dtype=np.float64)
        ob.data.vertices.foreach_get('co', vertices)
        vertices = vertices.reshape(-1, 3)
        matrix = np.asarray(ob.matrix_world, dtype=np.float64)
        arrays.append(vertices @ matrix[:3, :3].T + matrix[:3, 3])
    return np.concatenate(arrays)


def geometry_digest(ob):
    digest = hashlib.sha256()
    for collection, attr, count, dtype in (
        (ob.data.vertices, 'co', len(ob.data.vertices) * 3, np.float32),
        (ob.data.loops, 'vertex_index', len(ob.data.loops), np.int32),
        (ob.data.polygons, 'material_index', len(ob.data.polygons), np.int32),
    ):
        values = np.empty(count, dtype=dtype)
        collection.foreach_get(attr, values)
        digest.update(values.tobytes())
    for uv in ob.data.uv_layers:
        values = np.empty(len(uv.data) * 2, dtype=np.float32)
        uv.data.foreach_get('uv', values)
        digest.update(values.tobytes())
    return digest.hexdigest()


def frame(camera, direction, vertices, height, scene):
    camera.location = Vector(direction).normalized() * max(height * 4, 2)
    camera.rotation_euler = (-camera.location).to_track_quat('-Z', 'Y').to_euler()
    rotation = np.asarray(camera.rotation_euler.to_matrix())
    projected = vertices @ rotation
    lower, upper = projected.min(0), projected.max(0)
    extent = upper - lower
    center = (lower + upper) / 2
    camera.location += Vector(rotation @ np.array((center[0], center[1], 0)))
    aspect = scene.render.resolution_x / scene.render.resolution_y
    camera.data.ortho_scale = max(float(extent[1]), float(extent[0]) / aspect) / 0.9
    camera.data.clip_end = max(height * 20, 100)


def look(camera, detail):
    """Close view: azimuth 0 is the front (-Y), 90 the +X side; width_m is the width of the picture."""
    azimuth, elevation = math.radians(detail['azimuth']), math.radians(detail['elevation'])
    direction = Vector((math.sin(azimuth) * math.cos(elevation), -math.cos(azimuth) * math.cos(elevation),
                        math.sin(elevation)))
    camera.location = Vector(detail['at']) + direction * max(detail['width_m'] * 8, 2)
    camera.rotation_euler = (-direction).to_track_quat('-Z', 'Y').to_euler()
    camera.data.ortho_scale = detail['width_m']


def mirror_pair(meshes):
    """Keep original components and derive reflected counterparts with real winding."""
    original = points(meshes)
    width = float(original[:, 0].max() - original[:, 0].min())
    offset = width / 2 + max(width * 0.1, 0.01)
    reflection = Matrix.Diagonal((-1, 1, 1, 1))
    rights = []
    pairs = []
    for left in meshes:
        world = left.matrix_world.copy()
        left.parent = None
        left.matrix_world = Matrix.Translation((-offset, 0, 0)) @ world
        left.name = f'Left__{left.name}'
        right = left.copy()
        right.data = left.data.copy()
        right.name = left.name.replace('Left__', 'Right__', 1)
        bpy.context.scene.collection.objects.link(right)
        right.matrix_world = world
        right.data.transform(world.inverted() @ reflection @ left.matrix_world)
        right.data.flip_normals()
        if right.data.has_custom_normals:
            right.data.normals_split_custom_set([(0, 0, 0)] * len(right.data.loops))
        right.data.update()
        rights.append(right)
        pairs.append({'left': left.name, 'right': right.name})
    bpy.context.view_layer.update()
    expected = points(meshes) * np.array((-1, 1, 1))
    error = float(np.max(np.abs(points(rights) - expected)))
    if error > 1e-6:
        raise RuntimeError(f'Reflection preservation failed: {error}')
    return meshes + rights, {'pairs': pairs, 'axis': 'world X',
                            'orientation_status': 'provisional imported axis; anatomical fit pending',
                            'winding_reversed': True, 'normals_recalculated': True,
                            'max_world_reflection_error_m': error, 'display_offset_m': offset}


def main():
    a = arguments()
    out = Path(a.out).resolve()
    high, review = out / 'high', out / 'review'
    blend = high / f'{a.name}.blend'
    if blend.exists() or (high / 'import-report.json').exists():
        raise FileExistsError('Existing import output; use a new attempt directory')
    high.mkdir(parents=True, exist_ok=True)
    review.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.import_scene.gltf(filepath=str(Path(a.glb).resolve()))
    imported = list(bpy.context.scene.objects)
    meshes = [ob for ob in imported if ob.type == 'MESH' and len(ob.data.vertices)]
    if not meshes:
        raise ValueError('GLB has no nonempty meshes')
    before = {ob.name: geometry_digest(ob) for ob in meshes}
    raw = points(meshes)
    if not np.isfinite(raw).all():
        raise ValueError('Nonfinite geometry')
    lo, hi = raw.min(0), raw.max(0)
    if hi[2] - lo[2] <= 1e-8:
        raise ValueError('Cannot normalize zero height')
    if a.preserve_transform:                     # authored in the shared metre frame: keep every world position
        scale, center = 1.0, np.zeros(3)
        a.height_m = float(hi[2] - lo[2])        # framing follows the actual bounds
        transform = Matrix.Identity(4)
    else:
        scale = a.height_m / float(hi[2] - lo[2])
        center = (lo + hi) / 2
        transform = Matrix.Scale(scale, 4) @ Matrix.Translation(Vector(-center))
    for ob in imported:
        if ob.parent is None:
            ob.matrix_world = transform @ ob.matrix_world
    bpy.context.view_layer.update()
    if before != {ob.name: geometry_digest(ob) for ob in meshes}:
        raise RuntimeError('Import normalization changed local geometry or UVs')
    pair = None
    if a.mirror_pair:
        meshes, pair = mirror_pair(meshes)
    before = {ob.name: geometry_digest(ob) for ob in meshes}
    vertices = points(meshes)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1
    camera = bpy.data.objects.new('EquipmentReviewCamera', bpy.data.cameras.new('EquipmentReviewCamera'))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.type = 'ORTHO'
    evidence = standard.apply(ROOT / 'Pipeline/render/Render-Comparison-Standard.json', preset='ref_match')
    device = standard.use_gpu(scene)
    material = bpy.data.materials.new('Review neutral clay')
    material.use_nodes = True
    shader = material.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (0.38, 0.38, 0.38, 1)
    shader.inputs['Roughness'].default_value = 0.6
    # Save authoring materials intact; override exists only during review renders.
    frame(camera, VIEWS['front'], vertices, a.height_m, scene)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend), compress=True)
    scene.view_layers[0].material_override = material
    renders = {}
    refs = dict(zip(a.views, a.images))
    for view, direction in VIEWS.items():
        frame(camera, direction, vertices, a.height_m, scene)
        path = review / f'clay-{view}.png'
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        renders[view] = {'render': str(path), 'image': refs.get(view)}
    details = []
    if a.details:                                # closes of what a whole view cannot show (mouth, feet, hooks)
        scene.render.resolution_x, scene.render.resolution_y = 1200, 900
        for detail in a.details:
            look(camera, detail)
            path = review / f'clay-detail-{detail["name"]}.png'
            scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
            details.append({'name': detail['name'], 'render': str(path)})
    scene.view_layers[0].material_override = None
    report = {'status': 'pass', 'status_scope': 'Mechanical import and review-image creation only',
              'artistic_status': 'pending', 'fit_status': 'pending', 'pivot_status': 'pending_fit',
              'mirror_pair': pair,
              'glb': str(Path(a.glb).resolve()), 'blend': str(blend),
              'normalisation': {'uniform_scale': scale, 'raw_dimensions': (hi - lo).tolist(),
                                'height_m': a.height_m, 'preserved_transform': a.preserve_transform,
                                'physical_scale_status': 'authored metres' if a.preserve_transform else 'provisional',
                                'orientation': 'Imported orientation retained; not anatomically inferred'},
              'components': [{'name': ob.name, 'vertices': len(ob.data.vertices),
                              'triangles': sum(len(p.vertices) - 2 for p in ob.data.polygons),
                              'materials': [m.name if m else None for m in ob.data.materials],
                              'local_geometry_uv_digest': before[ob.name]} for ob in meshes],
              'bbox_m': {'min': vertices.min(0).tolist(), 'max': vertices.max(0).tolist()},
              'construction_counts': counted(meshes, a.count_triangles),
              'renders': renders, 'detail_renders': details, 'render_standard': evidence, 'device': device}
    (high / 'import-report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print('PART_HIGH_IMPORT', json.dumps({'blend': str(blend), 'components': len(meshes)}))


if __name__ == '__main__':
    main()
