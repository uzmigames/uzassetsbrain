"""Smooth a garment hem's trim guide in 3D without editing geometry or UVs.

Inputs are evaluated low.npz (co,lt,lv,lining,cn), UV raster.npz
(tri_id,bary,P,N), rim signed distance image .npy, and source vertex hem
distance .npz (d_hem). Outputs only six replacement trim masks and a recipe.
The recipe retains panel assignments and guide heights for future UV rasterization.
The segmentation settings are a tunic recipe, not an automatic garment classifier;
validate them on each asset. Only masks are changed.
Run with a Python providing NumPy, SciPy and Pillow.
"""
import argparse
import json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
import heapq


def smoothstep(a, b, x):
    t = np.clip((x-a)/(b-a), 0, 1)
    return t*t*(3-2*t)


def envelope_field(low,rz,field):
 co=low['co'];tv=low['lv'][low['lt']];nv=len(co);ed=np.unique(np.sort(np.concatenate([tv[:,[0,1]],tv[:,[1,2]],tv[:,[2,0]]]),axis=1),axis=0)
 ok=(co[:,2]<.58)&(low['lining']<.5);ce=ed[ok[ed].all(1)];g=coo_matrix((np.ones(len(ce)*2),(np.r_[ce[:,0],ce[:,1]],np.r_[ce[:,1],ce[:,0]])),shape=(nv,nv)).tocsr();n,c=connected_components(g)
 comps=sorted([np.where((c==i)&ok)[0] for i in range(n)],key=len,reverse=True)[:3]
 # Topological propagation prevents one overlapping flap borrowing another guide.
 adj=[[] for _ in range(nv)]
 for a,b in ed:
  w=float(np.linalg.norm(co[a]-co[b]));adj[a].append((b,w));adj[b].append((a,w))
 dist=np.full(nv,np.inf);labels=np.full(nv,-1);pq=[]
 for i,ix in enumerate(comps):
  for v in ix:dist[v]=0;labels[v]=i;heapq.heappush(pq,(0,int(v)))
 while pq:
  d,u=heapq.heappop(pq)
  if d!=dist[u]:continue
  for v,w in adj[u]:
   if d+w<dist[v]:dist[v]=d+w;labels[v]=labels[u];heapq.heappush(pq,(d+w,v))
 angle=np.arctan2(co[:,1]-.045,co[:,0]);grid=np.linspace(-np.pi,np.pi,721)[:-1];guides=[]
 for i in range(3):
  sel=(labels==i)&field['is_rim']&(co[:,2]<.38)
  th=angle[sel];zz=co[sel,2];delta=np.angle(np.exp(1j*(grid[:,None]-th[None,:])))
  b=[]
  for dd in np.abs(delta):
   use=dd<.20
   if use.sum()<3:use=np.argsort(dd)[:3]
   b.append(float(np.quantile(zz[use],.20)))
  if i==2: b=[float(np.quantile(co[comps[i],2],.05))]*len(grid)
  b=ndi.gaussian_filter1d(np.array(b),20,mode='wrap');guides.append(b)
 ids=rz['tri_id'];valid=ids>=0;pp=rz['P'][valid];bc=rz['bary'][valid].astype(float);tri=tv[ids[valid]]
 # Same analytic field evaluated for each triangle corner's panel; continuous bary mixture at patch joins.
 theta=np.arctan2(pp[:,1]-.045,pp[:,0]);base=np.zeros(len(pp))
 for k in range(3):
  labs=labels[tri[:,k]];values=np.zeros(len(pp))
  for i in range(3):
   sel=labs==i;values[sel]=np.interp(theta[sel],np.r_[grid,grid[0]+2*np.pi],np.r_[guides[i],guides[i][0]])
  base+=bc[:,k]*values
 return pp[:,2]-base,{'type':'angular lower envelope per topological skirt panel','center_xy':[0,.045],'quantile':.20,'window_radians':.20,'smooth_sigma_radians':20*2*np.pi/720,'flat_panel_index':2,'flat_panel_vertex_z_quantile':.05,'component_cut_height_m':.58,'candidate_rim_max_z_m':.38,'panel_vertex_labels':labels.tolist(),'angle_samples':grid.tolist(),'guide_heights':[b.tolist() for b in guides]}



def hash_noise(p, frequency, seed):
    q=np.floor(p*frequency+1000).astype(np.int64)
    h=(q[:,0]*374761393+q[:,1]*668265263+q[:,2]*2246822519+seed*3266489917).astype(np.uint64)
    h=((h^(h>>13))*1274126177)&0xffffffff
    return ((h^(h>>16))&65535).astype(float)/65535


