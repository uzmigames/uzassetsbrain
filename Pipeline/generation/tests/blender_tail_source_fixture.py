"""Inspect the exact saved procedural tail; no scene mutation or rendering."""
import json
from pathlib import Path
import sys
import bmesh
import bpy
import numpy as np

folder=Path(sys.argv[sys.argv.index('--')+1]).resolve()
record=json.loads((folder/'tail-source.json').read_text())
bpy.ops.wm.open_mainfile(filepath=str(folder/'tail-source.blend'),load_ui=False)
obj=bpy.data.objects[record['object']];mesh=obj.data
assert np.allclose(np.array(obj.matrix_world),np.eye(4))
assert bpy.context.scene.unit_settings.scale_length==1
assert len(mesh.materials)==1
for centre,radius,ring in zip(record['ring_centres_m'],record['radii_m'],record['rings']):
    positions=np.array([mesh.vertices[i].co[:] for i in ring])
    np.testing.assert_allclose(positions.mean(axis=0),centre,rtol=0,atol=2e-7)
    np.testing.assert_allclose(np.linalg.norm(positions-np.array(centre),axis=1),radius,rtol=0,atol=2e-7)
bm=bmesh.new();bm.from_mesh(mesh)
assert all(edge.is_manifold for edge in bm.edges)
assert bm.calc_volume(signed=True)>0
assert len(bm.verts)-len(bm.edges)+len(bm.faces)==2
assert all(face.calc_area()>1e-12 for face in bm.faces)
bm.free()
uv=np.array([item.uv[:] for item in mesh.uv_layers.active.data])
assert uv.min()>=0 and uv.max()<=1
for face in mesh.polygons:
    points=uv[list(face.loop_indices)]
    area=np.sum(points[:,0]*np.roll(points[:,1],-1)-points[:,1]*np.roll(points[:,0],-1))/2
    assert area>0,(face.index,area)
assert record['saved_reopened_identical'] is True
assert len(record['guide']['bones'])==8
np.testing.assert_allclose(record['guide']['points_m'][0],record['attachment']['position_m'])
np.testing.assert_allclose(record['guide']['points_m'][-1],record['tip_m'])
result={'status':'pass','vertices':len(mesh.vertices),'faces':len(mesh.polygons),'closed_manifold':True,
        'positive_volume':True,'euler_characteristic':2,'ring_radius_tolerance_m':2e-7,
        'uv_in_0_1':True,'uv_positive_area_every_face':True,'metre_identity_transform':True,
        'saved_reopened_identical':True,'guide_bones':8,'length_m':record['length_m']}
(folder/'fixture-result.json').write_text(json.dumps(result,indent=2))
print('TAIL_FIXTURE_PASS',json.dumps(result))
