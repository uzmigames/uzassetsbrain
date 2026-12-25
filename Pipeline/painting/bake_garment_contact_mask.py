"""Bake localized garment grime by distance to selected low hem edges.

Blender background, no source scene mutation on disk. Distances in world meters.
The output is a technical UV mask, not an albedo texture. Inspect edge selection.
"""
import argparse,bpy,bmesh,json,numpy as np,sys
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument('--scene',required=True);p.add_argument('--low-object',required=True)
p.add_argument('--output',required=True);p.add_argument('--resolution',type=int,default=2048)
p.add_argument('--edge-max-z',type=float,default=.52);p.add_argument('--reach',type=float,default=.065)
p.add_argument('--noise-scale',type=float,default=95)
a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
if a.reach<=0:raise ValueError('reach must be positive')
bpy.ops.wm.open_mainfile(filepath=a.scene);s=bpy.context.scene;original=bpy.data.objects[a.low_object]
dg=bpy.context.evaluated_depsgraph_get();mesh=bpy.data.meshes.new_from_object(original.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg);mesh.transform(original.matrix_world)
o=bpy.data.objects.new('Contact mask target',mesh);s.collection.objects.link(o)
for ob in s.objects:
 if ob.type=='MESH':ob.hide_render=ob!=o
bpy.ops.object.select_all(action='DESELECT');o.hide_set(False);o.select_set(True);bpy.context.view_layer.objects.active=o
bm=bmesh.new();bm.from_mesh(mesh);edges=[]
for e in bm.edges:
 if not e.is_boundary:continue
 x,y=e.verts;mid=(x.co+y.co)*.5;delta=y.co-x.co
 if mid.z<=a.edge_max_z and abs(delta.normalized().z)<.75:edges.append((np.array(x.co),np.array(y.co)))
bm.free()
if not edges:raise ValueError('No hem edges matched selection')
v=np.array([x.co[:] for x in mesh.vertices],float);distance=np.full(len(v),1e6)
for start,end in edges:
 d=end-start;t=np.clip(((v-start)@d)/(d@d),0,1);distance=np.minimum(distance,np.linalg.norm(v-(start+t[:,None]*d),axis=1))
attr=mesh.attributes.new('ContactDistance','FLOAT','POINT');attr.data.foreach_set('value',distance.astype(np.float32))
m=bpy.data.materials.new('Hem contact mask');m.use_nodes=True;mesh.materials.clear();mesh.materials.append(m)
n=m.node_tree.nodes;n.clear();L=m.node_tree.links.new
at=n.new('ShaderNodeAttribute');at.attribute_name=attr.name
mr=n.new('ShaderNodeMapRange');L(at.outputs['Fac'],mr.inputs[0]);mr.inputs['From Min'].default_value=0;mr.inputs['From Max'].default_value=a.reach;mr.inputs['To Min'].default_value=1;mr.inputs['To Max'].default_value=0
pos=n.new('ShaderNodeNewGeometry');noise=n.new('ShaderNodeTexNoise');L(pos.outputs['Position'],noise.inputs['Vector']);noise.inputs['Scale'].default_value=a.noise_scale;noise.inputs['Detail'].default_value=4;noise.inputs['Roughness'].default_value=.7
ramp=n.new('ShaderNodeValToRGB');L(noise.outputs['Fac'],ramp.inputs[0]);ramp.color_ramp.elements[0].position=.27;ramp.color_ramp.elements[1].position=.64
mult=n.new('ShaderNodeMath');mult.operation='MULTIPLY';L(mr.outputs[0],mult.inputs[0]);L(ramp.outputs[0],mult.inputs[1])
em=n.new('ShaderNodeEmission');L(mult.outputs[0],em.inputs[0]);out=n.new('ShaderNodeOutputMaterial');L(em.outputs[0],out.inputs[0])
im=bpy.data.images.new('Garment_Contact',a.resolution,a.resolution,alpha=False,float_buffer=True);im.colorspace_settings.name='Non-Color';tex=n.new('ShaderNodeTexImage');tex.image=im;n.active=tex
s.render.engine='CYCLES';s.cycles.samples=1;s.view_settings.view_transform='Raw';s.view_settings.look='None';s.view_settings.exposure=0;s.view_settings.gamma=1
bpy.ops.object.bake(type='EMIT',use_selected_to_active=False,margin=16)
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='BW';s.render.image_settings.color_depth='16'
Path(a.output).parent.mkdir(parents=True,exist_ok=True);im.save_render(a.output,scene=s)
print('CONTACT_MASK_COMPLETE',json.dumps({'parameters':vars(a),'selected_edges':len(edges),'distance_field':'closest world-space selected segment, interpolated across low triangles'}),flush=True)
