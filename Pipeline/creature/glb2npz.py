"""blender -b --python glb2npz.py -- IN.glb OUT.npz HEIGHT_M: largest mesh, metres, centred, triangles; vertices at one place welded"""
import bpy,sys,numpy as np
src,out,h=sys.argv[sys.argv.index('--')+1:]
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=src)
o=max((x for x in bpy.data.objects if x.type=='MESH'),key=lambda x:len(x.data.polygons)); bpy.context.view_layer.update(); me=o.data; me.calc_loop_triangles()
v=np.empty(len(me.vertices)*3); me.vertices.foreach_get('co',v); v=v.reshape(-1,3); M=np.array(o.matrix_world); v=v@M[:3,:3].T+M[:3,3]
t=np.empty(len(me.loop_triangles)*3,np.int32); me.loop_triangles.foreach_get('vertices',t); t=t.reshape(-1,3)
s=float(h)/np.ptp(v[:,2]); v=(v-(v.max(0)+v.min(0))/2)*s
_,i,inv=np.unique(np.round(v,7),axis=0,return_index=True,return_inverse=True); inv=inv.reshape(-1); v=v[i]; t=inv[t]; t=t[(t[:,0]!=t[:,1])&(t[:,1]!=t[:,2])&(t[:,0]!=t[:,2])]
np.savez(out,co=v,tri=t); print('NPZ',len(v),len(t),np.ptp(v,0).round(3))
