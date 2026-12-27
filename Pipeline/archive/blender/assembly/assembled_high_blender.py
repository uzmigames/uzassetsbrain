"""Headless, manifest-driven high assembly preview; no fitting or geometry edits.

blender -b --factory-startup --python-exit-code 1 --python this.py --
  --manifest manifest.json --output NEW_DIRECTORY
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
VIEWS = {'front': (0, -1, 0), 'back': (0, 1, 0), 'left': (1, 0, 0),
         'right': (-1, 0, 0), 'front_three_quarter': (1, -1, 0),
         'rear_three_quarter': (1, 1, 0)}


def sha(path):
    with open(path, 'rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def similarity(matrix):
    a = np.asarray(matrix, dtype=float)
    if a.shape != (4, 4) or not np.isfinite(a).all() or not np.allclose(a[3], [0, 0, 0, 1]):
        raise ValueError('Placement must be a finite affine 4x4 matrix')
    gram = a[:3, :3].T @ a[:3, :3]
    scale2 = np.trace(gram) / 3
    if scale2 <= 0 or np.linalg.det(a[:3, :3]) <= 0 or not np.allclose(gram, np.eye(3)*scale2, atol=1e-10, rtol=1e-7):
        raise ValueError('Only positive uniform scale and rotation are allowed')
    return a


def fixed_view(canonical, direction):
    target = np.asarray(canonical['target'], dtype=float)
    distance = np.linalg.norm(np.asarray(canonical['location'])-target)
    direction = np.asarray(direction, dtype=float)
    return {**canonical, 'location': (target+direction/np.linalg.norm(direction)*distance).tolist()}


def camera_valid(c):
    for key in ('location', 'target'):
        if np.asarray(c[key]).shape != (3,) or not np.isfinite(c[key]).all():
            raise ValueError('Invalid camera vector')
    if np.linalg.norm(np.array(c['location'])-c['target']) < 1e-8:
        raise ValueError('Camera location equals target')
    if not np.isfinite(c['ortho_scale']) or c['ortho_scale'] <= 0:
        raise ValueError('Invalid camera scale')
    if len(c['resolution']) != 2 or any(type(x) is not int or x < 16 for x in c['resolution']):
        raise ValueError('Invalid camera resolution')


def material_digest(ob):
    import bpy
    def value(x):
        if isinstance(x, (str, int, float, bool)) or x is None:
            return x
        try:
            return list(x)
        except TypeError:
            return str(x)
    slots = []
    for mat in ob.data.materials:
        if mat is None:
            slots.append(None)
            continue
        data = {'diffuse': list(mat.diffuse_color), 'nodes_enabled': mat.use_nodes}
        if mat.use_nodes:
            tree = mat.node_tree
            nodes = list(tree.nodes)
            data['nodes'] = [{'type': n.bl_idname,
                              'inputs': [(s.identifier, value(s.default_value)) for s in n.inputs if hasattr(s,'default_value')],
                              'image': (str(Path(bpy.path.abspath(n.image.filepath, library=n.image.library)).resolve())
                                        if getattr(n,'image',None) else None)} for n in nodes]
            data['links'] = [(nodes.index(x.from_node),x.from_socket.identifier,nodes.index(x.to_node),x.to_socket.identifier) for x in tree.links]
        slots.append(data)
    return hashlib.sha256(json.dumps(slots, sort_keys=True).encode()).hexdigest()


def validate(m):
    if m['schema'] != 'assembled-high-v1' or m['character_height_m'] <= 0:
        raise ValueError('Invalid assembly schema/height')
    ids = [p['id'] for p in m['parts']]
    if not ids or len(set(ids)) != len(ids) or sorted(ids) != sorted(m['inventory']):
        raise ValueError('Inventory must exactly match unique parts')
    camera_valid(m['canonical_camera'])
    if not m['canonical_camera']['calibration_evidence'] or not m['closes']:
        raise ValueError('Calibration evidence and joint/layer closes required')
    names = set()
    for p in m['parts']:
        if not p['source_status'] or not p['instances']:
            raise ValueError('Source status and instances required')
        for i in p['instances']:
            if i['name'] in names or not i['name']:
                raise ValueError('Instance names must be unique')
            names.add(i['name'])
            similarity(i['placement'])
            for key in ('object', 'side', 'slot', 'attachment', 'evidence'):
                if not i[key]:
                    raise ValueError('Missing instance '+key)
            cut = i.get('cut')
            if cut is not None and not (cut.get('map') and cut.get('map_sha256') and cut.get('rule')):
                raise ValueError('A covered-layer cut needs map, map_sha256 and rule: '+i['name'])
    close_names = set()
    for c in m['closes']:
        if not c['name'] or Path(c['name']).name != c['name'] or c['name'] in close_names:
            raise ValueError('Invalid close name')
        close_names.add(c['name'])
        camera_valid(c)


def main():
    import bpy
    from mathutils import Matrix, Vector
    sys.path.insert(0, str(ROOT/'Pipeline/generation'))
    sys.path.insert(0, str(ROOT/'Pipeline/render'))
    from part_high_import_blender import geometry_digest, points
    import blender_render_standard as standard
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    manifest = Path(args.manifest).resolve(strict=True)
    m = json.loads(manifest.read_text(encoding='utf-8-sig'))
    validate(m)
    out = Path(args.output).resolve()
    if any((out/name).exists() for name in ('assembly.blend','board.png','report.json','review')):
        raise FileExistsError('Preserve existing assembly outputs')
    def resolved(path):
        p = Path(path)
        return (p if p.is_absolute() else ROOT/p).resolve(strict=True)
    ref = resolved(m['reference']['path'])
    if sha(ref) != m['reference']['sha256']:
        raise ValueError('Reference hash mismatch')
    # Capture each source in isolation; then append exact meshes into an empty scene.
    sources = {}
    for p in m['parts']:
        path = resolved(p['source'])
        if sha(path) != p['sha256']:
            raise ValueError('Source hash mismatch: '+p['id'])
        bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False)
        unit = bpy.context.scene.unit_settings.scale_length or 1.0
        objects = {}
        for i in p['instances']:
            ob = bpy.data.objects[i['object']]
            if ob.type != 'MESH' or ob.modifiers or ob.constraints or ob.parent or ob.data.shape_keys:
                raise ValueError('Source must be explicit unparented mesh without modifiers/keys: '+ob.name)
            if not ob.users_scene:
                # a placed.blend written without a scene reads back with an identity matrix_world until linked
                # (Docs/Lessons/fit-placed-blend-outside-scene-reads-identity.md)
                bpy.context.scene.collection.objects.link(ob)
                bpy.context.view_layer.update()
            source_xyz = points([ob])*unit
            objects[ob.name] = {'digest': geometry_digest(ob), 'material_digest': material_digest(ob),
                                'dimensions_m': (source_xyz.max(0)-source_xyz.min(0)).tolist(),
                                'matrix': [list(r) for r in ob.matrix_world],
                                'materials': [x.name if x else None for x in ob.data.materials]}
        sources[p['id']] = {'path': str(path), 'unit': unit, 'objects': objects}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1
    records = []
    for p in m['parts']:
        s = sources[p['id']]
        for i in p['instances']:
            with bpy.data.libraries.load(s['path'], link=False) as (src, dst):
                dst.objects = [i['object']]
            ob = dst.objects[0]
            scene.collection.objects.link(ob)
            ob.name = i['name']
            ob.hide_render = False
            ob.hide_viewport = False
            state = s['objects'][i['object']]
            if geometry_digest(ob) != state['digest'] or material_digest(ob) != state['material_digest']:
                raise ValueError('Append changed source mesh')
            ob.matrix_world = Matrix(i['placement']) @ Matrix.Scale(s['unit'], 4) @ Matrix(state['matrix'])
            digest, cut_record = state['digest'], None
            if i.get('cut'):
                # Covered-layer cut on the derived assembly copy only: keep exactly the listed source faces; every
                # kept vertex must still be the source vertex (same index order, same coordinates).
                map_path = resolved(i['cut']['map'])
                if sha(map_path) != i['cut']['map_sha256']:
                    raise ValueError('Cut map hash mismatch: '+i['name'])
                cut_map = np.load(map_path)
                keep_faces, keep_verts = cut_map['source_face'], cut_map['source_index']
                source_co = np.empty(len(ob.data.vertices)*3); ob.data.vertices.foreach_get('co', source_co)
                import bmesh
                bm = bmesh.new(); bm.from_mesh(ob.data); bm.faces.ensure_lookup_table()
                keep = np.zeros(len(bm.faces), bool); keep[keep_faces] = True
                bmesh.ops.delete(bm, geom=[f for f in bm.faces if not keep[f.index]], context='FACES_ONLY')
                bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
                bm.to_mesh(ob.data); bm.free()
                kept_co = np.empty(len(ob.data.vertices)*3); ob.data.vertices.foreach_get('co', kept_co)
                if len(ob.data.polygons) != len(keep_faces) or len(ob.data.vertices) != len(keep_verts) or \
                        not np.array_equal(kept_co.reshape(-1, 3), source_co.reshape(-1, 3)[keep_verts]):
                    raise ValueError('Cut map does not describe a pure face subset of the source: '+i['name'])
                digest = geometry_digest(ob)
                cut_record = {'map': str(map_path), 'map_sha256': i['cut']['map_sha256'], 'rule': i['cut']['rule'],
                              'faces_kept': int(len(keep_faces)), 'faces_removed': int(len(keep) - len(keep_faces)),
                              'retained_vertices_exact': True}
            records.append({'part': p['id'], **i, 'digest': digest, 'source_digest': state['digest'], 'cut': cut_record,
                            'material_digest': state['material_digest'], 'source_sha256': p['sha256'],
                            'source_dimensions_m': state['dimensions_m'],
                            'matrix_world': [list(r) for r in ob.matrix_world],
                            'materials': [x.name if x else None for x in ob.data.materials],
                            'source_materials': state['materials'], 'source_status': p['source_status']})
    camera = bpy.data.objects.new('AssemblyCamera', bpy.data.cameras.new('AssemblyCamera'))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.rotation_mode = 'XYZ'
    camera.data.type = 'ORTHO'
    render_receipt = standard.apply(ROOT/'Pipeline/render/Render-Comparison-Standard.json', preset='ref_match')
    standard.use_gpu(scene)
    clay = bpy.data.materials.new('AssemblyReviewClay')
    clay.diffuse_color = (.38, .38, .38, 1)
    clay.use_nodes = True
    clay.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value = (.38, .38, .38, 1)
    clay.node_tree.nodes.get('Principled BSDF').inputs['Roughness'].default_value = .6
    scene.view_layers[0].material_override = clay
    def set_camera(c):
        camera.location = c['location']
        camera.rotation_euler = (Vector(c['target'])-camera.location).to_track_quat('-Z','Y').to_euler()
        camera.data.ortho_scale = c['ortho_scale']
        camera.data.clip_end = 1000
        scene.render.resolution_x, scene.render.resolution_y = c['resolution']
    set_camera(m['canonical_camera'])
    out.mkdir(parents=True, exist_ok=True)
    review = out/'review'
    review.mkdir()
    bpy.context.preferences.filepaths.save_version = 0
    saved = out/'assembly.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(saved), compress=True)
    print('ASSEMBLED_HIGH_SCENE_SAVED', str(saved), flush=True)
    bpy.ops.wm.open_mainfile(filepath=str(saved), load_ui=False)
    scene = bpy.context.scene
    camera = scene.camera
    for r in records:
        ob = bpy.data.objects[r['name']]
        if geometry_digest(ob) != r['digest'] or material_digest(ob) != r['material_digest'] or not np.allclose(np.array(ob.matrix_world), r['matrix_world'], atol=1e-7):
            raise ValueError('Saved assembly preservation failed')
        if [x.name if x else None for x in ob.data.materials] != r['materials']:
            raise ValueError('Saved material slots changed')
        placed_xyz = points([ob])
        r['placed_dimensions_m'] = (placed_xyz.max(0)-placed_xyz.min(0)).tolist()
        r['source_preservation_pass'] = True
    for p in m['parts']:
        if sha(sources[p['id']]['path']) != p['sha256']:
            raise ValueError('Source file changed during job')
    renders = {}
    def render(name):
        target = review/(name+'.png')
        scene.render.filepath = str(target)
        bpy.ops.render.render(write_still=True)
        print('ASSEMBLED_HIGH_RENDER_SAVED', str(target), flush=True)
        renders[name] = {'path': str(target), 'camera_matrix': [list(r) for r in camera.matrix_world],
                         'ortho_scale': camera.data.ortho_scale,
                         'resolution': [scene.render.resolution_x,scene.render.resolution_y]}
    render('canonical')
    # Publish the first comparison before the remaining diagnostic views finish.
    script = "from PIL import Image; import sys; a=Image.open(sys.argv[1]).convert('RGB'); b=Image.open(sys.argv[2]).convert('RGB'); assert abs(a.width/a.height-b.width/b.height)<0.001; a=a.resize(b.size); c=Image.new('RGB',(b.width*2,b.height)); c.paste(a,(0,0)); c.paste(b,(b.width,0)); c.save(sys.argv[3])"
    subprocess.run([shutil.which('python') or 'python', '-c', script, str(ref), renders['canonical']['path'], str(out/'board.png')], check=True, timeout=30)
    print('ASSEMBLED_HIGH_BOARD_SAVED', str(out/'board.png'), flush=True)
    xyz = points([bpy.data.objects[r['name']] for r in records])
    for name, direction in VIEWS.items():
        set_camera(fixed_view(m['canonical_camera'], direction))
        render(name)
    for c in m['closes']:
        set_camera(c)
        render('close-'+c['name'])
    # Flat-colour overlap review views: one solid colour per instance, Workbench.
    import colorsys
    scene.view_layers[0].material_override = None
    for k, r in enumerate(records):
        bpy.data.objects[r['name']].color = (*colorsys.hsv_to_rgb(k / max(1, len(records)), .65, .9), 1)
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.light = 'STUDIO'
    scene.display.shading.color_type = 'OBJECT'
    for name, direction in VIEWS.items():
        set_camera(fixed_view(m['canonical_camera'], direction))
        render('coloured-'+name)
    for c in m['closes']:
        set_camera(c)
        render('coloured-close-'+c['name'])
    report = {'schema': 'assembled-high-report-v1', 'status': 'pass', 'technical_status': 'pass',
              'status_scope': 'Mechanical preservation and required render creation only',
              'artistic_status': 'pending', 'fit_status': 'pending', 'coverage_status': 'pending',
              'manifest': str(manifest), 'manifest_sha256': sha(manifest), 'assembly_sha256': sha(saved),
              'sources': sources, 'instances': records, 'renders': renders, 'canonical_camera': m['canonical_camera'],
              'render_standard': render_receipt, 'dimensions_m': (xyz.max(0)-xyz.min(0)).tolist(),
              'limitations': ['Source failures retained; not artistic acceptance.', 'No collision, clearance or motion proof.',
                              'All six views use fixed canonical target, distance, scale and resolution.']}
    (out/'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print('ASSEMBLED_HIGH_REPORT_SAVED', str(out/'report.json'), flush=True)
    print('ASSEMBLED_HIGH_SAVED', str(saved), flush=True)


if __name__ == '__main__':
    main()
