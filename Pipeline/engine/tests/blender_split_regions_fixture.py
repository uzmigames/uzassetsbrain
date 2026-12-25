"""Blender side of test_export_split_regions: create a skinned 4-label fixture, then verify the split exports.

blender -b --factory-startup --python-exit-code 2 --python blender_split_regions_fixture.py -- create|verify FOLDER
"""
import json
import math
from pathlib import Path
import sys

import bpy

COLS, ROWS = 8, 3
LABELS = ['cloth', 'steel', 'skin', 'hair']           # two columns each
PARTS = {'UpperBody': ['cloth', 'steel'], 'Head': ['skin'], 'Hair': [3]}


def create(folder):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    arm_data = bpy.data.armatures.new('RigData')
    arm = bpy.data.objects.new('Rig', arm_data)                # not 'Armature': the tool renames its copy
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    bones = {}
    for name, head, tail, parent in (('root', (0, 0, 0), (0, 0, 0.1), None), ('spine', (0, 0, 0.1), (0, 0, 0.5), 'root'),
                                     ('head', (0, 0, 0.5), (0, 0, 0.8), 'spine'), ('hand_l', (0.4, 0, 0.3), (0.6, 0, 0.3), 'spine')):
        b = arm_data.edit_bones.new(name); b.head, b.tail = head, tail
        if parent:
            b.parent = bones[parent]
        bones[name] = b
    bpy.ops.object.mode_set(mode='OBJECT')
    arm_data.bones['root'].use_deform = False
    verts = [(x * 0.1, 0.05 * math.sin(x * 0.9), z * 0.25) for z in range(ROWS + 1) for x in range(COLS + 1)]
    faces = [(z * (COLS + 1) + x, z * (COLS + 1) + x + 1, (z + 1) * (COLS + 1) + x + 1, (z + 1) * (COLS + 1) + x)
             for z in range(ROWS) for x in range(COLS)]
    me = bpy.data.meshes.new('Creature')
    me.from_pydata(verts, [], faces); me.update()
    ob = bpy.data.objects.new('Creature', me)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = arm
    ob.modifiers.new('Armature', 'ARMATURE').object = arm
    for name in ('Cloth', 'Skin', 'Hair'):
        mat = bpy.data.materials.new(name); mat.use_nodes = True; me.materials.append(mat)
    ids = me.attributes.new('id_layer', 'INT', 'FACE')
    for f in me.polygons:
        col = f.index % COLS
        ids.data[f.index].value = col // 2
        f.material_index = 0 if col < 4 else (1 if col < 6 else 2)
        f.use_smooth = True                                   # border normals depend on the faces around them
    uv = me.uv_layers.new(name='UVMap')
    for f in me.polygons:
        for li, vi in zip(f.loop_indices, f.vertices):
            uv.data[li].uv = (verts[vi][0] / 0.8, verts[vi][2] / 0.75)
    spine, head, hand = (ob.vertex_groups.new(name=n) for n in ('spine', 'head', 'hand_l'))
    for v in me.vertices:
        x = v.index % (COLS + 1)
        w = 0.25 + 0.5 * x / COLS
        spine.add([v.index], w, 'REPLACE'); head.add([v.index], 1.0 - w, 'REPLACE')
        if x % 3 == 0:
            hand.add([v.index], 0.1, 'REPLACE')
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / 'rig.blend'))
    (folder / 'id-manifest.json').write_text(json.dumps(
        {'layers': [{'id': i, 'name': n} for i, n in enumerate(LABELS)]}), encoding='utf-8')
    (folder / 'parts.json').write_text(json.dumps(
        {'name': 'Fixture', 'id_attribute': 'id_layer', 'legend': 'id-manifest.json', 'parts': PARTS}), encoding='utf-8')
    print('SPLIT_FIXTURE_CREATED')


