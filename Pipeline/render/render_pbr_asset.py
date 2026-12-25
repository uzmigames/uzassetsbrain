"""Refresh a packed Blender review scene from UzPainter maps; isolated CLI worker.

Preserves source geometry/UV and existing lighting. Exporters receive copies.
Example: blender -b --python render_pbr_asset.py -- --scene scene.blend ...
"""
import argparse,bpy,hashlib,json,numpy as np,sys
from pathlib import Path
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
import gpu_turn
p=argparse.ArgumentParser()
for name in ['scene','textures','output','review','exports','report','views']:p.add_argument('--'+name,required=True)
p.add_argument('--low-object',required=True);p.add_argument('--high-scene');p.add_argument('--high-object')
p.add_argument('--samples',type=int,default=128);p.add_argument('--resolution',type=int,default=2560)
a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
bpy.ops.wm.open_mainfile(filepath=a.scene)
bpy.context.preferences.filepaths.save_version=0;bpy.context.preferences.filepaths.file_preview_type='NONE'
s=bpy.context.scene;low=bpy.data.objects[a.low_object]
def hashes():
 m=low.data
 if m.uv_layers.active is None:raise ValueError('The low mesh requires a validated active UV map')
 m.calc_loop_triangles()
 v=np.empty(len(m.vertices)*3,np.float32);m.vertices.foreach_get('co',v)
 uv=np.empty(len(m.loops)*2,np.float32);m.uv_layers.active.data.foreach_get('uv',uv)
 # Loop triangles support mixed quads/tris; triangle-only legacy hashes stay stable.
 f=np.array([t.vertices[:] for t in m.loop_triangles],np.int32)
 counts=np.array([p.loop_total for p in m.polygons],np.int32)
 corners=np.empty(len(m.loops),np.int32);m.loops.foreach_get('vertex_index',corners)
 return {'geometry_sha256':hashlib.sha256(v.tobytes()+f.tobytes()).hexdigest(),'topology_sha256':hashlib.sha256(counts.tobytes()+corners.tobytes()).hexdigest(),'uv_sha256':hashlib.sha256(uv.tobytes()).hexdigest(),'triangles':len(m.loop_triangles),'polygons':len(m.polygons),'hash_contract':'base_local_float32_loop_triangles_int32; topology_counts_and_corners_int32; uv_loop_float32'}
before=hashes();directory=Path(a.textures)
for folder in (Path(a.output).parent,Path(a.review),Path(a.exports),Path(a.report).parent):folder.mkdir(parents=True,exist_ok=True)
for mat in low.data.materials:
 if not mat or not mat.use_nodes:continue
 for node in mat.node_tree.nodes:
  if node.type!='TEX_IMAGE' or not node.image:continue
  path=directory/Path(node.image.filepath).name
  if not path.is_file():continue
  space=node.image.colorspace_settings.name;node.image=bpy.data.images.load(str(path),check_existing=False);node.image.colorspace_settings.name=space
collection=bpy.data.collections.get('Low_and_UV')
if collection is None:
 collection=bpy.data.collections.new('Low_and_UV');s.collection.children.link(collection)
for c in list(low.users_collection):c.objects.unlink(low)
collection.objects.link(low)
if a.high_scene and a.high_object:
 with bpy.data.libraries.load(a.high_scene,link=False) as (src,dst):dst.objects=[a.high_object]
 high=dst.objects[0];assert high is not None
 hc=bpy.data.collections.new('High_Work');s.collection.children.link(hc);hc.objects.link(high);high.hide_render=True;high.hide_set(True)
 # Pack useful original color tiles as source data if already in this scene.
for kind in ['gltf','fbx']:
 copy=low.copy();copy.data=low.data.copy();s.collection.objects.link(copy)
 bpy.ops.object.select_all(action='DESELECT');copy.hide_set(False);copy.select_set(True);bpy.context.view_layer.objects.active=copy
 target=str(Path(a.exports)/(Path(a.output).stem+('.glb' if kind=='gltf' else '.fbx')))
 if kind=='gltf':bpy.ops.export_scene.gltf(filepath=target,use_selection=True,export_format='GLB')
 else:bpy.ops.export_scene.fbx(filepath=target,use_selection=True,add_leaf_bones=False,axis_forward='-Z',axis_up='Y')
 mesh=copy.data;bpy.data.objects.remove(copy,do_unlink=True);bpy.data.meshes.remove(mesh)
assert before==hashes(),'Export changed the authoritative low/UV'
bpy.context.view_layer.objects.active=low;low.select_set(True)
for image in list(bpy.data.images):
 if image.users==0 and image.name not in ('Render Result','Viewer Node'):bpy.data.images.remove(image)
for image in bpy.data.images:
 if image.source=='FILE' and not image.packed_file:image.pack()
gpu_turn.queue();s.render.engine='CYCLES';s.cycles.samples=a.samples;s.cycles.use_denoising=True
prefs=bpy.context.preferences.addons['cycles'].preferences
try:
 prefs.compute_device_type='OPTIX';prefs.get_devices()
 for device in prefs.devices:device.use=device.type=='OPTIX'
 if any(d.use for d in prefs.devices):s.cycles.device='GPU'
except Exception:pass
s.render.resolution_x=s.render.resolution_y=a.resolution;s.render.resolution_percentage=100
bpy.ops.wm.save_as_mainfile(filepath=a.output)
views=json.loads(Path(a.views).read_text());camera=s.camera
camera_basis=camera.matrix_basis.copy();camera_mode=camera.rotation_mode;camera_lens=camera.data.lens
for view in views:
 camera.rotation_mode=camera_mode;camera.matrix_basis=camera_basis.copy();camera.data.lens=camera_lens
 if 'position' in view:
  camera.rotation_mode='XYZ';camera.location=view['position'];camera.rotation_euler=(Vector(view['target'])-camera.location).to_track_quat('-Z','Y').to_euler();camera.data.lens=view.get('lens',65)
 s.render.resolution_x=s.render.resolution_y=view.get('resolution',a.resolution);s.cycles.samples=view.get('samples',a.samples)
 s.render.filepath=str(Path(a.review)/view['filename']);bpy.ops.render.render(write_still=True)
report=Path(a.report);data=json.loads(report.read_text(encoding='utf-8')) if report.exists() else {}
data['render_validation']={'source':before,'final':hashes(),'geometry_uv_unchanged':before==hashes(),'textures':[{ 'name':q.name,'bytes':q.stat().st_size} for q in directory.glob('*.png')],'lighting':'Preserved from the supplied scene','views':[v['filename'] for v in views]}
report.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
print('RENDER_AND_VALIDATION_COMPLETE',flush=True)
