"""Synthetic articulated UE skeleton fixture; one mesh, no creature data."""
import argparse
from pathlib import Path
import sys
import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from Pipeline.rig.humanoid_rig_stage import build_skeleton

ap=argparse.ArgumentParser(); ap.add_argument('--out',required=True)
a=ap.parse_args(sys.argv[sys.argv.index('--')+1:]); out=Path(a.out).resolve()
if out.exists(): raise ValueError('fixture output already exists')
out.mkdir(parents=True)
build_skeleton(ROOT/'Pipeline/rig/skeletons/ue_main_skeleton.json',out/'skeleton.blend')
arm=bpy.data.objects['Armature']; verts=[]; faces=[]; weights=[]
for b in arm.data.bones:
    if b.name=='root' or not b.use_deform: continue
    start=b.head_local; children=[c for c in b.children if c.use_deform]
    end=children[0].head_local if children else b.tail_local
    if (end-start).length<.008: end=start+Vector((0,0,.025))
    axis=(end-start).normalized(); u=axis.cross(Vector((0,1,0)))
    if u.length<.1: u=axis.cross(Vector((1,0,0)))
    u.normalize(); v=axis.cross(u).normalized()
    radius=.009 if any(s in b.name for s in ('thumb','index','middle','ring','pinky')) else .035
    offset=len(verts)
    for center in (start,end):
        for x,y in ((-1,-1),(1,-1),(1,1),(-1,1)):
            verts.append(center+radius*(x*u+y*v)); weights.append(b.name)
    for f in ((0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
        faces.append(tuple(offset+i for i in f))
data=bpy.data.meshes.new('Body'); data.from_pydata(verts,[],faces); data.update()
mesh=bpy.data.objects.new('Body',data); bpy.context.collection.objects.link(mesh)
for name in sorted(set(weights)):
    mesh.vertex_groups.new(name=name).add([i for i,n in enumerate(weights) if n==name],1,'REPLACE')
mod=mesh.modifiers.new('Armature','ARMATURE'); mod.object=arm
mesh.parent=arm
uv=data.uv_layers.new(name='UVMap')
for poly in data.polygons:
    for j,li in enumerate(poly.loop_indices): uv.data[li].uv=((0,0),(1,0),(1,1),(0,1))[j]
mat=bpy.data.materials.new('Body'); mat.diffuse_color=(.5,.25,.08,1); data.materials.append(mat)
bpy.context.scene.unit_settings.scale_length=1
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(out/'rig.blend'))
