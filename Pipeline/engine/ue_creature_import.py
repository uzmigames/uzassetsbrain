"""Inside the Unreal 5.9 editor (Python, one call per step): a creature brought into /Game/<Name> in the owner's folder
layout (AGENTS.override.md "Unreal folder layout per creature"), for trying its animations, physics and look before its
engine_check attempt. The registered import with its receipts is engine_check.py.

  exec this file, then
    c = Creature('hexapod', skm='.../SKM_<Name>.fbx', anim='<animation stage folder>', maps='<folder>/Body_{}.png')
    c.folders(); c.textures(); c.material(); c.skeletal(); await c.animations()

Texture and material settings follow engine_check_editor.py; the Interchange options follow engine_check_editor.import_skeletal
and engine_clips_editor.import_clip. Everything is replaced in place, so a new pilot is imported over the old one. A Body_Opacity.png beside
the maps makes the material masked and two-sided (wings). Then
ue_ragdoll.build (physics asset), ue_animbp.build (Animation Blueprint) and ue_animbp_live.check."""
import asyncio
import json
from pathlib import Path

import unreal

SUBFOLDERS = ('Animations', 'Blueprints', 'Materials', 'Meshes', 'Rigs', 'Scenes', 'StaticMeshes', 'Textures')
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary


def save(asset):
    if not EAL.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError('save failed: ' + asset.get_path_name())


def put(target, **values):
    for key, value in values.items():
        target.set_editor_property(key, value)


