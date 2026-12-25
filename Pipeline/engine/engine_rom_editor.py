"""ROM animation construction and fresh-process evaluation on the imported mesh."""
import json
import hashlib
from pathlib import Path
import unreal
from Pipeline.engine.rom_contract import FPS, HOLD, POSITION_CM, ROTATION_RAD, targets, quaternion, matrix, errors

# The ROM measures the rig, not a codec: the project's default (ACL) may turn a bone by 0.0033 rad (0.01 cm at 3 cm from it),
# more than ROTATION_RAD. This one of the engine keeps every key and the whole rotation. The delivered clips keep the default.
COMPRESSION='/Engine/Animation/DefaultRecorderBoneCompression'


def bone_matrix(t):
    return matrix([t.translation.x,t.translation.y,t.translation.z],
                  [t.rotation.x,t.rotation.y,t.rotation.z,t.rotation.w], [t.scale3d.x,t.scale3d.y,t.scale3d.z])


def evaluate(animation, mesh, expected):
    options=unreal.AnimPoseEvaluationOptions()
    options.set_editor_property('optional_skeletal_mesh',mesh)
    checks={}
    for name in expected:
        time=expected[name]['frame']/FPS
        pose=unreal.AnimPoseExtensions.get_anim_pose_at_time(animation,time,options)
        worst_p=worst_r=0.
        for bone,want in expected[name]['world'].items():
            got=bone_matrix(unreal.AnimPoseExtensions.get_bone_pose(pose,bone,unreal.AnimPoseSpaces.WORLD))
            p,r=errors(got,want); worst_p=max(worst_p,p); worst_r=max(worst_r,r)
            if p>POSITION_CM or r>ROTATION_RAD:
                raise RuntimeError(f'ROM {name}/{bone} evaluation differs: {p} cm, {r} rad')
        checks[name]={'frame':expected[name]['frame'],'time_s':time,'bones':len(expected[name]['world']),
                      'max_position_error_cm':worst_p,'max_rotation_error_rad':worst_r}
    return checks


def capture_monitor(executor, mesh, observed, config, report):
    """Read the actual PIE actor at MRQ output times, after world evaluation."""
    expected=targets(json.loads(Path(config['rom_payload']).read_text()),observed['bones'])
    samples=report['actor_samples']={}
    by_frame={v['frame']:k for k,v in expected.items()}
    def tick(delta):
        try:
            pipelines=[p for p in unreal.ObjectIterator(unreal.MoviePipeline)
                       if unreal.MoviePipelineLibrary.get_pipeline_state(p)==unreal.MovieRenderPipelineState.PRODUCING_FRAMES]
            if not pipelines: return
            if len(pipelines)!=1: raise RuntimeError('MRQ must have exactly one producing pipeline')
            pipeline=pipelines[0]
            frame=unreal.MoviePipelineLibrary.get_root_frame_number(pipeline).value
            if frame not in by_frame: return
            world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
            if world is None: return
            actors=[a for a in unreal.GameplayStatics.get_all_actors_of_class(world,unreal.SkeletalMeshActor)
                    if a.skeletal_mesh_component.get_skeletal_mesh_asset()==mesh]
            if len(actors)!=1: raise RuntimeError('MRQ PIE must contain exactly the imported mesh actor')
            component=actors[0].skeletal_mesh_component
            pose=by_frame[frame]; worst_p=worst_r=0.; readback={}
            for bone,want in expected[pose]['world'].items():
                got=bone_matrix(component.get_socket_transform(bone,unreal.RelativeTransformSpace.RTS_COMPONENT))
                p,r=errors(got,want); worst_p=max(worst_p,p); worst_r=max(worst_r,r)
                readback[bone]=got
            samples[pose]={'frame':frame,'actor':actors[0].get_path_name(),'world':world.get_path_name(),
                           'mesh':mesh.get_path_name(),'pipeline':pipeline.get_path_name(),
                           'max_position_error_cm':worst_p,'max_rotation_error_rad':worst_r,
                           'bones_component_space':readback,
                           'status':'pass' if worst_p<=POSITION_CM and worst_r<=ROTATION_RAD else 'fail'}
        except Exception as exc:
            report.setdefault('capture_errors',[]).append(str(exc))
    return unreal.register_slate_post_tick_callback(tick),tick