def run(args):
    low=np.load(args.low);rz=np.load(args.raster);vertices=low['co'];triangles=low['lv'][low['lt']]
    ids=rz['tri_id'];valid=ids>=0;P=rz['P'][valid].astype(float);N=rz['N'][valid].astype(float)
    SD=np.load(args.rim)[valid].astype(float)
    vdist=np.load(args.distance)['d_hem'];bary=rz['bary'][valid].astype(float)
    old=(vdist[triangles[ids[valid]]]*bary).sum(1)
    new,envelope_recipe=envelope_field(low,rz,np.load(args.distance))
    eligible=np.flatnonzero(old<.3)
    outer=smoothstep(-.001,.0012,SD)
    hembase=1-smoothstep(.056,.063,new)
    # The actual torn edge still clips the cloth; soften the 3mm edge exclusion.
    hemband=outer*hembase*smoothstep(.002,.006,old)
    theta=np.arctan2(P[:,1]-.045,P[:,0]);t_h=theta*.40
    la=new/.0135;row=np.floor(la);lb=t_h/.0135+.5*(row%2)
    rr=np.sqrt(((lb%1)-.5)**2+((la%1)-.5)**2)
    lace_rows=smoothstep(.007,.010,new)*smoothstep(.050,.046,new)
    holes=hemband*lace_rows*(1-smoothstep(.15,.27,rr))
    rings=hemband*lace_rows*(1-smoothstep(.03,.08,np.abs(rr-.37)))
    line=outer*(1-smoothstep(.0007,.0020,np.abs(new-args.line_height)))*(.65+.35*hash_noise(P,300,62))
    band=outer*(1-smoothstep(.90,1.,SD/.026))*smoothstep(.004,.007,SD)*(1-hembase)
    sig=np.clip(SD/.026,0,1);zig=np.abs((P[:,2]/.021%1)-.5)*2
    l1=1-smoothstep(.035,.085,np.abs(sig-(.22+.56*zig)))
    l2=1-smoothstep(.035,.085,np.abs(sig-(.78-.56*zig)))
    # Keep existing wear pattern/holes unchanged away from the shifted outline.
    source=Path(args.masks)
    def existing(name):return np.asarray(Image.open(source/(name+'.png')),float)[::-1][valid]/65535
    oldzone=1-smoothstep(.9,1.,old/.062)
    oldband=outer*(1-smoothstep(.9,1.,SD/.026))*smoothstep(.004,.007,SD)*(1-oldzone)
    wear=np.divide(existing('M_embro'),oldband*np.maximum(l1,l2),out=np.ones_like(old),where=oldband*np.maximum(l1,l2)>.01)
    # A smooth stochastic attenuation for newly revealed embroidery pixels.
    wear=np.clip(wear,0,1)
    embro=band*np.maximum(l1,l2)*wear
    oldhemband=outer*oldzone*smoothstep(.003,.006,old)
    oldla=old/.0135;oldlb=t_h/.0135+.5*(np.floor(oldla)%2)
    oldrr=np.sqrt(((oldlb%1)-.5)**2+((oldla%1)-.5)**2)
    oldholes=oldhemband*smoothstep(.007,.010,old)*smoothstep(.050,.046,old)*(1-smoothstep(.15,.27,oldrr))
    # Broad hole-presence pattern stays coherent, avoiding new dense lace patches.
    attenuation=np.divide(existing('M_laceholes'),oldholes,out=np.full_like(old,.65),where=oldholes>.02)
    holes*=np.clip(attenuation,0,1)
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    padding=ndi.distance_transform_edt(~valid,return_distances=False,return_indices=True)
    for name,value in {'M_hemband':hemband,'M_lacerings':rings,'M_laceholes':holes,'M_hemline':line,'M_band':band,'M_embro':embro}.items():
        image=np.zeros(valid.shape,np.float32);image[valid]=np.clip(value,0,1)
        image=image[padding[0],padding[1]][::-1]
        Image.fromarray((image*65535+.5).astype(np.uint16)).save(out/(name+'.png'))
    np.savez(out/'hem_fields.npz',old=old,new=new,valid=valid)
    recipe={'method':'smoothed lower envelope for each connected skirt panel; continuous angular height field, silhouette unchanged',
            'line_height_m':args.line_height,
            'envelope':envelope_recipe,
            'affected_texels':int(np.sum(np.abs(new-old)>.001)),
            'delta_percentiles_m':np.percentile((new-old)[eligible],[0,10,50,90,100]).tolist()}
    (out/'recipe.json').write_text(json.dumps(recipe,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in recipe.items() if k!='envelope'}))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for name in ('low','raster','rim','distance','masks','output'):parser.add_argument('--'+name,required=True)
    parser.add_argument('--line-height',type=float,default=.055)
    run(parser.parse_args())