class Creature:
    def __init__(self, name, skm=None, anim=None, maps=None, emissive=4.0, px=2048, membrane=(1.5, 0.6, 0.45), two_sided=False):    # light through a wing is blood red
        self.name, self.root = name, f'/Game/{name}'
        self.skm, self.anim, self.maps, self.emissive, self.px, self.membrane = skm, Path(anim) if anim else None, maps, emissive, px, membrane
        self.two_sided = two_sided                                                 # open cloth or plates whose back can be seen: drawn from both sides, still opaque
        self.cut = bool(maps) and Path(maps.format('Opacity')).is_file()           # an opacity map: torn wings, masked and two-sided

    def folders(self):
        for f in SUBFOLDERS:
            EAL.make_directory(f'{self.root}/{f}')
        return [f for f in SUBFOLDERS if EAL.does_directory_exist(f'{self.root}/{f}')]

    def textures(self):
        out = {}
        for ch in ('BaseColor', 'Normal', 'ORM', 'Emissive') + (('Opacity',) if self.cut else ()):
            task = unreal.AssetImportTask()
            put(task, filename=self.maps.format(ch), destination_path=f'{self.root}/Textures',
                destination_name=f'T_{self.name}_Body_{ch}', automated=True, replace_existing=True, save=True)
            unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
            t = unreal.load_asset(f'{self.root}/Textures/T_{self.name}_Body_{ch}')
            if not isinstance(t, unreal.Texture2D):
                raise RuntimeError('texture import failed: ' + self.maps.format(ch))
            put(t, srgb=ch in ('BaseColor', 'Emissive'), max_texture_size=self.px)
            if ch == 'Normal':                                     # UzPainter exports OpenGL (+Y); Unreal is DirectX
                put(t, compression_settings=unreal.TextureCompressionSettings.TC_NORMALMAP, flip_green_channel=True)
            elif ch in ('ORM', 'Opacity'):
                put(t, compression_settings=unreal.TextureCompressionSettings.TC_MASKS)
            save(t)
            out[ch] = [t.blueprint_get_size_x(), t.blueprint_get_size_y()]
        return out

    def material(self):
        tools, folder = unreal.AssetToolsHelpers.get_asset_tools(), f'{self.root}/Materials'
        for a in (f'MI_{self.name}_Body', f'M_{self.name}_Master'):
            if EAL.does_asset_exist(f'{folder}/{a}'):
                EAL.delete_asset(f'{folder}/{a}')
        m = tools.create_asset(f'M_{self.name}_Master', folder, unreal.Material, unreal.MaterialFactoryNew())
        kinds, nodes, P = unreal.MaterialSamplerType, {}, unreal.MaterialProperty
        samplers = {'BaseColor': kinds.SAMPLERTYPE_COLOR, 'Normal': kinds.SAMPLERTYPE_NORMAL, 'ORM': kinds.SAMPLERTYPE_MASKS,
                    'Emissive': kinds.SAMPLERTYPE_COLOR}
        if self.cut:
            samplers['Opacity'] = kinds.SAMPLERTYPE_MASKS
            put(m, blend_mode=unreal.BlendMode.BLEND_MASKED, two_sided=True, opacity_mask_clip_value=0.333,
                shading_model=unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
        elif self.two_sided:
            put(m, two_sided=True)
        for i, (k, sampler) in enumerate(samplers.items()):
            nodes[k] = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSampleParameter2D, -600, i * 300)
            put(nodes[k], parameter_name=k, texture=unreal.load_asset(f'{self.root}/Textures/T_{self.name}_Body_{k}'), sampler_type=sampler)
        gain = MEL.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -600, 1600)
        put(gain, parameter_name='EmissiveIntensity', default_value=self.emissive)
        glow = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -300, 1050)
        ok = [MEL.connect_material_property(nodes[k], pin, prop) for k, pin, prop in
              (('BaseColor', 'RGB', P.MP_BASE_COLOR), ('Normal', 'RGB', P.MP_NORMAL), ('ORM', 'R', P.MP_AMBIENT_OCCLUSION),
               ('ORM', 'G', P.MP_ROUGHNESS), ('ORM', 'B', P.MP_METALLIC))]
        ok += [MEL.connect_material_expressions(nodes['Emissive'], 'RGB', glow, 'A'), MEL.connect_material_expressions(gain, '', glow, 'B'),
               MEL.connect_material_property(glow, '', P.MP_EMISSIVE_COLOR)]
        if self.cut:
            ok.append(MEL.connect_material_property(nodes['Opacity'], 'R', P.MP_OPACITY_MASK))
            through = MEL.create_material_expression(m, unreal.MaterialExpressionVectorParameter, -600, 1750)
            put(through, parameter_name='MembraneLight', default_value=unreal.LinearColor(*self.membrane, 1.0))
            lit = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -300, 1700)
            ok += [MEL.connect_material_expressions(nodes['BaseColor'], 'RGB', lit, 'A'), MEL.connect_material_expressions(through, 'RGB', lit, 'B'),
                   MEL.connect_material_property(lit, '', P.MP_SUBSURFACE_COLOR)]      # the closed body shades itself; only a single sheet lets light through
        if not all(ok):
            raise RuntimeError(f'material connections: {ok}')
        MEL.set_material_usage(m, unreal.MaterialUsage.MATUSAGE_SKELETAL_MESH)
        MEL.recompile_material(m)
        save(m)
        mi = tools.create_asset(f'MI_{self.name}_Body', folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, m)
        save(mi)
        return mi.get_path_name()

    def _load(self, pipe, folder, source):
        params = unreal.ImportAssetParameters()
        params.is_automated, params.replace_existing = True, True
        params.override_pipelines = [unreal.SoftObjectPath(pipe.get_path_name())]
        manager = unreal.InterchangeManager.get_interchange_manager_scripted()
        return list(manager.import_asset(folder, unreal.InterchangeManager.create_source_data(str(source)), params) or [])

    def skeletal(self):
        pipe = unreal.InterchangeGenericAssetsPipeline()
        put(pipe.get_editor_property('common_meshes_properties'), recompute_normals=False, recompute_tangents=True,
            use_mikk_t_space=True, force_all_mesh_as_type=unreal.InterchangeForceMeshType.IFMT_SKELETAL_MESH)
        put(pipe.get_editor_property('mesh_pipeline'), import_skeletal_meshes=True, import_static_meshes=False,
            create_physics_asset=True, build_nanite=False, import_morph_targets=False)
        put(pipe.get_editor_property('material_pipeline'), import_materials=False)
        put(pipe.get_editor_property('animation_pipeline'), import_animations=False)
        put(pipe, asset_name=f'SKM_{self.name}')
        loaded = self._load(pipe, f'{self.root}/Meshes', self.skm)
        if sum(isinstance(o, unreal.SkeletalMesh) for o in loaded) != 1:
            raise RuntimeError('expected one skeletal mesh: ' + str([o.get_path_name() for o in loaded]))
        for o in loaded:                                           # skeleton and physics asset belong to Rigs
            if isinstance(o, (unreal.Skeleton, unreal.PhysicsAsset)):
                target = f"{self.root}/Rigs/{'SK_' if isinstance(o, unreal.Skeleton) else 'PHYS_'}{self.name}"
                if o.get_path_name().split('.')[0] != target and not EAL.rename_loaded_asset(o, target):
                    raise RuntimeError(f'cannot move {o.get_path_name()} to {target}')
        mesh = unreal.load_asset(f'{self.root}/Meshes/SKM_{self.name}')
        mi = unreal.load_asset(f'{self.root}/Materials/MI_{self.name}_Body')
        slots = list(mesh.get_editor_property('materials'))
        for s in slots:
            s.set_editor_property('material_interface', mi)
        put(mesh, materials=slots)
        save(mesh)
        got = [s.get_editor_property('material_interface') for s in mesh.get_editor_property('materials')]
        if any(g != mi for g in got):
            raise RuntimeError(f'material not assigned: {got}')
        b = mesh.get_bounds()
        return {'mesh': mesh.get_path_name(), 'skeleton': mesh.get_editor_property('skeleton').get_path_name(),
                'physics': str(mesh.get_editor_property('physics_asset')), 'slots': len(slots),
                'size_cm': [round(2 * v, 2) for v in (b.box_extent.x, b.box_extent.y, b.box_extent.z)]}

    async def animations(self, only=None):
        clips = [c for c in json.loads((self.anim / 'clips.json').read_text(encoding='utf-8'))['clips'] if not only or c['name'] in only]
        skeleton = unreal.load_asset(f'{self.root}/Meshes/SKM_{self.name}').get_editor_property('skeleton')
        done, failed = {}, {}
        for c in clips:
            name = f"A_{self.name}_{c['name']}"
            pipe = unreal.InterchangeGenericAssetsPipeline()
            put(pipe.get_editor_property('common_skeletal_meshes_and_animations_properties'), import_only_animations=True,
                try_auto_select_skeleton=False, skeleton=skeleton)
            put(pipe.get_editor_property('animation_pipeline'), import_animations=True, custom_bone_animation_sample_rate=c['fps'])
            put(pipe.get_editor_property('material_pipeline'), import_materials=False)
            put(pipe, asset_name=name)
            made = [o for o in self._load(pipe, f'{self.root}/Animations', self.anim / 'fbx' / f'{name}.fbx') if isinstance(o, unreal.AnimSequence)]
            if len(made) != 1:
                failed[c['name']] = [o.get_path_name() for o in made]
                continue
            if made[0].get_name() != name:
                EAL.rename_loaded_asset(made[0], f'{self.root}/Animations/{name}')
            s = unreal.load_asset(f'{self.root}/Animations/{name}')
            put(s, loop=bool(c['loop']))
            save(s)
            seconds = unreal.AnimationLibrary.get_sequence_length(s)
            if abs(seconds - c['frames'] / c['fps']) > 1e-3:
                failed[c['name']] = f"{seconds:.3f} s, the source {c['frames'] / c['fps']:.3f} s"
            done[c['name']] = round(float(seconds), 3)
            await asyncio.sleep(0)
        return {'imported': len(done), 'failed': failed, 'seconds': done}
