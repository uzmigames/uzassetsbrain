"""The animation clips of the engine check inside Unreal: every clip FBX imported onto the imported mesh's own skeleton,
its loop flag and named notifies from clips.json, and the read-back of the saved sequence in each process."""
import json
from pathlib import Path

import unreal

from Pipeline.engine.clip_contract import clip_targets, contact_layout, sha
from Pipeline.engine.engine_rom_editor import bone_matrix
from Pipeline.engine.rom_contract import POSITION_CM, ROTATION_RAD, errors

EAL = unreal.EditorAssetLibrary
LIB = unreal.AnimationLibrary


def asset_path(config, clip):
    return f"{config['namespace']}/Animations/A_{config['character']}_{clip['name']}"


def notify_class(config, name, classes):
    """An AnimNotify Blueprint AnimNotify_<marker>: Unreal names a notify event after its class."""
    if name not in classes:
        factory = unreal.BlueprintFactory()
        factory.set_editor_property('parent_class', unreal.AnimNotify)
        folder = config['namespace'] + '/Animations/Notifies'
        blueprint = unreal.AssetToolsHelpers.get_asset_tools().create_asset(f'AnimNotify_{name}', folder, unreal.Blueprint, factory)
        if blueprint is None:
            raise RuntimeError(f'notify class creation failed: {name}')
        unreal.BlueprintEditorLibrary.compile_blueprint(blueprint)
        if not EAL.save_loaded_asset(blueprint, only_if_is_dirty=False):
            raise RuntimeError(f'notify class save failed: {name}')
        classes[name] = blueprint.generated_class()
    return classes[name]


def import_clip(mesh, config, clip, classes):
    path = asset_path(config, clip)
    if EAL.does_asset_exist(path):
        raise RuntimeError(f'refusing to replace existing animation: {path}')
    if sha(clip['fbx']) != clip['fbx_sha256']:
        raise RuntimeError(f"{clip['name']}: the clip FBX changed")
    folder, name = path.rsplit('/', 1)
    pipe = unreal.InterchangeGenericAssetsPipeline()
    shared = pipe.get_editor_property('common_skeletal_meshes_and_animations_properties')
    for key, value in {'import_only_animations': True, 'try_auto_select_skeleton': False,
                       'skeleton': mesh.get_editor_property('skeleton')}.items():
        shared.set_editor_property(key, value)
    animations = pipe.get_editor_property('animation_pipeline')
    animations.set_editor_property('import_animations', True)
    animations.set_editor_property('custom_bone_animation_sample_rate', clip['fps'])
    pipe.get_editor_property('material_pipeline').set_editor_property('import_materials', False)
    pipe.set_editor_property('asset_name', name)
    params = unreal.ImportAssetParameters()
    params.is_automated = True
    params.replace_existing = False
    params.override_pipelines = [unreal.SoftObjectPath(pipe.get_path_name())]
    manager = unreal.InterchangeManager.get_interchange_manager_scripted()
    loaded = list(manager.import_asset(folder, unreal.InterchangeManager.create_source_data(clip['fbx']), params) or [])
    sequences = [o for o in loaded if isinstance(o, unreal.AnimSequence)]
    if len(sequences) != 1 or len(loaded) != 1:
        raise RuntimeError(f"{clip['name']}: expected one animation; received {[o.get_path_name() for o in loaded]}")
    sequence = sequences[0]
    if sequence.get_name() != name:
        if not EAL.rename_loaded_asset(sequence, path):
            raise RuntimeError(f"{clip['name']}: {sequence.get_path_name()} cannot be named {path}")
        sequence = unreal.load_asset(path)
    sequence.set_editor_property('loop', clip['loop'])
    for marker in clip['markers']:
        if not LIB.is_valid_anim_notify_track_name(sequence, marker['name']):
            LIB.add_animation_notify_track(sequence, marker['name'])
        if LIB.add_animation_notify_event(sequence, marker['name'], marker['frame'] / clip['fps'],
                                          notify_class(config, marker['name'], classes)) is None:
            raise RuntimeError(f"{clip['name']}: notify {marker['name']} refused")
    if not EAL.save_loaded_asset(sequence, only_if_is_dirty=False):
        raise RuntimeError(f"{clip['name']}: animation save failed")
    return sequence


