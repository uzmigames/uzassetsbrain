"""Bake physical-scale stitches and an inset edge band from a garment's open edges.

Blender background: --scene FILE --low-object NAME --output-dir DIR [options].
The source scene is never saved. This is a starting mask, not an automatic choice
of which garment edges should be sewn: inspect and exclude frayed/open regions.
Coordinates and distance arguments use Blender world units (meters in this project).
"""
import argparse, bpy, bmesh, json, sys, random
from pathlib import Path
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'render'))
import gpu_turn

p=argparse.ArgumentParser()
p.add_argument('--scene',required=True);p.add_argument('--low-object',required=True)
p.add_argument('--output-dir',required=True);p.add_argument('--resolution',type=int,default=2048)
p.add_argument('--inset',type=float,default=.006);p.add_argument('--spacing',type=float,default=.008)
p.add_argument('--length',type=float,default=.004);p.add_argument('--radius',type=float,default=.0008)
p.add_argument('--min-z',type=float,default=.33);p.add_argument('--margin',type=int,default=0)
p.add_argument('--seed',type=int,default=0)
p.add_argument('--jitter',type=float,default=0,help='Fractional irregularity in stitch position and length, 0..0.5')
p.add_argument('--skip-probability',type=float,default=0,help='Deterministic missing stitches, 0..1')
p.add_argument('--unsewn-below',type=float,default=-100)
p.add_argument('--min-stitch-vertical',type=float,default=0,help='Below unsewn-below, omit edges whose absolute unit tangent Z is smaller')
a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);out=Path(a.output_dir);out.mkdir(parents=True,exist_ok=True)
if min(a.inset,a.spacing,a.length,a.radius)<=0:raise ValueError('Distances must be positive')
if not 0<=a.jitter<=.5 or not 0<=a.skip_probability<=1:raise ValueError('Invalid irregularity parameters')
bpy.ops.wm.open_mainfile(filepath=a.scene)
s=bpy.context.scene;original=bpy.data.objects[a.low_object];dg=bpy.context.evaluated_depsgraph_get()
mesh=bpy.data.meshes.new_from_object(original.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg)
mesh.transform(original.matrix_world)
low=bpy.data.objects.new('Mask bake target',mesh);s.collection.objects.link(low)
for obj in s.objects:
 if obj.type=='MESH':obj.hide_render=obj!=low
low.hide_set(False)
bm=bmesh.new();bm.from_mesh(mesh);bm.normal_update();bm.verts.ensure_lookup_table()
segments=[]
for e in bm.edges:
 if not e.is_boundary:continue
 v0,v1=e.verts;mid=(v0.co+v1.co)*.5
 if mid.z<a.min_z:continue
 face=e.link_faces[0];t=(v1.co-v0.co).normalized();n=face.normal.normalized()
 inward=face.calc_center_median()-mid;inward-=t*inward.dot(t);inward-=n*inward.dot(n)
 if inward.length<1e-7:continue
 inward.normalize()
 segments.append((v0.co.copy(),v1.co.copy(),inward,n))
bm.free()
def emission(name,value):
 mat=bpy.data.materials.new(name);mat.use_nodes=True;nodes=mat.node_tree.nodes;nodes.clear()
 em=nodes.new('ShaderNodeEmission');em.inputs['Color'].default_value=(value,value,value,1)
 output=nodes.new('ShaderNodeOutputMaterial');mat.node_tree.links.new(em.outputs[0],output.inputs[0]);return mat
black=emission('Mask background',0);white=emission('Mask source',1)
mesh.materials.clear();mesh.materials.append(black)
gpu_turn.queue();s.render.engine='CYCLES';s.cycles.samples=1;s.render.bake.use_clear=True;s.render.bake.margin=a.margin
s.view_settings.view_transform='Raw';s.view_settings.look='None';s.view_settings.exposure=0;s.view_settings.gamma=1
try:
 prefs=bpy.context.preferences.addons['cycles'].preferences;prefs.compute_device_type='OPTIX';prefs.get_devices()
 for d in prefs.devices:d.use=d.type=='OPTIX'
 if any(d.use for d in prefs.devices):s.cycles.device='GPU'
except Exception:pass
counts={}
rng=random.Random(a.seed)
for kind,radius in [('Stitches',a.radius),('EdgeBand',.002)]:
 curve=bpy.data.curves.new(kind,'CURVE');curve.dimensions='3D';curve.resolution_u=1;curve.bevel_depth=radius;curve.bevel_resolution=2;curve.resolution_u=2;curve.use_fill_caps=True
 source=bpy.data.objects.new(kind,curve);s.collection.objects.link(source);curve.materials.append(white)
 count=0
 def line(start,end):
  global count
  spline=curve.splines.new('POLY');spline.points.add(1)
  spline.points[0].co=(*start,1);spline.points[1].co=(*end,1);count+=1
 for v0,v1,inward,n in segments:
  tangent=v1-v0;length=tangent.length;tangent.normalize()
  offset=inward*a.inset+n*.0015
  if kind=='EdgeBand':line(v0+offset,v1+offset)
  else:
   if (v0.z+v1.z)*.5<a.unsewn_below and abs(tangent.z)<a.min_stitch_vertical:continue
   steps=max(1,round(length/a.spacing))
   for j in range(steps):
    if rng.random()<a.skip_probability:continue
    t=(j+.5+rng.uniform(-a.jitter,a.jitter))/steps
    mid=v0.lerp(v1,t)+offset+inward*rng.uniform(-a.jitter,a.jitter)*a.radius
    half=min(a.length*.5*(1+rng.uniform(-a.jitter,a.jitter)),length/steps*.32)
    line(mid-tangent*half,mid+tangent*half)
 image=bpy.data.images.new('Tunic_'+kind,width=a.resolution,height=a.resolution,alpha=False,float_buffer=True)
 image.colorspace_settings.name='Non-Color'
 node=black.node_tree.nodes.new('ShaderNodeTexImage');node.image=image;black.node_tree.nodes.active=node
 for ob in bpy.context.view_layer.objects:
  if ob:ob.select_set(False)
 source.select_set(True);bpy.context.view_layer.objects.active=source
 bpy.ops.object.convert(target='MESH');source=bpy.context.object
 low.select_set(True);bpy.context.view_layer.objects.active=low
 # Sparse curve hits must not be dilated: that joins stitches into a wide band.
 # UzPainter pads the final maps; this source mask intentionally keeps misses black.
 gpu_turn.bake(type='EMIT',use_selected_to_active=True,max_ray_distance=.012,cage_extrusion=.006,margin=a.margin)
 s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='BW';s.render.image_settings.color_depth='16'
 image.save_render(str(out/(kind+'.png')),scene=s)
 counts[kind]=count
 src_mesh=source.data;bpy.data.objects.remove(source,do_unlink=True);bpy.data.meshes.remove(src_mesh)
 black.node_tree.nodes.remove(node)
print('GARMENT_MASKS_COMPLETE',json.dumps({'segments':len(segments),'sources':counts,'parameters':vars(a)}),flush=True)
