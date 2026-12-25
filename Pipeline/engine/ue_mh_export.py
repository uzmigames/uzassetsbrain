"""Helpers for the MetaHuman editor scripts (run inside Unreal 5.8 by -ExecutePythonScript): import a static mesh
target through Interchange, export a MetaHuman Character's skeletal meshes as FBX. Imported by
ue_metahuman_base_editor.py and ue_metahuman_conform.py with this folder on sys.path.
"""
import os

import unreal


def export_fbx(asset, path, log=None):
    """One skeletal mesh asset to FBX: no morph targets (a MetaHuman head carries hundreds), no LODs, binary."""
    task = unreal.AssetExportTask()
    task.object = asset
    task.filename = path
    task.automated = True
    task.replace_identical = True
    task.prompt = False
    task.exporter = unreal.SkeletalMeshExporterFBX()
    options = unreal.FbxExportOption()
    for key, value in (('collision', False), ('level_of_detail', False), ('export_morph_targets', False),
                       ('export_preview_mesh', False), ('ascii', False), ('vertex_color', False), ('force_front_x_axis', False)):
        try:
            options.set_editor_property(key, value)
        except Exception as exc:                               # a property missing in this engine version is not fatal
            if log:
                log('OPTION', key, 'not set:', repr(exc))
    task.options = options
    return bool(unreal.Exporter.run_asset_export_task(task))


def export_character_meshes(character, package, fbx_out, log):
    """export_geometry (Head, Body, FullBody skeletal meshes under <package>/Export) then one FBX per asset."""
    if unreal.EditorAssetLibrary.does_directory_exist(f'{package}/Export'):
        unreal.EditorAssetLibrary.delete_directory(f'{package}/Export')
    geo = unreal.MetaHumanGeometryExportParams()
    geo.project_path = package + '/Export'
    geo.head_skeletal_mesh = True
    geo.body_skeletal_mesh = True
    geo.full_body_skeletal_mesh = True
    geo.overwrite_existing_assets = True
    unreal.MetaHumanCharacterExportBlueprintLibrary.export_geometry(character, geo)
    log('GEO_EXPORTED', package + '/Export')
    os.makedirs(fbx_out, exist_ok=True)
    exported = []
    for asset_path in sorted(unreal.EditorAssetLibrary.list_assets(package + '/Export', recursive=True)):
        asset = unreal.EditorAssetLibrary.load_asset(asset_path)
        if not isinstance(asset, unreal.SkeletalMesh):
            continue
        fbx = os.path.join(fbx_out, asset.get_name() + '.fbx').replace('\\', '/')
        ok = export_fbx(asset, fbx, log)
        log('FBX', asset.get_name(), ok, fbx)
        exported.append({'asset': str(asset_path), 'fbx': fbx, 'ok': ok, 'bytes': os.path.getsize(fbx) if os.path.exists(fbx) else 0})
    return exported


def import_static_mesh(fbx, destination, name, log):
    """Interchange import of an FBX as one static mesh (materials and animations off); returns the asset path."""
    pipe = unreal.InterchangeGenericAssetsPipeline()
    common = pipe.get_editor_property('common_meshes_properties')
    common.set_editor_property('recompute_normals', False)
    common.set_editor_property('force_all_mesh_as_type', unreal.InterchangeForceMeshType.IFMT_STATIC_MESH)
    mesh_pipeline = pipe.get_editor_property('mesh_pipeline')
    mesh_pipeline.set_editor_property('import_skeletal_meshes', False)
    mesh_pipeline.set_editor_property('import_static_meshes', True)
    mesh_pipeline.set_editor_property('build_nanite', False)
    enum = unreal.InterchangeCombineStaticMeshesBehavior
    combine_all = [m for m in dir(enum) if m.isupper() and 'ALL' in m and 'NOT' not in m]
    if len(combine_all) == 1:
        mesh_pipeline.set_editor_property('combine_static_meshes_behavior', getattr(enum, combine_all[0]))
    pipe.get_editor_property('material_pipeline').set_editor_property('import_materials', False)
    pipe.get_editor_property('animation_pipeline').set_editor_property('import_animations', False)
    pipe.set_editor_property('asset_name', name)
    task = unreal.AssetImportTask()
    task.filename = fbx
    task.destination_path = destination
    task.automated = True
    task.replace_existing = True
    task.save = True
    task.options = pipe
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    paths = [str(p) for p in task.get_editor_property('imported_object_paths')]
    log('TARGET_IMPORTED', paths)
    for path in paths:
        asset = unreal.load_asset(path)
        if isinstance(asset, unreal.StaticMesh):
            return path
    raise RuntimeError(f'no static mesh imported from {fbx}: {paths}')