def read_clip(sequence, mesh, clip, expected):
    """What Unreal holds of one clip, for clip_contract.judge_clip."""
    if not isinstance(sequence, unreal.AnimSequence):
        return {'sequence': None}
    options = unreal.AnimPoseEvaluationOptions()
    options.set_editor_property('optional_skeletal_mesh', mesh)
    samples = {}
    for frame, world in expected.items():
        pose = unreal.AnimPoseExtensions.get_anim_pose_at_time(sequence, frame / clip['fps'], options)
        worst = {'position_cm': 0.0, 'rotation_rad': 0.0, 'worst_bone': None, 'bones': len(world)}
        ratio = -1.0
        for bone, want in world.items():
            got = bone_matrix(unreal.AnimPoseExtensions.get_bone_pose(pose, bone, unreal.AnimPoseSpaces.WORLD))
            p, r = errors(got, want)
            worst['position_cm'], worst['rotation_rad'] = max(worst['position_cm'], p), max(worst['rotation_rad'], r)
            if max(p / POSITION_CM, r / ROTATION_RAD) > ratio:
                ratio, worst['worst_bone'] = max(p / POSITION_CM, r / ROTATION_RAD), bone
        samples[str(frame)] = worst
    notifies = [{'name': str(e.get_editor_property('notify_name')), 'time': float(LIB.get_anim_notify_event_trigger_time(e))}
                for e in LIB.get_animation_notify_events(sequence)]
    return {'sequence': sequence.get_path_name(),
            'skeleton_matches': sequence.get_editor_property('skeleton') == mesh.get_editor_property('skeleton'),
            'frames': int(LIB.get_num_frames(sequence)), 'seconds': float(sequence.get_play_length()),
            'tracks': [str(n) for n in LIB.get_animation_track_names(sequence)],
            'loop': bool(sequence.get_editor_property('loop')), 'notifies': notifies, 'samples': samples}


def prepare(mesh, observed, config, create):
    """Import (create) or load every clip and read it back; returns {'fresh_process', 'clips': {clip: read_clip}}."""
    payload_path = Path(config['clips_payload'])
    if sha(payload_path) != config['clips_payload_sha256']:
        raise RuntimeError('clip payload hash changed')
    expected = clip_targets(json.loads(payload_path.read_text(encoding='utf8')), observed['bones'])
    classes, result = {}, {}
    for clip in config['clips']:
        sequence = import_clip(mesh, config, clip, classes) if create else unreal.load_asset(asset_path(config, clip))
        result[clip['name']] = read_clip(sequence, mesh, clip, expected[clip['name']])
    return {'fresh_process': not create, 'clips': result}


def contact_sequence(config, folder, new_asset, actor, camera):
    """LS_EngineCheckClips: the actual imported clips one after another on the Preview actor and one single-frame
    camera cut per contact tile. Returns (sequence, [(clip, clip frame, sequence frame)])."""
    layout = contact_layout(config['clips'])
    by_name = {c['name']: c for c in config['clips']}
    starts = {name: at - frame for name, frame, at in layout}
    sequence = new_asset('LS_EngineCheckClips', folder, unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
    sequence.set_display_rate(unreal.FrameRate(config['clips'][0]['fps'], 1))
    sequence.set_playback_start(min(starts.values()))
    sequence.set_playback_end(max(starts[n] + by_name[n]['frames'] for n in starts))
    cuts = sequence.add_track(unreal.MovieSceneCameraCutTrack)
    camera_id = sequence.get_binding_id(sequence.add_possessable(camera))
    for _, _, at in layout:
        cut = cuts.add_section()
        cut.set_range(at, at + 1)
        cut.set_camera_binding_id(camera_id)
    track = sequence.add_possessable(actor).add_track(unreal.MovieSceneSkeletalAnimationTrack)
    for name, start in starts.items():
        animation = unreal.load_asset(asset_path(config, by_name[name]))
        section = track.add_section()
        section.set_range(start, start + by_name[name]['frames'])
        params = section.get_editor_property('params')
        params.set_editor_property('animation', animation)
        section.set_editor_property('params', params)
        if section.get_editor_property('params').get_editor_property('animation') != animation:
            raise RuntimeError(f'{name}: the contact track did not keep the clip')
    return sequence, layout
