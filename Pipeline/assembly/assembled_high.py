"""The assembled high of a character of several parts, from a manifest; no fitting and no change of a mesh. Runs without Blender.

    python Pipeline/assembly/assembled_high.py --manifest manifest.json --output NEW_DIRECTORY

Writes assembly.uzsource (one mesh for each instance, in metres), board.png (the reference beside the canonical view), the pictures of
review/ (the canonical view, six fixed views, every close; the same in one colour for each instance) and report.json.
A part comes from a .uzsource or a .blend. Its placement is a turn, a move and one uniform scale, over the place it has in its source.
"""
import argparse
import colorsys
import hashlib
import json
from pathlib import Path
import shutil
import sys

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'Pipeline/scene'))
import fbx  # noqa: E402
import toolbox  # noqa: E402
import uzsource  # noqa: E402

VIEWS = {'front': (0, -1, 0), 'back': (0, 1, 0), 'left': (1, 0, 0),
         'right': (-1, 0, 0), 'front_three_quarter': (1, -1, 0),
         'rear_three_quarter': (1, 1, 0)}
MAPS = ('base_color_map', 'emissive_map', 'normal_map', 'orm_map')
SHAPE = ('positions', 'face_sizes', 'corners', 'corner_normals', 'vertex_normals')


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


def digest(mesh):
    """Of its points, faces and normals, with the type they are stored in."""
    h = hashlib.sha256()
    for key in SHAPE:
        if mesh.get(key) is not None:
            h.update(f'{key} {mesh[key].dtype} {mesh[key].shape}'.encode() + np.ascontiguousarray(mesh[key]).tobytes())
    return h.hexdigest()


def dimensions(positions):
    return (positions.max(0) - positions.min(0)).tolist()


def placed(mesh, matrix):
    """A copy under a similarity: the points by all of it, the directions by its turn."""
    out, m = dict(mesh), similarity(matrix)
    turn = m[:3, :3] / np.cbrt(np.linalg.det(m[:3, :3]))
    out['positions'] = mesh['positions'].astype(float) @ m[:3, :3].T + m[:3, 3]
    for key in ('corner_normals', 'vertex_normals', 'corner_tangents'):
        if mesh.get(key) is not None:
            out[key] = np.hstack([mesh[key][:, :3].astype(float) @ turn.T, mesh[key][:, 3:]])
    return out


def cut_faces(mesh, faces, points, name):
    """Exactly the listed faces of the source; the points they leave must be the listed ones, in the same order."""
    keep = np.zeros(len(mesh['face_sizes']), bool)
    keep[faces] = True
    corner = np.repeat(keep, mesh['face_sizes'])
    left = np.unique(mesh['corners'][corner])
    if keep.sum() != len(faces) or not np.array_equal(left, points):
        raise ValueError('Cut map does not describe a pure face subset of the source: ' + name)
    new = np.zeros(len(mesh['positions']), np.uint32)
    new[left] = np.arange(len(left))
    out = dict(mesh, positions=mesh['positions'][left], corners=new[mesh['corners'][corner]], face_sizes=mesh['face_sizes'][keep])
    for key, rows in (('vertex_normals', left), ('corner_normals', corner), ('corner_tangents', corner), ('face_materials', keep), ('face_smooth', keep)):
        if mesh.get(key) is not None:
            out[key] = mesh[key][rows]
    for key in ('uv', 'colors'):
        if mesh.get(key):
            out[key] = [{**layer, 'values': layer['values'][corner]} for layer in mesh[key]]
    if mesh.get('attributes'):
        out['attributes'] = [{**a, 'values': a['values'][left if a['domain'] == 'vertex' else keep]} for a in mesh['attributes']]
    return out


def source_object(scene, name):
    """One mesh as a high: without skeleton and weights; what the reader could not carry of it is an error."""
    mesh = next((dict(o) for o in scene['meshes'] if o.get('node', o['name']) == name), None)
    if mesh is None:
        raise ValueError(f'no object {name} in the source; it has {sorted(o.get("node", o["name"]) for o in scene["meshes"])}')
    lost = [w for w in scene.get('not_carried', ()) if w.startswith((f'object {name}:', f'mesh {mesh["name"]}:')) and ('modifier' in w or 'shape key' in w)]
    if lost:
        raise ValueError(f'Source must be an explicit mesh without modifiers and shape keys: {lost}')
    mesh.pop('skin', None)
    return mesh


