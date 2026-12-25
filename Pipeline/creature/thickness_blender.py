"""blender -b --factory-startup --python thickness_blender.py -- MESH.npz OUT.npz: per face, the distance to the next surface behind it (th: thickness) and in front of it (op: opening), metres; 9 where nothing is met. MESH.npz: co, tri"""
import bpy,sys,numpy as np,time; from mathutils.bvhtree import BVHTree; from mathutils import Vector as V
i,o=sys.argv[sys.argv.index('--')+1:]; t0=time.time(); d=np.load(i); co,tri=d['co'],d['tri']; b=BVHTree.FromPolygons(co.tolist(),tri.tolist(),all_triangles=True); a=co[tri]; c=a.mean(1); n=np.cross(a[:,1]-a[:,0],a[:,2]-a[:,0]); n/=np.linalg.norm(n,axis=1,keepdims=True)+1e-30; th=np.full(len(tri),9.); op=np.full(len(tri),9.)
for k,(p,q) in enumerate(zip(c.tolist(),n.tolist())):
    p,q=V(p),V(q); h=b.ray_cast(p-q*2e-5,-q); th[k]=h[3] if h[0] else 9; h=b.ray_cast(p+q*2e-5,q); op[k]=h[3] if h[0] else 9
np.savez(o,th=th.astype('f'),op=op.astype('f')); print('THICK',len(tri),np.percentile(th*1000,[5,25,50,75]).round(1),round(time.time()-t0))
