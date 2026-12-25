"""Synthetic authored-low proof and rejection cases; no creature data."""
import copy
import importlib.util
import json
from pathlib import Path
import sys

import bpy
import numpy as np

spec = importlib.util.spec_from_file_location('strict_uv', Path(__file__).resolve().parents[1] / 'uv_strict_regions_blender.py')
adapter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adapter)
root = Path(sys.argv[sys.argv.index('--') + 1]).resolve()
root.mkdir(parents=True, exist_ok=False)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
bpy.context.preferences.filepaths.file_preview_type = 'NONE'
entries = []
names = ('Head_Skin', 'Head_Hair', 'Head_Hair_Extra') if '--multiobject' in sys.argv else ('Head_Skin', 'Head_Hair')
for index, name in enumerate(names):
    vertices, faces = [], []
    for x in (0, .9):
        offset = len(vertices)
        # Wide/shallow oblique region: the former -Y heuristic points opposite world Z.
        vertices.extend([(x, 0, 0), (x+.7, 0, 0), (x+.7, .3, .1), (x, .3, .1)])
        faces.append(tuple(range(offset, offset+4)))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    ob = bpy.data.objects.new(name+'_Low', mesh)
    bpy.context.scene.collection.objects.link(ob)
    ob.location.x = index
    mesh.attributes.new('UV_region', 'INT', 'FACE').data.foreach_set('value', [0, 1])
    face_ids = [0, 2] if index == 0 else [index, index]
    mesh.attributes.new('Material_ID', 'INT', 'FACE').data.foreach_set('value', face_ids)
    mesh.uv_layers.new(name='StaleUV')
    label = 'SKIN' if index == 0 else 'HAIR'
    id_names = {'0': 'SKIN', '2': 'LASH'} if index == 0 else {str(index): label}
    entries.append({'object': ob.name, 'texture_set': 'Head_Skin' if index == 0 else 'Head_Hair', 'material_ids': id_names,
                    'regions': [{'id': region, 'name': ('Face','Ear')[region] if index == 0 else 'Lock_'+str(region),
                                 'material_id': face_ids[region]} for region in range(2)]})
bpy.context.view_layer.update()
source = root / 'authored-low.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(source), compress=True)
plan = {'schema': 'strict-construction-uv-v1', 'blend': str(source), 'blend_sha256': adapter.sha(source), 'objects': entries}
manifest = root / 'manifest.json'
manifest.write_text(json.dumps(plan, indent=2))
report = adapter.run(manifest, root / 'result')
assert report['adapter_checks'] == 'pass' and report['status'] == 'pending'
assert len(report['regions']) == 2*len(names)
assert {r['texture_set'] for r in report['regions']} == {'Head_Skin', 'Head_Hair'}
assert all(r['border_px'] >= 39.999 and abs(r['up_angle_degrees']) < .1 for r in report['regions'])
assert all(r['up_axis'] == 'world_Z' for r in report['regions'])
assert all(v >= 39.999 for v in report['conservative_box_gap_px'].values())
overlap = 0
for entry in entries:
    ob = bpy.context.scene.objects[entry['object']]
    assert [layer.name for layer in ob.data.uv_layers] == ['UVMap']
    regions = adapter.attribute(ob.data, 'UV_region')
    for record in entry['regions']:
        overlap += len(adapter.HELPERS['overlaps'](ob.data, regions, record['id']))
assert overlap == 0
assert adapter.sha(source) == plan['blend_sha256']
assert len(report['images']) == 7
mask_samples = []
ob = bpy.context.scene.objects[entries[0]['object']]
for record in entries[0]['regions']:
    _, uv = adapter.region_uv(ob, record['id'])
    u, v = uv.mean(0)
    expected = entries[0]['material_ids'][str(record['material_id'])]
    for index, label in enumerate(('LASH', 'SKIN')):
        image = bpy.data.images.load(str(root / 'result' / f'Head_Skin-ID-{index:02d}-{label}.png'), check_existing=False)
        pixel = (int(v*image.size[1])*image.size[0]+int(u*image.size[0]))*4
        value = image.pixels[pixel]
        assert value > .99 if label == expected else value < .01, (record, label, value)
        assert image.pixels[0] < .01
        mask_samples.append({'region': record['name'], 'mask': label, 'value': value})
        bpy.data.images.remove(image)
negative = []
for kind in ('omitted_object', 'omitted_region', 'wrong_id'):
    bad = copy.deepcopy(plan)
    if kind == 'omitted_object':
        bad['objects'].pop()
    elif kind == 'omitted_region':
        bad['objects'][0]['regions'].pop()
    else:
        bad['objects'][0]['regions'][0]['material_id'] = 99
    try:
        adapter.validate(bad)
    except ValueError:
        negative.append(kind)
    else:
        raise AssertionError('Invalid coverage accepted: '+kind)
# Same ID on disconnected islands must fail instead of silently splitting the region.
bpy.ops.wm.open_mainfile(filepath=str(source))
ob = bpy.context.scene.objects[entries[0]['object']]
ob.data.attributes['UV_region'].data.foreach_set('value', [0, 0])
ob.data.attributes['Material_ID'].data.foreach_set('value', [0, 0])
bad_source = root / 'disconnected.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(bad_source), compress=True)
bad = copy.deepcopy(plan)
bad['blend'], bad['blend_sha256'] = str(bad_source), adapter.sha(bad_source)
bad['objects'][0]['regions'] = bad['objects'][0]['regions'][:1]
bad['objects'][0]['material_ids'] = {'0': 'SKIN'}
bad_manifest = root / 'disconnected.json'
bad_manifest.write_text(json.dumps(bad))
try:
    adapter.run(bad_manifest, root / 'disconnected-result')
except ValueError as exc:
    assert 'multiple UV islands' in str(exc), str(exc)
    negative.append('disconnected_named_region')
else:
    raise AssertionError('Disconnected region silently split')
bpy.ops.wm.open_mainfile(filepath=str(source))
ob = bpy.context.scene.objects[entries[0]['object']]
for vertex in ob.data.vertices:
    vertex.co.z = 0
try:
    adapter.unwrap(ob, entries[0]['regions'])
except ValueError as exc:
    assert 'world-Z up' in str(exc), str(exc)
    negative.append('flat_world_z')
else:
    raise AssertionError('Flat world-Z region accepted')
receipt = {'scope': 'Synthetic authored low only', 'status': 'pass', 'objects': len(names), 'sets': 2, 'regions': 2*len(names),
           'membership_preserved': True, 'geometry_preserved': True, 'fixture_internal_overlap_pairs': overlap,
           'border_min_px': min(r['border_px'] for r in report['regions']),
           'conservative_gap_min_px': min(report['conservative_box_gap_px'].values()),
           'up_angle_max_degrees': max(abs(r['up_angle_degrees']) for r in report['regions']),
           'id_mask_samples': mask_samples, 'rejections': negative, 'production_low_uv_status': 'pending'}
(root / 'fixture-receipt.json').write_text(json.dumps(receipt, indent=2))
print('STRICT_UV_FIXTURE_PASS', json.dumps(receipt))
