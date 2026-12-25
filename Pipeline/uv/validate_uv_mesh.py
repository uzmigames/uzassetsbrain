"""Independent UV audit: Blender --background file --python this.py -- low_name texture_px [density_floor_px_cm].

Measures area-weighted SVD distortion/density, exact triangle clipping overlaps
(including adjacent mesh faces), edge-connected UV islands and island padding.
Updates the piece's report.json without modifying or saving its Blender file.
"""
import bpy,sys,json,hashlib,math,argparse
from pathlib import Path
import numpy as np
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('object');parser.add_argument('resolution',type=int);parser.add_argument('density_floor',type=float,nargs='?')
parser.add_argument('--material',help='audit only this material; source blend remains unchanged')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:]);obj=bpy.data.objects[args.object];resolution=args.resolution;floor=args.density_floor
ev=obj.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ev.to_mesh();m.calc_loop_triangles()
if args.material:
 import bmesh
 bm=bmesh.new();bm.from_mesh(m)
 remove=[f for f in bm.faces if not m.materials[f.material_index] or m.materials[f.material_index].name!=args.material]
 bmesh.ops.delete(bm,geom=remove,context='FACES');bm.to_mesh(m);bm.free();m.calc_loop_triangles()
 if not m.polygons:raise ValueError('No faces for requested material')
vertices=np.array([obj.matrix_world@v.co for v in m.vertices],dtype=np.float64)
loops=np.array([t.loops for t in m.loop_triangles]);indices=np.array([t.vertices for t in m.loop_triangles]);face_ids=np.array([t.polygon_index for t in m.loop_triangles])
all_uv=np.array([u.uv[:] for u in m.uv_layers.active.data]);uv=all_uv[loops];xyz=vertices[indices]
def cross(a,b):return a[...,0]*b[...,1]-a[...,1]*b[...,0]
e1=xyz[:,1]-xyz[:,0];e2=xyz[:,2]-xyz[:,0];L=np.linalg.norm(e1,axis=1)
cx=np.sum(e1*e2,axis=1)/np.maximum(L,1e-15);cy=np.sqrt(np.maximum(np.sum(e2*e2,axis=1)-cx*cx,0))
area3=L*cy*.5;area2=cross(uv[:,1]-uv[:,0],uv[:,2]-uv[:,0])*.5
B=np.zeros((len(xyz),2,2));B[:,0,0]=L;B[:,0,1]=cx;B[:,1,1]=cy
D=np.stack((uv[:,1]-uv[:,0],uv[:,2]-uv[:,0]),axis=2)
valid=(area3>1e-14)&(abs(area2)>1e-14)
sv=np.linalg.svd(D[valid]@np.linalg.inv(B[valid]),compute_uv=False);aniso=sv[:,0]/sv[:,1]
density=np.sqrt(abs(area2[valid])/area3[valid])*resolution/100
def quant(values,weights,qs):
 order=np.argsort(values);return np.interp(np.array(qs)*weights.sum(),np.cumsum(weights[order]),values[order]).round(4).tolist()
parent=list(range(len(m.polygons)))
def find(x):
 while parent[x]!=x:parent[x]=parent[parent[x]];x=parent[x]
 return x
edge_owner={};edge_records=[]
for p in m.polygons:
 ls=list(p.loop_indices)
 for k,l in enumerate(ls):
  n=ls[(k+1)%len(ls)];a=(m.loops[l].vertex_index,*np.round(all_uv[l],6));b=(m.loops[n].vertex_index,*np.round(all_uv[n],6));key=tuple(sorted((a,b)))
  if key in edge_owner:parent[find(p.index)]=find(edge_owner[key])
  else:edge_owner[key]=p.index
  edge_records.append((key,p.index,all_uv[l],all_uv[n]))
roots=sorted({find(i) for i in parent});counts=[sum(find(int(f))==r for f in face_ids) for r in roots]
# Broad phase in UV; exact convex clipping rejects touching edges (zero area).
mins=uv.min(1);maxs=uv.max(1);bins={};G=64
for i in range(len(uv)):
 lo=np.floor(mins[i]*G).astype(int);hi=np.floor(maxs[i]*G).astype(int)
 for x in range(lo[0],hi[0]+1):
  for y in range(lo[1],hi[1]+1):bins.setdefault((x,y),[]).append(i)
def clipped_area(a,b):
 poly=[p.copy() for p in a];orient=1 if cross(b[1]-b[0],b[2]-b[0])>=0 else -1
 for k in range(3):
  start=b[k];edge=b[(k+1)%3]-start;out=[]
  if not poly:return 0.
  prev=poly[-1];dp=orient*cross(edge,prev-start)
  for cur in poly:
   dc=orient*cross(edge,cur-start)
   if (dc>=0)!=(dp>=0):out.append(prev+(cur-prev)*(dp/(dp-dc)))
   if dc>=0:out.append(cur)
   prev=cur;dp=dc
  poly=out
 if len(poly)<3:return 0.
 p=np.array(poly);return abs(np.sum(cross(p,np.roll(p,-1,axis=0))))*.5