def prepare(mesh, observed, config, create):
    raw=Path(config['rom_payload']).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=config['rom_payload_sha256']:
        raise RuntimeError('ROM payload hash changed')
    payload=json.loads(raw)
    expected=targets(payload,observed['bones'])
    poses=tuple(expected)
    path=config['namespace']+'/Animations/AS_EngineROM'
    eal=unreal.EditorAssetLibrary
    if create:
        if eal.does_asset_exist(path): raise RuntimeError('ROM animation already exists')
        factory=unreal.AnimSequenceFactory()
        factory.set_editor_property('target_skeleton',mesh.get_editor_property('skeleton'))
        factory.set_editor_property('preview_skeletal_mesh',mesh)
        animation=unreal.AssetToolsHelpers.get_asset_tools().create_asset('AS_EngineROM',config['namespace']+'/Animations',unreal.AnimSequence,factory)
        if animation is None: raise RuntimeError('ROM animation creation failed')
        unreal.AnimationLibrary.set_bone_compression_settings(animation,unreal.load_asset(COMPRESSION))
        ctl=animation.get_editor_property('controller')
        ctl.set_frame_rate(unreal.FrameRate(FPS,1),False)
        ctl.set_number_of_frames(unreal.FrameNumber(len(poses)*HOLD),False)
        for bone in observed['bones']:
            ctl.add_bone_track(bone,False)
            positions=[]; rotations=[]; scales=[]
            for frame in range(len(poses)*HOLD+1):
                pose=poses[min(frame//HOLD,len(poses)-1)]
                m=expected[pose]['local'][bone]
                positions.append(unreal.Vector(*[m[i][3] for i in range(3)]))
                rotations.append(unreal.Quat(*quaternion(m)))
                scales.append(unreal.Vector(1,1,1))
            if not ctl.set_bone_track_keys(bone,positions,rotations,scales,False):
                raise RuntimeError('ROM bone track refused: '+bone)
        if not eal.save_loaded_asset(animation,only_if_is_dirty=False): raise RuntimeError('ROM save failed')
    else:
        animation=unreal.load_asset(path)
    if not isinstance(animation,unreal.AnimSequence) or animation.get_editor_property('skeleton')!=mesh.get_editor_property('skeleton'):
        raise RuntimeError('ROM must use the actual imported skeleton')
    codec=animation.get_editor_property('bone_compression_settings')
    if codec is None or codec.get_path_name().split('.')[0]!=COMPRESSION:
        raise RuntimeError('the ROM animation must play without the default compression')
    if abs(animation.get_play_length()-len(poses)*HOLD/FPS)>1/FPS:
        raise RuntimeError('ROM animation duration differs')
    checks=evaluate(animation,mesh,expected)
    bounds=[payload['poses'][p]['bbox_m'] for p in poses]
    # Reflected Y changes the bound ordering; union encloses every deformed pose.
    lo=[100*min(b['min'][i] for b in bounds) for i in range(3)]
    hi=[100*max(b['max'][i] for b in bounds) for i in range(3)]
    lo[1],hi[1]=-hi[1],-lo[1]
    pose_set={'pose_set':payload['pose_set']} if 'pose_set' in payload else {}
    return animation, {'status':'pass',**pose_set,'animation':animation.get_path_name(),'mesh':mesh.get_path_name(),
                       'fresh_process':not create,'checks':checks,'fps':FPS,'hold_frames':HOLD,'compression':COMPRESSION,
                       'tolerances':{'position_cm':POSITION_CM,'rotation_rad':ROTATION_RAD},
                       'bounds_cm':{'min':lo,'max':hi},
                       'mapping':'C=diag(1,-1,1); cm translation; targetWorld=(C pose C^-1)(C bind C^-1)^-1 importedBind; local=parentWorld^-1 targetWorld'}
