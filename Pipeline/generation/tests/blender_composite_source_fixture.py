"""Tiny synthetic source fixture. No creature data or network requests."""
import importlib.util
import json
from pathlib import Path
import sys

import bpy
import numpy as np

REPO = next(p for p in Path(__file__).resolve().parents if (p / 'AGENTS.md').is_file())
sys.path.insert(0, str(REPO))
GENERATION = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


helper = load('composite_helper', GENERATION / 'part_high_composite.py')
composer = load('composite_blender', GENERATION / 'part_high_composite_blender.py')
out = Path(sys.argv[sys.argv.index('--') + 1]).resolve()
out.mkdir(parents=True, exist_ok=False)
records, expected = [], {}
for number, component in enumerate(('Head_Skin', 'Head_Hair')):
    child = out / 'components' / component
    for folder in ('high', 'review', 'meshy'):
        (child / folder).mkdir(parents=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    parent = bpy.data.objects.new('Root', None)
    bpy.context.scene.collection.objects.link(parent)
    parent.location = (number * .2, .05, .3)
    parent.scale = (.4, .4, .4)
    parent.rotation_euler = (.13, .37, -.21)
    objects = []
    for index in range(number + 1):
        bpy.ops.mesh.primitive_cube_add(size=.2, location=(index * .3, 0, 0))
        ob = bpy.context.object
        ob.name = 'Mesh' + str(index)
        ob.parent = parent
        material = bpy.data.materials.new(component + '_Material' + str(index))
        material.diffuse_color = (.2, .3, .4, 1)
        ob.data.materials.append(material)
        objects.append(ob)
    bpy.context.view_layer.update()
    declared = []
    for index, ob in enumerate(objects):
        name = component + f'__{index:03d}'
        expected[name] = {'points': composer.points([ob]).copy(), 'digest': composer.geometry_digest(ob),
                          'materials': [m.name for m in ob.data.materials],
                          'normals': [list(n.vector) for n in ob.data.corner_normals]}
        declared.append({'name': ob.name, 'local_geometry_uv_digest': composer.geometry_digest(ob)})
    blend, glb = child / 'high/source.blend', child / 'meshy/source.glb'
    bpy.ops.wm.save_as_mainfile(filepath=str(blend), compress=True)
    bpy.ops.export_scene.gltf(filepath=str(glb), export_format='GLB')
    board = child / 'review/source-board-front.png'
    image = bpy.data.images.new('Fixture evidence only', width=8, height=8)
    image.filepath_raw = str(board)
    image.file_format = 'PNG'
    image.save()
    (child / 'high/import-report.json').write_text(json.dumps({
        'status': 'pass', 'status_scope': 'Synthetic fixture only', 'artistic_status': 'pending',
        'blend': str(blend), 'glb': str(glb), 'components': declared}))
    (child / 'high/report.json').write_text(json.dumps({'status': 'pass', 'boards': [str(board)]}))
    records.append(helper.source_record({'name': component, 'views': ['front']}, child))
manifest = out / 'composite-sources.json'
manifest.write_text(json.dumps({'schema': 'composite-high-v1', 'components': records}, indent=2))
report = composer.compose(manifest, out, 'CompositeFixture')
assert {c['name'] for c in report['components']} == set(expected)
assert report['artistic_status'] == report['fit_status'] == 'pending'
assert report['composite_sha256'] == helper.sha(report['blend'])
for name, data in expected.items():
    ob = bpy.context.scene.objects[name]
    assert np.allclose(composer.points([ob]), data['points'], atol=1e-7, rtol=0), name
    assert composer.geometry_digest(ob) == data['digest'], name
    assert [m.name for m in ob.data.materials] == data['materials'], name
    assert [list(n.vector) for n in ob.data.corner_normals] == data['normals'], name
for record in records:
    assert helper.sha(record['blend']) == record['sha256']
receipt = {'status': 'pass', 'scope': 'Synthetic fixture only, not creature approval',
    'objects': sorted(expected), 'source_hashes_unchanged': True,
    'max_world_error_m': max(c['max_world_error_m'] for c in report['components']),
    'world_point_tolerance_m': 1e-7,
    'local_geometry_uv_unchanged': True, 'material_slots_unchanged': True,
    'corner_normals_unchanged': True, 'saved_reopened': True, 'report': str(out / 'high/import-report.json')}
(out / 'fixture-receipt.json').write_text(json.dumps(receipt, indent=2))
print('COMPOSITE_FIXTURE_PASS', json.dumps(receipt))
