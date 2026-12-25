"""Offline Blender transform pilot; analytic boxes are fixtures, never creature assets."""
import json
from pathlib import Path
import sys
import bpy

out=Path(sys.argv[sys.argv.index('--')+1]).resolve()
out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.mesh.primitive_cube_add()
source=bpy.context.object
source.scale=(.2,.1,1)
bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
bpy.ops.export_scene.gltf(filepath=str(out/'source.glb'),export_format='GLB')
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.object.armature_add()
arm=bpy.context.object
bpy.ops.object.mode_set(mode='EDIT')
for bone in list(arm.data.edit_bones):
    arm.data.edit_bones.remove(bone)
for name,head,tail in [('hand_l',(.5,0,1),(.5,0,1.1)),('middle_03_l',(.5,0,1.1),(.5,0,1.2)),
                        ('index_01_l',(.47,0,1.1),(.47,0,1.15)),('pinky_01_l',(.53,0,1.1),(.53,0,1.15))]:
    b=arm.data.edit_bones.new(name)
    b.head=head
    b.tail=tail
    right=arm.data.edit_bones.new(name[:-1]+'r')
    right.head=(-head[0],head[1],head[2])
    right.tail=(-tail[0],tail[1],tail[2])
bpy.ops.object.mode_set(mode='OBJECT')
for name,centre,scale in [('Head',(0,0,1.6),(.08,.1,.15)),('Body',(.5,0,1.05),(.04,.02,.15))]:
    bpy.ops.mesh.primitive_cube_add(location=centre)
    ob=bpy.context.object
    ob.name=name
    ob.scale=scale
    bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
    if name=='Body':
        ob.vertex_groups.new(name='hand_l').add(list(range(8)),1,'REPLACE')
bpy.ops.wm.save_as_mainfile(filepath=str(out/'base.blend'))
spec={'base':str(out/'base.blend'),'name':'analytic-pilot','jobs':{
    r:{'glb':str(out/'source.glb'),'views':{}} for r in ('head','hand-left')}}
(out/'spec.json').write_text(json.dumps(spec))
