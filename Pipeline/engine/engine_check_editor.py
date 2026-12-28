"""Private Unreal process for engine_check.py: isolated import or MRQ validation.

Configuration: UZ_ENGINE_CHECK_CONFIG; mode: UZ_ENGINE_CHECK_MODE=import|render.
Never deletes an existing asset or modifies another character's content.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import traceback
import sys

import unreal

CONFIG = json.loads(Path(os.environ['UZ_ENGINE_CHECK_CONFIG']).read_text(encoding='utf8'))
sys.path.insert(0, CONFIG['root'])
OUT = Path(CONFIG['out'])
NAME, NAMESPACE = CONFIG['character'], CONFIG['namespace']
EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
MEL = unreal.MaterialEditingLibrary
REPORT = {'result': 'running', 'engine': unreal.SystemLibrary.get_engine_version()}
TURN_VIEWS = (('front', 0.0), ('three_quarter', 45.0), ('back', 180.0))   # yaw from the +Y front camera, degrees
ROM_WARM_UP = 12   # engine warm-up frames before each ROM pose shot; they stay inside the pose's constant hold


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + '\n', encoding='utf8')


def sha(path):
    with Path(path).open('rb') as stream:
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
        return digest.hexdigest()


def vec(value):
    return [float(value.x), float(value.y), float(value.z)]


def save_asset(asset):
    if not EAL.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f'asset save failed: {asset.get_path_name()}')


def new_asset(name, folder, cls, factory):
    if EAL.does_asset_exist(f'{folder}/{name}'):
        raise RuntimeError(f'refusing to replace existing asset: {folder}/{name}')
    asset = AT.create_asset(name, folder, cls, factory)
    if asset is None:
        raise RuntimeError(f'asset creation failed: {folder}/{name}')
    return asset


def import_textures():
    imported = {}
    for set_name, channels in CONFIG['textures'].items():
        imported[set_name] = {}
        for channel, entry in channels.items():
            task = unreal.AssetImportTask()
            task.filename = entry['path']
            task.destination_path = f'{NAMESPACE}/Textures'
            task.destination_name = f'T_{NAME}_{set_name}_{channel}'
            task.automated = True
            task.replace_existing = False
            task.save = True
            AT.import_asset_tasks([task])
            texture = unreal.load_asset(f'{task.destination_path}/{task.destination_name}')
            if not isinstance(texture, unreal.Texture2D):
                raise RuntimeError(f'texture import failed: {task.filename}')
            texture.set_editor_property('srgb', channel in ('BaseColor', 'Emissive'))
            if channel == 'Normal':
                texture.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_NORMALMAP)
                texture.set_editor_property('flip_green_channel', True)
            elif channel in ('ORM', 'Opacity'):
                texture.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_MASKS)
            save_asset(texture)
            imported[set_name][channel] = texture
    return imported


def membrane_light():
    """What a lit skin lets through, times BaseColor: the values of the game package, kept in one place."""
    import inspect
    from Pipeline.engine.ue_creature_import import Creature
    return tuple(inspect.signature(Creature).parameters['membrane'].default)


def material_master(defaults, masked, light=(), both_sides=False):
    folder = f'{NAMESPACE}/Materials'
    emissive = 'Emissive' in defaults
    suffix = ('Masked' if masked else 'TwoSided' if both_sides else '') + ('Translucent' if light else '') + ('Emissive' if emissive else '') + 'Master'
    master = new_asset(f'M_{NAME}_{suffix}', folder, unreal.Material, unreal.MaterialFactoryNew())
    master.set_editor_property('blend_mode', unreal.BlendMode.BLEND_MASKED if masked else unreal.BlendMode.BLEND_OPAQUE)
    master.set_editor_property('two_sided', masked or both_sides)
    if masked:
        master.set_editor_property('opacity_mask_clip_value', 0.333)
    if light:
        master.set_editor_property('shading_model', unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    kinds = {'BaseColor': unreal.MaterialSamplerType.SAMPLERTYPE_COLOR,
             'Normal': unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL,
             'ORM': unreal.MaterialSamplerType.SAMPLERTYPE_MASKS}
    if masked:
        kinds['Opacity'] = unreal.MaterialSamplerType.SAMPLERTYPE_MASKS
    if emissive:
        kinds['Emissive'] = unreal.MaterialSamplerType.SAMPLERTYPE_COLOR
    nodes = {}
    for i, (name, sampler) in enumerate(kinds.items()):
        node = MEL.create_material_expression(master, unreal.MaterialExpressionTextureSampleParameter2D, -600, i * 300)
        node.set_editor_property('parameter_name', name)
        node.set_editor_property('texture', defaults[name])
        node.set_editor_property('sampler_type', sampler)
        nodes[name] = node
    props = unreal.MaterialProperty
    for name, pin, prop in [('BaseColor', 'RGB', props.MP_BASE_COLOR), ('Normal', 'RGB', props.MP_NORMAL),
                           ('ORM', 'R', props.MP_AMBIENT_OCCLUSION), ('ORM', 'G', props.MP_ROUGHNESS),
                           ('ORM', 'B', props.MP_METALLIC)]:
        if not MEL.connect_material_property(nodes[name], pin, prop):
            raise RuntimeError(f'cannot connect material channel {name}/{pin}')
    if masked and not MEL.connect_material_property(nodes['Opacity'], 'R', props.MP_OPACITY_MASK):
        raise RuntimeError('cannot connect Opacity/R to opacity mask')
    if light:
        # BaseColor x the vector parameter MembraneLight -> subsurface colour, as ue_creature_import.py makes the game package
        through = MEL.create_material_expression(master, unreal.MaterialExpressionVectorParameter, -600, len(kinds) * 300 + 150)
        through.set_editor_property('parameter_name', 'MembraneLight')
        through.set_editor_property('default_value', unreal.LinearColor(*light, 1.0))
        lit = MEL.create_material_expression(master, unreal.MaterialExpressionMultiply, -300, len(kinds) * 300 + 150)
        if not (MEL.connect_material_expressions(nodes['BaseColor'], 'RGB', lit, 'A')
                and MEL.connect_material_expressions(through, 'RGB', lit, 'B')
                and MEL.connect_material_property(lit, '', props.MP_SUBSURFACE_COLOR)):
            raise RuntimeError('cannot connect BaseColor x MembraneLight to subsurface colour')
    if emissive:
        # Emissive RGB x the scalar parameter EmissiveIntensity -> emissive colour
        intensity = MEL.create_material_expression(master, unreal.MaterialExpressionScalarParameter, -600, len(kinds) * 300)
        intensity.set_editor_property('parameter_name', 'EmissiveIntensity')
        intensity.set_editor_property('default_value', 1.0)
        glow = MEL.create_material_expression(master, unreal.MaterialExpressionMultiply, -300, len(kinds) * 300 - 150)
        if not (MEL.connect_material_expressions(nodes['Emissive'], 'RGB', glow, 'A')
                and MEL.connect_material_expressions(intensity, '', glow, 'B')
                and MEL.connect_material_property(glow, '', props.MP_EMISSIVE_COLOR)):
            raise RuntimeError('cannot connect Emissive x EmissiveIntensity to emissive colour')
    MEL.set_material_usage(master, unreal.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    MEL.recompile_material(master)
    save_asset(master)
    return master


def materials(textures):
    folder = f'{NAMESPACE}/Materials'
    masters = {}
    result = {}
    for set_name, channels in textures.items():
        masked = CONFIG.get('materials', {}).get(set_name, {}).get('masked', False)
        if masked and 'Opacity' not in channels:
            raise RuntimeError(f'{set_name}: masked material requires Opacity')
        light = membrane_light() if CONFIG.get('materials', {}).get(set_name, {}).get('translucent') else ()
        both_sides = CONFIG.get('materials', {}).get(set_name, {}).get('two_sided', False)
        kind = (masked, 'Emissive' in channels, light, both_sides)
        if kind not in masters:
            masters[kind] = material_master(channels, masked, light, both_sides)
        instance = new_asset(f'MI_{NAME}_{set_name}', folder, unreal.MaterialInstanceConstant,
                             unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(instance, masters[kind])
        for channel, texture in channels.items():
            MEL.set_material_instance_texture_parameter_value(instance, channel, texture)
        if 'Emissive' in channels:
            MEL.set_material_instance_scalar_parameter_value(instance, 'EmissiveIntensity',
                                                             CONFIG['materials'][set_name]['emissive_intensity'])
        MEL.update_material_instance(instance)
        save_asset(instance)
        result[set_name] = instance
    return result


def inspect_materials(instances):
    result = {}
    for name, instance in instances.items():
        parent = instance.get_editor_property('parent')
        blend = parent.get_editor_property('blend_mode')
        node = MEL.get_material_property_input_node(parent, unreal.MaterialProperty.MP_OPACITY_MASK)
        result[name] = {
            'parent': parent.get_path_name(),
            'blend_mode': 'masked' if blend == unreal.BlendMode.BLEND_MASKED else
                          'opaque' if blend == unreal.BlendMode.BLEND_OPAQUE else str(blend),
            'two_sided': bool(parent.get_editor_property('two_sided')),
            'opacity_mask_clip_value': float(parent.get_editor_property('opacity_mask_clip_value')),
            'opacity_parameter': str(node.get_editor_property('parameter_name'))
                if isinstance(node, unreal.MaterialExpressionTextureSampleParameter2D) else None,
            'opacity_output': str(MEL.get_material_property_input_node_output_name(
                parent, unreal.MaterialProperty.MP_OPACITY_MASK)) if node is not None else None,
        }
        if CONFIG.get('materials', {}).get(name, {}).get('translucent'):
            lit = MEL.get_material_property_input_node(parent, unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
            inputs = list(MEL.get_inputs_for_material_expression(parent, lit)) if isinstance(
                lit, unreal.MaterialExpressionMultiply) else []
            colour = MEL.get_material_instance_vector_parameter_value(instance, 'MembraneLight')
            model = parent.get_editor_property('shading_model')
            result[name].update(
                shading_model='two_sided_foliage' if model == unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE else str(model),
                subsurface_inputs=[str(n.get_editor_property('parameter_name')) for n in inputs if isinstance(
                    n, (unreal.MaterialExpressionTextureSampleParameter2D, unreal.MaterialExpressionVectorParameter))],
                membrane_light=[float(colour.r), float(colour.g), float(colour.b)], package_membrane_light=list(membrane_light()))
        if 'emissive_intensity' in CONFIG.get('materials', {}).get(name, {}):
            glow = MEL.get_material_property_input_node(parent, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
            inputs = list(MEL.get_inputs_for_material_expression(parent, glow)) if isinstance(
                glow, unreal.MaterialExpressionMultiply) else []
            result[name].update(
                emissive_inputs=[str(n.get_editor_property('parameter_name')) for n in inputs if isinstance(
                    n, (unreal.MaterialExpressionTextureSampleParameter2D, unreal.MaterialExpressionScalarParameter))],
                emissive_intensity=float(MEL.get_material_instance_scalar_parameter_value(instance, 'EmissiveIntensity')))
    return result


def import_skeletal(existing_skeleton=None):
    skeleton_path = existing_skeleton or CONFIG.get('existing_skeleton')
    skeleton = unreal.load_asset(skeleton_path) if skeleton_path else None
    if skeleton_path and not isinstance(skeleton, unreal.Skeleton):
        raise RuntimeError(f'existing_skeleton is not a saved Skeleton: {skeleton_path}')
    pipe = unreal.InterchangeGenericAssetsPipeline()
    if skeleton is not None:
        shared = pipe.get_editor_property('common_skeletal_meshes_and_animations_properties')
        shared.set_editor_property('skeleton', skeleton)
        shared.set_editor_property('try_auto_select_skeleton', False)
    common = pipe.get_editor_property('common_meshes_properties')
    for key, value in {'recompute_normals': False, 'recompute_tangents': True, 'use_mikk_t_space': True,
                       'force_all_mesh_as_type': unreal.InterchangeForceMeshType.IFMT_SKELETAL_MESH}.items():
        common.set_editor_property(key, value)
    mesh_options = pipe.get_editor_property('mesh_pipeline')
    for key, value in {'import_skeletal_meshes': True, 'import_static_meshes': False,
                       'create_physics_asset': True, 'build_nanite': False, 'import_morph_targets': False}.items():
        mesh_options.set_editor_property(key, value)
    pipe.get_editor_property('material_pipeline').set_editor_property('import_materials', False)
    pipe.get_editor_property('animation_pipeline').set_editor_property('import_animations', False)
    pipe.set_editor_property('asset_name', f'SKM_{NAME}')
    task = unreal.AssetImportTask()
    task.filename = str(OUT / f'export/SKM_{NAME}.fbx')
    task.destination_path = f'{NAMESPACE}/Meshes'
    task.automated = True
    task.replace_existing = False
    task.save = True
    task.options = pipe
    # AssetImportTask.options ignores transient Interchange pipelines. Explicit
    # overrides preserve normal/material settings for new and shared skeletons.
    params = unreal.ImportAssetParameters()
    params.is_automated = True
    params.replace_existing = False
    params.override_pipelines = [unreal.SoftObjectPath(pipe.get_path_name())]
    manager = unreal.InterchangeManager.get_interchange_manager_scripted()
    source_data = unreal.InterchangeManager.create_source_data(task.filename)
    loaded = list(manager.import_asset(task.destination_path, source_data, params) or [])
    for asset in loaded:
        save_asset(asset)
    meshes = [o for o in loaded if isinstance(o, unreal.SkeletalMesh)]
    if len(meshes) != 1:
        raise RuntimeError(f'expected one skeletal mesh; received {[o.get_path_name() for o in meshes]}')
    if skeleton is not None and meshes[0].get_editor_property('skeleton') != skeleton:
        raise RuntimeError('import did not retain the explicitly requested Skeleton')
    return meshes[0]


def mesh_inventory(mesh):
    """What the reviewer needs to see one combined skinned mesh: every SkeletalMesh asset in this check's namespace
    (exactly the candidate), its material slot, LOD and LOD0 section counts, read from Unreal in this process."""
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    registry.scan_paths_synchronous([NAMESPACE], True)
    assets = sorted(f'{d.package_name}.{d.asset_name}' for d in registry.get_assets_by_path(NAMESPACE, recursive=True)
                    if str(d.asset_class_path.asset_name) == 'SkeletalMesh')
    editor = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
    return {'namespace': NAMESPACE, 'skeletal_mesh_assets': assets,
            'material_slot_count': len(mesh.get_editor_property('materials')),
            'lod_count': int(unreal.SkeletalMeshEditorSubsystem.get_lod_count(mesh)),
            'lod0_section_count': int(editor.get_num_sections(mesh, 0))}


def preview_inventory(actors, level):
    """Every SkeletalMeshActor in the Preview level with the mesh it holds; the check needs exactly one."""
    found = []
    for actor in actors:
        if isinstance(actor, unreal.SkeletalMeshActor):
            mesh = actor.skeletal_mesh_component.get_skeletal_mesh_asset()
            found.append({'actor': actor.get_path_name(), 'mesh': mesh.get_path_name() if mesh else None})
    return {'level': level, 'skeletal_mesh_actors': found}


def rom_end(count, hold):
    """The end of the ROM sequence: every pose of the set holds its frames, however many poses the set has."""
    return count * hold


def rom_shots(count, hold, warm_up):
    """One single-frame camera cut per ROM pose, at the middle of its hold. MRQ resets the renderer history (lighting,
    shadows, previous-frame skinning) at each cut, and its engine warm-up walks back warm_up + 1 frames before the
    capture, which must stay inside the same constant hold so the history is built from the captured pose."""
    if not 0 < warm_up + 1 <= hold // 2:
        raise ValueError('ROM warm-up would leave the pose hold')
    return [(i * hold + hold // 2, i * hold + hold // 2 + 1) for i in range(count)]


def inspect_mesh(mesh, instances, textures):
    modifier = unreal.SkeletonModifier()
    if not modifier.set_skeletal_mesh(mesh):
        raise RuntimeError('cannot inspect imported reference skeleton')
    bones = {}
    for name in modifier.get_all_bone_names():
        transform = modifier.get_bone_transform(name, True)
        q = transform.rotation
        parent = str(modifier.get_parent_name(name))
        bones[str(name)] = {'parent': None if parent in ('None', '') else parent,
                            'translation_cm': vec(transform.translation), 'scale': vec(transform.scale3d),
                            'rotation_xyzw': [float(q.x), float(q.y), float(q.z), float(q.w)]}
    bounds = mesh.get_bounds()
    slots = []
    for slot in mesh.get_editor_property('materials'):
        name = str(slot.get_editor_property('material_slot_name'))
        material = slot.get_editor_property('material_interface')
        slots.append({'slot': name, 'material': material.get_path_name() if material else None,
                      'assigned': name in instances and material == instances[name]})
    texture_state = {}
    for name, channels in textures.items():
        texture_state[name] = {}
        for channel, texture in channels.items():
            actual = MEL.get_material_instance_texture_parameter_value(instances[name], channel)
            source = texture.get_editor_property('asset_import_data').get_first_filename()
            texture_state[name][channel] = {'asset': texture.get_path_name(), 'assigned': actual == texture,
                'source_path': source, 'source_sha256': sha(source),
                'srgb': bool(texture.get_editor_property('srgb')),
                'flip_green': bool(texture.get_editor_property('flip_green_channel')) if channel == 'Normal' else None,
                'compression': str(texture.get_editor_property('compression_settings'))}
    skeleton, physics = mesh.get_editor_property('skeleton'), mesh.get_editor_property('physics_asset')
    return {'mesh': mesh.get_path_name(), 'skeleton': skeleton.get_path_name() if skeleton else None,
            'physics_asset': physics.get_path_name() if physics else None, 'bones': bones,
            'dimensions_cm': [2 * v for v in vec(bounds.box_extent)], 'bounds_origin_cm': vec(bounds.origin),
            'material_slots': slots, 'textures': texture_state, 'materials': inspect_materials(instances),
            **mesh_inventory(mesh)}


def import_stage():
    if EAL.does_directory_exist(NAMESPACE):
        raise RuntimeError(f'namespace already exists; refusing to replace candidate: {NAMESPACE}')
    textures = import_textures()
    instances = materials(textures)
    mesh = import_skeletal()
    mesh.modify()
    slots = []
    for slot in mesh.get_editor_property('materials'):
        name = str(slot.get_editor_property('material_slot_name'))
        if name not in instances:
            raise RuntimeError(f'unexpected imported material slot: {name}')
        slot.set_editor_property('material_interface', instances[name])
        slots.append(slot)
    # The Python descriptor dispatches BlueprintSetter; no set_materials method is exposed.
    mesh.materials = slots
    save_asset(mesh)
    if not EAL.save_directory(NAMESPACE, only_if_is_dirty=True, recursive=True):
        raise RuntimeError(f'namespace save failed: {NAMESPACE}')
    REPORT.update(inspect_mesh(mesh, instances, textures), result='ok')
    if CONFIG.get('rom_payload'):
        from Pipeline.engine.engine_rom_editor import prepare
        _, REPORT['rom'] = prepare(mesh, REPORT, CONFIG, True)
    if CONFIG.get('clips_payload'):
        from Pipeline.engine import engine_clips_editor
        REPORT['clips'] = engine_clips_editor.prepare(mesh, REPORT, CONFIG, True)


def render_stage():
    observed = json.loads((OUT / 'export/engine-observed.json').read_text(encoding='utf8'))
    # This process has not imported or assigned anything: read persisted assets.
    mesh = unreal.load_asset(observed['mesh'])
    if not isinstance(mesh, unreal.SkeletalMesh):
        raise RuntimeError('saved skeletal mesh could not be loaded')
    instances = {name: unreal.load_asset(f'{NAMESPACE}/Materials/MI_{NAME}_{name}')
                 for name in CONFIG['textures']}
    textures = {name: {channel: unreal.load_asset(f'{NAMESPACE}/Textures/T_{NAME}_{name}_{channel}')
                      for channel in channels} for name, channels in CONFIG['textures'].items()}
    observed = dict(inspect_mesh(mesh, instances, textures), result='ok')
    REPORT['persisted_observed'] = observed
    animation = None
    if CONFIG.get('rom_payload'):
        from Pipeline.engine.engine_rom_editor import prepare
        animation, REPORT['rom'] = prepare(mesh, observed, CONFIG, False)
    if CONFIG.get('clips_payload'):
        from Pipeline.engine import engine_clips_editor
        REPORT['clips'] = engine_clips_editor.prepare(mesh, observed, CONFIG, False)
    level = f'/Game/{NAME}/Scenes/Preview'
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if not les.load_level(level):
        raise RuntimeError(f'cannot load {level}')
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    candidates = [a for a in eas.get_all_level_actors() if isinstance(a, unreal.SkeletalMeshActor)]
    REPORT['preview'] = preview_inventory(candidates, level)
    if [a['mesh'] for a in REPORT['preview']['skeletal_mesh_actors']] != [observed['mesh']]:
        raise RuntimeError('Preview must contain exactly one SkeletalMeshActor, holding the imported candidate')
    width, _, height = observed['dimensions_cm']
    cx, cy, cz = observed['bounds_origin_cm']
    if animation:
        bounds = REPORT['rom']['bounds_cm']
        width, _, height = [b-a for a,b in zip(bounds['min'],bounds['max'])]
        cx, cy, cz = [(a+b)/2 for a,b in zip(bounds['min'],bounds['max'])]
    distance = max(height * 55 / 36, width * 55 / 24) / 0.88
    if animation and REPORT['rom'].get('pose_set') in ('quadruped', 'hexapod', 'winged_biped', 'tailed_biped', 'serpent', 'dome_quadruped', 'hooked_serpent', 'knuckle_walker', 'heavy_biped', 'hoofed_quadruped'):
        from Pipeline.engine.rom_contract import view_distance
        distance = view_distance([b-a for a,b in zip(bounds['min'],bounds['max'])])
    target = unreal.Vector(cx, cy, cz)
    location = unreal.Vector(cx, cy + distance, cz)
    if animation:
        from Pipeline.engine.rom_contract import ROM_EYES, rom_eye
        if REPORT['rom'].get('pose_set') in ROM_EYES:
            location = unreal.Vector(*[a + b for a, b in zip((cx, cy, cz), rom_eye(REPORT['rom']['pose_set'], [b-a for a,b in zip(bounds['min'],bounds['max'])]))])
    rotation = unreal.MathLibrary.find_look_at_rotation(location, target)
    camera = eas.spawn_actor_from_class(unreal.CineCameraActor, location, rotation)
    camera.set_actor_label('EngineCheckCamera')
    component = camera.get_cine_camera_component()
    filmback = component.get_editor_property('filmback')
    filmback.set_editor_property('sensor_width', 24.0)
    filmback.set_editor_property('sensor_height', 36.0)
    component.set_editor_property('filmback', filmback)
    component.set_editor_property('current_focal_length', 55.0)
    focus = component.get_editor_property('focus_settings')
    focus.set_editor_property('focus_method', unreal.CameraFocusMethod.DISABLE)
    component.set_editor_property('focus_settings', focus)
    folder = f'{NAMESPACE}/Scenes'
    sequence = new_asset('LS_EngineCheck', folder, unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
    sequence.set_display_rate(unreal.FrameRate(30, 1))
    sequence.set_playback_start(0)
    from Pipeline.engine.rom_contract import HOLD, pose_names
    poses = pose_names(REPORT['rom']) if animation else ()
    end_frame = rom_end(len(poses), HOLD) if animation else 1   # past the last pose of the set; MRQ drops the shots beyond it
    sequence.set_playback_end(end_frame)
    binding = sequence.add_possessable(camera)
    cut_track = sequence.add_track(unreal.MovieSceneCameraCutTrack)
    if animation:
        # One shot per pose, not one shot rendered every 30th frame: with a frame step the skipped frames are never
        # rendered, so each capture inherited the previous pose's renderer history (ghost contours, G2 a3).
        shots = rom_shots(len(poses), HOLD, ROM_WARM_UP)
    else:
        shots = [(0, end_frame)]
    for start, end in shots:
        section = cut_track.add_section()
        section.set_range(start, end)
        section.set_camera_binding_id(sequence.get_binding_id(binding))
    if animation:
        actor_binding = sequence.add_possessable(candidates[0])
        track = actor_binding.add_track(unreal.MovieSceneSkeletalAnimationTrack)
        anim_section = track.add_section()
        anim_section.set_range(0, end_frame)
        params = anim_section.get_editor_property('params')
        params.set_editor_property('animation', animation)
        anim_section.set_editor_property('params', params)
        if anim_section.get_editor_property('params').get_editor_property('animation') != animation:
            raise RuntimeError('ROM animation track did not retain the imported-mesh animation')
        REPORT['rom']['sequence'] = sequence.get_path_name()
        REPORT['rom']['actor'] = candidates[0].get_path_name()
        REPORT['rom']['capture'] = {'shots': [list(s) for s in shots], 'engine_warm_up_count': ROM_WARM_UP,
                                    'history': 'reset at each pose shot (camera cut)'}
    save_asset(sequence)
    # G2 turnaround: the rest pose seen from the front, three-quarter and back, one camera per frame (frames 0, 1, 2);
    # a separate sequence without the ROM track, so the ROM frames stay exactly as they are
    turn_sequence = new_asset('LS_EngineCheckTurn', folder, unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
    turn_sequence.set_display_rate(unreal.FrameRate(30, 1))
    turn_sequence.set_playback_start(0)
    turn_sequence.set_playback_end(len(TURN_VIEWS))
    cut_track = turn_sequence.add_track(unreal.MovieSceneCameraCutTrack)
    turn_cameras = {}
    for i, (view, yaw) in enumerate(TURN_VIEWS):
        r = math.radians(yaw)
        spot = unreal.Vector(cx + distance * math.sin(r), cy + distance * math.cos(r), cz)
        cam = eas.spawn_actor_from_class(unreal.CineCameraActor, spot, unreal.MathLibrary.find_look_at_rotation(spot, target))
        cam.set_actor_label(f'EngineCheckTurn_{view}')
        cc = cam.get_cine_camera_component()
        cc.set_editor_property('filmback', filmback)
        cc.set_editor_property('current_focal_length', 55.0)
        cc.set_editor_property('focus_settings', focus)
        cut = cut_track.add_section()
        cut.set_range(i, i + 1)
        cut.set_camera_binding_id(turn_sequence.get_binding_id(turn_sequence.add_possessable(cam)))
        turn_cameras[view] = {'frame': i, 'location_cm': vec(spot), 'target_cm': vec(target), 'focal_mm': 55}
    save_asset(turn_sequence)
    REPORT['turnaround'] = {'sequence': turn_sequence.get_path_name(), 'views': turn_cameras}
    clip_sequence = None
    if CONFIG.get('clips_payload'):
        # the contact pictures of a few clips: one three-quarter camera that holds every sampled pose, one shot per tile
        low, high = CONFIG['clips_bounds_cm']['min'], CONFIG['clips_bounds_cm']['max']
        middle = unreal.Vector(*[(a + b) / 2 for a, b in zip(low, high)])
        reach = math.dist(low, high) / 2 * 1.05 * 55 / 12   # bounding sphere inside the 36x24 mm, 55 mm frame
        spot = unreal.Vector(middle.x + reach * 0.75, middle.y + reach * 0.64, middle.z + reach * 0.17)
        cam = eas.spawn_actor_from_class(unreal.CineCameraActor, spot, unreal.MathLibrary.find_look_at_rotation(spot, middle))
        cam.set_actor_label('EngineCheckClipsCamera')
        cc = cam.get_cine_camera_component()
        wide = cc.get_editor_property('filmback')
        wide.set_editor_property('sensor_width', 36.0)
        wide.set_editor_property('sensor_height', 24.0)
        cc.set_editor_property('filmback', wide)
        cc.set_editor_property('current_focal_length', 55.0)
        cc.set_editor_property('focus_settings', focus)
        clip_sequence, tiles = engine_clips_editor.contact_sequence(CONFIG, folder, new_asset, candidates[0], cam)
        save_asset(clip_sequence)
        REPORT['clips']['contact'] = {'sequence': clip_sequence.get_path_name(), 'tiles': [list(t) for t in tiles],
                                      'location_cm': vec(spot), 'target_cm': vec(middle), 'focal_mm': 55}
    if not les.save_current_level():
        raise RuntimeError('preview level save failed')
    mrq = new_asset('MRQ_EngineCheck', folder, unreal.MoviePipelinePrimaryConfig,
                    unreal.MoviePipelinePrimaryConfigFactory())
    output = mrq.find_or_add_setting_by_class(unreal.MoviePipelineOutputSetting)
    output.set_editor_property('output_directory', unreal.DirectoryPath(str(OUT / 'review')))
    output.set_editor_property('output_resolution', unreal.IntPoint(1024, 1536))
    output.set_editor_property('file_name_format', 'unreal-{frame_number}')
    output.set_editor_property('override_existing_output', False)
    mrq.find_or_add_setting_by_class(unreal.MoviePipelineDeferredPassBase)
    mrq.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_PNG)
    aa = mrq.find_or_add_setting_by_class(unreal.MoviePipelineAntiAliasingSetting)
    for key, value in {'override_anti_aliasing': True, 'anti_aliasing_method': unreal.AntiAliasingMethod.AAM_NONE,
                       'spatial_sample_count': 8, 'temporal_sample_count': 1,
                       'engine_warm_up_count': ROM_WARM_UP if animation else 64,
                       'render_warm_up_count': 32, 'render_warm_up_frames': True}.items():
        aa.set_editor_property(key, value)
    game = mrq.find_or_add_setting_by_class(unreal.MoviePipelineGameOverrideSetting)
    game.set_editor_property('texture_streaming', unreal.MoviePipelineTextureStreamingMethod.DISABLED)
    save_asset(mrq)
    subsystem = unreal.get_editor_subsystem(unreal.MoviePipelineQueueSubsystem)
    queue = subsystem.get_queue()
    if queue.get_jobs():
        raise RuntimeError('private editor unexpectedly has existing MRQ jobs')
    job = queue.allocate_new_job(unreal.MoviePipelineExecutorJob)
    job.set_editor_property('job_name', 'EngineCheck')
    job.set_editor_property('map', unreal.SoftObjectPath(f'{level}.Preview'))
    job.set_editor_property('sequence', unreal.SoftObjectPath(sequence.get_path_name()))
    job.set_configuration(mrq)
    turn_mrq = new_asset('MRQ_EngineCheckTurn', folder, unreal.MoviePipelinePrimaryConfig,
                         unreal.MoviePipelinePrimaryConfigFactory())
    turn_output = turn_mrq.find_or_add_setting_by_class(unreal.MoviePipelineOutputSetting)
    turn_output.set_editor_property('output_directory', unreal.DirectoryPath(str(OUT / 'review/turn')))
    turn_output.set_editor_property('output_resolution', unreal.IntPoint(1024, 1536))
    turn_output.set_editor_property('file_name_format', 'turn-{frame_number}')
    turn_output.set_editor_property('override_existing_output', False)
    turn_mrq.find_or_add_setting_by_class(unreal.MoviePipelineDeferredPassBase)
    turn_mrq.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_PNG)
    turn_aa = turn_mrq.find_or_add_setting_by_class(unreal.MoviePipelineAntiAliasingSetting)
    for key, value in {'override_anti_aliasing': True, 'anti_aliasing_method': unreal.AntiAliasingMethod.AAM_NONE,
                       'spatial_sample_count': 8, 'temporal_sample_count': 1, 'engine_warm_up_count': 64,
                       'render_warm_up_count': 32, 'render_warm_up_frames': True}.items():
        turn_aa.set_editor_property(key, value)
    turn_game = turn_mrq.find_or_add_setting_by_class(unreal.MoviePipelineGameOverrideSetting)
    turn_game.set_editor_property('texture_streaming', unreal.MoviePipelineTextureStreamingMethod.DISABLED)
    save_asset(turn_mrq)
    turn_job = queue.allocate_new_job(unreal.MoviePipelineExecutorJob)
    turn_job.set_editor_property('job_name', 'EngineCheckTurn')
    turn_job.set_editor_property('map', unreal.SoftObjectPath(f'{level}.Preview'))
    turn_job.set_editor_property('sequence', unreal.SoftObjectPath(turn_sequence.get_path_name()))
    turn_job.set_configuration(turn_mrq)
    if clip_sequence:
        clip_mrq = new_asset('MRQ_EngineCheckClips', folder, unreal.MoviePipelinePrimaryConfig,
                             unreal.MoviePipelinePrimaryConfigFactory())
        clip_output = clip_mrq.find_or_add_setting_by_class(unreal.MoviePipelineOutputSetting)
        clip_output.set_editor_property('output_directory', unreal.DirectoryPath(str(OUT / 'review/clips/frames')))
        clip_output.set_editor_property('output_resolution', unreal.IntPoint(960, 640))
        clip_output.set_editor_property('file_name_format', 'clip-{frame_number}')
        clip_output.set_editor_property('override_existing_output', False)
        clip_mrq.find_or_add_setting_by_class(unreal.MoviePipelineDeferredPassBase)
        clip_mrq.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_PNG)
        clip_aa = clip_mrq.find_or_add_setting_by_class(unreal.MoviePipelineAntiAliasingSetting)
        for key, value in {'override_anti_aliasing': True, 'anti_aliasing_method': unreal.AntiAliasingMethod.AAM_NONE,
                           'spatial_sample_count': 4, 'temporal_sample_count': 1, 'engine_warm_up_count': 0,
                           'render_warm_up_count': 32, 'render_warm_up_frames': True}.items():
            clip_aa.set_editor_property(key, value)
        clip_game = clip_mrq.find_or_add_setting_by_class(unreal.MoviePipelineGameOverrideSetting)
        clip_game.set_editor_property('texture_streaming', unreal.MoviePipelineTextureStreamingMethod.DISABLED)
        save_asset(clip_mrq)
        clip_job = queue.allocate_new_job(unreal.MoviePipelineExecutorJob)
        clip_job.set_editor_property('job_name', 'EngineCheckClips')
        clip_job.set_editor_property('map', unreal.SoftObjectPath(f'{level}.Preview'))
        clip_job.set_editor_property('sequence', unreal.SoftObjectPath(clip_sequence.get_path_name()))
        clip_job.set_configuration(clip_mrq)
    executor = unreal.MoviePipelinePIEExecutor(subsystem)
    capture_handle = None
    if animation:
        from Pipeline.engine.engine_rom_editor import capture_monitor
        capture_handle, capture_tick = capture_monitor(executor, mesh, observed, CONFIG, REPORT['rom'])
        globals()['_capture_tick'] = capture_tick

    def failed(ex, pipeline, fatal, error_text):
        REPORT.setdefault('errors', []).append({'fatal': bool(fatal), 'message': str(error_text)})

    def finished(ex, success):
        if capture_handle is not None:
            unreal.unregister_slate_post_tick_callback(capture_handle)
            from Pipeline.engine.rom_contract import pose_names
            samples=REPORT['rom'].get('actor_samples',{})
            if set(samples)!=set(pose_names(REPORT['rom'])) or any(s['status']!='pass' for s in samples.values()) or REPORT['rom'].get('capture_errors'):
                success=False
                REPORT.setdefault('errors',[]).append({'fatal':True,'message':'MRQ actor pose readback failed'})
        REPORT.update(result='ok' if success and not any(e['fatal'] for e in REPORT.get('errors', [])) else 'error',
                      success=bool(success), mesh=observed['mesh'], level=level,
                      camera={'location_cm': vec(location), 'target_cm': vec(target), 'focal_mm': 55})
        write(OUT / 'review/render-receipt.json', REPORT)
        unreal.SystemLibrary.quit_editor()

    # Delegate callbacks and executor must survive this script's return to the editor loop.
    globals().update(_executor=executor, _finished=finished, _failed=failed)
    executor.on_executor_errored_delegate.add_callable(failed)
    executor.on_executor_finished_delegate.add_callable(finished)
    write(OUT / 'review/render-receipt.json', REPORT)
    subsystem.render_queue_with_executor_instance(executor)


mode = os.environ['UZ_ENGINE_CHECK_MODE']
try:
    if mode == 'import':
        import_stage()
    elif mode == 'render':
        render_stage()
    else:
        raise RuntimeError(f'unsupported mode: {mode}')
except Exception:
    REPORT.update(result='error', error=traceback.format_exc())
    unreal.log_error(REPORT['error'])
finally:
    if mode == 'import':
        write(OUT / 'export/engine-observed.json', REPORT)
        unreal.SystemLibrary.quit_editor()
    elif REPORT.get('result') == 'error':
        write(OUT / 'review/render-receipt.json', REPORT)
        unreal.SystemLibrary.quit_editor()