def expected(folder):
    """Faces, vertices and weight sums per part, computed from the fixture itself."""
    bpy.ops.wm.open_mainfile(filepath=str(folder / 'rig.blend'), load_ui=False)
    ob = bpy.data.objects['Creature']; me = ob.data
    ids = me.attributes['id_layer'].data
    result = {}
    for part, labels in PARTS.items():
        keys = {LABELS.index(l) if isinstance(l, str) else l for l in labels}
        faces = [f for f in me.polygons if ids[f.index].value in keys]
        verts = sorted({v for f in faces for v in f.vertices})
        sums = {}
        for vi in verts:
            for g in me.vertices[vi].groups:
                n = ob.vertex_groups[g.group].name
                sums[n] = sums.get(n, 0.0) + g.weight
        result[part] = {'faces': len(faces), 'vertices': len(verts), 'tris': 2 * len(faces), 'weight_sums': sums,
                        'groups': len(ob.vertex_groups)}
    return result


def verify(folder):
    out = folder / 'out'
    report = json.loads((out / 'split-report.json').read_text(encoding='utf-8'))
    exp = expected(folder)
    assert report['status'] == 'pass', report['failures']
    assert report['faces_source'] == COLS * ROWS == report['faces_parts_sum'] == report['combined']['faces']
    assert report['every_face_in_exactly_one_part'] and report['source_unchanged']
    assert report['border_vertices_duplicated'] == 2 * (ROWS + 1)    # two part borders, ROWS+1 vertices each
    assert sorted(report['labels_present']) == ['0', '1', '2', '3']
    checks = {}
    for part, e in exp.items():
        r = report['parts'][part]
        assert (r['faces'], r['vertices']) == (e['faces'], e['vertices']), (part, r['faces'], r['vertices'])
        assert r['vertex_groups'] == e['groups'] == r['vertex_groups_source'], part
        assert r['weight_mismatched_vertices'] == 0 and r['max_vertex_move_m'] == 0.0, part
        assert r['max_normal_angle_deg'] < 0.5 and r['max_uv_delta'] < 1e-6, part
        for g, w in e['weight_sums'].items():
            assert abs(r['weight_sums'][g] - w) < 1e-5, (part, g, r['weight_sums'][g], w)
        assert all((out / r['files'][k]['path']).is_file() for k in ('fbx', 'glb', 'render')), part
        checks[part] = {'faces': r['faces'], 'weight_sums': r['weight_sums']}
    assert [s['material'] for s in report['parts']['UpperBody']['material_sections']] == ['Cloth']
    assert [s['material'] for s in report['parts']['Hair']['material_sections']] == ['Hair']
    # reimport every file: FBX keeps faces and weights, GLB keeps the triangles
    for part, e in list(exp.items()) + [('_combined', None)]:
        r = report['combined'] if part == '_combined' else report['parts'][part]
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=str(out / r['files']['fbx']['path']))
        meshes = [o for o in bpy.data.objects if o.type == 'MESH']
        arms = [o for o in bpy.data.objects if o.type == 'ARMATURE']
        assert len(meshes) == 1 and len(arms) == 1, part
        m = meshes[0]
        assert len(m.data.polygons) == r['faces'], (part, len(m.data.polygons))
        assert any(mod.type == 'ARMATURE' and mod.object == arms[0] for mod in m.modifiers), part
        sums = {}
        for v in m.data.vertices:
            for g in v.groups:
                n = m.vertex_groups[g.group].name
                sums[n] = sums.get(n, 0.0) + g.weight
        for g, w in r['weight_sums'].items():
            assert abs(sums.get(g, 0.0) - w) < 1e-4, ('fbx', part, g, sums.get(g), w)
        assert 'root' in arms[0].data.bones, part
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=str(out / r['files']['glb']['path']))
        # the glTF importer adds an icosphere as the bone display shape: count the skinned meshes only
        meshes = [o for o in bpy.data.objects if o.type == 'MESH' and any(mod.type == 'ARMATURE' for mod in o.modifiers)]
        tris = sum(len(p.vertices) - 2 for o in meshes for p in o.data.polygons)
        assert tris == r['tris'], ('glb', part, tris, r['tris'])
        assert any(mod.type == 'ARMATURE' for o in meshes for mod in o.modifiers), part
    (out / 'fixture-result.json').write_text(json.dumps({'status': 'pass', 'parts': checks}, indent=1))
    print('SPLIT_FIXTURE_PASS')


if __name__ == '__main__':
    mode, folder = sys.argv[sys.argv.index('--') + 1:]
    {'create': create, 'verify': verify}[mode](Path(folder).resolve())
