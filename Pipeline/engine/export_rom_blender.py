"""Read-only Blender export of the existing factory rig's exact six apply_pose ROMs.

--pose-set quadruped takes the poses of Pipeline/rig/chain_quadruped_rig_stage.py and the code that applies them in
Pipeline/rig/quadruped_rom_blender.py, so the engine ROM repeats the rig stage's own ROM. --pose-set hexapod does the same
with the poses of Pipeline/rig/hexapod_rig_stage.py, --pose-set winged_biped with those of Pipeline/rig/winged_biped_rig_stage.py
and --pose-set tailed_biped with those of Pipeline/rig/tailed_biped_rig_stage.py (both solved on the skeleton of the rig-report.json beside the rig);
--pose-set serpent takes those of Pipeline/rig/serpent_rig_stage.py, dome_quadruped those of Pipeline/rig/dome_quadruped_rig_stage.py,
hooked_serpent those of Pipeline/rig/hooked_serpent_rig_stage.py. knuckle_walker and heavy_biped take the turns their rig stage solved on the
rig and recorded as rom_turns in the rig-report.json beside it."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
REPORTED=('knuckle_walker','heavy_biped')                        # their turns are in the rig-report.json beside the rig
sys.path.insert(0,str(ROOT))


def rig_stage_method(arm,sha,pose_set,source):
    """(turns of every rig-stage pose, apply(pose name), method record). quadruped_rom_blender.py runs on import, so the
    start of its pose loop (rest reset, missing-bone refusal, world-axis turns) is compiled from its source."""
    import math
    import bpy
    from mathutils import Matrix, Vector
    path=ROOT/'Pipeline/rig/quadruped_rom_blender.py'
    loops=[n for n in ast.walk(ast.parse(path.read_text(encoding='utf8')))
           if isinstance(n,ast.For) and ast.unparse(n.target)=='(pose, rots)' and ast.unparse(n.iter)=='POSES.items()']
    ends=[i for n in loops for i,s in enumerate(n.body) if isinstance(s,ast.For) and ast.unparse(s.target)=='(bone, (axis, deg))']
    if len(loops)!=1 or len(ends)!=1: raise ValueError('the pose loop of quadruped_rom_blender.py changed: ROM method not found')
    code=compile(ast.Module(body=loops[0].body[:ends[0]+1],type_ignores=[]),str(path),'exec')
    if pose_set=='hexapod':
        from Pipeline.rig.hexapod_rig_stage import poses
        stage='hexapod_rig_stage.py'
        turns=poses({b.name:{'head':b.head_local[:],'tail':b.tail_local[:]} for b in arm.data.bones})
    elif pose_set=='serpent':
        from Pipeline.rig.serpent_rig_stage import poses
        stage='serpent_rig_stage.py'
        turns=poses({b.name:{'head':b.head_local[:],'tail':b.tail_local[:],'parent':b.parent.name if b.parent else None} for b in arm.data.bones})
    elif pose_set in ('winged_biped','tailed_biped','dome_quadruped','hooked_serpent',*REPORTED):
        if pose_set=='winged_biped': from Pipeline.rig.winged_biped_rig_stage import poses
        elif pose_set=='dome_quadruped': from Pipeline.rig.dome_quadruped_rig_stage import poses
        elif pose_set=='hooked_serpent': from Pipeline.rig.hooked_serpent_rig_stage import poses
        elif pose_set in REPORTED: poses=lambda report: report['rom_turns']
        else: from Pipeline.rig.tailed_biped_rig_stage import poses
        stage=f'{pose_set}_rig_stage.py'
        report=json.loads((source.parent/'rig-report.json').read_text(encoding='utf8'))
        turned={name for pose in report.get('rom_turns',{}).values() for name in pose} if pose_set in REPORTED else set()
        loose=lambda b: pose_set in REPORTED and not b.use_deform and not b.children and b.name not in turned      # a socket: no skin, no child, no turn, so its place changes no pose
        far=[b.name for b in arm.data.bones if b.name not in report['bones'] or not loose(b) and
             max(abs(x-y) for x,y in zip(b.head_local,report['bones'][b.name]['head']))>1e-4]
        if far or len(report['bones'])!=len(arm.data.bones):
            raise ValueError(f'rig-report.json beside the rig describes another skeleton: {far[:5]}')
        turns=poses(report['bones'],report['measurement']) if pose_set in ('dome_quadruped','hooked_serpent') else poses(report)
    else:
        from Pipeline.rig.chain_quadruped_rig_stage import poses
        stage='chain_quadruped_rig_stage.py'
        chain=[int(b.name[-2:]) for b in arm.data.bones if b.name.startswith('chain_') and b.name[-2:].isdigit()]
        if not chain: raise ValueError('quadruped ROM needs the chain bones of chain_quadruped_skeleton.py')
        turns=poses([b.name for b in arm.data.bones],max(chain))
    stage=ROOT/'Pipeline/rig'/stage if pose_set not in REPORTED else source.parent/'rig-report.json'
    def apply(name):
        exec(code,{'arm':arm,'pose':name,'rots':turns[name],'bpy':bpy,'math':math,'Matrix':Matrix,'Vector':Vector})
    return turns,apply,{'method':'Pipeline/rig/quadruped_rom_blender.py:main pose loop','method_sha256':sha(path),
                        'pose_source':f'Pipeline/rig/{stage.name}:poses' if pose_set not in REPORTED else 'rig-report.json:rom_turns',
                        'pose_source_sha256':sha(stage)}


def main():
    import bpy
    import numpy as np
    from Pipeline.rig.auto_rig_humanoid_blender import apply_pose, reset_pose
    from Pipeline.engine.rom_contract import POSE_SETS, rigid
    ap=argparse.ArgumentParser(); ap.add_argument('--rig',required=True); ap.add_argument('--out',required=True)
    ap.add_argument('--pose-set',choices=tuple(POSE_SETS),default='humanoid')
    a=ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    source=Path(a.rig).resolve(); out=Path(a.out).resolve()
    if out.exists(): raise ValueError('ROM payload already exists')
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    before=sha(source)
    bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False)
    arms=[o for o in bpy.data.objects if o.type=='ARMATURE']
    if len(arms)!=1: raise ValueError('ROM requires exactly one rig')
    arm=arms[0]
    if abs(bpy.context.scene.unit_settings.scale_length-1)>1e-6: raise ValueError('ROM needs metres')
    if any(abs(arm.matrix_world[i][j]-(i==j))>1e-6 for i in range(4) for j in range(4)):
        raise ValueError('ROM armature transform must be identity')
    if arm.constraints or any(b.constraints for b in arm.pose.bones): raise ValueError('ROM refuses constrained rig')
    if arm.animation_data and arm.animation_data.action: raise ValueError('ROM refuses existing action')
    meshes=[o for o in bpy.data.objects if o.type=='MESH' and any(m.type=='ARMATURE' and m.object==arm for m in o.modifiers)]
    if len(meshes)!=1: raise ValueError('ROM requires one skinned mesh')
    arm.data.pose_position='POSE'; reset_pose(arm)
    rows=lambda m:[[float(v) for v in r] for r in m]
    bones={b.name:{'parent':b.parent.name if b.parent else None,'rest_world_m':rigid(rows(arm.matrix_world@b.matrix_local))} for b in arm.data.bones}
    if a.pose_set!='humanoid':
        turns,apply,method=rig_stage_method(arm,sha,a.pose_set,source)
        method.update(pose_set=a.pose_set,turns={name:turns[name] for name in POSE_SETS[a.pose_set]})
    else:
        feet=np.mean([np.array(arm.data.bones['foot_'+s].head_local) for s in 'lr'],axis=0)
        apply=lambda name:apply_pose(arm,name,feet)
        method={'method':'Pipeline/rig/auto_rig_humanoid_blender.py:apply_pose',
                'method_sha256':sha(ROOT/'Pipeline/rig/auto_rig_humanoid_blender.py')}
    payload={'schema':'engine-rom-v1','rig':str(source),'rig_sha256':before,
             **method,
             'coordinate_contract':'column matrices; Blender world metres, Z up; UE = (100X,-100Y,100Z); per-bone bind-roll correction',
             'bones':bones,'poses':{}}
    try:
        for name in POSE_SETS[a.pose_set]:
            apply(name); bpy.context.view_layer.update()
            evaluated=meshes[0].evaluated_get(bpy.context.evaluated_depsgraph_get())
            points=[evaluated.matrix_world@v.co for v in evaluated.data.vertices]
            payload['poses'][name]={'world_m':{b.name:rigid(rows(arm.matrix_world@b.matrix)) for b in arm.pose.bones},
                                   'bbox_m':{'min':[min(p[i] for p in points) for i in range(3)],'max':[max(p[i] for p in points) for i in range(3)]}}
    finally:
        reset_pose(arm); bpy.context.view_layer.update()
    payload['rest_restored']=all(max(abs(b.matrix_basis[i][j]-(i==j)) for i in range(4) for j in range(4))<1e-6 for b in arm.pose.bones)
    if not payload['rest_restored'] or sha(source)!=before: raise ValueError('ROM did not preserve source/rest')
    out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(payload,indent=1)+'\n',encoding='utf8')


if __name__=='__main__': main()
