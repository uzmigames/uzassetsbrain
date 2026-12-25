"""Compose immutable imported highs without joining, fitting or editing their meshes."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from Pipeline.generation.part_high_import_blender import geometry_digest, points


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def compose(manifest, out, name):
    sources = json.loads(Path(manifest).read_text(encoding='utf-8'))
    if sources.get('schema') != 'composite-high-v1':
        raise ValueError('Unsupported composite manifest')
    names = [source['name'] for source in sources['components']]
    if (not 2 <= len(names) <= 8 or len({n.casefold() for n in names}) != len(names)
            or any(not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,39}', n) for n in names)):
        raise ValueError('Invalid or duplicate composite component names')
    if Path(name).name != name or name in ('.', '..'):
        raise ValueError('Invalid output name')
    out = Path(out).resolve()
    high = out / 'high'
    blend = high / (name + '.blend')
    report_path = high / 'import-report.json'
    if blend.exists() or report_path.exists():
        raise FileExistsError('Composite output exists; do not overwrite a source')
    high.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    components = []
    for source in sources['components']:
        for key, hash_key in [('blend', 'sha256'), ('glb', 'glb_sha256'), ('import_report', 'import_report_sha256'),
                              ('source_report', 'source_report_sha256')]:
            if sha(source[key]) != source[hash_key]:
                raise ValueError('Component source changed: ' + source[key])
        for board in source['boards']:
            if sha(board) != source['board_sha256'][board]:
                raise ValueError('Component board changed: ' + board)
        imported = json.loads(Path(source['import_report']).read_text(encoding='utf-8'))
        declared = imported['components']
        with bpy.data.libraries.load(source['blend'], link=False) as (data_from, data_to):
            original_names = list(data_from.objects)
            data_to.objects = list(original_names)
        loaded = dict(zip(original_names, data_to.objects))
        for ob in loaded.values():
            if ob.animation_data or ob.constraints:
                raise ValueError('Composite sources must have static unconstrained transforms')
            bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.update()
        actual_meshes = {key for key, ob in loaded.items() if ob.type == 'MESH' and len(ob.data.vertices)}
        if actual_meshes != {c['name'] for c in declared}:
            raise ValueError(f'Source mesh inventory differs from its import report: {actual_meshes}')
        keep = []
        for index, original in enumerate(sorted(declared, key=lambda c: c['name'])):
            ob = loaded[original['name']]
            if ob.modifiers or ob.constraints or ob.data.shape_keys:
                raise ValueError('Composite source must be static imported geometry')
            digest = geometry_digest(ob)
            if digest != original['local_geometry_uv_digest']:
                raise ValueError('Source geometry/UV digest mismatch')
            before = points([ob])
            world = ob.matrix_world.copy()
            ob.parent = None
            ob.matrix_world = world
            ob.name = source['name'] + f'__{index:03d}'
            if ob.name != source['name'] + f'__{index:03d}':
                raise ValueError('Composite object name collision')
            bpy.context.view_layer.update()
            after = points([ob])
            world_error = float(np.max(np.abs(after - before)))
            if geometry_digest(ob) != digest or world_error > 1e-7:
                raise ValueError('Composition changed source geometry, UV or world points')
            if not np.isfinite(before).all():
                raise ValueError('Nonfinite component geometry')
            keep.append(ob)
            components.append({'name': ob.name, 'component': source['name'], 'source_object': original['name'],
                'vertices': len(ob.data.vertices), 'triangles': sum(len(p.vertices)-2 for p in ob.data.polygons),
                'materials': [m.name if m else None for m in ob.data.materials],
                'local_geometry_uv_digest': digest, 'matrix_world': [list(row) for row in ob.matrix_world],
                'source_matrix_world': [list(row) for row in world], 'max_world_error_m': world_error,
                'bbox_m': {'min': after.min(0).tolist(), 'max': after.max(0).tolist()},
                'source_blend': source['blend'], 'source_sha256': source['sha256']})
        for ob in loaded.values():
            if ob not in keep:
                bpy.data.objects.remove(ob, do_unlink=True)
    if len({c['name'] for c in components}) != len(components) or not components:
        raise ValueError('Composite object inventory invalid')
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1
    bpy.ops.wm.save_as_mainfile(filepath=str(blend), compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(blend))
    meshes = [ob for ob in bpy.context.scene.objects if ob.type == 'MESH']
    if {ob.name for ob in meshes} != {c['name'] for c in components}:
        raise ValueError('Saved composite lost source objects')
    for component in components:
        ob = bpy.context.scene.objects[component['name']]
        if (geometry_digest(ob) != component['local_geometry_uv_digest'] or
                [list(row) for row in ob.matrix_world] != component['matrix_world']):
            raise ValueError('Saved composite changed geometry or transform')
    vertices = points(meshes)
    for source in sources['components']:
        if sha(source['blend']) != source['sha256']:
            raise ValueError('Source changed during composition')
    report = {'status': 'pass', 'status_scope': 'Mechanical composition and saved-file preservation only',
        'artistic_status': 'pending', 'fit_status': 'pending', 'pivot_status': 'pending_fit',
        'blend': str(blend), 'composite_sha256': sha(blend), 'components': components,
        'component_sources': sources['components'],
        'bbox_m': {'min': vertices.min(0).tolist(), 'max': vertices.max(0).tolist()},
        'renders': {}, 'normalisation': {'physical_scale_status': 'provisional per component',
            'orientation': 'Source transforms retained; component placement remains pending'}}
    report_path.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--name', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    compose(args.manifest, args.out, args.name)


if __name__ == '__main__':
    main()
