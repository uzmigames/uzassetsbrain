"""Headless integration proof for equipment import; creates only private fixtures.

Run with Blender --background --factory-startup --python THIS_FILE.
Temporary binaries are removed automatically; stdout contains computed evidence.
"""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile

import bpy

spec = importlib.util.spec_from_file_location('part_import', Path(__file__).with_name('part_high_import_blender.py'))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def reflection_check():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_cube_add(size=0.3, location=(0.1, 0.02, 0.1))
    left = bpy.context.object
    original_uv = {(p.index, left.data.loops[i].vertex_index): tuple(left.data.uv_layers.active.data[i].uv)
                   for p in left.data.polygons for i in p.loop_indices}
    original_order = [list(p.vertices) for p in left.data.polygons]
    meshes, evidence = module.mirror_pair([left])
    right = meshes[1]
    mirrored_uv = {(p.index, right.data.loops[i].vertex_index): tuple(right.data.uv_layers.active.data[i].uv)
                   for p in right.data.polygons for i in p.loop_indices}
    assert original_uv == mirrored_uv
    for original, poly in zip(original_order, right.data.polygons):
        order = list(poly.vertices)
        reversed_order = list(reversed(original))
        assert any(order == reversed_order[i:] + reversed_order[:i] for i in range(len(order)))
    assert evidence['max_world_reflection_error_m'] < 1e-6
    assert right.matrix_world.determinant() > 0
    print('PART_REFLECTION_TEST_PASS', json.dumps(evidence))


def hand_fixture(fused):
    """A palm block over five finger columns 0.03 m apart; fused joins the first two fingers with a bar."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.06, 0, 0.2))
    palm = bpy.context.object
    palm.scale = (0.08, 0.02, 0.04)
    for i in range(5):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.008, depth=0.14, location=(i * 0.03, 0, 0.09))
    if fused:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0.015, 0, 0.06))
        bpy.context.object.scale = (0.02, 0.01, 0.06)
    meshes = [ob for ob in bpy.context.scene.objects if ob.type == 'MESH']
    bpy.ops.object.select_all(action='SELECT')
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.ops.object.join()
    ob = bpy.context.object
    if fused:                                        # merge the bar into the two fingers: one solid shell
        mod = ob.modifiers.new('fuse', 'REMESH')
        mod.mode, mod.voxel_size = 'VOXEL', 0.002
        bpy.ops.object.modifier_apply(modifier='fuse')
    bpy.context.view_layer.update()
    return [ob]


def counts_check():
    """Finger level (fraction 0.3 of the height, inside the finger columns): 5 separate sections, 4 when fused."""
    for fused, expected in ((False, 5), (True, 4)):
        counts = module.construction_counts(hand_fixture(fused))
        at = next(s for s in counts['slices'] if s['fraction'] == 0.3)
        assert at['sections'] == expected, (fused, at)
    single = hand_fixture(False)                     # a mirrored pair is two objects: their parts must add up
    one = module.construction_counts(single)['connected_parts']
    copy = single[0].copy()
    copy.data = single[0].data.copy()
    bpy.context.scene.collection.objects.link(copy)
    copy.location.x += 0.5
    bpy.context.view_layer.update()
    pair = module.construction_counts(single + [copy])['connected_parts']
    assert pair == 2 * one, (one, pair)
    dense = hand_fixture(True)                       # counts on a decimated copy: same fingers, the high untouched
    full, objects = len(dense[0].data.polygons), len(bpy.data.objects)
    light = module.counted(dense, 8000)
    assert next(s for s in light['slices'] if s['fraction'] == 0.3)['sections'] == 4, light
    assert light['measured_on']['triangles'] <= 8100 < light['measured_on']['high_triangles'], light['measured_on']
    assert (len(dense[0].data.polygons), len(bpy.data.objects)) == (full, objects)
    assert 'measured_on' not in module.counted(dense) and 'measured_on' not in module.counted(dense, 10 ** 7)
    print('PART_COUNTS_TEST_PASS')


reflection_check()
counts_check()
if '--reflection-only' in sys.argv or '--counts-only' in sys.argv:
    raise SystemExit(0)

with tempfile.TemporaryDirectory(prefix='part-high-import-') as folder:
    root = Path(folder)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for index, location in enumerate(((-0.8, 0, 0), (0.8, 0, 0))):
        bpy.ops.mesh.primitive_cube_add(size=1, location=location)
        ob = bpy.context.object
        ob.name = f'Component{index}'
        mat = bpy.data.materials.new(f'Material{index}')
        ob.data.materials.append(mat)
    fixture = root / 'fixture.glb'
    bpy.ops.export_scene.gltf(filepath=str(fixture), export_format='GLB')
    image = bpy.data.images.new('reference fixture', width=8, height=8)
    ref = root / 'reference.png'
    image.filepath_raw = str(ref)
    image.file_format = 'PNG'
    image.save()
    sys.argv = ['blender', '--', '--glb', str(fixture), '--out', str(root / 'result'),
                '--name', 'fixture', '--height-m', '0.4', '--images', str(ref), '--views', 'front']
    module.main()
    report = json.loads((root / 'result/high/import-report.json').read_text())
    assert report['status'] == 'pass' and report['artistic_status'] == 'pending'
    assert len(report['components']) == 2
    assert abs(report['bbox_m']['max'][2] - report['bbox_m']['min'][2] - 0.4) < 1e-6
    for view in module.VIEWS:
        assert Path(report['renders'][view]['render']).is_file()
    bpy.ops.wm.open_mainfile(filepath=report['blend'])
    meshes = [ob for ob in bpy.context.scene.objects if ob.type == 'MESH']
    assert len(meshes) == 2
    assert bpy.context.scene.view_layers[0].material_override is None
    for component in report['components']:
        ob = bpy.data.objects[component['name']]
        assert module.geometry_digest(ob) == component['local_geometry_uv_digest']
        assert [mat.name for mat in ob.data.materials] == component['materials']
    print('PART_IMPORT_TEST_PASS', json.dumps({'components': len(meshes), 'height_m': 0.4,
          'views': len(report['renders']), 'source_reopened': True, 'materials_preserved': True}))
