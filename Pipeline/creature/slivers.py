"""python slivers.py LOW.npz: needle triangles of the low lose their long edge (it turns to the other diagonal, inside one part only), so that no triangle of the UV has zero area"""
import sys, numpy as np
z=dict(np.load(sys.argv[1])); co,tri,part=z['co'],z['tri'].copy().astype(int),z['part']
def shape(t): p=co[t]; e=[np.linalg.norm(p[(k+1)%3]-p[k]) for k in range(3)]; n=np.cross(p[1]-p[0],p[2]-p[0]); a=np.linalg.norm(n); return a/max(e)**2, int(np.argmax(e)), n/(a+1e-30)
E={}
for f,t in enumerate(tri):
    for k in range(3): E[(t[k],t[(k+1)%3])]=f
done=0
for _ in range(3):
    q=np.cross(co[tri[:,1]]-co[tri[:,0]],co[tri[:,2]]-co[tri[:,0]]); L=np.max([((co[tri[:,(k+1)%3]]-co[tri[:,k]])**2).sum(1) for k in range(3)],0); bad=np.flatnonzero(np.linalg.norm(q,axis=1)<.03*L)
    for f in bad:
        s,k,_n=shape(tri[f])
        if s>=.03: continue
        a,b,c=tri[f][k],tri[f][(k+1)%3],tri[f][(k+2)%3]; g=E.get((b,a))
        if g is None or part[g]!=part[f]: continue
        d=[v for v in tri[g] if v not in (a,b)][0]
        if (c,d) in E or (d,c) in E: continue
        t1,t2=np.array([c,a,d]),np.array([d,b,c]); s1,_,n1=shape(t1); s2,_,n2=shape(t2); sg,_,ng=shape(tri[g])
        if min(s1,s2)<=max(s,.004) or n1@ng<.3 or n2@ng<.3: continue
        for t in (tri[f],tri[g]):
            for m in range(3): E.pop((t[m],t[(m+1)%3]),None)
        tri[f],tri[g]=t1,t2; done+=1
        for h in (f,g):
            for m in range(3): E[(tri[h][m],tri[h][(m+1)%3])]=h
q=np.linalg.norm(np.cross(co[tri[:,1]]-co[tri[:,0]],co[tri[:,2]]-co[tri[:,0]]),axis=1); L=np.max([((co[tri[:,(k+1)%3]]-co[tri[:,k]])**2).sum(1) for k in range(3)],0); r=q/L; print('edges turned',done,'needles left under 0.03:',int((r<.03).sum()),'under 0.005:',int((r<.005).sum()),'thinnest',r.min()); z['tri']=tri; np.savez(sys.argv[1],**z)