def camera(c):
    return {'eye': c['location'], 'target': c['target'], 'width': c['ortho_scale'], 'size': c['resolution']}


def coloured(scene):
    """One colour for each instance."""
    out, n = dict(scene, materials=[], meshes=[]), len(scene['meshes'])
    for k, mesh in enumerate(scene['meshes']):
        out['materials'].append({'name': mesh['node'], 'base_color': list(colorsys.hsv_to_rgb(k / n, .65, .9)), 'roughness': .6, 'metallic': 0., 'two_sided': True})
        out['meshes'].append({**{key: v for key, v in mesh.items() if key not in ('colors', 'uv', 'corner_tangents')},
                              'materials': [k], 'face_materials': np.zeros(len(mesh['face_sizes']), np.uint32)})
    return out


def draw(work, scene, cameras, review, prefix='', *flags):
    """review/<prefix><camera>.png for every camera; the rows of the report by the name of the picture."""
    work = work / (prefix + next(iter(cameras)))
    work.mkdir()
    folder, report = toolbox.call('geometry.picture', work, '', *flags, fine=(0, 2), input=scene, cameras={'cameras': cameras})
    rows = {}
    for row in report['summary']['cameras']:
        name = prefix + row['name']
        target = review / f'{name}.png'
        (folder / f'{row["name"]}.png').replace(target)
        if not row['covered_pixels']:
            raise ValueError('The camera sees nothing: ' + name)
        rows[name] = {'path': str(target), 'eye': row['eye'], 'right': row['right'], 'up': row['up'], 'ortho_scale': row['width_m'], 'resolution': row['size'],
                      'covered_pixels': row['covered_pixels']}
    return rows


def board(reference, canonical, out):
    a, b = (Image.open(p).convert('RGB') for p in (reference, canonical))
    if abs(a.width/a.height - b.width/b.height) >= .001:
        raise ValueError(f'The reference is {a.size} and the canonical view {b.size}: not the same shape')
    both = Image.new('RGB', (b.width*2, b.height))
    both.paste(a.resize(b.size), (0, 0))
    both.paste(b, (b.width, 0))
    both.save(out)


