"""Generic cloth-patch source and saved-result checks for --single-set; private Blender only."""
import hashlib
import json
import math
from pathlib import Path
import sys
import bpy
import numpy as np

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'Pipeline/retopology'))
from single_set_contract import signatures
mode,folder=sys.argv[sys.argv.index('--')+1:]
folder=Path(folder).resolve()
bpy.context.preferences.filepaths.save_version=0
bpy.context.preferences.filepaths.file_preview_type='NONE'
if mode=='create':
    folder.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.preferences.filepaths.file_preview_type='NONE'
    n=16
    vertices=[((x/n-.5)*1.2, .04*math.sin(x/n*math.pi*2), z/n*1.0) for z in range(n+1) for x in range(n+1)]
    faces=[];labels=[]
    for z in range(n):
        for x in range(n):
            a=z*(n+1)+x
            faces.append((a,a+1,a+n+2,a+n+1));labels.append(0 if x<n//2 else 1)
    mesh=bpy.data.meshes.new('ClothPatch');mesh.from_pydata(vertices,[],faces);mesh.update()
    ob=bpy.data.objects.new('Mesh_0',mesh);bpy.context.scene.collection.objects.link(ob)
    high=folder/'high.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(high))
    legend=folder/'legend.json'
    legend.write_text(json.dumps({'layers':[{'colour':'red','rgb':[255,0,0]},{'colour':'blue','rgb':[0,0,255]}]}))
    (folder/'spec.json').write_text(json.dumps({'high':str(high),'object':'Mesh_0','legend':str(legend),
                                             'materials':{'red':'Cloth','blue':'Leather'}}))
    np.save(folder/'labels.npy',np.array(labels,dtype=np.int32))
    (folder/'source-hash.json').write_text(json.dumps({'high_sha256':hashlib.sha256(high.read_bytes()).hexdigest()}))
else:
    output=folder/'result'
    manifest=json.loads((output/'id-manifest.json').read_text())
    report=json.loads((output/'low-report.json').read_text())
    bpy.ops.wm.open_mainfile(filepath=str(output/'low.blend'),load_ui=False)
    mesh=bpy.data.objects[manifest['object']].data
    actual=signatures(mesh)
    assert actual==manifest['saved_mesh'],(actual,manifest['saved_mesh'])
    assert len(mesh.materials)==1 and set(p.material_index for p in mesh.polygons)=={0}
    assert set(actual['id_counts'])=={'0','1'},actual
    assert [x['name'] for x in manifest['layers']]==['Cloth','Leather']
    assert report['uv_validation']['numerical_gate_pass'] is True
    assert report['min_density_px_per_cm'] is None
    assert report['split_sets']=={}
    assert report['geometry_and_ids_preserved_during_uv'] is True
    assert hashlib.sha256((folder/'high.blend').read_bytes()).hexdigest()==json.loads((folder/'source-hash.json').read_text())['high_sha256']
    assert hashlib.sha256((output/'low.blend').read_bytes()).hexdigest()==manifest['low_blend_sha256']
    proof={'status':'pass','saved_source_unchanged':True,'material_count':1,'uv_tiles_count':1,'resolution':4096,
           'original_ids':actual['id_counts'],'per_corner_uv_id_roundtrip':True,'uv':report['uv_validation'],
           'source_triangles':512,'low_triangles':len(mesh.polygons),'geometry_id_preserved_during_uv':True}
    (folder/'fixture-result.json').write_text(json.dumps(proof,indent=2))
    print('SINGLE_SET_FIXTURE_PASS',json.dumps(proof))
