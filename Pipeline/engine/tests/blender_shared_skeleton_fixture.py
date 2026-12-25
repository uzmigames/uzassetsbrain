"""Two generic export copies; identical skeleton, only B weights its dummy tail."""
import hashlib
import json
from pathlib import Path
import runpy
import sys
import bpy

ROOT = Path(__file__).resolve().parents[3]
out = Path(sys.argv[sys.argv.index('--') + 1]).resolve()
donor = ROOT / 'Docs/analysis/production-stage-tools/pilots/bone-roundtrip-20261025/source.blend'
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
donor_hash = sha(donor)
out.mkdir(parents=True, exist_ok=True)
manifest = {'donor': str(donor), 'donor_sha256': donor_hash, 'forms': {}}
for form in ('A', 'B'):
    source = out / f'source-{form}.blend'
    if source.exists():
        raise RuntimeError('Refusing overwrite: ' + str(source))
    bpy.ops.wm.open_mainfile(filepath=str(donor))
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    arm = bpy.data.objects['Armature']
    mesh_names = {'Bar': 'Body'}
    if form == 'B':
        verts = [(x, y, z) for z in (.48, .52) for x, y in ((-.02, .8), (.02, .8), (.02, 1.0), (-.02, 1.0))]
        faces = [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
        me = bpy.data.meshes.new('DummyTailMesh'); me.from_pydata(verts, [], faces)
        obj = bpy.data.objects.new('DummyTail', me); bpy.context.collection.objects.link(obj)
        me.materials.append(bpy.data.materials['Fixture'])
        obj.vertex_groups.new(name='tail_08').add(list(range(8)), 1.0, 'REPLACE')
        obj.modifiers.new('Armature','ARMATURE').object = arm; obj.parent = arm
        mesh_names['DummyTail'] = 'Tail'
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(source))
    expected = {b.name: {'parent': b.parent.name if b.parent else None,
                        'translation_cm': [b.head_local.x*100,-b.head_local.y*100,b.head_local.z*100]}
                for b in arm.data.bones}
    manifest['forms'][form] = {'source':str(source),'source_sha256':sha(source),'bones':expected,
                              'tail_weighted_vertices': 8 if form == 'B' else 0}
    cfg = {'staging': str(out/'export'), 'skm': {'name':f'SKM_Shared{form}','armature':'Armature',
           'meshes':mesh_names,'material_slots':{'Fixture':'Body'},'required_bones':list(expected)}}
    config = out/f'config-{form}.json'; config.write_text(json.dumps(cfg,indent=2))
    (out/'expected.json').write_text(json.dumps(manifest,indent=2))
    sys.argv = ['export','--',str(config),str(ROOT)]
    runpy.run_path(str(ROOT/'Pipeline/engine/export_skm_blender.py'),run_name='__main__')
    assert sha(source) == manifest['forms'][form]['source_sha256']
assert sha(donor) == donor_hash
assert manifest['forms']['A']['bones'] == manifest['forms']['B']['bones']
(out/'blender-receipt.json').write_text(json.dumps({'status':'pass','donor_hash_unchanged':True,
    'sources_unchanged':True,'bone_count':len(expected),'A_tail_weighted_vertices':0,'B_tail_weighted_vertices':8},indent=2))
print('SHARED_SKELETON_FIXTURE_PASS')