def assemble(manifest, out, blend=False):
    manifest, out = Path(manifest).resolve(strict=True), Path(out).resolve()
    m = json.loads(manifest.read_text(encoding='utf-8-sig'))
    validate(m)
    if any((out/name).exists() for name in ('assembly.uzsource', 'assembly.blend', 'board.png', 'report.json', 'review')):
        raise FileExistsError('Preserve existing assembly outputs')

    def resolved(path):
        p = Path(path)
        return (p if p.is_absolute() else ROOT/p).resolve(strict=True)

    def checked(path, wanted, what):
        path = resolved(path)
        if sha(path) != wanted:
            raise ValueError(f'{what} hash mismatch')
        return path

    ref = checked(m['reference']['path'], m['reference']['sha256'], 'Reference')
    out.mkdir(parents=True, exist_ok=True)
    scene = {'schema': 'uzasset.source/2', 'units': 'metres', 'frame': 'z_up', 'name': 'Assembly', 'materials': [], 'bones': [], 'meshes': [], 'clips': []}
    records, sources = [], {}
    with toolbox.working(out / 'assembly') as work:
        for p in m['parts']:
            path = checked(p['source'], p['sha256'], 'Source ' + p['id'])
            read = fbx.load(path, work)
            first = len(scene['materials'])
            for material in read['materials']:                 # a high is judged by its form; the maps stay with the source
                scene['materials'].append({**{k: v for k, v in material.items() if k not in MAPS}, 'name': f'{p["id"]}-{material["name"]}'})
            sources[p['id']] = {'path': str(path), 'objects': {}}
            for i in p['instances']:
                mesh = source_object(read, i['object'])
                before = digest(mesh)
                slots = [read['materials'][s]['name'] for s in mesh.get('materials', ())]
                sources[p['id']]['objects'][i['object']] = {'digest': before, 'dimensions_m': dimensions(mesh['positions']), 'materials': slots,
                                                            'maps_left_out': sorted({read['materials'][s][k] for s in mesh.get('materials', ()) for k in MAPS if k in read['materials'][s]})}
                cut_record = None
                if i.get('cut'):
                    cut_path = checked(i['cut']['map'], i['cut']['map_sha256'], 'Cut map ' + i['name'])
                    cut, faces = np.load(cut_path), len(mesh['face_sizes'])
                    mesh = cut_faces(mesh, cut['source_face'], cut['source_index'], i['name'])
                    cut_record = {'map': str(cut_path), 'map_sha256': i['cut']['map_sha256'], 'rule': i['cut']['rule'], 'faces_kept': len(mesh['face_sizes']),
                                  'faces_removed': faces - len(mesh['face_sizes']), 'retained_vertices_exact': True}
                mesh = {**placed(mesh, i['placement']), 'name': i['name'], 'node': i['name'], 'materials': [first + s for s in mesh.get('materials', ())]}
                scene['meshes'].append(mesh)
                records.append({'part': p['id'], **i, 'digest': digest(mesh), 'source_digest': before, 'cut': cut_record, 'source_sha256': p['sha256'],
                                'source_dimensions_m': sources[p['id']]['objects'][i['object']]['dimensions_m'], 'placed_dimensions_m': dimensions(mesh['positions']),
                                'materials': slots, 'source_status': p['source_status']})
        saved = out / 'assembly.uzsource'
        uzsource.write(saved, scene)
        print('ASSEMBLED_HIGH_SCENE_SAVED', saved, flush=True)
        back = {mesh['node']: digest(mesh) for mesh in uzsource.read(saved)['meshes']}
        for r in records:
            if back[r['name']] != r['digest']:
                raise ValueError('Saved assembly preservation failed: ' + r['name'])
            r['source_preservation_pass'] = True
        for p in m['parts']:
            checked(p['source'], p['sha256'], 'Source changed during the job, ' + p['id'])
        if blend:                                             # the recipes on record name assembly.blend as their scene
            made, _ = toolbox.call('export.blend', work, 'assembly.blend', input=saved)
            shutil.move(made, out / 'assembly.blend')
        review = out / 'review'
        review.mkdir()
        # The first comparison is there before the other views are drawn.
        renders = draw(work, saved, {'canonical': camera(m['canonical_camera'])}, review)
        board(ref, renders['canonical']['path'], out / 'board.png')
        print('ASSEMBLED_HIGH_BOARD_SAVED', out / 'board.png', flush=True)
        cameras = {name: camera(fixed_view(m['canonical_camera'], direction)) for name, direction in VIEWS.items()}
        cameras |= {'close-' + c['name']: camera(c) for c in m['closes']}
        renders |= draw(work, saved, cameras, review)
        renders |= draw(work, coloured(scene), cameras, review, 'coloured-', '--painted')          # parts that go through one another show by their colour
    xyz = np.vstack([mesh['positions'] for mesh in scene['meshes']])
    report = {'schema': 'assembled-high-report-v1', 'status': 'pass', 'technical_status': 'pass',
              'status_scope': 'Mechanical preservation and required render creation only',
              'artistic_status': 'pending', 'fit_status': 'pending', 'coverage_status': 'pending',
              'manifest': str(manifest), 'manifest_sha256': sha(manifest), 'assembly': str(saved), 'assembly_sha256': sha(saved),
              'sources': sources, 'instances': records, 'renders': renders, 'canonical_camera': m['canonical_camera'],
              'render_standard': 'geometry.picture of UzToolbox: clay, soft light with shadows', 'dimensions_m': dimensions(xyz),
              'limitations': ['Source failures retained; not artistic acceptance.', 'No collision, clearance or motion proof.',
                              'All six views use fixed canonical target, distance, scale and resolution.',
                              'The maps of a source are not carried into the assembly.']}
    (out/'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print('ASSEMBLED_HIGH_SAVED', saved, flush=True)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--manifest', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--blend', action='store_true', help='also write assembly.blend, the scene name of the recipes on record')
    args = parser.parse_args()
    assemble(args.manifest, args.output, args.blend)


if __name__ == '__main__':
    main()
