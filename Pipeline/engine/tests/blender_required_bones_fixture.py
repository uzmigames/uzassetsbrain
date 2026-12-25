"""Private generic bar fixture. Writes independent expectation BEFORE export policy runs."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import sys
import bpy

ROOT = Path(__file__).resolve().parents[3]
ap = argparse.ArgumentParser()
ap.add_argument('--out', required=True)
a = ap.parse_args(sys.argv[sys.argv.index('--') + 1:])
out = Path(a.out).resolve()
out.mkdir(parents=True, exist_ok=True)
source = out / 'source.blend'
if source.exists():
    raise RuntimeError('Fixture source exists; refusing overwrite')
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
bpy.context.preferences.filepaths.file_preview_type = 'NONE'
data = bpy.data.armatures.new('FixtureSkeleton')
arm = bpy.data.objects.new('Armature', data)
bpy.context.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm
arm.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
definitions = [('root', None, (0, 0, 0), (0, .2, 0), False),
               ('lower', 'root', (0, 0, 0), (0, 0, 1), True),
               ('upper', 'lower', (0, 0, 1), (0, 0, 2), True),
               ('weapon_r', 'upper', (.1, 0, 1.8), (.3, 0, 1.8), False),
               ('ik_leaf', 'root', (.4, .2, .2), (.4, .2, .4), False)]
for i in range(1, 9):
    definitions.append((f'tail_{i:02}', 'lower' if i == 1 else f'tail_{i-1:02}',
                        (0, i * .1, .5), (0, (i + 1) * .1, .5), False))
for name, parent, head, tail, deform in definitions:
    bone = data.edit_bones.new(name)
    bone.head, bone.tail, bone.use_deform = head, tail, deform
    if parent:
        bone.parent = data.edit_bones[parent]
bpy.ops.object.mode_set(mode='OBJECT')
vertices = [(x, y, z) for z in (0, 1, 2) for x, y in ((-.1, -.1), (.1, -.1), (.1, .1), (-.1, .1))]
faces = [(3, 2, 1, 0), (8, 9, 10, 11)]
for j in (0, 4):
    faces.extend((j+i, j+(i+1)%4, j+4+(i+1)%4, j+4+i) for i in range(4))
mesh = bpy.data.meshes.new('BarMesh')
mesh.from_pydata(vertices, [], faces)
obj = bpy.data.objects.new('Bar', mesh)
bpy.context.collection.objects.link(obj)
mesh.materials.append(bpy.data.materials.new('Fixture'))
for name, indices in [('lower', list(range(8))), ('upper', list(range(8, 12)))]:
    obj.vertex_groups.new(name=name).add(indices, 1.0, 'REPLACE')
obj.modifiers.new('Armature', 'ARMATURE').object = arm
obj.parent = arm
bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=str(source))
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
expected = {'source': str(source), 'source_sha256': sha(source),
            'bones': {b.name: {'parent': b.parent.name if b.parent else None,
                              'translation_cm': [b.head_local.x * 100, -b.head_local.y * 100, b.head_local.z * 100],
                              'source_use_deform': b.use_deform} for b in data.bones},
            'dimensions_cm': [20, 20, 200], 'max_position_error_cm': .1, 'max_dimension_relative_error': .005}
(out / 'expected.json').write_text(json.dumps(expected, indent=2))
required = [name for name, _, _, _, deform in definitions if not deform]
cfg = {'staging': str(out / 'export'), 'skm': {'armature': 'Armature', 'name': 'SKM_BoneRoundtrip',
       'meshes': {'Bar': 'Body'}, 'material_slots': {'Fixture': 'Body'}, 'required_bones': required}}
(out / 'export-config.json').write_text(json.dumps(cfg, indent=2))
sys.argv = ['export', '--', str(out / 'export-config.json'), str(ROOT)]
runpy.run_path(str(ROOT / 'Pipeline/engine/export_skm_blender.py'), run_name='__main__')
assert sha(source) == expected['source_sha256'], 'source changed'
fbx = out / 'export/SKM_BoneRoundtrip.fbx'
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(fbx), automatic_bone_orientation=False)
imported = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
actual = {b.name: {'parent': b.parent.name if b.parent else None,
                   'head_m': list(imported.matrix_world @ b.head_local)} for b in imported.data.bones}
assert set(actual) == set(expected['bones']), (set(actual), set(expected['bones']))
assert all(actual[n]['parent'] == b['parent'] for n, b in expected['bones'].items())
receipt = {'status': 'blender_roundtrip_pass_ue_pending', 'bone_count': len(actual), 'bones': actual,
           'source_sha256_unchanged': sha(source) == expected['source_sha256'], 'fbx_sha256': sha(fbx)}
(out / 'blender-receipt.json').write_text(json.dumps(receipt, indent=2))
print('REQUIRED_BONES_FIXTURE_PASS', json.dumps(receipt))
