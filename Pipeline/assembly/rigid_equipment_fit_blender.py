"""Place an approved equipment checkpoint over a hash-locked body, rigidly.

Run in background Blender. Placement JSON supplies source_sha256, body_sha256,
objects, translation_m, rotation_degrees_xyz and uniform_scale. This tool proves
shape preservation only; saved multiview/contact evidence still requires review.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Matrix, Euler, Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'Pipeline/generation'))
from part_high_import_blender import frame, points, geometry_digest
sys.path.insert(0,str(ROOT/'Pipeline/render'))
import blender_render_standard as standard


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('source','body','placement-json','out'):
        parser.add_argument('--'+key,required=True)
    parser.add_argument('--samples',type=int,default=256)
    parser.add_argument('--resolution',type=int,default=1200)
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    source,body,out=Path(args.source).resolve(),Path(args.body).resolve(),Path(args.out).resolve()
    config=json.loads(Path(args.placement_json).read_text(encoding='utf-8'))
    hashes={'source':sha(source),'body':sha(body)}
    if hashes != {key:config[key+'_sha256'] for key in hashes}:
        raise ValueError('Source/body hash does not match placement contract')
    scale=float(config['uniform_scale'])
    translation=np.asarray(config['translation_m'],dtype=float)
    angles=np.asarray(config['rotation_degrees_xyz'],dtype=float)
    if not np.isfinite(scale) or scale<=0 or translation.shape!=(3,) or angles.shape!=(3,) or not np.isfinite(translation).all() or not np.isfinite(angles).all():
        raise ValueError('Placement must be finite, with positive uniform scale')
    if (out/'fit/placed.blend').exists():
        raise FileExistsError('Existing fit; use new attempt')
    names=list(config.get('objects',['High']))
    if len(names)!=len(set(names)) or not names:
        raise ValueError('Distinct source mesh objects required')
    bpy.ops.wm.open_mainfile(filepath=str(body))
    for name in names:
        conflict=bpy.data.objects.get(name)
        if conflict:
            conflict.name='Body__'+name
    body_meshes=[o for o in bpy.context.scene.objects if o.type=='MESH' and len(o.data.vertices)]
    body_before={o.name:geometry_digest(o) for o in body_meshes}
    with bpy.data.libraries.load(str(source),link=False) as (available,loaded):
        if any(name not in available.objects for name in names):
            raise ValueError('Requested source object absent')
        loaded.objects=list(names)
    equipment=[]
    transform=Matrix.Translation(Vector(translation)) @ Euler(np.radians(angles),'XYZ').to_matrix().to_4x4() @ Matrix.Scale(scale,4)
    before={}
    source_world={}
    for ob in loaded.objects:
        if ob.type!='MESH' or ob.parent or ob.constraints or ob.data.shape_keys:
            raise ValueError('Equipment must be explicit mesh without parent, constraints or shape keys')
        if any(mod.type not in {'WEIGHTED_NORMAL','TRIANGULATE','EDGE_SPLIT'} for mod in ob.modifiers):
            raise ValueError('Apply source construction modifiers before fit')
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.update()
        before[ob.name]=geometry_digest(ob)
        source_world[ob.name]=points([ob])
        ob.matrix_world=transform @ ob.matrix_world
        equipment.append(ob)
    bpy.context.view_layer.update()
    if before!={o.name:geometry_digest(o) for o in equipment} or body_before!={o.name:geometry_digest(o) for o in body_meshes}:
        raise RuntimeError('Placement changed local geometry/UV/materials')
    matrix=np.asarray(transform)
    errors={}
    for ob in equipment:
        expected=source_world[ob.name] @ matrix[:3,:3].T + matrix[:3,3]
        errors[ob.name]=float(np.abs(points([ob])-expected).max())
    if max(errors.values())>1e-6:
        raise RuntimeError('World placement differs from declared similarity transform')
    fit,review=out/'fit',out/'review'
    fit.mkdir(parents=True,exist_ok=True)
    review.mkdir(parents=True,exist_ok=True)
    scene=bpy.context.scene
    camera=bpy.data.objects.new('RigidFitCamera',bpy.data.cameras.new('RigidFitCamera'))
    scene.collection.objects.link(camera)
    scene.camera=camera
    camera.data.type='ORTHO'
    preset=standard.apply(ROOT/'Pipeline/render/Render-Comparison-Standard.json',preset='ref_match')
    standard.use_gpu(scene)
    scene.cycles.samples=args.samples
    scene.render.resolution_x=scene.render.resolution_y=args.resolution
    scene.render.resolution_percentage=100
    all_points=points(body_meshes+equipment)
    height=float(np.ptp(all_points[:,2]))
    frame(camera,(1,-1,0),all_points,height,scene)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(fit/'placed.blend'),compress=True)
    clay=bpy.data.materials.new('Fit review clay')
    clay.use_nodes=True
    shader=clay.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value=(0.38,0.38,0.38,1)
    shader.inputs['Roughness'].default_value=0.6
    scene.view_layers[0].material_override=clay
    renders={}
    views={'front':(0,-1,0),'back':(0,1,0),'left':(1,0,0),'right':(-1,0,0),'three_quarter':(1,-1,0),'rear_three_quarter':(1,1,0)}
    for name,direction in views.items():
        frame(camera,direction,all_points,height,scene)
        scene.render.filepath=str(review/f'fit-{name}.png')
        bpy.ops.render.render(write_still=True)
        renders[name]=scene.render.filepath
    contact=points(equipment)
    for name,direction in {'side':(1,0,0),'front':(0,-1,0),'three_quarter':(1,-1,0)}.items():
        frame(camera,direction,contact,height,scene)
        camera.data.ortho_scale*=1.2
        scene.render.filepath=str(review/f'contact-{name}.png')
        bpy.ops.render.render(write_still=True)
        renders['contact_'+name]=scene.render.filepath
    if hashes != {'source':sha(source),'body':sha(body)}:
        raise RuntimeError('Input checkpoint changed during fit')
    report={'status':'pass','status_scope':'Rigid placement and evidence only; fit/coverage/artistic review pending',
        'source_preserved':True,'body_preserved':True,'geometry_preserved':True,
        'source':str(source),'body':str(body),'hashes':hashes,'placement':config,
        'object_names':[o.name for o in equipment],'geometry_digests':before,
        'maximum_transform_error_m':errors,'renders':renders,'render_standard':preset,
        'render_overrides':{'samples':args.samples,'resolution':args.resolution},
        'placed':str(fit/'placed.blend'),'artistic_status':'pending','coverage_status':'pending'}
    (fit/'report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