checked=set();overlap=[]
for bucket in bins.values():
 for pos,i in enumerate(bucket):
  for j in bucket[pos+1:]:
   pair=(i,j)
   if pair in checked:continue
   checked.add(pair)
   if np.any(np.minimum(maxs[i],maxs[j])-np.maximum(mins[i],mins[j])<=1e-12):continue
   area=clipped_area(uv[i],uv[j])
   if area>1e-12:overlap.append([int(i),int(j),float(area)])
# Edge segments belonging to only one face are island boundaries.
owners={}
for key,fi,a,b in edge_records:owners.setdefault(key,[]).append((fi,a,b))
island_segments={r:[] for r in roots}
for records in owners.values():
 if len(records)==1:
  fi,a,b=records[0];island_segments[find(fi)].append((a,b))
def point_segment(p,a,b):
 d=b-a;t=np.clip(np.sum((p-a)*d,axis=-1)/np.maximum(np.sum(d*d,axis=-1),1e-30),0,1)
 return np.linalg.norm(p-a-t[...,None]*d,axis=-1)
gap=1.;pair_min=None
segment_arrays={r:np.array(island_segments[r]) for r in roots}
# UV chart bounding boxes give a conservative distance lower bound. Skip pairs
# that cannot improve the current minimum; exact segment distances remain the test.
segment_bounds={r:(a.reshape(-1,2).min(0),a.reshape(-1,2).max(0)) for r,a in segment_arrays.items() if len(a)}
for k,ra in enumerate(roots):
 A=segment_arrays[ra]
 if not len(A):continue
 alo,ahi=segment_bounds[ra]
 for rb in roots[k+1:]:
  B=segment_arrays[rb]
  if not len(B):continue
  blo,bhi=segment_bounds[rb]
  lower_bound=np.maximum(np.maximum(alo-bhi,blo-ahi),0.)
  if np.dot(lower_bound,lower_bound)>=gap*gap:continue
  a=A[:,0,None,:];b=A[:,1,None,:];c=B[None,:,0,:];d=B[None,:,1,:]
  dist=min(float(point_segment(a,c,d).min()),float(point_segment(b,c,d).min()),float(point_segment(c,a,b).min()),float(point_segment(d,a,b).min()))
  if dist<gap:gap=dist;pair_min=[ra,rb]
outside=int(np.any((uv< -1e-7)|(uv>1+1e-7),axis=(1,2)).sum());zero=int((abs(area2)<1e-12).sum())
result={'object':obj.name,'texture_px':resolution,'triangles':len(uv),'uv_islands':len(roots),'triangles_per_island':sorted(counts),'uv_zero_area_triangles':zero,'uv_flipped_triangles':int((area2< -1e-12).sum()),'uv_outside_unit_square_triangles':outside,'exact_overlap_pairs':len(overlap),'exact_overlap_area':float(sum(p[2] for p in overlap)),'exact_overlap_method':'Sutherland-Hodgman triangle clipping; shared mesh vertices are NOT excluded','anisotropy_area_weighted_p50_p90_p95_p99':quant(aniso,area3[valid],[.5,.9,.95,.99]),'surface_fraction_anisotropy_over_2':float(area3[valid][aniso>2].sum()/area3[valid].sum()),'texel_density_area_weighted_p10_p50_p90':quant(density,area3[valid],[.1,.5,.9]),'texel_density_global_px_cm':float(np.sqrt(abs(area2).sum()/area3.sum())*resolution/100),'density_floor_px_cm':floor,'surface_fraction_density_below_floor':(float(area3[valid][density<floor].sum()/area3[valid].sum()) if floor is not None else None),'uv_occupancy':float(abs(area2).sum()),'island_gap_min_px':gap*resolution,'tile_border_min_px':float(min(uv.min(),1-uv.max())*resolution),'geometry_sha256':hashlib.sha256(vertices.tobytes()+indices.tobytes()).hexdigest(),'uv_sha256':hashlib.sha256(all_uv.tobytes()).hexdigest()}
result['numerical_gate_pass']=not(overlap or zero or outside or result['uv_flipped_triangles']) and gap*resolution>=15.9 and result['tile_border_min_px']>=7.9 and result['anisotropy_area_weighted_p50_p90_p95_p99'][1]<=1.3
result['material']=args.material
path=Path(bpy.data.filepath).parent/'report.json';report=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {};report['uv_validation']=result;path.write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
if overlap: print('OVERLAP_SAMPLE',overlap[:10])
print('UV_VALIDATION',json.dumps(result));ev.to_mesh_clear()
